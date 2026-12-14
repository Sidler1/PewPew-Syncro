"""Cut the local-only Overlord clips and their subtitles from the episode, and check the subtitle offset per clip.

    python -m pewpew_syncro.benchmarks.overlord_prepare EPISODE.mkv JA.srt DE.srt [--release NAME] [--clip NAME]
        [--range NAME START END] [--offset NAME SECONDS]

The ranges come from `benchmarks/clips/overlord-ranges.json`; --range, --offset, --release and --episode-label
change it. Per clip it writes `clip.mkv` (the cut of `fetch`), `ja.srt` and `de.srt` into the clip's folder, all
git-ignored. Then Silero VAD finds the speech in the cut audio and the cue shift that fits it best is printed with the
overlap shares. The estimate is never applied: rerun with `--offset NAME SECONDS`. The offset used for the cut is
written to the ranges file when the check says ok or weak, and cleared on a warning, so the bench skips the clip until
a rerun with a good offset. The subtitles must match the release of the video file.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from pewpew_syncro import tools
from pewpew_syncro.benchmarks import local_ranges, subtitle_cut, subtitle_offset
from pewpew_syncro.benchmarks.check_lines import video_seconds
from pewpew_syncro.benchmarks.fetch import CLIPS_DIR, Clip, FetchError, cut
from pewpew_syncro.benchmarks.metrics import parse_srt
from pewpew_syncro.config import Config
from pewpew_syncro.skip import parse_time
from pewpew_syncro.steps.ffmpeg import extract_audio_args, run_ffmpeg

Spans = list[tuple[float, float]]
AudioReader = Callable[[str, Path], Any]  # (ffmpeg, cut video) -> 16 kHz mono float32 samples
Vad = Callable[[Any], Spans]  # samples -> speech spans in seconds


class PrepareError(Exception):
    """A bad input or a failed cut; the message names the clip and the file."""


def read_clip_audio(ffmpeg: str, video: Path) -> Any:
    """The first audio stream of the cut as 16 kHz mono samples."""
    from pewpew_syncro.steps import asr

    with tempfile.TemporaryDirectory(prefix="pewpew-offset-") as scratch:
        wav = Path(scratch) / "audio.wav"
        run_ffmpeg(extract_audio_args(ffmpeg, video, wav))
        return asr._read_audio(wav)


def silero_spans(audio: Any) -> Spans:
    """Speech spans with the default VAD settings, merged as the `--vad-only` bench path does."""
    from pewpew_syncro.steps import asr

    config = Config(input_video=Path())
    return asr.merge_spans(asr._speech_spans(np.asarray(audio, dtype=np.float32), config), max_gap=config.vad_merge_gap_s)


@dataclass(frozen=True)
class Plan:
    name: str
    start: float
    end: float
    start_text: str
    end_text: str
    offset: float  # applied to the cues before the cut


def _write_ranges(path: Path, ranges: dict[str, Any]) -> None:
    path.write_text(json.dumps(ranges, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _override(ranges: dict[str, Any], label: str | None, release: str | None, new_ranges: list[list[str]], offsets: list[list[str]]) -> bool:
    """Apply the command line values to `ranges`; True when something changed. PrepareError on a bad one."""
    clips = ranges.setdefault("clips", {})
    changed = False
    if label is not None:
        ranges["episode"], changed = label, True
    if release is not None:
        ranges["release"], changed = release, True
    for name, start, end in new_ranges:
        if name not in clips:
            raise PrepareError(f"--range: unknown clip {name}; the ranges file has {', '.join(clips)}")
        try:
            if parse_time(end) <= parse_time(start):
                raise PrepareError(f"--range {name}: the end {end} must be after the start {start}")
        except ValueError as err:
            raise PrepareError(f"--range {name}: {err}") from None
        clips[name].update(start=start, end=end)
        changed = True
    for name, seconds in offsets:
        if name not in clips:
            raise PrepareError(f"--offset: unknown clip {name}; the ranges file has {', '.join(clips)}")
        try:
            clips[name]["offset"] = round(float(seconds), 3)
        except ValueError:
            raise PrepareError(f"--offset {name}: {seconds!r} is not a number of seconds") from None
        changed = True
    return changed


def _plans(
    ranges: dict[str, Any], names: list[str] | None, clips_dir: Path, duration: float | None, offsets: dict[str, float],
) -> tuple[list[Plan], list[str]]:
    """The clips to cut and what is wrong with their ranges."""
    where = f"benchmarks/clips/{local_ranges.RANGES_FILE}"
    entries = ranges.get("clips") or {}
    problems, plans = [], []
    for name in names or list(entries):
        entry = entries.get(name)
        if not isinstance(entry, dict):
            problems.append(f"{name}: no entry in {where}")
            continue
        unset = [field for field in ("start", "end") if entry.get(field) is None]
        if unset:
            problems.append(f"{name}: {' and '.join(unset)} not set in {where}; pass --range {name} START END")
            continue
        try:
            start, end = parse_time(str(entry["start"])), parse_time(str(entry["end"]))
        except ValueError as err:
            problems.append(f"{name}: bad range in {where}: {err}")
            continue
        if end <= start:
            problems.append(f"{name}: the end {entry['end']} is not after the start {entry['start']} in {where}")
        elif duration is not None and end > duration:
            problems.append(f"{name}: the range ends at {entry['end']}, after the end of the episode ({duration:.1f} s)")
        elif not (clips_dir / name / "metadata.json").is_file():
            problems.append(f"{name}: the clip folder {clips_dir / name} has no metadata.json")
        else:
            offset = offsets.get(name, entry.get("offset"))
            plans.append(Plan(name, start, end, str(entry["start"]), str(entry["end"]), 0.0 if offset is None else float(offset)))
    return plans, problems


def _empty_cuts(plan: Plan, subtitles: dict[str, tuple[Path, list]]) -> list[str]:
    cut_problems = []
    for lang, (path, cues) in subtitles.items():
        if not subtitle_cut.cut_cues(cues, plan.start, plan.end, plan.offset):
            cut_problems.append(
                f"{plan.name}: no cue of {path} ({lang}.srt) lies in {plan.start_text}-{plan.end_text} with offset "
                f"{plan.offset:g} s; check the range, the offset and that the subtitles match the video"
            )
    return cut_problems


def check_line(name: str, applied: float, estimate: subtitle_offset.OffsetEstimate) -> str:
    """One line for the docs: the applied offset, the best one, the overlap shares and the verdict."""
    text = (
        f"{name}: applied offset {applied:+.2f} s, best {estimate.best:+.2f} s, overlap at applied "
        f"{estimate.share_zero:.0%}, at best {estimate.share_best:.0%}"
    )
    tolerance = subtitle_offset.TOLERANCE_S
    if estimate.verdict == "ok":
        return f"{text}: ok (within {tolerance:g} s)"
    if estimate.verdict == "warning":
        return f"{text}: WARNING shift beyond {tolerance:g} s, not applied; rerun with --offset {name} {applied + estimate.best:.2f}"
    return f"{text}: WEAK estimate (low or flat overlap, the VAD is less reliable here), not applied; check by ear"


def prepare(
    episode: Path,
    ja: Path,
    de: Path,
    clips_dir: Path = CLIPS_DIR,
    names: list[str] | None = None,
    label: str | None = None,
    release: str | None = None,
    new_ranges: list[list[str]] | None = None,
    offsets: list[list[str]] | None = None,
    ffmpeg: str | None = None,
    audio_reader: AudioReader = read_clip_audio,
    vad: Vad = silero_spans,
) -> list[str]:
    """Cut and check the clips; return the report lines. PrepareError before any cut when an input is bad."""
    ranges_path = clips_dir / local_ranges.RANGES_FILE
    try:
        ranges = local_ranges.read_ranges(ranges_path)
    except (OSError, ValueError) as err:
        raise PrepareError(f"cannot read the ranges file {ranges_path}: {err}") from None
    if _override(ranges, label, release, new_ranges or [], offsets or []):
        _write_ranges(ranges_path, ranges)
    problems = [f"{what} {path} does not exist" for what, path in (("episode video", episode), ("JA subtitles", ja), ("DE subtitles", de)) if not path.is_file()]
    if problems:
        raise PrepareError("; ".join(problems))
    try:
        ffmpeg = ffmpeg or tools.check_ffmpeg()
        duration = video_seconds(ffmpeg, episode)
    except (tools.ToolError, OSError, RuntimeError) as err:
        raise PrepareError(f"ffmpeg: {err}") from None
    if duration is None:
        raise PrepareError(f"cannot read the length of the episode video {episode}")
    plans, problems = _plans(ranges, names, clips_dir, duration, {name: round(float(seconds), 3) for name, seconds in offsets or []})
    subtitles = {}
    for lang, path in (("ja", ja), ("de", de)):
        try:
            subtitles[lang] = (path, parse_srt(path.read_text(encoding="utf-8")))
        except (OSError, UnicodeDecodeError) as err:
            raise PrepareError(f"the {lang.upper()} subtitle file {path} cannot be read as UTF-8 SRT: {err}") from None
    for plan in plans:
        problems += _empty_cuts(plan, subtitles)
    if problems:
        raise PrepareError("\n".join(problems))
    lines = []
    for plan in plans:
        folder = clips_dir / plan.name
        for lang, (path, _cues) in subtitles.items():
            try:
                subtitle_cut.cut_file(path, folder / f"{lang}.srt", plan.start, plan.end, plan.offset)
            except subtitle_cut.CutError as err:
                raise PrepareError(f"{plan.name}: {err}") from None
        try:
            video = cut(ffmpeg, episode, Clip(plan.name, folder / "metadata.json", "", 0, "", None, f"{plan.start:.3f}", f"{plan.end:.3f}", plan.name), folder)
        except FetchError as err:
            raise PrepareError(str(err)) from None
        cues = [(cue.start, cue.end) for cue in parse_srt((folder / "ja.srt").read_text(encoding="utf-8"))]
        estimate = subtitle_offset.estimate_offset(cues, vad(audio_reader(ffmpeg, video)))
        entry = ranges["clips"][plan.name]
        entry["offset"] = None if estimate.verdict == "warning" else round(plan.offset, 3)
        _write_ranges(ranges_path, ranges)
        note = "offset left unset" if entry["offset"] is None else f"offset {plan.offset:+.2f} s written to {local_ranges.RANGES_FILE}"
        lines.append(f"{check_line(plan.name, plan.offset, estimate)}; {note}")
    if ranges.get("release") is None:
        lines.append("note: the release is not set; pass --release NAME, the bench skips the clips until it is")
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Cut the Overlord clips and their subtitles from the episode and check the subtitle offset per clip.",
        epilog="The subtitles must match the release of the video file. The estimated offset is only printed; apply it with --offset.",
    )
    parser.add_argument("episode", type=Path, help="the episode video file")
    parser.add_argument("ja", type=Path, help="the Japanese SRT of the episode (UTF-8)")
    parser.add_argument("de", type=Path, help="the German SRT of the episode (UTF-8)")
    parser.add_argument("--clip", action="append", metavar="NAME", help="only this clip (repeatable; default: all of the ranges file)")
    parser.add_argument("--range", action="append", nargs=3, default=[], metavar=("NAME", "START", "END"), help="set the range of a clip (seconds, mm:ss or HH:MM:SS) and write it to the ranges file")
    parser.add_argument("--offset", action="append", nargs=2, default=[], metavar=("NAME", "SECONDS"), help="shift the cues of a clip by this before the cut (the suggestion of a warning)")
    parser.add_argument("--episode-label", metavar="TEXT", help="the episode label, written to the ranges file")
    parser.add_argument("--release", metavar="NAME", help="the release name of the video file, written to the ranges file")
    parser.add_argument("--clips-dir", type=Path, default=CLIPS_DIR, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    try:
        lines = prepare(
            args.episode, args.ja, args.de, args.clips_dir, args.clip, args.episode_label, args.release, args.range, args.offset
        )
    except PrepareError as err:
        print(err, file=sys.stderr)
        return 2
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
