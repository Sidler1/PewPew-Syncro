"""The separation bench takes a human-reference clip when --clips names it, and reports it apart. Synthetic clips and fakes only."""

import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest
import soundfile
from test_bench import write_clip
from test_separation_bench import (  # noqa: F401
    CUES,
    RATE,
    SECONDS,
    STATS,
    background_of,
    mix_of,
    report_of,
    run,
    separation,
    table_row,
)

from pewpew_syncro.benchmarks import bench, listening_sheet, separation_bench

ROOT = Path(__file__).resolve().parents[1]
HUMAN_JA = "1\n00:00:02,000 --> 00:00:05,000\nあ\n"
HUMAN_META = {"reference_kind": "human", "scene_type": "dialogue", "local_only": True}
REASON = "human-reference clip: scored only by the normal bench run, not in this mode"


@pytest.fixture
def human(separation, monkeypatch, tmp_path):  # noqa: F811, the imported fixture
    """The separation fixture plus a set-up human-reference clip `human-a` (20 s, one cue at 2-5 s)."""
    monkeypatch.setitem(SECONDS, "human-a", 20)
    monkeypatch.setitem(CUES, "human-a", [(2, 5)])
    monkeypatch.setitem(STATS, "human-a", STATS["short"])
    write_clip(tmp_path / "clips", separation["media"], "human-a", ja=HUMAN_JA, de=None)
    (tmp_path / "clips" / "human-a" / "metadata.json").write_text(json.dumps(HUMAN_META), encoding="utf-8")
    return separation


def test_a_named_human_clip_is_separated_and_scored_on_its_cues(human, capsys, tmp_path):
    code, _ = run(human, capsys, "--clips", "long", "human-a")
    report = report_of(tmp_path)
    assert code == 0
    assert [step[0] for step in human["steps"]] == ["human-a", "long"]  # the clips run in name order
    assert list(report["clips"]) == ["long"]
    row = report["human_reference"]["clips"]["human-a"]
    # the voice is 20 dB quieter inside the one 3 s cue; no speech is left (the fake VAD finds none at 20 s)
    assert (row["audio_seconds"], row["cues"], row["cue_seconds"]) == (20.0, 1, 3.0)
    assert row["voice_leakage"] == 0.0 and row["rms_ratio_db"] == pytest.approx(-20.0, abs=0.01)
    assert row["music_effects_loss_db"] == separation_bench.separation_metrics.DB_FLOOR
    assert report["human_reference"]["total"]["clips"] == 1


def test_unnamed_human_clips_stay_skipped_with_the_existing_reason(human, capsys, tmp_path):
    code, out = run(human, capsys)
    report = report_of(tmp_path)
    assert code == 0
    assert [step[0] for step in human["steps"]] == ["long", "short"]
    assert report["skipped"]["human-a"] == REASON and f"skipped human-a: {REASON}" in out
    assert "human_reference" not in report


def test_naming_only_other_clips_does_not_take_the_human_clip(human, capsys, tmp_path):
    run(human, capsys, "--clips", "long")
    assert [step[0] for step in human["steps"]] == ["long"]
    assert "human_reference" not in report_of(tmp_path)


def stable_lines(out):
    """The block without the lines that change per run (date, the one-line JSON)."""
    return [line for line in out.splitlines() if not line.startswith(("date:", "{"))]


def test_the_results_of_the_existing_clips_are_the_same_whether_or_not_a_human_clip_exists(
    separation, capsys, tmp_path, monkeypatch  # noqa: F811, the imported fixture
):
    _, before = run(separation, capsys, "--clips", "long", "short")
    first = report_of(tmp_path)
    monkeypatch.setitem(SECONDS, "human-a", 20)
    monkeypatch.setitem(CUES, "human-a", [(2, 5)])
    monkeypatch.setitem(STATS, "human-a", STATS["short"])
    write_clip(tmp_path / "clips", separation["media"], "human-a", ja=HUMAN_JA, de=None)
    (tmp_path / "clips" / "human-a" / "metadata.json").write_text(json.dumps(HUMAN_META), encoding="utf-8")
    _, after = run(separation, capsys, "--clips", "long", "short")
    second = report_of(tmp_path)
    assert stable_lines(after) == stable_lines(before)
    assert {key: value for key, value in second.items() if key != "timestamp"} == {
        key: value for key, value in first.items() if key != "timestamp"
    }


def test_the_human_clip_has_its_own_section_and_does_not_touch_the_total(human, capsys, tmp_path):
    _, plain = run(human, capsys, "--clips", "long", "short")
    plain_total = table_row(plain, "TOTAL")
    _, out = run(human, capsys, "--clips", "long", "short", "human-a")
    report = report_of(tmp_path)
    assert table_row(out, "TOTAL") == plain_total
    assert report["total"]["clips"] == 2 and set(report["clips"]) == {"long", "short"}
    before, heading, after = out.partition(separation_bench.HUMAN_HEADING)
    assert heading and "human-a" not in before.split("per stem")[0]
    assert table_row(after, "human-a")[:4] == ["human-a", "20.0", "1", "0.000"]
    assert table_row(after, "HUMAN")[:2] == ["HUMAN", "TOTAL"]
    assert "(git-ignored, never committed)" in after
    assert report["human_reference"]["total"]["audio_seconds"] == 20.0


