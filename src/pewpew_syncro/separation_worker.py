"""Worker of the voice separation; runs in the separation environment (see separation.py), never in the app's one.

`python -m pewpew_syncro.separation_worker VIDEO --language ja --ffmpeg EXE --model-dir DIR --voice-out FILE
--background-out FILE [--cpu] [--separation-model M] [--part-seconds S] [--overlap-seconds S] [--stems-dir DIR] [--inference-batch-size N]` writes the
speech stem and the music plus effects stem as WAV files (the track is separated in overlapping parts, see `separate`),
then prints one JSON line with its runtime and peak memory (`SeparationStats`, plus the process memory after the model
load and after the first part) as the last line of stdout. The model is
BandIt Plus unless `--separation-model bandit-v2-multi` asks for Bandit v2 `multi`. With `--stems-dir` the raw `music.wav`
and `effects.wav` stems are written to DIR as well (the bench uses them); without it nothing else is written or kept.
`--inference-batch-size N` lowers the number of chunks the model runs at once (less memory, more time); unset, the model's
config is used as it is.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import struct
import sys
import tempfile
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any, Self

import numpy as np
import soundfile as sf

from pewpew_syncro.config import DEFAULT_SEPARATION_MODEL, SEPARATION_MODELS
from pewpew_syncro.runtime_stats import cuda_peaks_gib, current_rss_gib, peak_rss_gib
from pewpew_syncro.separation import (
    CHECKPOINT,
    CONFIG,
    V2_CHECKPOINT,
    V2_CONFIG,
    V2_MODEL,
    V2_MODEL_ONLY,
    SeparationError,
)
from pewpew_syncro.separation_seams import check_part_sizes
from pewpew_syncro.steps.base import PIPELINE_FIGURES, SeparationStats
from pewpew_syncro.steps.ffmpeg import (
    audio_streams,
    late_start_padding,
    probe_listing,
    run_ffmpeg,
    select_audio_stream,
)
from pewpew_syncro.tools import fail_message
from pewpew_syncro.wav_header import read_wav_header

# The track is separated in parts of this length that overlap by this much; the overlap is crossfaded linearly.
PART_SECONDS = 300.0
OVERLAP_SECONDS = 5.0
# The seam disagreement in dB (see seam_disagreement) is never lower than this: identical parts and silence give it.
DISAGREEMENT_FLOOR_DB = -120.0
# One video frame, the tolerance of the stem lengths, when the video's frame rate is unknown.
DEFAULT_FRAME_SECONDS = 1 / 24
# Bandit v2 works at 48 kHz and returns its stems at that rate (msst resamples only the input).
V2_RATE = 48000
# The names of the stems each model returns: speech is the voice, music plus effects the background.
STEM_NAMES = {DEFAULT_SEPARATION_MODEL: ("speech", "music", "effects"), V2_MODEL: ("speech", "music", "sfx")}
_BATCH_SIZE = re.compile(r"^(\s+batch_size:\s*)\d+(\s*(?:#.*)?\n?)$")
_VIDEO_FPS = re.compile(r"^ *Stream #0:\d+.*?: Video: .*?, (\d+(?:\.\d+)?) fps", re.MULTILINE)


def frame_seconds(listing: str) -> float:
    """Duration of one frame of the first video stream in `ffmpeg -i` output; 1/24 s when it is not given."""
    found = _VIDEO_FPS.search(listing)
    fps = float(found[1]) if found else 0.0
    return 1 / fps if fps > 0 else DEFAULT_FRAME_SECONDS


def extract_track(ffmpeg: str, source: Path, wav: Path, language: str) -> float:
    """Write the audio track of `language` as the 44.1 kHz stereo the model expects.

    The track is aligned with the video at t=0: when the audio starts later than the video, the start of the WAV is
    padded with silence by that offset. Returns the duration of one video frame.
    """
    listing = probe_listing(ffmpeg, source)
    chosen = select_audio_stream(audio_streams(listing), language)
    mapping = [] if chosen is None else ["-map", f"0:{chosen.index}"]
    padding = late_start_padding(ffmpeg, source, None if chosen is None else chosen.index)
    run_ffmpeg([
        ffmpeg, "-y", "-i", str(source), *mapping,
        "-vn", *padding, "-ac", "2", "-ar", "44100", "-c:a", "pcm_s16le", str(wav),
    ])
    return frame_seconds(listing)


def wav_seconds(path: Path) -> float:
    """Length of a WAV file in seconds, read from its chunk headers (never the data); PCM and float files alike."""
    try:
        fmt, _, size = read_wav_header(path)
        byte_rate = struct.unpack("<I", fmt[8:12])[0]
        if not byte_rate:
            raise ValueError("no fmt chunk before the data")
        return size / byte_rate
    except (OSError, ValueError, struct.error) as err:
        raise SeparationError(f"Could not read the length of {path.name}: {err}.") from err


def check_stem_lengths(track: Path, stems: dict[str, Path], tolerance: float) -> None:
    """Fail when a stem is longer or shorter than the extracted track by more than `tolerance` seconds."""
    expected = wav_seconds(track)
    for name, stem in stems.items():
        actual = wav_seconds(stem)
        if abs(actual - expected) > tolerance:
            raise SeparationError(fail_message(
                f"The {name} stem is {actual:.3f} s long, but the extracted audio track is {expected:.3f} s "
                f"(allowed difference: one video frame, {tolerance:.3f} s); the stems would not line up with the video.",
                "run again; if it repeats, report it with the video's audio track.",
            ))


def convert_checkpoint(checkpoint: dict[str, Any]) -> dict[str, Any]:
    """The weights of the model alone from a Lightning training checkpoint of Bandit v2.

    The `model.` prefix is stripped and the `loss_handler.*` entries of the training are dropped, because msst loads
    strictly. A checkpoint that is already a bare state dict (no `state_dict` key) is read as it is.
    """
    weights = checkpoint.get("state_dict", checkpoint)
    kept = {key.removeprefix("model."): value for key, value in weights.items() if key.startswith("model.")}
    if not kept:
        raise SeparationError(fail_message(
            "The Bandit v2 checkpoint has no `model.*` weights.",
            "delete the model folder and fetch the weights again (`pewpew-syncro-fetch-models --separation-model "
            f"{V2_MODEL} --only-separation`).",
        ))
    return kept


def model_only_checkpoint(model_dir: Path) -> Path:
    """The checkpoint of Bandit v2 that msst can load, made once from the downloaded one and kept next to it.

    The download is read with `weights_only=True`, so no pickled code runs. The file appears atomically.
    """
    target = model_dir / V2_MODEL_ONLY
    if target.is_file():
        return target
    import torch

    weights = convert_checkpoint(torch.load(model_dir / V2_CHECKPOINT, map_location="cpu", weights_only=True))
    part = target.with_name(target.name + ".part")
    try:
        torch.save(weights, part)
        os.replace(part, target)
    finally:
        part.unlink(missing_ok=True)
    return target


class ResampledSeparator:
    """A separator whose stems come back at the sample rate of the input: msst returns them at the model's rate."""

    def __init__(self, inner: Any, model_rate: int) -> None:
        self._inner, self._rate, self._entered = inner, model_rate, None

    def __enter__(self) -> Self:
        self._entered = self._inner.__enter__()
        return self

    def __exit__(self, *exc_info: object) -> Any:
        return self._inner.__exit__(*exc_info)

    def separate(self, audio: Any, sample_rate: int | None = None) -> dict[str, Any]:
        stems = self._entered.separate(audio, sample_rate=sample_rate)
        if sample_rate is None or sample_rate == self._rate:
            return stems
        import librosa

        return {
            name: librosa.resample(np.asarray(stem, dtype=np.float32), orig_sr=self._rate, target_sr=sample_rate, axis=-1)
            for name, stem in stems.items()
        }


