"""Separation quality metrics on synthetic signals with known answers; the VAD is faked."""

from __future__ import annotations

import json
import math

import numpy as np
import pytest

from pewpew_syncro.benchmarks import separation_metrics as sm
from pewpew_syncro.benchmarks.separation_metrics import (
    DB_FLOOR,
    complement_intervals,
    cue_intervals,
    merge_intervals,
    music_effects_loss_db,
    rms_ratio_db,
    voice_leakage,
)

RATE = 1000
SECONDS = 10


def noise(seed: int = 1, seconds: int = SECONDS) -> np.ndarray:
    return np.random.default_rng(seed).uniform(-1, 1, seconds * RATE)


def no_speech(signal, rate):
    return []


def speech_in(*spans):
    return lambda signal, rate: list(spans)


SRT = """1
00:00:01,000 --> 00:00:03,000
a

2
00:00:05,000 --> 00:00:07,000
b
"""


def test_cue_intervals_come_from_the_srt():
    assert cue_intervals(SRT, SECONDS) == [(1.0, 3.0), (5.0, 7.0)]


def test_unsorted_and_overlapping_cues_are_merged_and_cues_past_the_end_are_clipped():
    text = (
        "1\n00:00:08,000 --> 00:00:12,000\nlate\n\n"
        "2\n00:00:01,000 --> 00:00:04,000\nfirst\n\n"
        "3\n00:00:03,000 --> 00:00:05,000\noverlaps\n\n"
        "4\n00:00:20,000 --> 00:00:22,000\nbeyond\n"
    )
    assert cue_intervals(text, SECONDS) == [(1.0, 5.0), (8.0, 10.0)]


def test_no_cue_gives_no_interval_and_the_whole_track_is_outside():
    assert cue_intervals("", SECONDS) == []
    assert complement_intervals([], SECONDS) == [(0.0, 10.0)]


def test_the_complement_is_everything_outside_the_cues():
    assert complement_intervals([(5.0, 7.0), (1.0, 3.0)], SECONDS) == [(0.0, 1.0), (3.0, 5.0), (7.0, 10.0)]
    assert complement_intervals([(0.0, 4.0), (3.0, 12.0)], SECONDS) == []
    assert merge_intervals([(2.0, 2.0), (-3.0, 1.0)], SECONDS) == [(0.0, 1.0)]


def test_speech_free_background_has_no_leakage():
    assert voice_leakage(noise(), RATE, [(1.0, 3.0), (5.0, 7.0)], no_speech) == 0.0


def test_speech_in_half_of_the_cue_time_gives_half_leakage():
    cues = [(1.0, 3.0), (5.0, 7.0)]
    assert voice_leakage(noise(), RATE, cues, speech_in((1.0, 2.0), (5.0, 6.0))) == pytest.approx(0.5)


def test_speech_outside_the_cues_is_not_leakage_and_full_cover_is_one():
    cues = [(2.0, 4.0)]
    assert voice_leakage(noise(), RATE, cues, speech_in((0.0, 2.0), (4.0, 10.0))) == 0.0
    assert voice_leakage(noise(), RATE, cues, speech_in((0.0, 10.0))) == pytest.approx(1.0)


def test_leakage_counts_overlapping_cues_and_overlapping_speech_once():
    cues = [(3.0, 5.0), (1.0, 4.0)]  # unsorted, merged to 1..5
    speech = speech_in((1.0, 3.0), (2.0, 3.0))  # merged to 1..3
    assert voice_leakage(noise(), RATE, cues, speech) == pytest.approx(0.5)


def test_leakage_ignores_cue_time_past_the_track_end():
    assert voice_leakage(noise(), RATE, [(8.0, 14.0)], speech_in((9.0, 10.0))) == pytest.approx(0.5)


def test_leakage_hands_the_background_and_its_rate_to_the_vad():
    seen = []
    background = noise()

    def vad(signal, rate):
        seen.append((signal, rate))
        return []

    voice_leakage(background, RATE, [(1.0, 2.0)], vad)
    assert seen[0][1] == RATE and np.array_equal(seen[0][0], background)


def test_leakage_without_cues_is_undefined():
    assert voice_leakage(noise(), RATE, [], speech_in((0.0, 10.0))) is None
    assert voice_leakage(noise(), RATE, [(12.0, 15.0)], speech_in((0.0, 10.0))) is None


