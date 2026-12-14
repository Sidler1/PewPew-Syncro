"""Estimate how far the subtitle cues of a clip are shifted against the speech in its audio.

The shift is searched in a bounded range: for every step the cue intervals are moved and the share of the cue time
that lies in speech spans (from a VAD) is measured. The best shift is the one to add to the cue times, the same sign
as `subtitle_cut --offset`. The result is an estimate: it is printed, never applied silently. In music or fight scenes
the VAD is less reliable, so a low overlap share or a flat curve is reported as `weak`.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass

from pewpew_syncro.benchmarks.separation_metrics import (
    Interval,
    _overlap_seconds,
    merge_intervals,
)

SEARCH_S = 3.0  # shifts from -SEARCH_S to +SEARCH_S
STEP_S = 0.02
TOLERANCE_S = 0.3  # a best shift within this is ok
WEAK_SHARE = 0.5  # below this overlap share at the best shift the estimate is weak
MIN_CONTRAST = 0.1  # best share minus the mean share over all shifts; a flat curve says nothing
_EPS = 1e-9


@dataclass(frozen=True)
class OffsetEstimate:
    best: float  # seconds to add to the cue times
    share_zero: float  # share of the cue time in speech without a shift
    share_best: float  # the same at the best shift
    contrast: float  # share_best minus the mean share over the searched shifts
    verdict: str  # "ok", "warning" (shift beyond the tolerance) or "weak" (no reliable estimate)


def overlap_share(cues: list[Interval], spans: list[Interval], shift: float = 0.0) -> float:
    """Share of the cue time (merged `cues`) that lies in `spans` (merged) after moving the cues by `shift`."""
    total = sum(end - start for start, end in cues)
    if total <= 0:
        return 0.0
    moved = [(start + shift, end + shift) for start, end in cues]
    return _overlap_seconds(moved, spans) / total


def _best_index(shares: list[float], shifts: list[float]) -> int:
    """Centre of the run of best shares that lies closest to zero shift."""
    top = max(shares)
    runs: list[tuple[int, int]] = []
    for index, share in enumerate(shares):
        if share >= top - _EPS:
            if runs and runs[-1][1] == index - 1:
                runs[-1] = (runs[-1][0], index)
            else:
                runs.append((index, index))
    first, last = min(runs, key=lambda run: abs(shifts[(run[0] + run[1]) // 2]))
    return (first + last) // 2


def estimate_offset(
    cues: Iterable[Interval],
    spans: Iterable[Interval],
    search: float = SEARCH_S,
    step: float = STEP_S,
    tolerance: float = TOLERANCE_S,
) -> OffsetEstimate:
    """Search the shift in [-search, +search] that maximises the overlap of `cues` with the speech `spans`."""
    merged_cues = merge_intervals(cues, math.inf)
    merged_spans = merge_intervals(spans, math.inf)
    count = round(search / step)
    shifts = [round(k * step, 6) for k in range(-count, count + 1)]
    shares = [overlap_share(merged_cues, merged_spans, shift) for shift in shifts]
    index = _best_index(shares, shifts)
    best, share_best = shifts[index], shares[index]
    contrast = share_best - sum(shares) / len(shares)
    at_edge = abs(best) >= search - step - _EPS
    if share_best < WEAK_SHARE or contrast < MIN_CONTRAST or at_edge:
        verdict = "weak"
    elif abs(best) <= tolerance + _EPS:
        verdict = "ok"
    else:
        verdict = "warning"
    return OffsetEstimate(best, shares[shifts.index(0.0)], share_best, contrast, verdict)
