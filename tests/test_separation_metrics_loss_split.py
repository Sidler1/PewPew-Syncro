"""`music_effects_loss_split`: the loss outside the cues, split by the judge's speech spans on the mix.

Clips are 10 s at 100 Hz with a constant mix of 1.0, so the energy of a part is its length times 100. Expected values
are worked out by hand in the comments.
"""

import numpy as np
import pytest

from pewpew_syncro.benchmarks import separation_metrics as sm
from pewpew_syncro.voice_check import DB_FLOOR

RATE = 100
CLIP = np.ones(10 * RATE)


def _background(*changes, mix=None):
    """A copy of the mix with `gain` applied to each (start_s, end_s, gain) part."""
    background = (CLIP if mix is None else mix).copy()
    for start, end, gain in changes:
        background[round(start * RATE):round(end * RATE)] *= gain
    return background


def test_loss_only_in_speech_outside_cues():
    # outside = 2..10 s; speech 3..5 s (2 s) at half amplitude: 200 * 0.25 / 200 = 0.25 -> -6.02 dB
    result = sm.music_effects_loss_split(CLIP, _background((3, 5, 0.5)), RATE, [(0, 2)], [(3, 5)])
    assert result.speech_loss_db == pytest.approx(-6.0206, abs=0.01)
    assert result.speech_free_loss_db == DB_FLOOR
    assert (result.speech_seconds, result.speech_free_seconds) == (2.0, 6.0)


def test_loss_only_in_speech_free_time():
    # speech-free outside time = 2..3 and 5..10 s (6 s = 600); 6..8 s zeroed: 200 / 600 -> -4.77 dB
    result = sm.music_effects_loss_split(CLIP, _background((6, 8, 0.0)), RATE, [(0, 2)], [(3, 5)])
    assert result.speech_free_loss_db == pytest.approx(-4.7712, abs=0.01)
    assert result.speech_loss_db == DB_FLOOR
    assert (result.speech_seconds, result.speech_free_seconds) == (2.0, 6.0)


def test_no_speech_outside_the_cues():
    # the only span lies inside the cue; outside 2..10 s (800), 4..6 s at half amplitude: 50 / 800 = 1/16 -> -12.04 dB
    background = _background((4, 6, 0.5))
    result = sm.music_effects_loss_split(CLIP, background, RATE, [(0, 2)], [(0.5, 1.5)])
    assert result.speech_loss_db is None
    assert result.speech_seconds == 0.0
    assert result.speech_free_loss_db == pytest.approx(-12.0412, abs=0.01)
    assert result.speech_free_loss_db == sm.music_effects_loss_db(CLIP, background, RATE, [(2, 10)])
    assert result.speech_free_seconds == 8.0


def test_no_spans_at_all():
    result = sm.music_effects_loss_split(CLIP, _background((4, 6, 0.5)), RATE, [(0, 2)], [])
    assert result.speech_loss_db is None
    assert (result.speech_seconds, result.speech_free_seconds) == (0.0, 8.0)
    assert result.speech_free_loss_db == pytest.approx(-12.0412, abs=0.01)


def test_no_time_outside_the_cues():
    result = sm.music_effects_loss_split(CLIP, _background((0, 10, 0.0)), RATE, [(0, 10)], [(3, 5)])
    assert result == (None, None, 0.0, 0.0)


def test_cues_past_the_clip_end_leave_no_time_either():
    result = sm.music_effects_loss_split(CLIP, CLIP, RATE, [(-1, 12)], [])
    assert result == (None, None, 0.0, 0.0)


def test_side_just_below_the_minimum_has_no_value_but_its_seconds():
    # speech 3..3.99 s = 0.99 s; the rest of 2..10 s is 7.01 s and measured
    result = sm.music_effects_loss_split(CLIP, _background((3, 3.99, 0.0)), RATE, [(0, 2)], [(3, 3.99)])
    assert result.speech_loss_db is None
    assert result.speech_seconds == pytest.approx(0.99)
    assert result.speech_free_loss_db == DB_FLOOR
    assert result.speech_free_seconds == pytest.approx(7.01)


def test_side_at_the_minimum_has_a_value():
    # speech 3..4 s = exactly 1.0 s, zeroed: all of its energy is lost -> 0 dB
    result = sm.music_effects_loss_split(CLIP, _background((3, 4, 0.0)), RATE, [(0, 2)], [(3, 4)])
    assert result.speech_loss_db == pytest.approx(0.0)
    assert result.speech_seconds == 1.0