def batch_size_value(text: str) -> int:
    """A positive integer from the command line; anything else is an argparse error with a clear message."""
    try:
        value = int(text)
    except ValueError:
        value = 0
    if value < 1:
        raise argparse.ArgumentTypeError(f"must be a whole number of at least 1, not {text!r}")
    return value


def config_with_batch_size(config_text: str, batch_size: int) -> str:
    """The text of a model config with `inference.batch_size` set to `batch_size`; every other line stays as it is."""
    lines = config_text.splitlines(keepends=True)
    inside = False
    for number, line in enumerate(lines):
        if line.strip() and not line[0].isspace() and not line.lstrip().startswith("#"):
            inside = line.split("#")[0].strip() == "inference:"
        elif inside and (found := _BATCH_SIZE.match(line)):
            lines[number] = f"{found[1]}{batch_size}{found[2]}"
            return "".join(lines)
    raise SeparationError(fail_message(
        "The model config has no `inference.batch_size` to lower.",
        "delete the model folder and fetch the weights again with `pewpew-syncro-fetch-models`.",
    ))


def load_separator(
    model_dir: Path, cpu: bool, model: str = DEFAULT_SEPARATION_MODEL, batch_size: int | None = None
) -> Any:
    """The model, loaded once for all parts; a context manager whose `separate(audio, sample_rate=)` returns the
    stems named in `STEM_NAMES[model]` as (channels, samples) arrays at the rate of `audio`. The only place that touches
    msst's API.

    With `batch_size` the model reads a copy of its config (in a temporary folder, gone after the load) whose
    `inference.batch_size` is that many chunks per forward pass; the config on disk is never edited.
    """
    from msst import Separator

    device = {"force_cpu": True} if cpu else {"device_ids": 0}
    config = model_dir / (V2_CONFIG if model == V2_MODEL else CONFIG)
    checkpoint = model_only_checkpoint(model_dir) if model == V2_MODEL else model_dir / CHECKPOINT
    model_type = "bandit_v2" if model == V2_MODEL else "bandit"
    if batch_size is None:
        separator = Separator(config_path=config, checkpoint_path=checkpoint, model_type=model_type, **device)
    else:
        with tempfile.TemporaryDirectory() as scratch:  # msst reads the config while it loads, so the copy is not needed after
            lowered = Path(scratch, config.name)
            lowered.write_text(config_with_batch_size(config.read_text(encoding="utf-8"), batch_size), encoding="utf-8")
            separator = Separator(config_path=lowered, checkpoint_path=checkpoint, model_type=model_type, **device)
    return ResampledSeparator(separator, V2_RATE) if model == V2_MODEL else separator


