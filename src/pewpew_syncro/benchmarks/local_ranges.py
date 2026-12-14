"""Time ranges of the local-only clips that are cut from an episode by hand.

The ranges of these clips live in ONE committed file, `benchmarks/clips/overlord-ranges.json`: the episode label, the
release name of the video, and per clip `start`, `end` (stamps of `skip.parse_time`) and `offset` (seconds, the
checked shift of the subtitles against the video). A clip's metadata.json names the file in `ranges_file` and does not
repeat the values. While a value is null the clip counts as not set up and the tools skip it with `unset_reason`.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pewpew_syncro.skip import parse_time

RANGES_FILE = "overlord-ranges.json"
RANGE_FIELDS = ("start", "end", "offset")


def read_ranges(path: Path) -> dict[str, Any]:
    """The ranges file as a dict."""
    return json.loads(path.read_text(encoding="utf-8"))


def _problem(ranges: dict[str, Any], name: str) -> str | None:
    """What is missing or wrong in the entry of clip `name`, or None when it is set."""
    entry = (ranges.get("clips") or {}).get(name)
    if not isinstance(entry, dict):
        return f"no entry for {name}"
    null = [field for field in RANGE_FIELDS if entry.get(field) is None]
    if ranges.get("release") is None:
        null.append("release")
    if null:
        return f"{', '.join(null)} not set"
    try:
        if parse_time(str(entry["end"])) <= parse_time(str(entry["start"])):
            return "end is not after start"
        float(entry["offset"])
    except (ValueError, TypeError):
        return "start, end or offset is not a valid number or time"
    return None


def unset_reason(clips_dir: Path, meta: dict[str, Any], name: str) -> str | None:
    """One line saying why clip `name` is not set up, or None when it is (or has no `ranges_file`)."""
    file_name = meta.get("ranges_file")
    if not file_name:
        return None
    where = f"benchmarks/clips/{file_name}"
    try:
        problem = _problem(read_ranges(clips_dir / file_name), name)
    except (OSError, ValueError) as err:
        problem = f"cannot read it ({err.__class__.__name__})"
    return None if problem is None else f"range of {name} not set up in {where}: {problem}"


def local_notes(clips_dir: Path, only: list[str] | None = None) -> list[str]:
    """For the fetch command: one line per local-only clip with a `ranges_file`, naming why it is skipped."""
    lines = []
    for path in sorted(clips_dir.glob("*/metadata.json")):
        meta = json.loads(path.read_text(encoding="utf-8"))
        name = path.parent.name
        if not (meta.get("local_only") and meta.get("ranges_file")) or (only and name not in only):
            continue
        reason = unset_reason(clips_dir, meta, name)
        lines.append(f"{name}: skipped, {reason}" if reason else f"{name}: local only, nothing to fetch (video and subtitles are kept in its folder)")
    return lines
