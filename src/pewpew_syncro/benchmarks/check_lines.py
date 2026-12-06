"""Listening check of the annotated fight-clip lines: a checklist TSV and one short excerpt per line.

A person listens to each annotated line (the draft label is `speech` or `vocalization`) in the clip mix and, where the
separation environment exists, in the voice stem, and writes into the checklist what they heard. Run it with
`scripts/check-lines.sh`; docs: docs/benchmarks/vocalizations.md#listening-check. Nothing here changes ASR, VAD,
separation or translation, and no output is ever committed.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from pewpew_syncro import separation
from pewpew_syncro.benchmarks.bench import _clip_video
from pewpew_syncro.benchmarks.fetch import (
    BENCHMARKS_DIR,
    CLIPS_DIR,
    DEFAULT_DEST,
    digests,
)
from pewpew_syncro.benchmarks.metrics import parse_srt
from pewpew_syncro.benchmarks.vocal import ANNOTATION_NAME, parse_annotation
from pewpew_syncro.steps.ffmpeg import (
    audio_streams,
    probe_listing,
    run_ffmpeg,
    select_audio_stream,
)
from pewpew_syncro.tools import ToolError, check_ffmpeg

REPO_ROOT = BENCHMARKS_DIR.parent
DEFAULT_OUTPUT = BENCHMARKS_DIR / "results" / "check-lines"
PAD_SECONDS = 1.0
SOURCE_LANGUAGE = "ja"
MATCH_TOLERANCE_S = 0.05  # a vocalizations.tsv row and its ja.srt cue have the same times, up to rounding
COLUMNS = (
    "clip", "cue_id", "start", "end", "label", "text", "excerpt_mix", "excerpt_voice", "heard", "text_ok",
)
_DURATION = re.compile(r"Duration: (\d+):(\d{2}):(\d{2}(?:\.\d+)?)")


@dataclass(frozen=True)
class Line:
    """One annotated line: the draft label and the clip-relative span of the cue."""

    clip: str
    cue_id: int
    start: float
    end: float
    label: str
    text: str


def display(path: Path) -> str:
    """The path relative to the repository root, else as given; no absolute path of the account in the output."""
    try:
        return path.resolve().relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def excerpt_span(start: float, end: float, duration: float | None) -> tuple[float, float]:
    """The cue span widened by PAD_SECONDS on both sides and clamped to [0, duration]."""
    low = max(0.0, start - PAD_SECONDS)
    high = end + PAD_SECONDS
    return low, high if duration is None else min(high, duration)


def read_lines(folder: Path) -> list[Line]:
    """The lines of `vocalizations.tsv` of a clip folder, with the cue id of the row.

    The id is the `cue` column; without it, the index of the `ja.srt` cue with the same times, else the row number.
    """
    text = (folder / ANNOTATION_NAME).read_text(encoding="utf-8")
    entries = parse_annotation(text)
    rows = [
        row for row in csv.DictReader(text.lstrip("﻿").splitlines(), delimiter="\t", quoting=csv.QUOTE_NONE)
        if any(row.values())
    ]
    srt = folder / "ja.srt"
    cues = parse_srt(srt.read_text(encoding="utf-8")) if srt.is_file() else []
    lines = []
    for number, (entry, row) in enumerate(zip(entries, rows, strict=True), 1):
        cue = (row.get("cue") or "").strip()
        if not cue.isdigit():
            matching = [
                index for index, c in enumerate(cues, 1)
                if abs(c.start - entry.start) <= MATCH_TOLERANCE_S and abs(c.end - entry.end) <= MATCH_TOLERANCE_S
            ]
            cue = str(matching[0]) if matching else str(number)
        lines.append(Line(folder.name, int(cue), entry.start, entry.end, entry.kind, entry.text))
    return lines


def video_seconds(ffmpeg: str, video: Path) -> float | None:
    """Duration of a media file as ffmpeg lists it; None when it does not say."""
    found = _DURATION.search(probe_listing(ffmpeg, video))
    return None if found is None else int(found[1]) * 3600 + int(found[2]) * 60 + float(found[3])


def cut_excerpt(ffmpeg: str, source: Path, low: float, high: float, target: Path, stream: int | None = None) -> None:
    """Write the part [low, high] of the audio of `source` as 44.1 kHz stereo WAV."""
    target.parent.mkdir(parents=True, exist_ok=True)
    mapping = [] if stream is None else ["-map", f"0:{stream}"]
    run_ffmpeg([
        ffmpeg, "-y", "-ss", f"{low:.3f}", "-i", str(source), "-t", f"{high - low:.3f}", *mapping,
        "-vn", "-ac", "2", "-ar", "44100", "-c:a", "pcm_s16le", str(target),
    ])


def separate_voice(ffmpeg: str, video: Path, voice: Path, extra: str) -> None:
    """Write the voice stem of the video with the existing separation worker (the background stem is thrown away)."""
    voice.parent.mkdir(parents=True, exist_ok=True)
    background = voice.with_name("background.wav")
    command = [
        str(separation.env_python()), "-m", separation.WORKER_MODULE, str(video), "--language", SOURCE_LANGUAGE,
        "--ffmpeg", ffmpeg, "--model-dir", str(separation.ensure_models()),
        "--voice-out", str(voice), "--background-out", str(background),
        *(["--cpu"] if extra == "cpu" else []),
    ]
    try:
        result = subprocess.run(command, check=False, capture_output=True, text=True, errors="replace")
    finally:
        background.unlink(missing_ok=True)
    if result.returncode != 0:
        tail = (result.stderr or result.stdout)[-300:]
        raise separation.SeparationError(f"separation failed with exit code {result.returncode}: {tail}")


def local_video(folder: Path) -> tuple[Path | None, str | None]:
    """The video of a local-only clip checked against `source.sha256` of its metadata.json, or why there is none."""
    source = json.loads((folder / "metadata.json").read_text(encoding="utf-8"))["source"]
    path = folder / source["file"]
    if not path.is_file():
        return None, (
            f"{folder.name}: local-only clip (copyrighted, never fetched) skipped, the video is missing. "
            f"Copy it to {display(path)}, then check it with `sha256sum {display(path)}` "
            f"(expected {source['sha256']}), and run again."
        )
    actual = digests(path)[1]
    if actual != source["sha256"]:
        return None, (
            f"{folder.name}: {display(path)} skipped, SHA-256 {actual} differs from metadata.json "
            f"({source['sha256']}); copy the right file ({source['file']}) and run again."
        )
    return path, None


def is_local_only(folder: Path) -> bool:
    return bool(json.loads((folder / "metadata.json").read_text(encoding="utf-8")).get("local_only"))


def checklist_row(line: Line, mix: str, voice: str) -> dict[str, str]:
    """One row of the checklist; `heard` and `text_ok` stay empty for the listener."""
    clean = " ".join(line.text.split())
    return {
        "clip": line.clip, "cue_id": str(line.cue_id), "start": f"{line.start:.2f}", "end": f"{line.end:.2f}",
        "label": line.label, "text": clean, "excerpt_mix": mix, "excerpt_voice": voice, "heard": "", "text_ok": "",
    }


def write_checklist(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, COLUMNS, delimiter="\t", quoting=csv.QUOTE_NONE, escapechar="\\", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def check_clip(
    folder: Path, video: Path, out_dir: Path, ffmpeg: str, voice_extra: str | None, notes: list[str]
) -> list[dict[str, str]]:
    """The checklist rows of one clip; its excerpts are written below `out_dir/excerpts/<clip>`.

    `voice_extra` is the separation extra, or None when there is no separation environment (no voice excerpts).
    """
    lines = read_lines(folder)
    duration = video_seconds(ffmpeg, video)
    chosen = select_audio_stream(audio_streams(probe_listing(ffmpeg, video)), SOURCE_LANGUAGE)
    voice_stem: Path | None = None
    if voice_extra is not None:
        stem = out_dir / "stems" / f"{folder.name}.voice.wav"
        try:
            print(f"{folder.name}: separating the voice ({voice_extra}), this can take a while", file=sys.stderr)
            separate_voice(ffmpeg, video, stem, voice_extra)
            voice_stem = stem
        except (ToolError, OSError) as err:
            notes.append(f"{folder.name}: voice excerpts skipped, {err}")
    rows = []
    for line in lines:
        low, high = excerpt_span(line.start, line.end, duration)
        stem_name = f"excerpts/{folder.name}/{line.cue_id:02d}"
        mix = voice = ""
        if high > low:
            mix_stream = None if chosen is None else chosen.index
            cut_excerpt(ffmpeg, video, low, high, out_dir / f"{stem_name}.mix.wav", mix_stream)
            mix = f"{stem_name}.mix.wav"
            if voice_stem is not None:
                cut_excerpt(ffmpeg, voice_stem, low, high, out_dir / f"{stem_name}.voice.wav")
                voice = f"{stem_name}.voice.wav"
        else:
            notes.append(f"{folder.name} cue {line.cue_id}: starts after the end of the clip, no excerpt")
        rows.append(checklist_row(line, mix, voice))
    return rows


def run(
    clips_dir: Path, media_dir: Path, out_dir: Path, only: list[str] | None = None, extra: str | None = None
) -> int:
    """Write the checklist and the excerpts of every clip with an annotation; 0 when at least one clip was done."""
    ffmpeg = check_ffmpeg()
    notes: list[str] = []
    has_voice_env = separation.has_separation_env()
    voice_extra = (extra or separation.detect_extra()) if has_voice_env else None
    if not has_voice_env:
        notes.append(
            "Voice stem excerpts skipped (excerpt_voice stays empty): the separation environment is missing. "
            f"Install it with `{separation.install_command(extra or separation.detect_extra())}` "
            "(extra separation-rocm, separation-cuda or separation-cpu) and run again."
        )
    rows: list[dict[str, str]] = []
    for annotation in sorted(clips_dir.glob(f"*/{ANNOTATION_NAME}")):
        folder = annotation.parent
        if only and folder.name not in only:
            continue
        if is_local_only(folder):
            video, problem = local_video(folder)
        else:
            video = _clip_video(folder, media_dir)
            problem = None if video.is_file() else (
                f"{folder.name}: skipped, {display(video)} is missing; run `uv run pewpew-syncro-fetch-clips`"
            )
            video = video if problem is None else None
        if video is None:
            notes.append(problem or f"{folder.name}: skipped")
            continue
        try:
            rows += check_clip(folder, video, out_dir, ffmpeg, voice_extra, notes)
        except (ToolError, OSError, ValueError) as err:
            notes.append(f"{folder.name}: failed, {err}")
    for note in notes:
        print(f"Note: {note}", file=sys.stderr)
    if not rows:
        print("No clip was checked: no checklist written.", file=sys.stderr)
        return 1
    write_checklist(out_dir / "checklist.tsv", rows)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Checklist and listening excerpts of the annotated fight-clip lines.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="folder for the checklist and excerpts (default: %(default)s)")
    parser.add_argument("--media", type=Path, default=DEFAULT_DEST, help="folder of the fetched clips (default: %(default)s)")
    parser.add_argument("--clips", nargs="+", metavar="NAME", help="only these clips")
    parser.add_argument("--separation-extra", choices=("rocm", "cuda", "cpu"), help="extra of the separation environment (default: from torch, else cpu)")
    args = parser.parse_args(argv)
    return run(CLIPS_DIR, args.media, args.output, args.clips, args.separation_extra)


if __name__ == "__main__":
    sys.exit(main())
