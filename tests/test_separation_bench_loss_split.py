"""The loss out of cues split by the judge's speech on the mix, in the separation report, its JSON and the episode path.

Fakes as in test_separation_bench: the worker, the extraction and the VAD. Clips: `long` 30 s with cues 5-8 s and 10-12 s
(25 s outside), `short` 12 s with one cue 10-12 s (10 s outside); the mix is random noise in [-1, 1].
"""

import numpy as np
import pytest
import test_bench_episode as episode_tests
import test_separation_bench as base
import test_separation_bench_human as human_tests
from test_bench_episode import quality_mix, write_quality_stems
from test_separation_bench import RATE, SECONDS, mix_of, report_of, run, table_row

from pewpew_syncro.benchmarks import separation_bench, separation_metrics
from pewpew_syncro.steps.base import Segment

# the fixtures of the other test files, under their own names
separation, human, quality = base.separation, human_tests.human, episode_tests.quality
SPLIT_CELLS = 4  # the split columns follow the 12 columns of the table that were there before
FIRST_SPLIT_CELL = 12


def judge_of(mix_spans):
    """A judge that finds `mix_spans` in the long clip's original mix and nothing anywhere else."""

    def judge(signal, rate):
        return list(mix_spans) if np.array_equal(signal, mix_of("long")) else []

    return judge


def half_amplitude_in(monkeypatch, start, end):
    """The long clip's background is the mix, but at half amplitude between `start` and `end` s (outside its cues)."""
    original = base.background_of

    def background_of(name, cues):
        background = original(name, cues)
        if name == "long":
            background[start * RATE:end * RATE] *= 0.5
        return background

    monkeypatch.setattr(base, "background_of", background_of)


def split_cells(out, name):
    return table_row(out, name)[FIRST_SPLIT_CELL:FIRST_SPLIT_CELL + SPLIT_CELLS]


def test_both_losses_and_their_seconds_are_in_the_json_and_the_table(separation, capsys, tmp_path, monkeypatch):
    # speech 1-4 s and 5-6 s in the mix; 5-6 s lies in a cue, so 3 s of speech time outside the cues, 22 s speech-free
    monkeypatch.setattr(separation_metrics, "silero_speech_spans", judge_of([(1.0, 4.0), (5.0, 6.0)]))
    half_amplitude_in(monkeypatch, 1, 4)  # the background at half amplitude: a quarter of the energy lost -> -6.02 dB
    code, out = run(separation, capsys)

    long, short = report_of(tmp_path)["clips"]["long"], report_of(tmp_path)["clips"]["short"]
    assert code == 0
    assert long["loss_speech_db"] == pytest.approx(-6.0206, abs=0.01) and long["loss_speech_seconds"] == 3.0
    assert long["loss_speech_free_db"] == separation_metrics.DB_FLOOR and long["loss_speech_free_seconds"] == 22.0
    assert short["loss_speech_free_db"] == separation_metrics.DB_FLOOR and short["loss_speech_free_seconds"] == 10.0
    assert split_cells(out, "long") == ["-120.0", "22.00", "-6.0", "3.00"]
    assert split_cells(out, "short") == ["-120.0", "10.00", "n/a", "0.00"]
    header = next(line for line in out.splitlines() if line.startswith("clip "))
    assert "loss out of cues, speech-free dB" in header and "loss out of cues, speech dB" in header
    assert "speech-free s" in header and "speech s" in header


def test_a_side_without_speech_outside_the_cues_is_null_in_the_json_and_n_a_in_the_table_but_keeps_its_seconds(
    separation, capsys, tmp_path
):
    code, out = run(separation, capsys)  # the default fake finds speech only at 5-7.5 s, inside the cues

    long = report_of(tmp_path)["clips"]["long"]
    assert code == 0
    assert long["loss_speech_db"] is None and long["loss_speech_seconds"] == 0.0
    assert long["loss_speech_free_seconds"] == 25.0
    assert split_cells(out, "long")[2:] == ["n/a", "0.00"]


