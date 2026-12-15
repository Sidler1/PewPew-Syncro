"""Cue-events analysis: what is in the annotated cues that the first-pass VAD loses?

For each clip with a `vocalizations.tsv` the mode runs Silero with the default VAD settings, takes the annotated cues
that overlap none of the windows the pipeline would decode (the lost cues), and labels the audio of each lost cue with
the audio-event output of FireRedVAD (speech, singing, music) on the original mix and, where a voice stem exists, on the
stem. The result is a markdown table per clip and a summary. CPU only; it changes no default, ASR, VAD, separation or
translation setting. FireRedVAD is the optional extra `cue-events`; its weights are fetched on first use.
"""

from __future__ import annotations

import argparse
import hashlib
import math
import os
import re
import sys
import urllib.error
import urllib.request
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from pewpew_syncro import vocalization
from pewpew_syncro.benchmarks.bench import _clip_video
from pewpew_syncro.benchmarks.check_lines import (
    Line,
    display,
    is_local_only,
    local_video,
    read_lines,
)
from pewpew_syncro.benchmarks.fetch import CLIPS_DIR, DEFAULT_DEST
from pewpew_syncro.benchmarks.vocal import ANNOTATION_NAME
from pewpew_syncro.config import Config
from pewpew_syncro.steps import asr
from pewpew_syncro.steps.ffmpeg import (
    audio_streams,
    extract_audio_args,
    late_start_padding,
    probe_listing,
    run_ffmpeg,
    select_audio_stream,
)
from pewpew_syncro.tools import ToolError, check_ffmpeg, fail_message

SAMPLE_RATE = 16_000
FRAME_SAMPLES = 512  # Silero's chunk at 16 kHz
FRAME_S = FRAME_SAMPLES / SAMPLE_RATE
EVENTS = ("speech", "singing", "music")  # FireRedVAD's AED labels, in this order
NO_EVENT = "none"
MIN_COVERAGE = 0.5  # an event labels a cue when its time spans cover at least this share of the cue
STEM_SUFFIX = ".voice.wav"  # a stem of `<clip>` is `<stems dir>/<clip>.voice.wav`, as written by scripts/check-lines.sh

EXTRA = "cue-events"
INSTALL_COMMAND = f"uv sync --extra {EXTRA}"
# The AED weights of FireRedTeam/FireRedVAD at a pinned commit; the wheel ships none. SHA-256 computed on 2026-12-08.
WEIGHTS_REVISION = "7990aaccc6b7aec1e527743bd30201f2c4a03b8c"
WEIGHTS_URL = f"https://huggingface.co/FireRedTeam/FireRedVAD/resolve/{WEIGHTS_REVISION}/AED"
WEIGHTS_SHA256 = {
    "model.pth.tar": "ad08a4e05b58ca328154e158d24cff57a2fe796ceabb63bb701544c3f7d4f7ad",
    "cmvn.ark": "c87f6f13edf0f0ec7535ddfc9cc3387d9268cb234b70182d566c5e2edf3ca473",
}
WEIGHTS_HOSTS = "huggingface.co and us.aws.cdn.hf.co"
FETCH_COMMAND = "uv run pewpew-syncro-fetch-models --cue-events --only-cue-events"
DOWNLOAD_TIMEOUT_S = 60
CHUNK_BYTES = 1 << 20


class CueEventsError(ToolError):
    """The cue-events extra or its weights are missing, or a file could not be read."""


Span = tuple[float, float]


class EventModel(Protocol):
    def label(self, samples: Any) -> dict[str, list[Span]]:
        """Time spans in seconds per event of 16 kHz mono int16 `samples`; an event without spans may be absent."""


class VadModel(Protocol):
    def analyze(self, audio: Any) -> tuple[list[Span], list[float]]:
        """The windows the pipeline decodes and the Silero speech probability of each `FRAME_S` of float32 `audio`."""


