"""The per-stem window check: the choice of the window, the cues in it, the rows and the worker's command line."""

import json
from pathlib import Path

import numpy as np
import pytest

from pewpew_syncro.benchmarks import separation_metrics, stem_window

RATE = 1000


def test_the_window_is_the_one_with_the_most_cue_time():
    cues = [(0.0, 2.0), (40.0, 48.0), (50.0, 58.0), (70.0, 72.0)]

    start, end = stem_window.densest_window(cues, 100.0, 30.0)

    # 40..58 holds 16 s of cues; any window that holds both middle cues has them whole, and the earliest one wins
    assert (start, end) == (28.0, 58.0)


def test_equal_windows_give_the_earliest_and_overlapping_cues_count_once():
    cues = [(10.0, 20.0), (12.0, 18.0), (60.0, 70.0)]  # 10 s of cues twice over

    assert stem_window.densest_window(cues, 100.0, 30.0) == (0.0, 30.0)


def test_the_window_stays_inside_the_clip_and_a_short_clip_is_taken_whole():
    assert stem_window.densest_window([(95.0, 100.0)], 100.0, 30.0) == (70.0, 100.0)
    assert stem_window.densest_window([(1.0, 2.0)], 20.0, 30.0) == (0.0, 20.0)
    assert stem_window.densest_window([], 100.0, 30.0) == (0.0, 30.0)


def test_cues_are_clipped_to_the_window_and_start_at_zero():
    cues = [(5.0, 12.0), (14.0, 16.0), (29.0, 40.0)]

    assert stem_window.cues_in_window(cues, 10.0, 30.0) == [(0.0, 2.0), (4.0, 6.0), (19.0, 20.0)]


def test_a_stem_row_has_its_rms_against_the_mix_and_the_judge_share(monkeypatch):
    mix = np.ones((10 * RATE, 1), dtype=np.float32)
    stem = np.full((10 * RATE, 1), 0.5, dtype=np.float32)
    monkeypatch.setattr(separation_metrics, "silero_speech_spans", lambda signal, rate: [(2.0, 4.0)])

    row = stem_window.stem_row(stem, mix, RATE, [(0.0, 4.0)])

    # half the amplitude is -6.02 dB; 2 s of speech in 4 s of cues
    assert row["rms_in_cues_db"] == pytest.approx(-6.0206, abs=1e-3)
    assert row["silero_share"] == pytest.approx(0.5)


def test_the_window_row_scores_each_stem_and_the_mix_with_the_same_judge(monkeypatch):
    mix = np.ones((10 * RATE, 2), dtype=np.float32)
    stems = {"speech": mix * 0.5, "music": mix * 0.1, "effects": mix * 0.0}
    judged = []

    def judge(signal, rate):
        judged.append(float(np.max(signal)))
        return [(0.0, 1.0)] if float(np.max(signal)) >= 0.5 else []

    monkeypatch.setattr(separation_metrics, "silero_speech_spans", judge)

    row = stem_window.window_row(stems, mix, RATE, [(0.0, 2.0), (5.0, 6.0)])

    assert row["cues"] == 2 and row["cue_seconds"] == 3.0
    assert row["mix_silero_share"] == pytest.approx(1 / 3)  # the mix and the speech stem are judged speaking
    assert row["stems"]["speech"]["silero_share"] == pytest.approx(1 / 3)
    assert row["stems"]["music"]["silero_share"] == 0.0 and row["stems"]["effects"]["silero_share"] == 0.0
    assert row["stems"]["music"]["rms_in_cues_db"] == pytest.approx(-20.0, abs=1e-4)
    assert row["stems"]["effects"]["rms_in_cues_db"] == separation_metrics.DB_FLOOR
    assert sorted(judged) == pytest.approx([0.0, 0.1, 0.5, 1.0])  # mix and three stems, one run each


def test_the_worker_runs_on_the_cpu_and_writes_the_raw_stems_next_to_the_speech_stem():
    command = stem_window.worker_command(Path("py"), Path("w.wav"), "ffmpeg", Path("models"), Path("out/clip"))

    assert command[:3] == ["py", "-m", "pewpew_syncro.separation_worker"]
    assert "--cpu" in command and "--separation-model" not in command
    assert command[command.index("--stems-dir") + 1] == str(Path("out/clip/stems"))
    assert command[command.index("--voice-out") + 1] == str(Path("out/clip/speech.wav"))
    assert command[command.index("--language") + 1] == "ja"
    assert "--separation-model" in stem_window.worker_command(
        Path("py"), Path("w.wav"), "ffmpeg", Path("m"), Path("o"), "bandit-v2-multi"
    )


def test_the_stats_are_the_last_json_line_of_the_workers_output():
    assert stem_window.worker_stats('loading\n{"wall_seconds": 12.5}\n\n') == {"wall_seconds": 12.5}
    with pytest.raises(ValueError):
        stem_window.worker_stats("no json here\n")
    with pytest.raises(ValueError):
        stem_window.worker_stats("")
    with pytest.raises(TypeError):
        stem_window.worker_stats("[1, 2]")


def test_the_table_names_each_clip_stem_and_window_and_ends_with_the_json_line():
    stems = {name: {"rms_in_cues_db": -3.0, "silero_share": 0.25} for name in stem_window.STEMS}
    stems["effects"]["silero_share"] = None
    rows = {"clip": {"window_start_s": 10.0, "window_end_s": 40.0, "cues": 3, "cue_seconds": 12.5, "mix_silero_share": 0.5, "stems": stems}}

    out = stem_window.render(rows)

    lines = [line.split() for line in out.splitlines()[1:4]]  # after the header
    assert [line[4] for line in lines] == ["speech", "music", "effects"]
    assert lines[0] == ["clip", "10.0-40.0", "3", "12.5", "speech", "-3.0", "0.250", "0.500"]
    assert lines[2][6] == "n/a"
    assert json.loads(out.strip().splitlines()[-1]) == rows


def test_the_memory_marks_of_the_worker_are_kept_only_when_it_reports_them():
    base = {"wall_seconds": 12.5, "peak_rss_gib": 3.0}
    marks = {key: 1.5 for key in stem_window.MEMORY_KEYS}

    old = stem_window.worker_figures(base)
    new = stem_window.worker_figures({**base, **marks, "seams": {}})

    assert old == {"wall_seconds": 12.5, "extract_seconds": None, "model_seconds": None, "mix_seconds": None, "peak_rss_gib": 3.0}
    assert new == {**old, **marks}
    assert set(marks) == {
        "rss_after_load_peak_gib", "rss_after_load_gib", "rss_after_first_part_peak_gib", "rss_after_first_part_gib",
    }


def test_the_inference_batch_size_is_added_to_the_workers_command_only_when_given():
    unset = stem_window.worker_command(Path("py"), Path("w.wav"), "ffmpeg", Path("m"), Path("o"), "bandit-v2-multi")
    lowered = stem_window.worker_command(Path("py"), Path("w.wav"), "ffmpeg", Path("m"), Path("o"), "bandit-v2-multi", 2)

    assert "--inference-batch-size" not in unset
    assert lowered == [*unset, "--inference-batch-size", "2"]


def test_a_batch_size_that_is_not_a_positive_whole_number_is_refused(capsys):
    with pytest.raises(SystemExit) as stopped:
        stem_window.main(["--out", "o", "--inference-batch-size", "0"])

    assert stopped.value.code == 2 and "--inference-batch-size" in capsys.readouterr().err
