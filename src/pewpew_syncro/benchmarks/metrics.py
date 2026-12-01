"""Benchmark metrics: SRT parsing, CER, chrF and timing alignment (stdlib only)."""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Sequence

from pewpew_syncro.steps.base import Segment

_TIME = r"(\d+):(\d{2}):(\d{2})[,.](\d{1,3})"
_TIMING_LINE = re.compile(rf"^\s*{_TIME}\s*-->\s*{_TIME}")

CHRF_ORDER = 6
CHRF_BETA = 2


def _seconds(hours: str, minutes: str, secs: str, millis: str) -> float:
    return int(hours) * 3600 + int(minutes) * 60 + int(secs) + int(millis.ljust(3, "0")) / 1000


def parse_srt(text: str) -> list[Segment]:
    """Parse SRT text into cues; the cue index line is optional, blocks without timing are skipped."""
    cues = []
    for block in re.split(r"\n\s*\n", text.lstrip("﻿").replace("\r\n", "\n").replace("\r", "\n")):
        lines = block.strip().split("\n")
        for i, line in enumerate(lines):
            match = _TIMING_LINE.match(line)
            if match:
                groups = match.groups()
                body = "\n".join(lines[i + 1 :]).strip()
                cues.append(Segment(_seconds(*groups[:4]), _seconds(*groups[4:]), body))
                break
    return cues


def _normalise_cer(text: str) -> str:
    """NFKC, casefold, then drop whitespace, control characters and punctuation."""
    text = unicodedata.normalize("NFKC", text).casefold()
    return "".join(c for c in text if unicodedata.category(c)[0] not in "PZC")


def _edit_distance(a: str, b: str) -> int:
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        current = [i]
        for j, cb in enumerate(b, 1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (ca != cb)))
        previous = current
    return previous[-1]


def cer(reference: str, hypothesis: str) -> float:
    """Character edit distance divided by reference length, after normalisation.

    An empty reference gives 0.0 for an empty hypothesis and 1.0 otherwise. The value
    can exceed 1.0 when the hypothesis has many insertions.
    """
    ref, hyp = _normalise_cer(reference), _normalise_cer(hypothesis)
    if not ref:
        return 0.0 if not hyp else 1.0
    return _edit_distance(ref, hyp) / len(ref)


def _char_ngrams(text: str, n: int) -> Counter[str]:
    return Counter(text[i : i + n] for i in range(len(text) - n + 1))


def chrf(reference: str, hypothesis: str) -> float:
    """chrF (0-100): character n-grams 1..6, beta 2, whitespace removed.

    Follows the sacrebleu defaults: precision and recall are averaged over the n-gram
    orders for which both texts have n-grams, then combined into one F-beta score.
    Pass the concatenated text of all cues for a corpus-level score; n-grams then also
    span cue boundaries. Two empty texts score 100.0, one empty text 0.0.
    """
    ref = "".join(reference.split())
    hyp = "".join(hypothesis.split())
    if not ref and not hyp:
        return 100.0
    precisions, recalls = [], []
    for n in range(1, CHRF_ORDER + 1):
        ref_grams, hyp_grams = _char_ngrams(ref, n), _char_ngrams(hyp, n)
        n_ref, n_hyp = sum(ref_grams.values()), sum(hyp_grams.values())
        if not n_ref or not n_hyp:
            continue
        matches = sum((ref_grams & hyp_grams).values())
        precisions.append(matches / n_hyp)
        recalls.append(matches / n_ref)
    if not precisions:
        return 0.0
    precision = sum(precisions) / len(precisions)
    recall = sum(recalls) / len(recalls)
    factor = CHRF_BETA**2
    denominator = factor * precision + recall
    if not denominator:
        return 0.0
    return 100 * (1 + factor) * precision * recall / denominator


def _overlap(a: Segment, b: Segment) -> float:
    return min(a.end, b.end) - max(a.start, b.start)


def timing_deviation(
    ref_cues: Sequence[Segment], hyp_segments: Sequence[Segment]
) -> dict[str, float | int | None]:
    """Align each reference cue to the hypothesis segment with the largest time overlap.

    A cue without any overlapping segment is unmatched. Reports the mean and maximum
    absolute start and end deviation in seconds (None when nothing matched), the number
    of matched cues and the number of unmatched cues. Several cues may share a segment.
    """
    start_dev, end_dev, unmatched = [], [], 0
    for cue in ref_cues:
        best = max(hyp_segments, key=lambda seg: _overlap(cue, seg), default=None)
        if best is None or _overlap(cue, best) <= 0:
            unmatched += 1
            continue
        start_dev.append(abs(best.start - cue.start))
        end_dev.append(abs(best.end - cue.end))
    return {
        "mean_start": sum(start_dev) / len(start_dev) if start_dev else None,
        "max_start": max(start_dev, default=None),
        "mean_end": sum(end_dev) / len(end_dev) if end_dev else None,
        "max_end": max(end_dev, default=None),
        "matched": len(start_dev),
        "unmatched": unmatched,
    }
