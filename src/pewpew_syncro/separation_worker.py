"""Worker of the voice separation; runs in the separation environment (see separation.py), never in the app's one.

`python -m pewpew_syncro.separation_worker VIDEO --language ja --ffmpeg EXE --model-dir DIR --voice-out FILE
--background-out FILE [--cpu]` writes the speech stem and the music plus effects stem as WAV files (the track is
separated in overlapping parts, see `separate`), then prints one
JSON line with its runtime and peak memory (`SeparationStats`) as the last line of stdout.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from dataclasses import asdict
from importlib.metadata import entry_points
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf

from pewpew_syncro.runtime_stats import cuda_peaks_gib, peak_rss_gib
from pewpew_syncro.separation import CHECKPOINT, CONFIG, SeparationError
from pewpew_syncro.steps.base import SeparationStats
from pewpew_syncro.steps.ffmpeg import (
    audio_streams,
    probe_listing,
    run_ffmpeg,
    select_audio_stream,
)
from pewpew_syncro.tools import fail_message

# The track is separated in parts of this length that overlap by this much; the overlap is crossfaded linearly.
PART_SECONDS = 300.0
OVERLAP_SECONDS = 5.0
# One video frame, the tolerance of the stem lengths, when the video's frame rate is unknown.
DEFAULT_FRAME_SECONDS = 1 / 24
_PTS_TIME = re.compile(r"pts_time:(-?\d+(?:\.\d+)?)")
_VIDEO_FPS = re.compile(r"^ *Stream #0:\d+.*?: Video: .*?, (\d+(?:\.\d+)?) fps", re.MULTILINE)


def first_timestamp(ffmpeg: str, source: Path, kind: str, index: int | None = None) -> float | None:
    """Seconds at which the first audio ("a") or video ("v") frame starts, as the container stores it.

    Read from the first frame (`-copyts` keeps the stored time instead of shifting it to 0). None when there is
    no such stream or ffmpeg cannot tell, which callers treat as 0.
    """
    mapping = f"0:{index}" if index is not None else f"0:{kind}:0"
    filtering = ["-af", "ashowinfo"] if kind == "a" else ["-vf", "showinfo"]
    command = [
        ffmpeg, "-hide_banner", "-copyts", "-i", str(source), "-map", mapping, f"-frames:{kind}", "1",
        *filtering, "-f", "null", "-",
    ]
    try:
        result = subprocess.run(command, check=False, capture_output=True, text=True, errors="replace")
    except OSError:
        return None
    found = _PTS_TIME.search(result.stderr)
    return float(found[1]) if found else None


def frame_seconds(listing: str) -> float:
    """Duration of one frame of the first video stream in `ffmpeg -i` output; 1/24 s when it is not given."""
    found = _VIDEO_FPS.search(listing)
    fps = float(found[1]) if found else 0.0
    return 1 / fps if fps > 0 else DEFAULT_FRAME_SECONDS


def late_start(audio: float | None, video: float | None) -> float:
    """Seconds the audio starts after the video; 0 when it starts with it or earlier, or a start is unknown."""
    if audio is None or video is None:
        return 0.0
    return max(0.0, audio - video)


def extract_track(
    ffmpeg: str, source: Path, wav: Path, language: str, start: float | None = None, length: float | None = None
) -> float:
    """Write the audio track of `language`, or an excerpt of it, as the 44.1 kHz stereo the model expects.

    The track is aligned with the video at t=0: when the audio starts later than the video, the start of the WAV is
    padded with silence by that offset. An excerpt (`start`) is not padded. Returns the duration of one video frame.
    """
    listing = probe_listing(ffmpeg, source)
    chosen = select_audio_stream(audio_streams(listing), language)
    seek = [] if start is None else ["-ss", str(start)]
    limit = [] if length is None else ["-t", str(length)]
    mapping = [] if chosen is None else ["-map", f"0:{chosen.index}"]
    padding: list[str] = []
    if start is None:
        offset = late_start(
            first_timestamp(ffmpeg, source, "a", None if chosen is None else chosen.index),
            first_timestamp(ffmpeg, source, "v"),
        )
        if round(offset * 1000) > 0:
            padding = ["-af", f"adelay={round(offset * 1000)}:all=1"]
    run_ffmpeg([
        ffmpeg, "-y", *seek, "-i", str(source), *limit, *mapping,
        "-vn", *padding, "-ac", "2", "-ar", "44100", "-c:a", "pcm_s16le", str(wav),
    ])
    return frame_seconds(listing)


def wav_seconds(path: Path) -> float:
    """Length of a WAV file in seconds, read from its header; PCM and float files alike."""
    try:
        data = path.read_bytes()
        if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
            raise ValueError("not a RIFF/WAVE file")
        byte_rate = None
        position = 12
        while position + 8 <= len(data):
            name, size = data[position:position + 4], struct.unpack("<I", data[position + 4:position + 8])[0]
            body = position + 8
            if name == b"fmt ":
                byte_rate = struct.unpack("<I", data[body + 8:body + 12])[0]
            elif name == b"data":
                if not byte_rate:
                    raise ValueError("no fmt chunk before the data")
                return min(size, len(data) - body) / byte_rate  # a size beyond the file means it was cut short
            position = body + size + (size & 1)
        raise ValueError("no data chunk")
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


def run_msst(model_dir: Path, in_dir: Path, out_dir: Path, cpu: bool) -> None:
    """Run `msst inference` in this process, so that torch's memory peaks and the RSS cover it."""
    (script,) = entry_points(group="console_scripts", name="msst")
    main_function = script.load()
    argv = sys.argv
    sys.argv = [
        "msst", "inference", "--model_type", "bandit",
        "--config_path", str(model_dir / CONFIG),
        "--start_check_point", str(model_dir / CHECKPOINT),
        "--input_folder", str(in_dir), "--store_dir", str(out_dir),
        *(["--force_cpu"] if cpu else ["--device_ids", "0"]),
    ]
    try:
        main_function()
    except SystemExit as err:
        if err.code not in (None, 0):
            raise RuntimeError(f"msst inference exited with {err.code}") from err
    finally:
        sys.argv = argv