@dataclass(frozen=True)
class CueRow:
    cue_id: int
    text: str
    kind: str
    mix: tuple[str, ...]
    stem: tuple[str, ...] | None
    silero_max: float | None
    stem_silero_max: float | None = None  # as `silero_max`, on the voice stem; None without a stem
    stem_found: bool | None = None  # a decode window overlaps the cue on the voice stem; None without a stem


@dataclass
class ClipResult:
    name: str
    cues: int
    rows: list[CueRow] = field(default_factory=list)
    has_stem: bool = False


def weights_dir() -> Path:
    cache = os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
    return Path(cache) / "pewpew-syncro" / "fireredvad-aed"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        while chunk := file.read(CHUNK_BYTES):
            digest.update(chunk)
    return digest.hexdigest()


def _download(name: str, target: Path, expected: str) -> None:
    """Download one weight file and move it to `target` only when its SHA-256 matches; never leave a corrupt file."""
    part = target.with_name(target.name + ".part")
    digest = hashlib.sha256()
    try:
        with urllib.request.urlopen(f"{WEIGHTS_URL}/{name}", timeout=DOWNLOAD_TIMEOUT_S) as response, part.open("wb") as out:
            while chunk := response.read(CHUNK_BYTES):
                digest.update(chunk)
                out.write(chunk)
    except (urllib.error.URLError, OSError) as err:
        part.unlink(missing_ok=True)
        raise CueEventsError(fail_message(
            f"Could not download the FireRedVAD file {name} ({err}).",
            f"check the network connection ({WEIGHTS_HOSTS} must be reachable) and run again.",
        )) from err
    if digest.hexdigest() != expected:
        part.unlink(missing_ok=True)
        raise CueEventsError(fail_message(
            f"The downloaded FireRedVAD file {name} is corrupt: SHA-256 {digest.hexdigest()}, expected {expected}. "
            "The file was not kept.",
            "run again; if it repeats, the file at the source has changed.",
        ))
    os.replace(part, target)


def ensure_weights() -> Path:
    """Fetch the AED weights on first use, check their SHA-256 and return their folder."""
    folder = weights_dir()
    folder.mkdir(parents=True, exist_ok=True)
    for name, expected in WEIGHTS_SHA256.items():
        target = folder / name
        if target.is_file():
            if _sha256(target) == expected:
                continue
            target.unlink()  # a corrupt file from an earlier run
        _download(name, target, expected)
    return folder


def missing_extra_message() -> str:
    return fail_message(
        "FireRedVAD is not installed; the cue-events mode needs the optional extra.",
        f"in the repository root run `{INSTALL_COMMAND}` (add the extra you already use, for example "
        f"`uv sync --extra rocm --extra {EXTRA}`, or uv removes it), then run again.",
    )


class FireRedEvents:
    """FireRedVAD's audio-event detector on the CPU, loaded from the fetched weights."""

    def __init__(self, folder: Path) -> None:
        try:
            from fireredvad import FireRedAed, FireRedAedConfig
        except ImportError as err:
            raise CueEventsError(missing_extra_message()) from err
        self._aed = FireRedAed.from_pretrained(str(folder), FireRedAedConfig(use_gpu=False))

    def label(self, samples: Any) -> dict[str, list[Span]]:
        result, _ = self._aed.detect(samples)  # int16 samples give the same output as the WAV file
        return {event: [(float(a), float(b)) for a, b in spans] for event, spans in result["event2timestamps"].items()}


class SileroVad:
    """Silero with the default VAD settings: the pipeline's decode windows and the speech probability per chunk."""

    def __init__(self, config: Config | None = None) -> None:
        self._config = config or Config(input_video=Path())

    def analyze(self, audio: Any) -> tuple[list[Span], list[float]]:
        import torch
        from silero_vad import load_silero_vad

        windows = asr.merge_spans(asr._speech_spans(audio, self._config), max_gap=self._config.vad_merge_gap_s)
        threads = torch.get_num_threads()
        model = load_silero_vad()
        torch.set_num_threads(threads)
        probabilities = []
        signal = torch.from_numpy(audio)
        with torch.inference_mode():
            for start in range(0, len(signal), FRAME_SAMPLES):
                chunk = signal[start : start + FRAME_SAMPLES]
                if len(chunk) < FRAME_SAMPLES:
                    chunk = torch.nn.functional.pad(chunk, (0, FRAME_SAMPLES - len(chunk)))
                probabilities.append(float(model(chunk, SAMPLE_RATE).item()))
        return windows, probabilities


