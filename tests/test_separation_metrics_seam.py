"""Seam-difference metric and metric deltas of the separation bench, on synthetic signals."""

import numpy as np
import pytest

from pewpew_syncro.benchmarks.separation_metrics import (
    max_seam_difference,
    metric_deltas,
    overall_seam_difference,
)

RATE = 100  # a low rate keeps the signals small; the metric takes it as an argument


def noise(seconds, channels=None, seed=1):
    shape = (round(seconds * RATE),) if channels is None else (round(seconds * RATE), channels)
    return np.random.default_rng(seed).uniform(-0.5, 0.5, shape)


@pytest.mark.parametrize("channels", [None, 2])
def test_identical_signals_differ_by_zero_at_every_seam(channels):
    signal = noise(30, channels)

    assert max_seam_difference(signal, signal.copy(), RATE, [5.0, 15.0, 25.0]) == [0.0, 0.0, 0.0]


def test_an_injected_difference_near_a_seam_is_found_with_its_magnitude():
    one_part = noise(30)
    parted = one_part.copy()
    parted[round(15.5 * RATE)] += 0.25  # 0.5 s after the second seam
    parted[round(15.8 * RATE)] -= 0.1  # smaller, same window

    assert max_seam_difference(one_part, parted, RATE, [5.0, 15.0, 25.0]) == pytest.approx([0.0, 0.25, 0.0])


def test_the_difference_is_the_absolute_value_of_either_sign_and_the_largest_channel():
    one_part = np.zeros((3000, 2))
    parted = one_part.copy()
    parted[1500, 0] = -0.3
    parted[1510, 1] = 0.2

    assert max_seam_difference(one_part, parted, RATE, [15.0]) == pytest.approx([0.3])


def test_a_difference_outside_the_window_is_ignored():
    one_part = noise(30)
    parted = one_part.copy()
    parted[round(20.0 * RATE)] += 1.0  # 5 s after the seam at 15 s

    assert max_seam_difference(one_part, parted, RATE, [15.0], window_s=2.5) == [0.0]
    assert max_seam_difference(one_part, parted, RATE, [15.0], window_s=5.0) == pytest.approx([1.0])


def test_the_default_window_is_two_and_a_half_seconds_either_side():
    one_part = np.zeros(3000)
    inside, outside = one_part.copy(), one_part.copy()
    inside[1750] = 1.0  # 2.5 s after the seam at 15 s
    outside[1752] = 1.0  # 2.52 s after it

    assert max_seam_difference(one_part, inside, RATE, [15.0]) == [1.0]
    assert max_seam_difference(one_part, outside, RATE, [15.0]) == [0.0]


def test_the_window_is_clipped_at_the_start_and_the_end_of_the_signal():
    one_part = np.zeros(1000)  # 10 s
    parted = one_part.copy()
    parted[0] = 0.4
    parted[-1] = 0.6

    assert max_seam_difference(one_part, parted, RATE, [1.0, 9.5]) == pytest.approx([0.4, 0.6])
    assert max_seam_difference(one_part, parted, RATE, [-3.0, 30.0]) == [0.0, 0.0]  # no samples in reach


def test_a_small_length_mismatch_compares_the_common_length():
    one_part = np.zeros(1000)
    parted = np.zeros(1003)
    parted[1001] = 5.0  # beyond the shorter signal: not compared
    parted[995] = 0.5

    assert max_seam_difference(one_part, parted, RATE, [9.0]) == pytest.approx([0.5])
    assert max_seam_difference(parted, one_part, RATE, [9.0]) == pytest.approx([0.5])


def test_no_seams_give_an_empty_result_and_no_overall_maximum():
    signal = noise(10)

    assert max_seam_difference(signal, signal, RATE, []) == []
    assert overall_seam_difference([]) is None


def test_the_overall_maximum_is_the_largest_seam_difference():
    assert overall_seam_difference([0.0, 0.25, 0.1]) == 0.25


def test_signals_with_different_channel_counts_are_refused():
    with pytest.raises(ValueError, match="channels"):
        max_seam_difference(np.zeros((100, 2)), np.zeros((100, 1)), RATE, [0.5])


def test_a_negative_window_is_refused():
    with pytest.raises(ValueError, match="window"):
        max_seam_difference(np.zeros(100), np.zeros(100), RATE, [0.5], window_s=-1.0)


def test_metric_deltas_are_parted_minus_one_part_and_none_when_a_value_is_missing():
    parted = {"voice_leakage": 0.30, "rms_ratio_db": -20.0, "music_effects_loss_db": None}
    one_part = {"voice_leakage": 0.25, "rms_ratio_db": -25.0, "music_effects_loss_db": -90.0, "extra": 1.0}

    deltas = metric_deltas(parted, one_part, ("voice_leakage", "rms_ratio_db", "music_effects_loss_db"))

    assert deltas == {"voice_leakage": pytest.approx(0.05), "rms_ratio_db": 5.0, "music_effects_loss_db": None}
