"""Vocalization metrics: how many annotated shouts are dropped and how many real speech lines are lost."""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from collections.abc import Sequence
from dataclasses import dataclass, fields
from pathlib import Path

from pewpew_syncro import vocalization
from pewpew_syncro.steps.base import Segment

ANNOTATION_NAME = "vocalizations.tsv"
COLUMNS = ("start_s", "end_s", "kind", "text")
KINDS = (vocalization.SPEECH, vocalization.VOCALIZATION)
MATCH_TOLERANCE_S = 0.05  # a vocalizations.tsv row and its ja.srt cue have the same times, up to rounding


@dataclass(frozen=True)
class Annotated:
    start: float
    end: float
    kind: str
    text: str


@dataclass(frozen=True)
class VocalScore:
    """Counts of one clip; `*_dropped` lines are not translated or subtitled.

    A line is dropped when the ASR segment that overlaps it most is a vocalization, or when no
    segment overlaps it (`*_without_text`: Whisper or its guards left the span empty).
    """

    vocalizations: int = 0
    vocalizations_dropped: int = 0
    vocalizations_without_text: int = 0
    speech: int = 0
    speech_dropped: int = 0
    speech_without_text: int = 0

    @property
    def recall(self) -> float | None:
        """Share of the annotated vocalizations that are dropped; None without any."""
        return self.vocalizations_dropped / self.vocalizations if self.vocalizations else None

    @property
    def false_drop_rate(self) -> float | None:
        """Share of the annotated speech lines that are dropped; None without any."""
        return self.speech_dropped / self.speech if self.speech else None

    def as_dict(self) -> dict[str, int | float | None]:
        counts = {f.name: getattr(self, f.name) for f in fields(self)}
        return {
            **counts,
            "vocalization_recall": None if self.recall is None else round(self.recall, 4),
            "speech_false_drop_rate": None if self.false_drop_rate is None else round(self.false_drop_rate, 4),
        }

    def __add__(self, other: VocalScore) -> VocalScore:
        return VocalScore(*(getattr(self, f.name) + getattr(other, f.name) for f in fields(self)))


def parse_annotation(text: str) -> list[Annotated]:
    """Parse a tab-separated annotation with the header `start_s end_s kind text`."""
    rows = csv.DictReader(io.StringIO(text.lstrip("﻿")), delimiter="\t", quoting=csv.QUOTE_NONE)
    missing = set(COLUMNS) - set(rows.fieldnames or ())
    if missing:
        raise ValueError(f"annotation lacks the column(s) {', '.join(sorted(missing))}")
    entries = []
    for number, row in enumerate(rows, 2):
        if not any(row.values()):
            continue
        if row["kind"] not in KINDS:
            raise ValueError(f"annotation line {number}: kind must be one of {', '.join(KINDS)}")
        start, end = float(row["start_s"]), float(row["end_s"])
        if end <= start:
            raise ValueError(f"annotation line {number}: end_s must be after start_s")
        entries.append(Annotated(start, end, row["kind"], (row["text"] or "").strip()))
    return entries


def _overlap(entry: Annotated, segment: Segment) -> float:
    return min(entry.end, segment.end) - max(entry.start, segment.start)


def _tally(score: dict[str, int], kind: str, dropped: bool, without_text: bool) -> None:
    prefix = "vocalizations" if kind == vocalization.VOCALIZATION else "speech"
    score[prefix] += 1
    score[f"{prefix}_dropped"] += dropped
    score[f"{prefix}_without_text"] += without_text


def _empty() -> dict[str, int]:
    return {f.name: 0 for f in fields(VocalScore)}


def score_segments(annotation: Sequence[Annotated], segments: Sequence[Segment]) -> VocalScore:
    """Score ASR segments against the annotation; each entry is judged by its best-overlapping segment."""
    counts = _empty()
    for entry in annotation:
        best = max(segments, key=lambda seg: _overlap(entry, seg), default=None)
        without_text = best is None or _overlap(entry, best) <= 0
        dropped = without_text or best.kind == vocalization.VOCALIZATION
        _tally(counts, entry.kind, dropped, without_text)
    return VocalScore(**counts)


def score_reference(annotation: Sequence[Annotated]) -> VocalScore:
    """Score the classifier on the annotated text itself, without ASR."""
    counts = _empty()
    for entry in annotation:
        _tally(counts, entry.kind, vocalization.classify(entry.text) == vocalization.VOCALIZATION, False)
    return VocalScore(**counts)


def main(argv: list[str] | None = None) -> int:
    """Print the classifier's scores on an annotation file; needs no ASR, media or Ollama."""
    parser = argparse.ArgumentParser(description="Score the vocalization rule on an annotated text.")
    parser.add_argument("annotation", type=Path, help=f"a {ANNOTATION_NAME} file")
    args = parser.parse_args(argv)
    score = score_reference(parse_annotation(args.annotation.read_text(encoding="utf-8")))
    print(json.dumps(score.as_dict(), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
