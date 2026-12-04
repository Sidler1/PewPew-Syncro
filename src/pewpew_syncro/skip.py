"""Skip ranges (opening, ending) of an episode: excluded from speech recognition and translation.

All times are seconds of the whole episode; the audio and video are never cut.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pewpew_syncro.steps.base import Segment

KINDS = ("opening", "ending")
# Where a range comes from, best first: a range of a better source replaces those of the others.
SOURCES = ("manual", "chapter", "auto")
# Shortest piece kept after a cut or at the end of fixed windows (Silero's default min_speech_duration_ms);
# Whisper hallucinates on less.
MIN_PIECE_SECONDS = 0.25


@dataclass(frozen=True)
class SkipRange:
    start: float
    end: float
    kind: str
    source: str

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise ValueError(f"Unknown skip kind '{self.kind}'; choose one of: {', '.join(KINDS)}.")
        if self.source not in SOURCES:
            raise ValueError(f"Unknown skip source '{self.source}'; choose one of: {', '.join(SOURCES)}.")
        if not 0 <= self.start < self.end:
            raise ValueError(f"A skip range needs 0 <= start < end, got {self.start}-{self.end}.")

    def to_dict(self) -> dict[str, float | str]:
        return {"start": self.start, "end": self.end, "kind": self.kind, "source": self.source}


def parse_time(text: str) -> float:
    """Seconds from `90`, `90.5`, `1:30` or `1:02:30`."""
    parts = text.strip().split(":")
    try:
        if not 1 <= len(parts) <= 3 or any(not part.strip() for part in parts):
            raise ValueError
        seconds = 0.0
        for part in parts:
            seconds = seconds * 60 + float(part)
    except ValueError:
        raise ValueError(f"Invalid time '{text}'; use seconds or mm:ss.") from None
    if seconds < 0:
        raise ValueError(f"Invalid time '{text}'; it must not be negative.")
    return seconds


def parse_range(text: str) -> tuple[float, float]:
    """`START-END` in seconds or mm:ss as (start, end)."""
    start, dash, end = text.partition("-")
    if not dash:
        raise ValueError(f"Invalid range '{text}'; use START-END, for example 0-90 or 1:30-3:00.")
    first, last = parse_time(start), parse_time(end)
    if first >= last:
        raise ValueError(f"Invalid range '{text}'; the start must be before the end.")
    return first, last


def manual_ranges(opening: tuple[float, float] | None, ending: tuple[float, float] | None) -> list[SkipRange]:
    """The ranges given by the user."""
    given = {"opening": opening, "ending": ending}
    return [SkipRange(*span, kind, "manual") for kind, span in given.items() if span is not None]


def resolve(found: Iterable[SkipRange]) -> list[SkipRange]:
    """Per kind only the ranges of the best source (manual > chapter > auto), ordered by start."""
    found = list(found)
    kept: list[SkipRange] = []
    for kind in KINDS:
        of_kind = [r for r in found if r.kind == kind]
        for source in SOURCES:
            best = [r for r in of_kind if r.source == source]
            if best:
                kept.extend(best)
                break
    return sorted(kept, key=lambda r: r.start)


def clip_spans(spans: Iterable[tuple[float, float]], ranges: Sequence[SkipRange]) -> list[tuple[float, float]]:
    """The parts of the speech spans outside the ranges, without tiny leftovers of a cut; times stay absolute."""
    clipped: list[tuple[float, float]] = []
    for span in spans:
        pieces = [span]
        for skip in ranges:
            pieces = [
                part
                for start, end in pieces
                for part in _outside(start, end, skip)
            ]
        clipped.extend(pieces)
    return clipped


def _outside(start: float, end: float, skip: SkipRange) -> list[tuple[float, float]]:
    if skip.end <= start or skip.start >= end:
        return [(start, end)]
    parts = []
    if start < skip.start:
        parts.append((start, skip.start))
    if skip.end < end:
        parts.append((skip.end, end))
    return [(first, last) for first, last in parts if last - first >= MIN_PIECE_SECONDS]


def drop_segments(segments: Iterable[Segment], ranges: Sequence[SkipRange]) -> list[Segment]:
    """The segments whose middle is not inside a range."""
    return [
        segment
        for segment in segments
        if not any(skip.start <= (segment.start + segment.end) / 2 < skip.end for skip in ranges)
    ]