def test_a_background_equal_to_the_mix_loses_nothing():
    mix = noise()
    assert music_effects_loss_db(mix, mix.copy(), RATE, [(0.0, 1.0), (3.0, 5.0), (7.0, 10.0)]) == DB_FLOOR
    assert math.isfinite(DB_FLOOR)


def test_a_known_residual_gives_the_expected_loss():
    mix = noise()
    outside = complement_intervals([(1.0, 3.0), (5.0, 7.0)], SECONDS)
    # residual = 10 % of the mix amplitude = 1 % of the energy = -20 dB
    assert music_effects_loss_db(mix, 0.9 * mix, RATE, outside) == pytest.approx(-20.0)
    # a background of half the amplitude loses 25 % of the energy: 10 log10(0.25)
    assert music_effects_loss_db(mix, 0.5 * mix, RATE, outside) == pytest.approx(-6.0206, abs=1e-3)
    assert music_effects_loss_db(mix, np.zeros_like(mix), RATE, outside) == pytest.approx(0.0)


def test_loss_is_measured_only_in_the_given_intervals():
    mix = noise()
    background = mix.copy()
    background[2000:4000] = 0.0  # lost in 2..4 s only
    assert music_effects_loss_db(mix, background, RATE, [(5.0, 10.0)]) == DB_FLOOR
    assert music_effects_loss_db(mix, background, RATE, [(2.0, 4.0)]) == pytest.approx(0.0)


def test_loss_is_undefined_without_samples_or_with_a_silent_mix():
    mix = noise()
    assert music_effects_loss_db(mix, mix, RATE, []) is None
    assert music_effects_loss_db(np.zeros(SECONDS * RATE), mix, RATE, [(0.0, 5.0)]) is None


def test_rms_ratio_is_zero_db_for_equal_signals_and_follows_the_gain():
    mix = noise()
    cues = [(1.0, 3.0), (5.0, 7.0)]
    assert rms_ratio_db(mix, mix, RATE, cues) == pytest.approx(0.0)
    assert rms_ratio_db(0.5 * mix, mix, RATE, cues) == pytest.approx(20 * math.log10(0.5))
    assert rms_ratio_db(2 * mix, mix, RATE, cues) == pytest.approx(20 * math.log10(2))


def test_rms_ratio_uses_only_the_cues():
    mix = noise()
    background = mix.copy()
    background[1000:3000] *= 0.1  # quiet inside the first cue only
    # energy: first cue 1/100, second cue 1 -> mean ~ 0.505 of the mix; compare with the clean second cue alone
    assert rms_ratio_db(background, mix, RATE, [(5.0, 7.0)]) == pytest.approx(0.0)
    assert rms_ratio_db(background, mix, RATE, [(1.0, 3.0)]) == pytest.approx(-20.0)


def test_rms_ratio_of_a_silent_background_is_the_floor_and_of_a_silent_mix_undefined():
    mix = noise()
    silence = np.zeros_like(mix)
    assert rms_ratio_db(silence, mix, RATE, [(1.0, 3.0)]) == DB_FLOOR
    assert rms_ratio_db(silence, silence, RATE, [(1.0, 3.0)]) is None
    assert rms_ratio_db(mix, mix, RATE, []) is None


def test_silent_signals_give_no_leakage_loss_or_nan():
    silence = np.zeros(SECONDS * RATE)
    assert voice_leakage(silence, RATE, [(1.0, 3.0)], no_speech) == 0.0
    assert music_effects_loss_db(silence, silence, RATE, [(3.0, 5.0)]) is None


def test_stereo_signals_and_signals_of_different_length_are_compared_over_their_common_frames():
    mix = np.stack([noise(1), noise(2)], axis=1)
    background = (0.9 * mix)[: 8 * RATE]
    assert music_effects_loss_db(mix, background, RATE, [(0.0, 10.0)]) == pytest.approx(-20.0)
    assert rms_ratio_db(background, mix, RATE, [(1.0, 9.0)]) == pytest.approx(20 * math.log10(0.9))
    with pytest.raises(ValueError, match="channels"):
        rms_ratio_db(mix[:, 0], mix, RATE, [(0.0, 1.0)])