def lost_cues(lines: Sequence[Line], windows: Sequence[Span]) -> list[Line]:
    """The cues that overlap none of the windows (touching does not count as overlap)."""
    return [
        line for line in lines
        if all(min(line.end, end) - max(line.start, start) <= 0 for start, end in windows)
    ]


def event_labels(events: dict[str, list[Span]], start: float, end: float) -> tuple[str, ...]:
    """The events whose spans cover at least `MIN_COVERAGE` of the cue [start, end], in `EVENTS` order."""
    length = end - start
    found = []
    for event in EVENTS:
        covered = sum(max(0.0, min(end, b) - max(start, a)) for a, b in events.get(event, []))
        if length > 0 and covered / length >= MIN_COVERAGE:
            found.append(event)
    return tuple(found)


def max_probability(probabilities: Sequence[float], start: float, end: float) -> float | None:
    """The largest Silero probability of the chunks that overlap [start, end]; None when the audio ends before it."""
    first = int(start / FRAME_S)
    last = math.ceil(end / FRAME_S) - 1  # a chunk that only touches the end does not count
    inside = probabilities[first : max(first, last) + 1]
    return max(inside) if inside else None


def analyse_clip(
    name: str, lines: Sequence[Line], mix: Any, vad: VadModel, events: EventModel, stem: Any = None
) -> ClipResult:
    """The lost cues of one clip with their event labels on `mix` and on `stem`; both are 16 kHz mono int16 arrays."""
    windows, probabilities = vad.analyze(mix.astype("float32") / 32768)
    result = ClipResult(name, len(lines), has_stem=stem is not None)
    lost = lost_cues(lines, windows)
    if not lost:
        return result
    mix_events = events.label(mix)
    stem_events = None if stem is None else events.label(stem)
    stem_windows, stem_probabilities = ([], []) if stem is None else vad.analyze(stem.astype("float32") / 32768)
    for line in lost:
        result.rows.append(CueRow(
            line.cue_id, line.text, line.label,
            event_labels(mix_events, line.start, line.end),
            None if stem_events is None else event_labels(stem_events, line.start, line.end),
            max_probability(probabilities, line.start, line.end),
            None if stem is None else max_probability(stem_probabilities, line.start, line.end),
            None if stem is None else not lost_cues([line], stem_windows),
        ))
    return result


def summarize(results: Sequence[ClipResult]) -> dict[str, dict[str, int]]:
    """Per kind: the lost cues, and how many are labelled speech or not on the mix and on the stem.

    `stem_*` count only the cues of the clips that have a stem. A cue is labelled speech when `speech` is among its events.
    """
    summary = {
        kind: {"lost": 0, "mix_speech": 0, "mix_other": 0, "stem_speech": 0, "stem_other": 0}
        for kind in (vocalization.SPEECH, vocalization.VOCALIZATION)
    }
    for result in results:
        for row in result.rows:
            counts = summary[row.kind]
            counts["lost"] += 1
            counts["mix_speech" if "speech" in row.mix else "mix_other"] += 1
            if row.stem is not None:
                counts["stem_speech" if "speech" in row.stem else "stem_other"] += 1
    return summary


def recovery(results: Sequence[ClipResult]) -> dict[str, tuple[int, int | None]]:
    """Per kind: (cues lost on the mix, of those the cues whose window is found on the voice stem).

    When some lost cues of the kind have a stem result, only those cues count. When lost cues exist but none has one,
    the recovered count is None (not measured). A kind without lost cues gives (0, 0).
    """
    summary: dict[str, tuple[int, int | None]] = {}
    for kind in (vocalization.SPEECH, vocalization.VOCALIZATION):
        rows = [row for result in results for row in result.rows if row.kind == kind]
        measured = [row for row in rows if row.stem_found is not None]
        if measured:
            summary[kind] = (len(measured), sum(bool(row.stem_found) for row in measured))
        else:
            summary[kind] = (len(rows), None if rows else 0)
    return summary


