import json
import re
from pathlib import Path

import pytest
from test_bench import FakeStep, fake_meter, fake_pipeline, write_clip

from pewpew_syncro.benchmarks import bench
from pewpew_syncro.pipeline import Pipeline

PRESETS_DOC = Path(__file__).resolve().parent.parent / "docs" / "benchmarks" / "presets.md"
SYSTEM = {
    "commit": "abc1234", "date": "2026-12-02T10:00:00+01:00", "gpu": "Radeon RX 7900 XT", "vram_total": "20.0 GiB",
    "torch": "2.9.0+rocm6.4", "torch_hip": "6.4.1", "torch_cuda": "none", "rocm": "6.4.1",
    "env": "HSA_OVERRIDE_GFX_VERSION=11.0.0", "cpu_model": "Test CPU", "cpu_cores": "8 physical / 16 logical",
    "ram_total": "62.3 GiB", "os": "Linux 7.0", "ollama": "0.40.19",
}  # fmt: skip


class Boom(FakeStep):
    def run(self, context):
        raise RuntimeError("HIP error: device kernel image is invalid")


def crashing_on(clip_name):
    def build(config):
        pipeline = fake_pipeline(config)
        if config.input_video.parent.name == clip_name:
            pipeline.steps[1] = Boom("transcribe")
        return pipeline

    return build


def run_bench(tmp_path, monkeypatch, capsys, args, build=fake_pipeline):
    clips, media = tmp_path / "clips", tmp_path / "media"
    for name in ("a", "b"):
        write_clip(clips, media, name)
    monkeypatch.setattr(bench, "CLIPS_DIR", clips)
    monkeypatch.setattr(bench, "default_pipeline", build)
    monkeypatch.setattr(bench, "vram_meter", fake_meter({}))
    monkeypatch.setattr(bench, "collect_system_info", lambda host=None: SYSTEM)
    code = bench.main([*args, "--media", str(media), "--output", str(tmp_path / "out.json")])
    return code, capsys.readouterr().out


def the_block(out):
    assert out.count(bench.BLOCK_START) == 1
    assert out.count(bench.BLOCK_END) == 1
    block = out[out.index(bench.BLOCK_START) : out.index(bench.BLOCK_END) + len(bench.BLOCK_END)]
    assert out.strip().endswith(bench.BLOCK_END)
    return block


def compact_json(block):
    line = block.splitlines()[-2]
    assert "\n" not in line and ": " not in line.split('"')[0]
    return json.loads(line)


def doc_table_columns():
    lines = PRESETS_DOC.read_text(encoding="utf-8").splitlines()
    columns = []
    for header, rule in zip(lines, lines[1:]):
        if header.startswith("|") and re.fullmatch(r"\|( --- \|)+", rule):
            columns += [cell.strip().strip("`") for cell in header.strip("|").split("|")]
    return columns


def test_normal_run_prints_one_block_with_all_fields_and_the_presets_doc_columns(tmp_path, monkeypatch, capsys):
    doc_before = PRESETS_DOC.read_bytes()
    code, out = run_bench(tmp_path, monkeypatch, capsys, ["--preset", "fast", "best", "--asr-beams", "2"])
    block = the_block(out)
    assert code == 0
    assert out.startswith(bench.BLOCK_START)  # progress goes to stderr
    for value in SYSTEM.values():
        assert value in block
    for fact in ("openai/whisper-large-v3-turbo", "translategemma:4b", "qwen3.5:9b"):
        assert fact in block
    assert {"fast", "best", "Preset", "Clip", "CER", "ASR model", "Peak VRAM ASR (GiB)"} <= set(doc_table_columns())
    for column in doc_table_columns():
        assert column in block, column
    reports = [json.loads(line) for line in block.splitlines() if line.startswith('{"timestamp"')]
    assert [r["settings"]["preset"] for r in reports] == ["fast", "best"]
    assert all(set(r["clips"]) == {"a", "b"} and r["settings"]["asr_num_beams"] == 2 for r in reports)
    assert (tmp_path / "out-fast.json").is_file() and (tmp_path / "out-best.json").is_file()
    assert PRESETS_DOC.read_bytes() == doc_before


def test_unexpected_error_still_prints_one_block_with_partial_results(tmp_path, monkeypatch, capsys):
    code, out = run_bench(tmp_path, monkeypatch, capsys, ["--preset", "fast"], build=crashing_on("b"))
    block = the_block(out)
    assert code != 0
    assert "status: CRASHED" in block
    assert "CRASH in preset fast, clip b, step transcribe" in block
    assert "Traceback (most recent call last)" in block
    assert "RuntimeError: HIP error: device kernel image is invalid" in block
    report = compact_json(block)
    assert set(report["clips"]) == {"a"}  # the clip that finished before the crash
    assert report["crash"]["clip"] == "b" and report["crash"]["step"] == "transcribe"
    assert (tmp_path / "out.json").is_file()


def test_expected_error_fails_the_clip_and_the_run_goes_on(tmp_path, monkeypatch, capsys):
    def build(config):
        pipeline = fake_pipeline(config)
        if config.input_video.parent.name == "a":
            pipeline.steps[1] = FakeStep("transcribe")
            pipeline.checks.append(lambda: (_ for _ in ()).throw(ValueError("no model")))
        return Pipeline(pipeline.steps, pipeline.checks)

    code, out = run_bench(tmp_path, monkeypatch, capsys, [], build=build)
    block = the_block(out)
    assert code == 1
    assert "failed best/a: no model" in block
    assert set(compact_json(block)["clips"]) == {"b"}


def test_block_is_printed_once_without_clips(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(bench, "find_clips", lambda *args: ([], {"a": "not fetched"}))
    code, out = run_bench(tmp_path, monkeypatch, capsys, [])
    block = the_block(out)
    assert code == 1
    assert "No clip to benchmark." in block
    assert "skipped a: not fetched" in block


def test_missing_probe_values_show_unknown(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(bench, "find_clips", lambda *args: ([], {}))
    monkeypatch.setattr(bench, "CLIPS_DIR", tmp_path)
    monkeypatch.setattr(bench, "collect_system_info", lambda host=None: {})
    code = bench.main(["--output", str(tmp_path / "out.json")])
    block = the_block(capsys.readouterr().out)
    assert code == 1
    assert "GPU: unknown, VRAM unknown" in block
    assert "Ollama: unknown" in block

