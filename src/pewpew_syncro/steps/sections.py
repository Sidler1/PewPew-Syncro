"""Detect the opening and ending of an episode: from its chapter titles, or as music recurring in the series."""

from __future__ import annotations

import json
import logging
import re
import shutil
import sqlite3
import subprocess
from pathlib import Path

from pewpew_syncro import fingerprint
from pewpew_syncro.library import Library
from pewpew_syncro.skip import SkipRange
from pewpew_syncro.steps.base import PipelineContext
from pewpew_syncro.tools import check_ffmpeg

log = logging.getLogger(__name__)

# Whole titles only, so "Preview" or "Part A" never match. An optional number follows: "OP1", "Ending 2".
_NUMBER = r"[\s_-]*\d*"
_TITLES = {
    "opening": re.compile(
        rf"(?:op|opening|intro|introduction|opening (?:theme|credits)|オープニング)(?:{_NUMBER})", re.IGNORECASE
    ),
    "ending": re.compile(
        rf"(?:ed|ending|outro|credits|end credits|ending (?:theme|credits)|closing|エンディング)(?:{_NUMBER})",
        re.IGNORECASE,
    ),
}


def classify(title: str) -> str | None:
    """`opening`, `ending` or None for a chapter title."""
    title = title.strip()
    for kind, pattern in _TITLES.items():
        if pattern.fullmatch(title):
            return kind
    return None


def chapter_ranges(probe: dict) -> list[SkipRange]:
    """Skip ranges of the chapters in an ffprobe `-show_chapters` result whose title is an opening or ending."""
    ranges = []
    for chapter in probe.get("chapters", []):
        kind = classify(str(chapter.get("tags", {}).get("title", "")))
        if kind is None:
            continue
        try:
            start, end = float(chapter["start_time"]), float(chapter["end_time"])
            ranges.append(SkipRange(start, end, kind, "chapter"))
        except (KeyError, TypeError, ValueError):
            continue
    return ranges


def find_ffprobe() -> str | None:
    """ffprobe next to the ffmpeg binary, else on the PATH."""
    ffmpeg = Path(check_ffmpeg())
    sibling = ffmpeg.with_name(ffmpeg.name.replace("ffmpeg", "ffprobe"))
    if sibling != ffmpeg and sibling.is_file():
        return str(sibling)
    return shutil.which("ffprobe")


def read_chapters(ffprobe: str, video: Path) -> dict:
    result = subprocess.run(
        [ffprobe, "-v", "error", "-show_chapters", "-of", "json", str(video)],
        capture_output=True, text=True, errors="replace",
    )
    if result.returncode != 0:
        raise RuntimeError(f"ffprobe failed with exit code {result.returncode}: {result.stderr.strip()}")
    return json.loads(result.stdout)


def detect_chapters(context: PipelineContext) -> list[SkipRange]:
    """Skip detector for the pipeline: opening and ending from the chapters of the input video.

    A video that cannot be probed gives no ranges; the episode is then processed whole.
    """
    try:
        ffprobe = find_ffprobe()
        if ffprobe is None:
            log.warning("Chapter detection skipped: no ffprobe found next to ffmpeg or on the PATH.")
            return []
        return chapter_ranges(read_chapters(ffprobe, context.config.input_video))
    except (OSError, RuntimeError, ValueError) as err:
        log.warning("Chapter detection skipped: %s", err)
        return []


def detect_recurring(context: PipelineContext) -> list[SkipRange]:
    """Skip detector for the pipeline: opening and ending as music that recurs in the series' other episodes.

    Needs a series and the extracted audio. It always stores the episode's fingerprints for the later
    episodes; the pipeline prefers manual and chapter ranges over the ones found here.
    """
    config = context.config
    if config.series_id is None or context.audio_path is None:
        return []
    try:
        library = Library(config.library_path)
        return fingerprint.detect_file(context.audio_path, library, config.series_id, config.input_video.name)
    except (OSError, RuntimeError, ValueError, KeyError, sqlite3.Error) as err:
        log.warning("Recurring music detection skipped: %s", err)
        return []