def test_a_side_just_below_the_minimum_time_has_no_value_but_its_real_seconds(separation, capsys, tmp_path, monkeypatch):
    monkeypatch.setattr(separation_metrics, "silero_speech_spans", judge_of([(1.0, 1.5)]))  # 0.5 s outside the cues
    half_amplitude_in(monkeypatch, 1, 2)
    _, out = run(separation, capsys, "--clips", "long")

    long = report_of(tmp_path)["clips"]["long"]
    assert long["loss_speech_db"] is None and long["loss_speech_seconds"] == 0.5
    assert split_cells(out, "long")[2:] == ["n/a", "0.50"]
    # the speech-free side still holds the other 24.5 s, among them the half-amplitude 1.5-2 s: 0.5 s of a quarter
    assert long["loss_speech_free_seconds"] == 24.5
    assert separation_metrics.DB_FLOOR < long["loss_speech_free_db"] < 0.0


def test_the_total_is_the_mean_over_the_clips_with_a_value_and_the_seconds_of_those_clips(
    separation, capsys, tmp_path, monkeypatch
):
    monkeypatch.setattr(separation_metrics, "silero_speech_spans", judge_of([(1.0, 4.0)]))
    half_amplitude_in(monkeypatch, 1, 4)
    _, out = run(separation, capsys)

    total = report_of(tmp_path)["total"]
    # speech side: only `long` has a value (-6.02 dB, 3 s); `short` is n/a and counts in neither number
    assert total["loss_speech_db"] == pytest.approx(-6.0206, abs=0.01) and total["loss_speech_seconds"] == 3.0
    # speech-free side: both clips, -120 dB each, 22 s + 10 s
    assert total["loss_speech_free_db"] == separation_metrics.DB_FLOOR and total["loss_speech_free_seconds"] == 32.0
    assert split_cells(out, "TOTAL") == ["-120.0", "32.00", "-6.0", "3.00"]
    assert "TOTAL of the two split losses: mean over the clips that have a value for that side" in out


def split_row(free, free_seconds, speech, speech_seconds, **extra):
    """A clip row of the report with the old keys and the four split keys."""
    return {
        "audio_seconds": 10.0, "cues": 1, "voice_leakage": 0.1, "rms_ratio_db": -3.0, "music_effects_loss_db": -120.0,
        "leakage_floor": 0.0, "voice_rms_in_cues_db": -6.0, "wall_seconds": 1.0, "peak_vram_reserved_gib": None,
        "peak_vram_allocated_gib": None, "peak_rss_gib": 1.0,
        "loss_speech_free_db": free, "loss_speech_free_seconds": free_seconds,
        "loss_speech_db": speech, "loss_speech_seconds": speech_seconds, **extra,
    }


def test_the_total_leaves_out_the_clips_with_an_n_a_side_in_the_value_and_in_the_seconds():
    clips = {
        "a": split_row(-10.0, 20.0, -4.0, 5.0),
        "b": split_row(None, 0.5, -8.0, 3.0),  # speech-free side below the minimum: n/a, its 0.5 s do not count
        "c": split_row(-30.0, 8.0, None, 0.0),
    }

    total = separation_bench.separation_total(clips)

    assert total["loss_speech_free_db"] == pytest.approx(-20.0) and total["loss_speech_free_seconds"] == 28.0  # a and c
    assert total["loss_speech_db"] == pytest.approx(-6.0) and total["loss_speech_seconds"] == 8.0  # a and b


def test_the_total_without_any_clip_that_counts_has_no_value_and_zero_seconds():
    total = separation_bench.separation_total({"a": split_row(None, 0.5, None, 0.0)})

    assert total["loss_speech_free_db"] is None and total["loss_speech_free_seconds"] == 0.0
    assert total["loss_speech_db"] is None and total["loss_speech_seconds"] == 0.0


def test_the_existing_metrics_and_keys_are_the_same_with_and_without_a_split(separation, capsys, tmp_path, monkeypatch):
    monkeypatch.setattr(separation_metrics, "silero_speech_spans", judge_of([(1.0, 4.0), (5.0, 6.0)]))
    _, _ = run(separation, capsys)

    long = report_of(tmp_path)["clips"]["long"]
    # the mix speech is the judge on the mix inside the cues: 1 s (5-6 s) of the 5 s of cues
    assert long["mix_speech_in_cues"] == pytest.approx(0.2)
    assert long["voice_leakage"] == 0.0 and long["rms_ratio_db"] == pytest.approx(-20.0, abs=0.01)
    assert long["music_effects_loss_db"] == separation_metrics.DB_FLOOR
    assert list(long)[:4] == ["audio_seconds", "cues", "cue_seconds", "mix_speech_in_cues"]
    assert all(key in long for key in separation_bench.LOSS_SPLIT_KEYS)  # the new keys sit next to them


