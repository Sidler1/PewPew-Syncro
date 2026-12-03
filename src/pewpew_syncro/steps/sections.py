"""Detect the opening and ending of an episode: from its chapter titles, or as music recurring in the series."""

from __future__ import annotations

import logging
import re
import sqlite3
import subprocess
from pathlib import Path

from pewpew_syncro import fingerprint
from pewpew_syncro.library import Library
from pewpew_syncro.skip import SkipRange
from pewpew_syncro.steps.base import PipelineContext
from pewpew_syncro.steps.ffmpeg import stderr_tail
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
    """Skip ranges of the chapters from `read_chapters` whose title is an opening or ending."""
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


def parse_chapters(metadata: str) -> dict:
    """The [CHAPTER] blocks of ffmpeg's ffmetadata text, times in seconds."""
    blocks: list[dict[str, str]] = []
    block = None
    # A backslash escapes the next character, also a newline inside a value.
    for line in re.findall(r"(?:\\.|[^\\\n])+", metadata, re.DOTALL):
        if line == "[CHAPTER]":
            block = {}
            blocks.append(block)
        elif line == "[STREAM]":
            block = None
        elif block is not None:
            key, _, value = line.partition("=")
            block[key] = re.sub(r"\\(.)", r"\1", value, flags=re.DOTALL)
    return {"chapters": [_chapter(block) for block in blocks]}


def _chapter(block: dict[str, str]) -> dict:
    chapter = {"tags": {"title": block.get("title", "")}}
    try:
        num, den = (int(part) for part in block["TIMEBASE"].split("/"))
        chapter["start_time"] = int(block["START"]) * num / den
        chapter["end_time"] = int(block["END"]) * num / den
    except (KeyError, ValueError, ZeroDivisionError):
        pass  # chapter_ranges ignores a chapter without times
    return chapter


def read_chapters(ffmpeg: str, video: Path) -> dict:
    result = subprocess.run(
        [ffmpeg, "-v", "error", "-i", str(video), "-f", "ffmetadata", "-"],
        capture_output=True, encoding="utf-8", errors="replace",
    )
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg failed with exit code {result.returncode}: {stderr_tail(result.stderr)}")
    return parse_chapters(result.stdout)


def detect_chapters(context: PipelineContext) -> list[SkipRange]:
    """Skip detector for the pipeline: opening and ending from the chapters of the input video.

    A video that cannot be read gives no ranges; the episode is then processed whole.
    """
    try:
        return chapter_ranges(read_chapters(check_ffmpeg(), context.config.input_video))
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