def _labels(labels: tuple[str, ...] | None) -> str:
    if labels is None:
        return "n/a"
    return "+".join(labels) or NO_EVENT


def _cell(text: str) -> str:
    return re.sub(r"\s+", " ", text).replace("|", "\\|").strip()


def render(results: Sequence[ClipResult], notes: Sequence[str] = (), stems: bool = False) -> str:
    """The markdown report: one table of lost cues per clip, then the summary.

    With `stems` (a stems folder was given) each table gets the voice-stem Silero and window columns, and the summary
    one recovery line per kind; a clip without a stem shows `n/a` there.
    """
    out = [
        "# Cue events",
        "",
        (
            "Lost cue: an annotated cue that overlaps none of the windows Silero's default settings give the ASR. Events "
            f"are FireRedVAD's labels (speech, singing, music; `{NO_EVENT}` = none covers at least {MIN_COVERAGE:.0%} of "
            "the cue); `n/a` = no stem. Silero max p: the largest speech probability of any 32 ms chunk in the cue on the mix."
        ),
        "",
    ]
    for result in results:
        out.append(f"## {result.name}")
        out.append("")
        out.append(f"{len(result.rows)} of {result.cues} annotated cues are lost.")
        out.append("")
        if result.rows:
            head = "| cue | text | kind | events (mix) | events (stem) | Silero max p |"
            rule = "| --- | --- | --- | --- | --- | --- |"
            if stems:
                head += " Silero max p (stem) | window found (stem) |"
                rule += " --- | --- |"
            out += [head, rule]
            for row in result.rows:
                probability = "n/a" if row.silero_max is None else f"{row.silero_max:.2f}"
                cells = (
                    f"| {row.cue_id} | {_cell(row.text)} | {row.kind} | {_labels(row.mix)} | {_labels(row.stem)} | {probability} |"
                )
                if stems:
                    stem_probability = "n/a" if row.stem_found is None or row.stem_silero_max is None else f"{row.stem_silero_max:.2f}"
                    found = "n/a" if row.stem_found is None else "yes" if row.stem_found else "no"
                    cells += f" {stem_probability} | {found} |"
                out.append(cells)
            out.append("")
    out += [
        "## Summary",
        "",
        "| kind | lost | mix: speech | mix: other | stem: speech | stem: other |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for kind, counts in summarize(results).items():
        out.append(
            f"| {kind} | {counts['lost']} | {counts['mix_speech']} | {counts['mix_other']} | "
            f"{counts['stem_speech']} | {counts['stem_other']} |"
        )
    out.append("")
    out.append("`speech` = FireRedVAD's speech label covers the cue (among others); `other` = it does not. "
               "Stem counts cover only the clips that have a stem.")
    if stems:
        out.append("")
        out += [
            f"lost on the mix / recovered on the stem ({kind}): {lost} / {'n/a' if found is None else found}"
            for kind, (lost, found) in recovery(results).items()
        ]
        out += ["", (
            "Recovered: lost on the mix and a decode window overlaps the cue on the voice stem (same VAD settings). "
            "Clips without a stem are not counted; their stem values are `n/a`. When no lost cue of a kind has a stem "
            "result, the first number counts the cues lost on the mix and the recovery is `n/a` (not measured)."
        )]
    out += ["", *(f"Note: {note}" for note in notes)] if notes else []
    return "\n".join(out) + "\n"


def read_samples(path: Path) -> Any:
    """A 16 kHz mono WAV as int16 samples."""
    import soundfile

    samples, rate = soundfile.read(str(path), dtype="int16")
    if rate != SAMPLE_RATE or samples.ndim != 1:
        raise CueEventsError(f"{display(path)} must be 16 kHz mono WAV.")
    return samples


def extract_16k(ffmpeg: str, source: Path, wav: Path, language: str | None = None) -> None:
    """Write the audio of `source` as 16 kHz mono WAV; with `language` the track in that language, as the pipeline does."""
    wav.parent.mkdir(parents=True, exist_ok=True)
    stream = padding = None
    if language is not None:
        chosen = select_audio_stream(audio_streams(probe_listing(ffmpeg, source)), language)
        stream = chosen.index if chosen else None
        padding = late_start_padding(ffmpeg, source, stream)
    run_ffmpeg(extract_audio_args(ffmpeg, source, wav, stream, padding or ()))


def run(
    clips_dir: Path, media_dir: Path, stems_dir: Path | None, only: list[str] | None,
    vad: VadModel, events_factory: Callable[[], EventModel], work_dir: Path,
) -> tuple[list[ClipResult], list[str]]:
    """Analyse every annotated clip; `notes` say which clips were skipped and why."""
    ffmpeg = check_ffmpeg()
    events = events_factory()  # fails at once when the extra or the weights are missing
    results: list[ClipResult] = []
    notes: list[str] = []
    for annotation in sorted(clips_dir.glob(f"*/{ANNOTATION_NAME}")):
        folder = annotation.parent
        if only and folder.name not in only:
            continue
        if is_local_only(folder):
            video, problem = local_video(folder)
        else:
            video = _clip_video(folder, media_dir)
            problem = None if video.is_file() else (
                f"{folder.name}: skipped, <media>/{video.relative_to(media_dir).as_posix()} is missing; "
                "run `uv run pewpew-syncro-fetch-clips`"
            )
            video = video if problem is None else None
        if video is None:
            notes.append(problem or f"{folder.name}: skipped")
            continue
        try:
            mix_wav = work_dir / f"{folder.name}.mix16k.wav"
            extract_16k(ffmpeg, video, mix_wav, "ja")
            stem = None
            stem_path = None if stems_dir is None else stems_dir / f"{folder.name}{STEM_SUFFIX}"
            if stem_path is not None and stem_path.is_file():
                stem_wav = work_dir / f"{folder.name}.stem16k.wav"
                extract_16k(ffmpeg, stem_path, stem_wav)
                stem = read_samples(stem_wav)
            elif stem_path is not None:
                notes.append(f"{folder.name}: no voice stem <stems>/{stem_path.name}; the stem column stays n/a, "
                             "as do the stem Silero and window columns")
            results.append(analyse_clip(folder.name, read_lines(folder), read_samples(mix_wav), vad, events, stem))
        except (ToolError, OSError, ValueError) as err:
            notes.append(f"{folder.name}: failed, {err}")
    return results, notes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Label the annotated cues that the first-pass VAD loses with FireRedVAD's audio events "
        f"(optional extra: `{INSTALL_COMMAND}`).",
    )
    parser.add_argument("--media", type=Path, default=DEFAULT_DEST, help="folder of the fetched clips (default: %(default)s)")
    parser.add_argument("--clips", nargs="+", metavar="NAME", help="only these clips")
    parser.add_argument(
        "--stems", type=Path, metavar="DIR",
        help=f"folder with a voice stem `<clip>{STEM_SUFFIX}` per clip, for the stem columns and the recovery lines (default: none)",
    )
    parser.add_argument("--output", type=Path, metavar="FILE", help="also write the markdown report to this file")
    args = parser.parse_args(argv)
    import tempfile

    try:
        with tempfile.TemporaryDirectory() as work:
            results, notes = run(
                CLIPS_DIR, args.media, args.stems, args.clips, SileroVad(), lambda: FireRedEvents(ensure_weights()), Path(work)
            )
    except CueEventsError as err:
        print(err, file=sys.stderr)
        return 2
    for note in notes:
        print(f"Note: {note}", file=sys.stderr)
    if not results:
        print("No clip was analysed: no report written.", file=sys.stderr)
        return 1
    report = render(results, notes, stems=args.stems is not None)
    print(report, end="")
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