def test_the_judge_runs_on_the_mix_once_per_clip(separation, capsys, monkeypatch):
    mixes = {len(mix_of(name)): name for name in SECONDS}
    on_mix = []

    def judge(signal, rate):
        name = mixes[len(signal)]
        if np.array_equal(signal, mix_of(name)):
            on_mix.append(name)
        return []

    monkeypatch.setattr(separation_metrics, "silero_speech_spans", judge)
    run(separation, capsys)

    assert sorted(on_mix) == ["long", "short"]  # one run per clip, shared by mix_speech_in_cues and the split


def test_a_report_of_an_older_run_without_the_keys_still_renders_with_n_a(separation, capsys, tmp_path):
    run(separation, capsys)
    report = report_of(tmp_path)
    for row in (*report["clips"].values(), report["total"]):
        for key in separation_bench.LOSS_SPLIT_KEYS:
            del row[key]

    out = separation_bench.render_separation_report(report)

    for name in ("long", "short", "TOTAL"):
        assert split_cells(out, name) == ["n/a"] * SPLIT_CELLS
    assert table_row(out, "long")[:FIRST_SPLIT_CELL][-3:] == ["12.5", "n/a", "2.00"]  # the old columns are as before


def test_the_older_total_without_the_keys_is_none():
    old = {key: value for key, value in split_row(0.0, 0.0, 0.0, 0.0).items() if key not in separation_bench.LOSS_SPLIT_KEYS}

    total = separation_bench.separation_total({"old": old})

    assert all(total[key] is None for key in separation_bench.LOSS_SPLIT_KEYS)


def test_a_human_reference_clip_has_the_split_in_its_row_and_in_its_own_table(human, capsys, tmp_path):
    _, out = run(human, capsys, "--clips", "long", "human-a")

    row = report_of(tmp_path)["human_reference"]["clips"]["human-a"]
    # 20 s clip with one cue at 2-5 s: 17 s outside, no speech found there
    assert (row["loss_speech_free_db"], row["loss_speech_free_seconds"]) == (separation_metrics.DB_FLOOR, 17.0)
    assert (row["loss_speech_db"], row["loss_speech_seconds"]) == (None, 0.0)
    after = out.partition(separation_bench.HUMAN_HEADING)[2]
    assert split_cells(after, "human-a") == ["-120.0", "17.00", "n/a", "0.00"]
    assert table_row(after, "HUMAN")[1 + FIRST_SPLIT_CELL:][:SPLIT_CELLS] == ["-120.0", "17.00", "n/a", "0.00"]  # "HUMAN TOTAL"
    assert report_of(tmp_path)["human_reference"]["total"]["loss_speech_free_seconds"] == 17.0


# --- the episode path: the one judge run on the mix is shared -----------------------------------------------------------


def test_the_episode_quality_holds_the_split_and_judges_the_mix_once(quality, monkeypatch):
    config, context = quality
    write_quality_stems(config, [(5, 9)])
    mix, on_mix = quality_mix(), []

    def judge(signal, rate):
        on_mix.append(np.array_equal(signal, mix))
        return [(5.0, 7.0), (12.0, 15.0)]

    monkeypatch.setattr(separation_metrics, "silero_speech_spans", judge)

    result = separation_bench.episode_quality(config.input_video, config, context([Segment(5.0, 9.0, "あ")]))

    # outside the cue 5-9 s: 26 s; speech there at 12-15 s (3 s); the background equals the mix there, so nothing is lost
    assert (result["loss_speech_db"], result["loss_speech_seconds"]) == (separation_metrics.DB_FLOOR, 3.0)
    assert (result["loss_speech_free_db"], result["loss_speech_free_seconds"]) == (separation_metrics.DB_FLOOR, 23.0)
    assert result["mix_speech_in_cues"] == pytest.approx(0.5)  # 2 s of the 4 s cue
    assert on_mix.count(True) == 1


def test_an_episode_without_quality_has_null_split_keys():
    result = separation_bench.quality_not_computed("no segments")

    assert all(result[key] is None for key in separation_bench.LOSS_SPLIT_KEYS)
