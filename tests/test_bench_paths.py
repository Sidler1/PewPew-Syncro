"""The bench report and its JSON carry no absolute user path: repo-relative, `~` or `<media>`."""

import json
import re
from pathlib import Path

import pytest
from test_bench import FakeStep, fake_meter, fake_pipeline, write_clip
from test_bench_report import SYSTEM, the_block

from pewpew_syncro.benchmarks import bench, report_common


@pytest.fixture
def home(tmp_path, monkeypatch):
    folder = tmp_path / "home" / "someone"
    folder.mkdir(parents=True)
    monkeypatch.setenv("HOME", str(folder))
    return folder


def run_bench(home, monkeypatch, capsys, args=(), build=fake_pipeline, unfetched=False):
    clips, media = home / "clips", home / "media"
    write_clip(clips, media, "good")
    if unfetched:
        write_clip(clips, media, "gone", fetched=False)
    monkeypatch.setattr(bench, "CLIPS_DIR", clips)
    monkeypatch.setattr(bench, "default_pipeline", build)
    monkeypatch.setattr(bench, "vram_meter", fake_meter({}))
    monkeypatch.setattr(bench, "collect_system_info", lambda host=None, ollama=True: SYSTEM)
    code = bench.main([*args, "--media", str(media), "--output", str(home / "out.json")])
    return code, the_block(capsys.readouterr().out), json.loads((home / "out.json").read_text(encoding="utf-8"))


def failing_with(error):
    class Fails(FakeStep):
        def run(self, context):
            raise error

    def build(config):
        pipeline = fake_pipeline(config)
        pipeline.steps[1] = Fails("transcribe")
        return pipeline

    return build


def test_skipped_clip_names_its_video_relative_to_the_media_folder(home, monkeypatch, capsys):
    _, block, saved = run_bench(home, monkeypatch, capsys, unfetched=True)
    reason = "not fetched (<media>/gone/clip.mkv missing); run pewpew-syncro-fetch-clips"
    assert f"skipped gone: {reason}" in block
    assert saved["skipped"] == {"gone": reason}
    for text in (block, json.dumps(saved)):
        assert str(home) not in text
        assert str(home / "media") not in text


def test_find_clips_skip_reason_has_no_absolute_path(tmp_path):
    clips, media = tmp_path / "clips", tmp_path / "media"
    write_clip(clips, media, "c", fetched=False)
    _, skipped = bench.find_clips(clips, media)
    assert skipped == {"c": "not fetched (<media>/c/clip.mkv missing); run pewpew-syncro-fetch-clips"}


def test_results_line_of_an_absolute_output_under_home_uses_tilde(home, monkeypatch, capsys):
    _, block, _ = run_bench(home, monkeypatch, capsys)
    assert "Results: ~/out.json\n" in block
    assert str(home) not in block


def test_subtitles_line_of_an_absolute_output_under_home_uses_tilde(home, monkeypatch, capsys):
    _, block, _ = run_bench(home, monkeypatch, capsys)
    assert "Subtitles: ~/out-" in block
    assert str(home) not in block


def test_failed_message_with_a_home_path_is_shown_with_tilde_in_block_and_json(home, monkeypatch, capsys):
    error = OSError(f"cannot read {home}/media/good/clip.mkv")
    code, block, saved = run_bench(home, monkeypatch, capsys, build=failing_with(error))
    assert code == 1
    assert re.search(r"^failed \S+/good: cannot read ~/media/good/clip.mkv$", block, re.M)
    assert saved["failed"] == {"good": "cannot read ~/media/good/clip.mkv"}
    assert str(home) not in block


def test_crash_message_with_a_home_path_is_shown_with_tilde_in_block_and_json(home, monkeypatch, capsys):
    code, block, saved = run_bench(home, monkeypatch, capsys, build=failing_with(RuntimeError(f"broken {home}/cache")))
    assert code == 1
    assert "RuntimeError: broken ~/cache" in block
    assert "RuntimeError: broken ~/cache" in saved["crash"]["trace"]
    assert str(home) not in block + json.dumps(saved)


def test_display_path_prefers_the_repo_then_home_else_leaves_the_path(home):
    assert bench.display_path(report_common.REPO_ROOT / "benchmarks" / "results" / "x.json") == "benchmarks/results/x.json"
    assert bench.display_path(home / "out" / "x.json") == "~/out/x.json"
    assert bench.display_path(home) == "~"
    assert bench.display_path(Path("/opt/rocm/version")) == "/opt/rocm/version"
    assert bench.display_path(Path("relative/x.json")) == "relative/x.json"


def test_redact_paths_replaces_repo_and_home_prefixes_only_at_path_borders(home):
    text = f"{report_common.REPO_ROOT}/src/a.py and {home}/x, {home} but {home}2/y and /opt/z"
    assert bench.redact_paths(text) == f"src/a.py and ~/x, ~ but {home}2/y and /opt/z"
