"""Reference values of the separation metrics on synthetic signals with known answers: the leakage floor (the judge's
false alarms outside the cues) and the voice-stem RMS in the cues. The VAD is faked; no Silero.
"""

from __future__ import annotations

import numpy as np
import pytest

from pewpew_syncro.benchmarks.separation_metrics import (
    DB_FLOOR,
    leakage_floor,
    voice_leakage,
    voice_rms_in_cues_db,
)

RATE = 1000
SECONDS = 10
CUES = [(2.0, 4.0), (6.0, 8.0)]  # 4 s of cues, 6 s outside: 0-2, 4-6, 8-10


def noise(seed: int = 1, seconds: int = SECONDS) -> np.ndarray:
    return np.random.default_rng(seed).uniform(-1, 1, seconds * RATE)


def no_speech(signal, rate):
    return []


def speech_in(*spans):
    return lambda signal, rate: list(spans)


def test_no_speech_flags_outside_the_cues_give_a_floor_of_zero():
    assert leakage_floor(noise(), RATE, CUES, no_speech) == 0.0


def test_speech_flags_outside_the_cues_raise_the_floor_by_their_share_of_the_outside_time():
    # 1.5 s of the 6 s outside the cues are flagged
    assert leakage_floor(noise(), RATE, CUES, speech_in((0.0, 1.0), (9.0, 9.5))) == pytest.approx(0.25)
    assert leakage_floor(noise(), RATE, CUES, speech_in((0.0, 10.0))) == pytest.approx(1.0)  # speech everywhere


def test_speech_inside_the_cues_does_not_raise_the_floor():
    assert leakage_floor(noise(), RATE, CUES, speech_in((2.0, 4.0), (6.0, 8.0))) == 0.0


def test_overlapping_flags_are_counted_once_and_a_flag_across_a_cue_edge_counts_only_its_outside_part():
    assert leakage_floor(noise(), RATE, CUES, speech_in((0.0, 1.0), (0.5, 1.5))) == pytest.approx(1.5 / 6)
    assert leakage_floor(noise(), RATE, CUES, speech_in((1.0, 3.0))) == pytest.approx(1.0 / 6)  # 1-2 is outside


def test_the_floor_and_the_leakage_use_the_same_judge_on_complementary_time():
    judge = speech_in((1.0, 3.0))  # 1 s outside the cues, 1 s inside
    assert leakage_floor(noise(), RATE, CUES, judge) == pytest.approx(1.0 / 6)
    assert voice_leakage(noise(), RATE, CUES, judge) == pytest.approx(1.0 / 4)


def test_without_cues_the_whole_clip_is_outside():
    assert leakage_floor(noise(), RATE, [], speech_in((0.0, 2.5))) == pytest.approx(0.25)
    assert leakage_floor(noise(), RATE, [], no_speech) == 0.0


def test_no_time_outside_the_cues_gives_none():
    assert leakage_floor(noise(), RATE, [(0.0, 10.0)], speech_in((0.0, 10.0))) is None
    assert leakage_floor(noise(), RATE, [(-1.0, 6.0), (5.0, 12.0)], no_speech) is None  # merged and clipped to the clip


def test_a_voice_stem_equal_to_the_mix_is_at_zero_db():
    mix = noise()
    assert voice_rms_in_cues_db(mix, mix, RATE, CUES) == pytest.approx(0.0)


def test_half_the_amplitude_is_minus_six_db():
    mix = noise()
    assert voice_rms_in_cues_db(mix * 0.5, mix, RATE, CUES) == pytest.approx(-6.0206, abs=1e-3)


def test_only_the_cue_time_counts_for_the_voice_rms():
    mix = noise()
    voice = np.zeros_like(mix)
    voice[2000:4000] = mix[2000:4000]  # the voice stem holds the first cue only
    # it carries half of the cue samples' energy (the two cues are equally long, the noise has equal power): about -3 dB
    assert voice_rms_in_cues_db(voice, mix, RATE, CUES) == pytest.approx(-3.0, abs=0.5)
    loud_outside = mix.copy()
    loud_outside[:1000] *= 100.0  # a loud passage outside the cues changes nothing
    assert voice_rms_in_cues_db(loud_outside, mix, RATE, CUES) == pytest.approx(0.0)


def test_a_silent_voice_stem_gives_a_very_low_finite_value():
    value = voice_rms_in_cues_db(np.zeros(SECONDS * RATE), noise(), RATE, CUES)

    assert value is not None and np.isfinite(value)
    assert value <= -100.0
    assert value == DB_FLOOR


def test_no_cues_or_a_silent_mix_give_none_for_the_voice_rms():
    mix = noise()
    assert voice_rms_in_cues_db(mix, mix, RATE, []) is None
    assert voice_rms_in_cues_db(mix, np.zeros_like(mix), RATE, CUES) is None
    assert voice_rms_in_cues_db(mix, mix, RATE, [(11.0, 12.0)]) is None  # cues past the end of the clip


def test_stereo_signals_work_for_both_helpers():
    mix = np.stack([noise(1), noise(2)], axis=1)
    assert voice_rms_in_cues_db(mix * 0.5, mix, RATE, CUES) == pytest.approx(-6.0206, abs=1e-3)
    assert leakage_floor(mix, RATE, CUES, speech_in((0.0, 3.0))) == pytest.approx(2.0 / 6)