def test_speech_free_side_below_the_minimum():
    # outside time is 9.5..10 s = 0.5 s and holds no speech
    result = sm.music_effects_loss_split(CLIP, _background((9.5, 10, 0.0)), RATE, [(0, 9.5)], [])
    assert result.speech_free_loss_db is None
    assert result.speech_free_seconds == 0.5


def test_span_across_a_cue_edge_counts_only_its_outside_part():
    # span 1..4 s, cue 0..2 s: the speech time is 2..4 s; the loss inside the cue (1..2 s zeroed) is not counted
    result = sm.music_effects_loss_split(CLIP, _background((1, 2, 0.0)), RATE, [(0, 2)], [(1, 4)])
    assert result.speech_seconds == 2.0
    assert result.speech_loss_db == DB_FLOOR
    assert result.speech_free_seconds == 6.0


def test_overlapping_spans_count_once():
    # 3..5 and 4..6 s are 3..6 s = 3 s; half amplitude on 3..6 s -> -6.02 dB
    result = sm.music_effects_loss_split(CLIP, _background((3, 6, 0.5)), RATE, [(0, 2)], [(4, 6), (3, 5)])
    assert result.speech_seconds == 3.0
    assert result.speech_free_seconds == 5.0
    assert result.speech_loss_db == pytest.approx(-6.0206, abs=0.01)


def test_spans_past_the_clip_end_are_clamped():
    # 8..15 s and -2..0.5 s count only as 8..10 s; the cue 0..2 s hides the start
    result = sm.music_effects_loss_split(CLIP, _background((8, 10, 0.5)), RATE, [(0, 2)], [(8, 15), (-2, 0.5)])
    assert result.speech_seconds == 2.0
    assert result.speech_free_seconds == 6.0
    assert result.speech_loss_db == pytest.approx(-6.0206, abs=0.01)


def test_no_cues_the_whole_clip_is_outside():
    result = sm.music_effects_loss_split(CLIP, _background((2, 4, 0.5)), RATE, [], [(2, 4)])
    assert (result.speech_seconds, result.speech_free_seconds) == (2.0, 8.0)
    assert result.speech_loss_db == pytest.approx(-6.0206, abs=0.01)
    assert result.speech_free_loss_db == DB_FLOOR


def test_silent_mix_in_the_speech_side_has_no_value():
    # no energy to compare with, as in music_effects_loss_db: None, but the seconds stay
    mix = _background((3, 5, 0.0))
    result = sm.music_effects_loss_split(mix, mix * 0.5, RATE, [(0, 2)], [(3, 5)])
    assert result.speech_loss_db is None
    assert result.speech_seconds == 2.0
    # the speech-free side: 6 s with half amplitude -> -6.02 dB
    assert result.speech_free_loss_db == pytest.approx(-6.0206, abs=0.01)


def test_silent_mix_in_the_speech_free_side_has_no_value():
    mix = _background((6, 10, 0.0))
    result = sm.music_effects_loss_split(mix, mix, RATE, [(0, 2)], [(3, 5)])
    # speech-free outside time is 2..3 and 5..10 s, silent only from 6 s on: measurable and nothing lost
    assert result.speech_free_loss_db == DB_FLOOR
    silent = sm.music_effects_loss_split(mix, mix, RATE, [(0, 6)], [(7, 8)])
    assert silent.speech_free_loss_db is None
    assert silent.speech_free_seconds == 3.0
    assert silent.speech_loss_db is None


def test_stereo_input():
    # channel amplitudes 1 and 2 (energy 1 : 4); the second channel zeroed on the speech span 3..5 s
    # -> lost 4 of 5 parts of the energy -> 10 log10(0.8) = -0.97 dB
    mix = np.stack([CLIP, 2 * CLIP], axis=1)
    background = mix.copy()
    background[300:500, 1] = 0.0
    result = sm.music_effects_loss_split(mix, background, RATE, [(0, 2)], [(3, 5)])
    assert result.speech_loss_db == pytest.approx(-0.9691, abs=0.01)
    assert result.speech_free_loss_db == DB_FLOOR
    assert (result.speech_seconds, result.speech_free_seconds) == (2.0, 6.0)


def test_the_two_lengths_add_up_to_the_out_of_cue_time():
    cues = [(1, 2), (6, 7.5)]
    result = sm.music_effects_loss_split(CLIP, CLIP, RATE, cues, [(1.5, 3), (7, 9.25)])
    outside = sm.total_seconds(sm.complement_intervals(cues, 10.0))
    assert result.speech_seconds + result.speech_free_seconds == pytest.approx(outside)
    # outside speech: 2..3 and 7.5..9.25 s = 2.75 s
    assert result.speech_seconds == pytest.approx(2.75)