def test_the_excerpts_and_stems_of_a_human_clip_go_to_folders_of_their_own(human, capsys, tmp_path):
    run(human, capsys, "--clips", "long", "human-a")
    result = tmp_path / "res"
    excerpts = result / "excerpts-human"
    assert sorted(path.name for path in excerpts.iterdir()) == ["human-a.background.wav", "human-a.mix.wav"]
    assert sorted(path.name for path in (result / "excerpts").iterdir()) == ["long.background.wav", "long.mix.wav"]
    assert sorted(path.name for path in (result / "stems-human" / "human-a").iterdir()) == ["effects.wav", "music.wav"]
    mix, rate = soundfile.read(str(excerpts / "human-a.mix.wav"), dtype="float32", always_2d=True)
    assert rate == RATE and len(mix) == 20 * RATE and np.array_equal(mix, mix_of("human-a"))  # from the first cue, kept inside the clip
    assert report_of(tmp_path)["human_reference"]["clips"]["human-a"]["excerpts"] == {
        "mix": "excerpts-human/human-a.mix.wav", "background": "excerpts-human/human-a.background.wav",
    }
    assert np.array_equal(
        soundfile.read(str(excerpts / "human-a.background.wav"), dtype="float32", always_2d=True)[0],
        background_of("human-a", CUES["human-a"]),
    )


def test_the_listening_sheet_has_mix_and_background_rows_for_the_human_clip(human, capsys, tmp_path):
    run(human, capsys, "--clips", "long", "human-a")
    rows = listening_sheet.rows_of(tmp_path / "res" / "sep.json")
    mine = [(row.kind, row.path) for row in rows if row.clip == "human-a"]
    assert mine == [
        ("mix", (tmp_path / "res" / "excerpts-human" / "human-a.mix.wav").as_posix()),
        ("background", (tmp_path / "res" / "excerpts-human" / "human-a.background.wav").as_posix()),
    ]
    assert {row.clip for row in rows} == {"long", "human-a"}


def test_the_human_clip_is_not_compared_in_parts(human, capsys, tmp_path):
    run(human, capsys, "--clips", "long", "human-a", "--seam-part-seconds", "8", "--seam-overlap-seconds", "2")
    assert [args for name, args, _ in human["worker_calls"] if name == "human-a"] == [[]]
    assert "seam" not in report_of(tmp_path)["human_reference"]["clips"]["human-a"]


def test_a_named_human_clip_that_is_not_set_up_is_skipped_with_a_reason_and_no_traceback(human, capsys, tmp_path):
    write_clip(tmp_path / "clips", human["media"], "human-b", ja=HUMAN_JA, de=None, fetched=False)
    (tmp_path / "clips" / "human-b" / "metadata.json").write_text(json.dumps(HUMAN_META), encoding="utf-8")
    code, out = run(human, capsys, "--clips", "long", "human-b")
    report = report_of(tmp_path)
    assert code == 0 and list(report["clips"]) == ["long"]
    assert "fetch" in report["skipped"]["human-b"] and "Traceback" not in out and "CRASH" not in out
    assert "human_reference" not in report


def test_only_a_missing_human_clip_is_a_failed_run_with_a_note(human, capsys, tmp_path):
    write_clip(tmp_path / "clips", human["media"], "human-b", ja=None, de=None)
    (tmp_path / "clips" / "human-b" / "metadata.json").write_text(json.dumps(HUMAN_META), encoding="utf-8")
    code, out = run(human, capsys, "--clips", "human-b")
    assert code == 1 and "No clip to benchmark." in out and "skipped human-b: ja.srt" in out
    assert "Traceback" not in out


def test_a_result_folder_git_does_not_ignore_fails_the_human_clip_before_any_audio_is_written(human, capsys, tmp_path, monkeypatch):
    monkeypatch.setattr(bench, "not_ignored_reason", lambda *folders: "excerpts-human is not git-ignored")
    code, _ = run(human, capsys, "--clips", "long", "human-a")
    assert code == 1
    assert [step[0] for step in human["steps"]] == ["long"]
    assert report_of(tmp_path)["failed"] == {"human-a": "excerpts-human is not git-ignored"}
    assert not (tmp_path / "res" / "excerpts-human").exists()


@pytest.mark.skipif(shutil.which("git") is None, reason="git is not available")
def test_not_ignored_reason_names_only_folders_git_definitely_does_not_ignore(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    (repo / ".gitignore").write_text("results/\n", encoding="utf-8")
    assert separation_bench.not_ignored_reason(repo / "results" / "excerpts-human", repo / "results" / "stems-human" / "x") is None
    assert "not git-ignored" in separation_bench.not_ignored_reason(repo / "elsewhere" / "excerpts-human")
    assert separation_bench.not_ignored_reason(tmp_path / "no-repo" / "excerpts-human") is None  # nothing can be committed there


@pytest.mark.skipif(shutil.which("git") is None, reason="git is not available")
def test_the_default_result_folders_of_the_human_clips_are_git_ignored_in_this_repository():
    for path in ("benchmarks/results/excerpts-human/overlord-dialogue.mix.wav", "benchmarks/results/stems-human/overlord-dialogue/music.wav"):
        done = subprocess.run(["git", "check-ignore", "-q", "--no-index", path], cwd=ROOT, check=False)
        assert done.returncode == 0, path


def test_find_clips_in_other_modes_keeps_skipping_a_human_clip_even_when_it_is_named(human, tmp_path):
    clips = tmp_path / "clips"
    found, skipped = bench.find_clips(clips, human["media"], ["human-a"], asr_only=True)
    assert found == [] and skipped == {"human-a": REASON}
    found, skipped = bench.find_clips(clips, human["media"], asr_only=True, human_named=True)  # nothing is named
    assert "human-a" not in [clip.name for clip in found] and skipped["human-a"] == REASON
    found, _ = bench.find_clips(clips, human["media"], ["human-a"], asr_only=True, human_named=True)
    assert [(clip.name, clip.human_reference, clip.scene) for clip in found] == [("human-a", True, "dialogue")]