def load_separator(model_dir: Path, cpu: bool) -> Any:
    """The model, loaded once for all parts; a context manager whose `separate(audio, sample_rate=)` returns the
    stems `speech`, `music` and `effects` as (channels, samples) arrays. The only place that touches msst's API."""
    from msst import Separator

    return Separator(
        config_path=model_dir / CONFIG, checkpoint_path=model_dir / CHECKPOINT, model_type="bandit",
        **({"force_cpu": True} if cpu else {"device_ids": 0}),
    )


class CrossfadeWriter:
    """Appends consecutive overlapping parts of a stem to a WAV file, with a linear crossfade in each overlap.

    Only the last `overlap` frames of the previous part are held back; the output has as many frames as the parts
    cover together. Every part but the first and last must be longer than twice the overlap.
    """

    def __init__(self, path: Path, rate: int, channels: int, overlap: int) -> None:
        self._file = sf.SoundFile(path, "w", samplerate=rate, channels=channels, format="WAV", subtype="FLOAT")
        self._overlap = overlap
        self._tail: Any = None
        # Weight of the new part: rises from 0 to 1 without reaching either end, so a seam has no level jump.
        self._ramp = ((np.arange(overlap, dtype=np.float32) + 1) / (overlap + 1))[:, None]

    def add(self, part: Any, last: bool) -> None:
        """Append `part`, a (frames, channels) array; the next part must start `overlap` frames before its end."""
        overlap = self._overlap
        if self._tail is not None:
            self._file.write(self._tail * (1 - self._ramp) + part[:overlap] * self._ramp)
            part = part[overlap:]
        if not last:
            self._tail = part[-overlap:]
            part = part[:-overlap]
        self._file.write(part)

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


