"""What the bench modes share: the repository root, the report block markers, a clip's input, the table and path helpers.

Kept apart from bench.py so that separation_bench.py can use them without importing bench.py.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from pewpew_syncro.benchmarks.fetch import BENCHMARKS_DIR
from pewpew_syncro.benchmarks.vocal import Annotated
from pewpew_syncro.steps.base import Segment

REPO_ROOT = BENCHMARKS_DIR.parent
BLOCK_START = "===== PEWPEW BENCH REPORT ====="
BLOCK_END = "===== END REPORT ====="


@dataclass(frozen=True)
class ClipInput:
    name: str
    video: Path
    ja: list[Segment]
    de: list[Segment]
    glossary: Path | None = None
    annotation: list[Annotated] = field(default_factory=list)
    cer_comparable: bool = True
    references: dict[str, Path] = field(default_factory=dict)  # true stems (`speech`, `background`) of the separation bench
    human_reference: bool = False  # references made by people: reported apart from the machine-reference clips
    scene: str | None = None  # scene type of a human-reference clip
    annotation_error: str | None = None  # why the clip's vocalizations.tsv could not be read (only when find_clips is lenient)


@dataclass
class Crash:
    """An unexpected error: where it happened and its traceback."""

    preset: str
    clip: str
    step: str
    trace: str


def format_table(header: list[str], rows: list[list[str]]) -> str:
    """Aligned text table; the first column is left-aligned, the others right-aligned."""
    table = [header, *rows]
    widths = [max(len(row[i]) for row in table) for i in range(len(header))]
    lines = [
        "  ".join(cell.ljust(w) if i == 0 else cell.rjust(w) for i, (cell, w) in enumerate(zip(row, widths)))
        for row in table
    ]
    return "\n".join(lines)


def display_path(path: Path | str) -> str:
    """A path as the report shows it: relative to the repository root, else with the home folder as `~`, else as is."""
    given = Path(path)
    if not given.is_absolute():
        return str(path)
    for root, mark in ((REPO_ROOT, ""), (Path.home(), "~")):
        try:
            rest = given.relative_to(root).as_posix()
        except ValueError:
            continue
        if not mark:
            return rest
        return mark if rest == "." else f"{mark}/{rest}"
    return str(path)


def redact_paths(text: str) -> str:
    """`text` with the absolute repository prefix removed and the home prefix written as `~`."""
    for root, mark in ((REPO_ROOT, ""), (Path.home(), "~")):
        prefix = root.as_posix().rstrip("/")
        if prefix:
            text = re.sub(re.escape(prefix) + r"/", f"{mark}/" if mark else "", text)
            text = re.sub(re.escape(prefix) + r"(?![\w.\-/])", mark or ".", text)
    return text


def _commit_lines(system: dict[str, str]) -> list[str]:
    modified = system.get("modified")
    return [f"commit: {system.get('commit') or 'unknown'}", *([f"modified: {modified}"] if modified else [])]