def test_every_result_is_json_safe():
    mix = noise()
    results = {
        "leak": voice_leakage(mix, RATE, [(1.0, 3.0)], speech_in((1.0, 2.0))),
        "rms": rms_ratio_db(np.zeros_like(mix), mix, RATE, [(1.0, 3.0)]),
        "loss": music_effects_loss_db(mix, mix, RATE, [(3.0, 5.0)]),
        "undefined": voice_leakage(mix, RATE, [], no_speech),
    }
    assert json.loads(json.dumps(results, allow_nan=False)) == results


def test_silero_helper_hands_the_asr_vad_a_16k_mono_float32_signal(monkeypatch):
    seen = {}

    def spans(audio, config):
        seen["audio"] = audio
        return [(0.1, 0.2)]

    monkeypatch.setattr("pewpew_syncro.steps.asr._speech_spans", spans)
    stereo = np.stack([noise(1, 2), noise(2, 2)], axis=1)
    assert sm.silero_speech_spans(stereo, RATE) == [(0.1, 0.2)]
    assert seen["audio"].dtype == np.float32 and seen["audio"].shape == (16_000 * 2,)
    sm.silero_speech_spans(np.zeros(48_000), 48_000)
    assert seen["audio"].shape == (16_000,)


def test_a_perfect_or_scaled_estimate_gives_the_ceiling_and_a_scaled_copy_scores_like_the_copy():
    reference = noise(1)
    assert sm.si_sdr(reference, reference) == sm.DB_CEIL
    assert sm.si_sdr(0.25 * reference, reference) == sm.DB_CEIL
    noisy = reference + 0.1 * noise(2)
    assert sm.si_sdr(7.0 * noisy, reference) == pytest.approx(sm.si_sdr(noisy, reference))


def test_si_sdr_of_the_reference_plus_independent_noise_is_the_signal_to_noise_ratio():
    reference = noise(1, seconds=60)
    for noise_gain, snr_db in ((0.1, 20.0), (1.0, 0.0)):
        # equal-variance uniform noise scaled by noise_gain is 20 log10(1 / noise_gain) dB below the reference
        assert sm.si_sdr(reference + noise_gain * noise(2, seconds=60), reference) == pytest.approx(snr_db, abs=0.5)


def test_si_sdr_ignores_a_dc_offset_and_compares_over_the_common_length_of_the_mono_downmix():
    reference = noise(1)
    stereo = np.stack([reference + 3.0, reference + 3.0], axis=1)[: 8 * RATE]
    assert sm.si_sdr(stereo, reference) == sm.DB_CEIL


def test_si_sdr_of_an_unrelated_or_silent_estimate_is_very_low_and_of_a_silent_reference_undefined():
    reference = np.sin(np.arange(SECONDS * RATE) * 2 * np.pi * 50 / RATE)
    orthogonal = np.cos(np.arange(SECONDS * RATE) * 2 * np.pi * 50 / RATE)
    assert sm.si_sdr(orthogonal, reference) < -60.0
    assert sm.si_sdr(np.zeros_like(reference), reference) == DB_FLOOR
    assert sm.si_sdr(reference, np.zeros_like(reference)) is None


def test_a_background_that_still_holds_the_speech_leaks_about_zero_db_and_a_clean_one_very_little():
    speech = noise(1)
    assert sm.speech_leak_db(speech, speech) == pytest.approx(0.0, abs=1e-6)
    assert sm.speech_leak_db(speech + noise(2), speech) == pytest.approx(0.0, abs=0.5)  # the noise is independent of it
    assert sm.speech_leak_db(0.5 * speech, speech) == pytest.approx(20 * math.log10(0.5))
    sine, cosine = (f(np.arange(SECONDS * RATE) * 2 * np.pi * 50 / RATE) for f in (np.sin, np.cos))
    assert sm.speech_leak_db(cosine, sine) < -60.0
    assert sm.speech_leak_db(np.zeros_like(speech), speech) == DB_FLOOR
    assert sm.speech_leak_db(speech, np.zeros_like(speech)) is None


def test_the_reference_metrics_are_json_safe():
    reference = noise(1)
    results = [sm.si_sdr(reference, reference), sm.si_sdr(reference, 0 * reference), sm.speech_leak_db(0 * reference, reference)]
    assert json.loads(json.dumps(results, allow_nan=False)) == results
