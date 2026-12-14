"""The subtitle offset estimator finds a known shift on synthetic cues and speech spans."""

from __future__ import annotations

import pytest

from pewpew_syncro.benchmarks.subtitle_offset import estimate_offset

CUES = [(10.0, 12.0), (20.0, 23.0), (30.0, 31.0)]  # 6 s of cue time


def shifted(shift, cues=CUES):
    return [(start + shift, end + shift) for start, end in cues]


def test_a_positive_shift_is_found_with_the_overlap_shares_and_a_warning():
    # Speech is 0.5 s after the cues: overlap without a shift 1.5 + 2.5 + 0.5 = 4.5 of 6 s.
    estimate = estimate_offset(CUES, shifted(0.5))
    assert estimate.best == pytest.approx(0.5)
    assert estimate.share_zero == pytest.approx(0.75)
    assert estimate.share_best == pytest.approx(1.0)
    assert estimate.verdict == "warning"


def test_a_negative_shift_is_found():
    # Speech is 1 s before the cues: overlap without a shift 1 + 2 + 0 = 3 of 6 s.
    estimate = estimate_offset(CUES, shifted(-1.0))
    assert estimate.best == pytest.approx(-1.0)
    assert estimate.share_zero == pytest.approx(0.5)
    assert estimate.share_best == pytest.approx(1.0)
    assert estimate.verdict == "warning"


def test_no_shift_is_ok_with_full_overlap_at_zero():
    estimate = estimate_offset(CUES, shifted(0.0))
    assert estimate.best == pytest.approx(0.0)
    assert estimate.share_zero == pytest.approx(1.0)
    assert estimate.share_best == pytest.approx(1.0)
    assert estimate.contrast > 0.5
    assert estimate.verdict == "ok"


def test_the_tolerance_is_0_3_seconds_inclusive():
    assert estimate_offset(CUES, shifted(0.3)).verdict == "ok"
    assert estimate_offset(CUES, shifted(-0.3)).verdict == "ok"
    assert estimate_offset(CUES, shifted(0.32)).verdict == "warning"


def test_speech_longer_than_the_cue_gives_the_centre_of_the_best_shifts():
    # The cue (10, 12) lies fully inside the span (11, 14) for shifts from +1 to +2: the centre is +1.5.
    estimate = estimate_offset([(10.0, 12.0)], [(11.0, 14.0)])
    assert estimate.best == pytest.approx(1.5)
    assert estimate.share_best == pytest.approx(1.0)
    assert estimate.verdict == "warning"


def test_a_spurious_span_does_not_move_the_best_shift():
    spans = shifted(-0.5) + [(14.0, 15.0)]
    estimate = estimate_offset(CUES, spans)
    assert estimate.best == pytest.approx(-0.5)
    assert estimate.verdict == "warning"


def test_speech_unrelated_to_the_cues_is_weak():
    estimate = estimate_offset(CUES, [(50.0, 52.0)])
    assert estimate.share_best == 0.0
    assert estimate.verdict == "weak"


def test_a_low_overlap_at_the_best_shift_is_weak():
    # Only the first cue has speech: at most 2 of 6 s overlap.
    estimate = estimate_offset(CUES, [(10.0, 12.0)])
    assert estimate.best == pytest.approx(0.0)
    assert estimate.share_best == pytest.approx(2 / 6)
    assert estimate.verdict == "weak"


def test_continuous_speech_is_weak_because_every_shift_fits_equally():
    estimate = estimate_offset(CUES, [(0.0, 100.0)])
    assert estimate.share_best == pytest.approx(1.0)
    assert estimate.contrast == pytest.approx(0.0)
    assert estimate.best == 0.0
    assert estimate.verdict == "weak"


def test_a_best_shift_at_the_edge_of_the_search_range_is_weak():
    assert estimate_offset(CUES, shifted(3.0)).verdict == "weak"


def test_no_cues_or_no_speech_is_weak_and_zero():
    for cues, spans in (([], shifted(0.0)), (CUES, [])):
        estimate = estimate_offset(cues, spans)
        assert (estimate.best, estimate.share_zero, estimate.share_best, estimate.verdict) == (0.0, 0.0, 0.0, "weak")