def join_stems(stems: dict[str, Any], model: str) -> dict[str, Any]:
    """The `voice` and `background` stems, as (frames, channels) float32 arrays, of what the model returned.

    Voice is the speech stem; the background is the music stem plus the effects stem (`effects` of BandIt Plus, `sfx` of
    Bandit v2). A missing stem is an error naming those the model returned.
    """
    speech, music, effects = STEM_NAMES[model]
    if missing := {speech, music, effects} - stems.keys():
        raise RuntimeError(f"msst returned no stem {sorted(missing)}; it returned {sorted(stems)}")
    return {
        "voice": np.asarray(stems[speech], dtype=np.float32).T,
        "background": np.asarray(stems[music], dtype=np.float32).T + np.asarray(stems[effects], dtype=np.float32).T,
    }


def raw_stems(stems: dict[str, Any], model: str) -> dict[str, Any]:
    """The `music` and `effects` stems the model returned, before `join_stems` adds them, as (frames, channels) arrays.

    Same names and error as `join_stems`: `effects` is the model's `effects` or `sfx` stem.
    """
    speech, music, effects = STEM_NAMES[model]
    if missing := {speech, music, effects} - stems.keys():
        raise RuntimeError(f"msst returned no stem {sorted(missing)}; it returned {sorted(stems)}")
    return {
        "music": np.asarray(stems[music], dtype=np.float32).T,
        "effects": np.asarray(stems[effects], dtype=np.float32).T,
    }