def separate(args: argparse.Namespace) -> SeparationStats:
    """Write the voice and the background stem; the stems appear only when both are complete.

    The track is extracted once, then separated in parts of `PART_SECONDS` that overlap by `OVERLAP_SECONDS`, so that
    only one part is in memory; a track that fits in one part is one part. The model is loaded once. Each stem is
    appended to its file as it comes, with a linear crossfade in the overlaps.
    Returns what the whole call took and the memory peaks of the process (VRAM: None on the CPU).
    """
    began = time.monotonic()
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
        with sf.SoundFile(track) as source, load_separator(args.model_dir, args.cpu) as separator:
            rate, channels, total = source.samplerate, source.channels, source.frames
            part, overlap, tolerance = round(PART_SECONDS * rate), round(OVERLAP_SECONDS * rate), round(frame * rate)
            if part <= 2 * overlap:
                raise ValueError("a part must be longer than twice the overlap")
            if total == 0:
                raise SeparationError("The extracted audio track is empty.")
            writers = {
                name: CrossfadeWriter(path, rate, channels, overlap) for name, path in (("voice", voice), ("background", background))
            }
            try:
                start = 0
                while True:
                    end = min(start + part, total)
                    source.seek(start)
                    audio = source.read(end - start, dtype="float32", always_2d=True)
                    stems = separator.separate(audio.T, sample_rate=rate)
                    reading = time.monotonic()
                    if missing := {"speech", "music", "effects"} - stems.keys():
                        raise RuntimeError(f"msst returned no stem {sorted(missing)}; it returned {sorted(stems)}")
                    joined = {
                        "voice": np.asarray(stems["speech"], dtype=np.float32).T,
                        "background": np.asarray(stems["music"], dtype=np.float32).T
                        + np.asarray(stems["effects"], dtype=np.float32).T,
                    }
                    for name, writer in writers.items():
                        writer.add(fit_stem(joined[name], end - start, tolerance, name, rate), last=end >= total)
                    mixing += time.monotonic() - reading
                    if end >= total:
                        break
                    start = end - overlap
            finally:
                for writer in writers.values():
                    writer.close()
        finished = time.monotonic()
        check_stem_lengths(track, {"voice": voice, "background": background}, frame)
        shutil.move(background, args.background_out)
        shutil.move(voice, args.voice_out)
    reserved, allocated = cuda_peaks_gib(torch)
    return SeparationStats(
        wall_seconds=round(time.monotonic() - began, 2),
        extract_seconds=round(modelling - extracting, 2),
        model_seconds=round(finished - modelling - mixing, 2),
        mix_seconds=round(mixing, 2),
        peak_vram_reserved_gib=None if reserved is None else round(reserved, 2),
        peak_vram_allocated_gib=None if allocated is None else round(allocated, 2),
        peak_rss_gib=round(peak_rss_gib(), 2),
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Separate the voice from music and effects (BandIt Plus).")
    parser.add_argument("input", type=Path, help="video or audio file")
    parser.add_argument("--language", required=True, help="language of the audio track to separate")
    parser.add_argument("--ffmpeg", required=True, help="ffmpeg executable")
    parser.add_argument("--model-dir", type=Path, required=True, help="folder with the checkpoint and the config")
    parser.add_argument("--voice-out", type=Path, required=True)
    parser.add_argument("--background-out", type=Path, required=True)
    parser.add_argument("--cpu", action="store_true", help="run on the CPU instead of the first GPU")
    try:
        stats = separate(parser.parse_args(argv))
    except SeparationError as err:  # the step shows the end of this output; a traceback would only bury the message
        print(err, file=sys.stderr)
        return 1
    print(json.dumps(asdict(stats)))  # the last line of stdout; the step reads it (separation.read_stats)
    return 0


if __name__ == "__main__":
    sys.exit(main())