def seam_disagreement(tail: Any, head: Any, mixed: Any, seam_s: float) -> dict[str, float]:
    """How much the two versions of an overlap differ before they are crossfaded.

    `tail` and `head` are the (frames, channels) overlap as the previous and the new part gave it, `mixed` the crossfaded
    overlap that is written, `seam_s` the middle of the crossfade in seconds. `disagreement_db` is
    10 * log10(energy(tail - head) / energy(mixed)), summed over all frames and channels in float64, so 0 dB means the
    parts differ as much as the signal is loud and lower is better; identical parts and an overlap without energy give
    `DISAGREEMENT_FLOOR_DB`, which is also the lowest value. `max_abs_diff` is the largest |tail - head| of any sample.
    """
    difference = np.subtract(tail, head, dtype=np.float64)
    difference_energy = float(np.sum(difference * difference))
    mixed_energy = float(np.sum(np.square(mixed, dtype=np.float64)))
    if difference_energy <= 0 or mixed_energy <= 0:
        decibel = DISAGREEMENT_FLOOR_DB
    else:
        decibel = max(DISAGREEMENT_FLOOR_DB, 10 * float(np.log10(difference_energy / mixed_energy)))
    return {"seam_s": seam_s, "disagreement_db": decibel, "max_abs_diff": float(np.max(np.abs(difference)))}


class CrossfadeWriter:
    """Appends consecutive overlapping parts of a stem to a WAV file, with a linear crossfade in each overlap.

    Only the last `overlap` frames of the previous part are held back; the output has as many frames as the parts
    cover together. Every part but the first and last must be longer than twice the overlap.

    Before each overlap is mixed, the two versions of it (the held-back tail of the previous part and the head of the new
    one) are compared and the result is appended to `seams`; the comparison does not touch what is written.
    """

    def __init__(self, path: Path, rate: int, channels: int, overlap: int) -> None:
        self._file = sf.SoundFile(path, "w", samplerate=rate, channels=channels, format="WAV", subtype="FLOAT")
        self._rate = rate
        self._overlap = overlap
        self._written = 0  # frames written to the file so far
        self._tail: Any = None
        # Weight of the new part: rises from 0 to 1 without reaching either end, so a seam has no level jump.
        self._ramp = ((np.arange(overlap, dtype=np.float32) + 1) / (overlap + 1))[:, None]
        self.seams: list[dict[str, float]] = []

    def add(self, part: Any, last: bool) -> None:
        """Append `part`, a (frames, channels) array; the next part must start `overlap` frames before its end."""
        overlap = self._overlap
        if self._tail is not None:
            head = part[:overlap]
            mixed = self._tail * (1 - self._ramp) + head * self._ramp
            self.seams.append(seam_disagreement(self._tail, head, mixed, (self._written + overlap / 2) / self._rate))
            self._write(mixed)
            part = part[overlap:]
        if not last:
            self._tail = part[-overlap:]
            part = part[:-overlap]
        self._write(part)

    def _write(self, frames: Any) -> None:
        self._file.write(frames)
        self._written += len(frames)

    def close(self) -> None:
        self._file.close()


def fit_stem(stem: Any, frames: int, tolerance: int, name: str, rate: int) -> Any:
    """The (frames, channels) stem cut or padded with silence to `frames`; a bigger difference than `tolerance` is an error."""
    if abs(len(stem) - frames) > tolerance:
        raise SeparationError(fail_message(
            f"The {name} stem is {len(stem) / rate:.3f} s long, but the part of the extracted audio track is {frames / rate:.3f} s "
            f"(allowed difference: one video frame, {tolerance / rate:.3f} s); the stems would not line up with the video.",
            "run again; if it repeats, report it with the video's audio track.",
        ))
    if len(stem) >= frames:
        return stem[:frames]
    return np.concatenate([stem, np.zeros((frames - len(stem), stem.shape[1]), dtype=stem.dtype)])


def mark_memory(marks: dict[str, float | None] | None, point: str) -> None:
    """Record the peak and the current resident memory of the process (GiB) as `rss_<point>_peak_gib` and `rss_<point>_gib`."""
    if marks is not None:
        peak, now = peak_rss_gib(), current_rss_gib()
        marks[f"rss_{point}_peak_gib"] = round(peak, 2)
        marks[f"rss_{point}_gib"] = None if now is None else round(now, 2)


def separate(args: argparse.Namespace) -> SeparationStats:
    """Write the voice and the background stem; the stems appear only when both are complete.

    The track is extracted once, then separated in parts of `args.part_seconds` (default `PART_SECONDS`) that overlap by
    `args.overlap_seconds` (default `OVERLAP_SECONDS`), so that only one part is in memory; a track that fits in one part is one part. The model is loaded once. Each stem is
    appended to its file as it comes, with a linear crossfade in the overlaps.
    Returns what the whole call took and the memory peaks of the process (VRAM: None on the CPU). When `args.marks` is a dict,
    the process memory after the model load (`after_load`) and after the first part (`after_first_part`) is added to it.
    """
    began = time.monotonic()
    stems_dir: Path | None = getattr(args, "stems_dir", None)
    marks: dict[str, float | None] | None = getattr(args, "marks", None)
    batch_size: int | None = getattr(args, "inference_batch_size", None)
    torch = None
    if not args.cpu:
        import torch

        if not torch.cuda.is_available():
            raise RuntimeError("torch sees no GPU; use the separation-cpu extra (or --separation-extra cpu)")
    args.voice_out.parent.mkdir(parents=True, exist_ok=True)
    args.background_out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.voice_out.parent) as work:
        track = Path(work, "clip.wav")
        voice, background = Path(work, "voice.wav"), Path(work, "background.wav")
        extracting = time.monotonic()
        frame = extract_track(args.ffmpeg, args.input, track, args.language)
        modelling = time.monotonic()
        mixing = 0.0  # seconds spent on summing the background and writing the stems
        # The default model is loaded exactly as before; only the opt-in one is named.
        load = (
            load_separator(args.model_dir, args.cpu) if args.separation_model == DEFAULT_SEPARATION_MODEL
            else load_separator(args.model_dir, args.cpu, args.separation_model)
        ) if batch_size is None else load_separator(args.model_dir, args.cpu, args.separation_model, batch_size)
        with sf.SoundFile(track) as source, load as separator:
            mark_memory(marks, "after_load")
            rate, channels, total = source.samplerate, source.channels, source.frames
            part, overlap = round(args.part_seconds * rate), round(args.overlap_seconds * rate)
            tolerance = round(frame * rate)
            if part <= 2 * overlap or overlap <= 0:
                raise ValueError("a part must be longer than twice the overlap, and the overlap longer than 0 samples")
            if total == 0:
                raise SeparationError("The extracted audio track is empty.")
            writers = {
                name: CrossfadeWriter(path, rate, channels, overlap) for name, path in (("voice", voice), ("background", background))
            }
            # Only with --stems-dir: the raw music and effects stems, written part by part like the two outputs.
            stem_writers = {
                name: CrossfadeWriter(Path(work, f"{name}.wav"), rate, channels, overlap)
                for name in (("music", "effects") if stems_dir else ())
            }
            try:
                start = 0
                while True:
                    end = min(start + part, total)
                    source.seek(start)
                    audio = source.read(end - start, dtype="float32", always_2d=True)
                    stems = separator.separate(audio.T, sample_rate=rate)
                    if start == 0:
                        mark_memory(marks, "after_first_part")
                    reading = time.monotonic()
                    joined = join_stems(stems, args.separation_model)
                    for name, writer in writers.items():
                        writer.add(fit_stem(joined[name], end - start, tolerance, name, rate), last=end >= total)
                    if stem_writers:
                        raw = raw_stems(stems, args.separation_model)
                        for name, writer in stem_writers.items():
                            writer.add(fit_stem(raw[name], end - start, tolerance, name, rate), last=end >= total)
                    mixing += time.monotonic() - reading
                    if end >= total:
                        break
                    start = end - overlap
            finally:
                for writer in (*writers.values(), *stem_writers.values()):
                    writer.close()
        finished = time.monotonic()
        check_stem_lengths(
            track, {"voice": voice, "background": background, **{name: Path(work, f"{name}.wav") for name in stem_writers}}, frame
        )
        shutil.move(background, args.background_out)
        shutil.move(voice, args.voice_out)
        if stem_writers:
            stems_dir.mkdir(parents=True, exist_ok=True)
            for name in stem_writers:
                shutil.move(Path(work, f"{name}.wav"), stems_dir / f"{name}.wav")
    reserved, allocated = cuda_peaks_gib(torch)
    return SeparationStats(
        seams={
            name: [
                {"seam_s": round(seam["seam_s"], 3), "disagreement_db": round(seam["disagreement_db"], 2),
                 "max_abs_diff": round(seam["max_abs_diff"], 6)}
                for seam in writer.seams
            ]
            for name, writer in writers.items()
        },
        wall_seconds=round(time.monotonic() - began, 2),
        extract_seconds=round(modelling - extracting, 2),
        model_seconds=round(finished - modelling - mixing, 2),
        mix_seconds=round(mixing, 2),
        peak_vram_reserved_gib=None if reserved is None else round(reserved, 2),
        peak_vram_allocated_gib=None if allocated is None else round(allocated, 2),
        peak_rss_gib=round(peak_rss_gib(), 2),
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Separate the voice from music and effects (BandIt Plus or Bandit v2).")
    parser.add_argument("input", type=Path, help="video or audio file")
    parser.add_argument("--language", required=True, help="language of the audio track to separate")
    parser.add_argument("--ffmpeg", required=True, help="ffmpeg executable")
    parser.add_argument("--model-dir", type=Path, required=True, help="folder with the checkpoint and the config")
    parser.add_argument("--voice-out", type=Path, required=True)
    parser.add_argument("--background-out", type=Path, required=True)
    parser.add_argument("--cpu", action="store_true", help="run on the CPU instead of the first GPU")
    parser.add_argument(
        "--separation-model", choices=SEPARATION_MODELS, default=DEFAULT_SEPARATION_MODEL,
        help="model to separate with; the step names it only when it is not the default (default: %(default)s)",
    )
    parser.add_argument(
        "--part-seconds", type=float, default=PART_SECONDS,
        help=f"length of the parts the track is separated in (default {PART_SECONDS:g}); the step never sets it",
    )
    parser.add_argument(
        "--overlap-seconds", type=float, default=OVERLAP_SECONDS,
        help=f"overlap of consecutive parts, crossfaded (default {OVERLAP_SECONDS:g}); the step never sets it",
    )
    parser.add_argument(
        "--inference-batch-size", type=batch_size_value, default=None, metavar="N",
        help="chunks the model runs at once (its config sets 8 for bandit-v2-multi, 1 for BandIt Plus): fewer use less memory "
        "and more time; the stems stay the same up to rounding. Default: the model's config; the step never sets it",
    )
    parser.add_argument(
        "--stems-dir", type=Path, default=None,
        help="also write the raw music.wav and effects.wav stems (before they are added to the background) to this "
        "folder; only the bench sets it, the step never does",
    )
    args = parser.parse_args(argv)
    try:
        check_part_sizes(args.part_seconds, args.overlap_seconds)
    except ValueError as err:
        parser.error(f"--part-seconds/--overlap-seconds: {err}")
    try:
        args.marks = {}
        stats = separate(args)
    except SeparationError as err:  # the step shows the end of this output; a traceback would only bury the message
        print(err, file=sys.stderr)
        return 1
    figures = {key: value for key, value in asdict(stats).items() if key not in PIPELINE_FIGURES}
    print(json.dumps({**figures, **args.marks}))  # the last line of stdout; the step reads it (separation.read_stats)
    return 0


if __name__ == "__main__":
    sys.exit(main())
