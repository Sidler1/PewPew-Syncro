import json
import re
import wave
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

import pytest
from test_bench import DE, JA, LIMIT, FakeStep, fake_clock, fake_meter, fake_pipeline, offload_meter, write_clip

from pewpew_syncro import pipeline as pipeline_module
from pewpew_syncro.benchmarks import bench
from pewpew_syncro.benchmarks.bench import ClipInput
from pewpew_syncro.config import Config
from pewpew_syncro.pipeline import Pipeline
from pewpew_syncro.steps import asr, translate
from pewpew_syncro.steps.base import AsrStats, DecodeCounts, Segment, TranslateStats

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


def run_bench(tmp_path, monkeypatch, capsys, args, build=fake_pipeline, meter=None):
    clips, media = tmp_path / "clips", tmp_path / "media"
    for name in ("a", "b"):
        write_clip(clips, media, name)
    monkeypatch.setattr(bench, "CLIPS_DIR", clips)
    monkeypatch.setattr(bench, "default_pipeline", build)
    monkeypatch.setattr(bench, "vram_meter", meter or fake_meter({}))
    monkeypatch.setattr(bench, "collect_system_info", lambda host=None, ollama=True: SYSTEM)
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


def test_modified_files_follow_the_commit_line_only_for_a_dirty_commit():
    dirty = {**SYSTEM, "commit": "abc1234-dirty", "modified": "a.py, b.py"}
    vad = {"clips": {}, "total": [], "skipped": {}, "failed": {}}
    for render in (lambda s: bench.render_report(s, []), lambda s: bench.render_vad_report({**vad, "system": s})):
        lines = render(dirty).splitlines()
        assert lines[lines.index("commit: abc1234-dirty") + 1] == "modified: a.py, b.py"
        assert "modified:" not in render(SYSTEM)


@pytest.mark.parametrize(("extra", "code"), [([], 0), (["--fail-over-limit"], 1)])
def test_offload_is_warned_in_the_block_and_fails_only_with_fail_over_limit(tmp_path, monkeypatch, capsys, extra, code):
    meter = offload_meter(10, 6)
    exit_code, out = run_bench(tmp_path, monkeypatch, capsys, ["--preset", "fast", *extra], meter=meter)
    block = the_block(out)
    assert exit_code == code
    assert "!! offload 4.00GiB on CPU" in block and "partly on the CPU" in block
    assert compact_json(block)["offload"] is True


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


class OutOfMemoryError(RuntimeError):
    """Stands in for torch.OutOfMemoryError, which the code recognises by name."""


def test_gpu_out_of_memory_fails_the_clip_and_the_run_goes_on(tmp_path, monkeypatch, capsys):
    def oom(*args):
        raise OutOfMemoryError("HIP out of memory")

    monkeypatch.setattr(asr, "_read_audio", lambda path: "audio")
    monkeypatch.setattr(asr, "_speech_spans", lambda audio, config: [(1.0, 4.0)])
    monkeypatch.setattr(asr, "select_device", lambda requested: "cpu")
    monkeypatch.setattr(asr, "_load_asr", lambda config, device: object())
    monkeypatch.setattr(asr, "_transcribe", oom)
    monkeypatch.setattr(asr, "release_gpu_memory", lambda: None)

    def build(config):
        pipeline = fake_pipeline(config)
        if config.input_video.parent.name == "a":
            pipeline.steps[0] = FakeStep("extract_audio", audio_path=Path("a.wav"))
            pipeline.steps[1] = asr.Transcribe()
        return pipeline

    code, out = run_bench(tmp_path, monkeypatch, capsys, ["--preset", "fast", "best"], build=build)
    block = the_block(out)
    assert code == 1
    assert "status: completed with failed clips" in block
    for preset in ("fast", "best"):
        assert f"failed {preset}/a: The GPU ran out of memory in the transcribe step" in block
    assert "--asr-beams" not in block and "--asr-batch-size" not in block
    reports = [json.loads(line) for line in block.splitlines() if line.startswith('{"timestamp"')]
    assert [set(r["clips"]) for r in reports] == [{"b"}, {"b"}]
    assert all("transcribe step" in r["failed"]["a"] for r in reports)
    assert ["--preset fast" in r["failed"]["a"] for r in reports] == [False, True]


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



@pytest.mark.parametrize(("only", "total_cer", "cell"), [([], 0.1, "0.100"), (["--clips", "b"], None, "n/a")])
def test_total_cer_leaves_out_clips_marked_not_comparable(tmp_path, monkeypatch, capsys, only, total_cer, cell):
    clips, media = tmp_path / "clips", tmp_path / "media"
    # a: one wrong character of ten; b: a one-character reference, so its CER is huge
    write_clip(clips, media, "a", ja="1\n00:00:00,000 --> 00:00:02,000\nこんにちわさようなら\n")
    write_clip(clips, media, "b")
    (clips / "b" / "metadata.json").write_text('{"cer_comparable": false}')
    monkeypatch.setattr(bench, "CLIPS_DIR", clips)
    monkeypatch.setattr(bench, "default_pipeline", fake_pipeline)
    monkeypatch.setattr(bench, "vram_meter", fake_meter({}))
    monkeypatch.setattr(bench, "collect_system_info", lambda host=None, ollama=True: SYSTEM)

    assert bench.main([*only, "--media", str(media), "--output", str(tmp_path / "out.json")]) == 0
    block = the_block(capsys.readouterr().out)

    report = compact_json(block)
    assert report["total"]["cer"] == total_cer
    assert (report["clips"]["b"]["cer"], report["clips"]["b"]["cer_comparable"]) == (10.0, False)
    rows = [line.split() for line in block.splitlines()]
    assert [row[1] for row in rows if row[:1] == ["b"]][0] == "10.000*"
    assert ["TOTAL", cell] in [row[:2] for row in rows]
    assert cell in [row[1] for row in rows if row[:1] == ["best"]]  # results table of the presets
    assert "* CER not comparable" in block


def write_wav(path, seconds, rate=1000):
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(b"\0\0" * rate * seconds)
    return path


def measure(audio, ticks, stats=None):
    """Benchmark one fake clip; `audio` is a WAV path the fake extract_audio step reports, or None."""

    def build(config):
        pipeline = fake_pipeline(config)
        pipeline.steps[0] = FakeStep("extract_audio", audio_path=audio)
        if stats:
            pipeline.steps[1] = FakeStep("transcribe", asr_stats=stats)
        return pipeline

    clip = ClipInput(Path(audio).stem if audio else "none", Path("clip.mkv"), JA, DE)
    return bench.benchmark_clip(
        clip, Config(input_video=clip.video), LIMIT, build_pipeline=build, meter=fake_meter({}), clock=fake_clock(*ticks),
    )


def render(results):
    report = bench.build_report(
        Config(input_video=Path("clip.mkv"), preset="fast"), 8.0, results, {}, {}, {},
        datetime(2026, 12, 1, tzinfo=timezone.utc),
    )
    return report, bench.render_report(SYSTEM, [report])


def test_audio_seconds_and_realtime_factors_per_clip_and_total_and_the_episode_line(tmp_path):
    pytest.importorskip("soundfile")
    # a: 10 s of audio, steps 1 + 2 + 4 s; b: 20 s of audio, steps 2 + 4 + 2 s
    a = measure(write_wav(tmp_path / "a.wav", 10), (0, 1, 1, 3, 3, 7), AsrStats(load_seconds=1.5, decode_seconds=0.5))
    b = measure(write_wav(tmp_path / "b.wav", 20), (0, 2, 2, 6, 6, 8), AsrStats(load_seconds=2.0, decode_seconds=2.0))
    report, block = render([a, b])
    rt = {name: (s["audio_seconds"], s["realtime"]) for name, s in {**report["clips"], "TOTAL": report["total"]}.items()}
    assert rt["a"] == (10.0, {"transcribe": 20.0, "translate": 2.5, "total": 1.429})
    assert rt["b"] == (20.0, {"transcribe": 10.0, "translate": 10.0, "total": 2.5})
    assert rt["TOTAL"] == (30.0, {"transcribe": 12.0, "translate": 5.0, "total": 2.0})
    assert (report["total"]["asr_load_seconds"], report["total"]["asr_decode_seconds"]) == (3.5, 2.5)
    lines = block.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("realtime factor ="))
    assert [line.split() for line in lines[start + 1 : start + 5]] == [
        ["clip", "audio_s", "asr_load_s", "asr_decode_s", "rt_transcribe", "rt_translate", "rt_total"],
        ["a", "10.0", "1.5", "0.5", "20.0", "2.5", "1.4"],
        ["b", "20.0", "2.0", "2.0", "10.0", "10.0", "2.5"],
        ["TOTAL", "30.0", "3.5", "2.5", "12.0", "5.0", "2.0"],
    ]
    assert "fast: minutes per 24-min episode 12.0 (derived: 24 min / measured total realtime factor 2.0)" in block
    assert "system ROCm 6.4.1" in block and "HIP 6.4.1" in block


def test_missing_audio_gives_unknown_factors_and_does_not_crash(tmp_path):
    result = measure(None, (0, 1, 1, 3, 3, 7))
    report, block = render([result])
    assert report["total"]["audio_seconds"] is None
    assert report["total"]["realtime"] == {"transcribe": None, "translate": None, "total": None}
    assert "minutes per 24-min episode unknown" in block
    assert json.loads(json.dumps(report))["clips"]["none"]["realtime"]["total"] is None


CUES = [Segment(0.0, 2.0, "a"), Segment(3.0, 5.0, "b"), Segment(6.0, 8.0, "c"), Segment(9.0, 11.0, "d")]


def test_unmatched_cues_are_classified_by_where_the_text_got_lost():
    # a: no span; b: only an empty span; c: a span with text, but no segment overlaps; d: matched
    stats = AsrStats(vad_spans=[(2.9, 5.1), (5.9, 8.1), (9.0, 11.0)], empty_spans=[(2.9, 5.1)])
    hyp = [Segment(8.5, 8.9, "x"), Segment(9.5, 10.5, "y")]
    assert bench.classify_unmatched(CUES, hyp, stats) == {"no_vad_span": 1, "empty_span": 1, "text_unmatched": 1}


def test_a_cue_with_an_empty_and_a_text_span_counts_as_text_unmatched():
    stats = AsrStats(vad_spans=[(0.0, 1.0), (1.0, 2.0)], empty_spans=[(0.0, 1.0)])
    assert bench.classify_unmatched(CUES[:1], [], stats) == {"no_vad_span": 0, "empty_span": 0, "text_unmatched": 1}


def test_unmatched_cue_counts_are_in_the_block_and_the_json_per_clip_and_total():
    def build(config):
        pipeline = fake_pipeline(config)
        stats = AsrStats(vad_spans=[(2.9, 5.1), (5.9, 8.1), (9.0, 11.0)], empty_spans=[(2.9, 5.1)])
        pipeline.steps[1] = FakeStep("transcribe", segments=[Segment(9.5, 10.5, "y")], asr_stats=stats)
        return pipeline

    clip = ClipInput("a", Path("clip.mkv"), CUES, DE)
    results = [
        bench.benchmark_clip(clip, Config(input_video=clip.video), LIMIT, build_pipeline=build, meter=fake_meter({}))
        for _ in range(2)
    ]
    report, block = render(results)
    expected = {"no_vad_span": 1, "empty_span": 1, "text_unmatched": 1}
    assert report["clips"]["a"]["unmatched_cues"] == expected
    assert report["total"]["unmatched_cues"] == {key: 2 for key in expected}
    assert "unmatched cues by cause" in block and "text, unmatched" in block
    assert json.loads(json.dumps(report))["total"]["unmatched_cues"]["empty_span"] == 2


def test_asr_filter_counts_are_in_the_block_and_the_json_per_clip_and_total():
    def build(config):
        pipeline = fake_pipeline(config)
        pipeline.steps[1] = FakeStep("transcribe", segments=[Segment(9.5, 10.5, "y")], asr_stats=AsrStats(dropped_segments=3, shortened_segments=1))
        return pipeline

    clip = ClipInput("a", Path("clip.mkv"), CUES, DE)
    results = [
        bench.benchmark_clip(clip, Config(input_video=clip.video), LIMIT, build_pipeline=build, meter=fake_meter({}))
        for _ in range(2)
    ]
    report, block = render(results)
    assert report["clips"]["a"]["asr_filter"] == {"dropped": 3, "shortened": 1}
    assert report["total"]["asr_filter"] == {"dropped": 6, "shortened": 2}
    assert "ASR filter" in block and "dropped  shortened" in block


def test_asr_guard_counts_are_in_the_block_and_the_json_per_clip_and_total():
    def build(config):
        pipeline = fake_pipeline(config)
        pipeline.steps[1] = FakeStep("transcribe", asr_stats=AsrStats(silence_dropped_spans=2, redecoded_spans=5))
        return pipeline

    clip = ClipInput("a", Path("clip.mkv"), CUES, DE)
    results = [
        bench.benchmark_clip(clip, Config(input_video=clip.video), LIMIT, build_pipeline=build, meter=fake_meter({}))
        for _ in range(2)
    ]
    report, block = render(results)
    assert report["clips"]["a"]["asr_guards"] == {"silence_dropped": 2, "redecoded": 5}
    assert report["total"]["asr_guards"] == {"silence_dropped": 4, "redecoded": 10}
    table = block.split("ASR guards")[1].split("\n\n")[0].splitlines()
    assert [line.split() for line in table[1:]] == [
        ["clip", "silence_dropped", "redecoded"], ["a", "2", "5"], ["TOTAL", "4", "10"],
    ]


def test_asr_counts_are_in_the_block_and_the_json_and_ctranslate2_leaves_the_decoding_open():
    spans = [(1.0, 4.0), (10.0, 12.5)]

    def measured(name, decode_counts, **options):
        def build(config):
            pipeline = fake_pipeline(config)
            pipeline.steps[1] = FakeStep("transcribe", asr_stats=AsrStats(vad_spans=spans, decode_counts=decode_counts))
            return pipeline

        clip = ClipInput(name, Path("clip.mkv"), CUES, DE)
        return bench.benchmark_clip(clip, Config(input_video=clip.video), LIMIT, build_pipeline=build, meter=fake_meter({}), **options)

    def row(block, name):
        table = block.split("ASR counts")[1].split("\n\n")[0].splitlines()
        return next(line.split() for line in table if line.split()[:1] == [name])

    keys = ("vad_windows", "vad_window_seconds", "windows_decoded", "generate_attempts", "fallback_windows")
    counted = [measured("a", DecodeCounts(3, 5, 1)), measured("b", DecodeCounts(2, 1, 0))]
    report, block = render(counted)
    in_json = json.loads(block.splitlines()[-2])
    assert [in_json["clips"]["a"]["asr_counts"][key] for key in keys] == [2, 5.5, 3, 5, 1]
    assert [in_json["total"]["asr_counts"][key] for key in keys] == [4, 11.0, 5, 6, 1]
    assert row(block, "clip") == ["clip", *keys]
    assert row(block, "TOTAL") == ["TOTAL", "4", "11.0", "5", "6", "1"]

    report, block = render([measured("a", None)])  # ctranslate2
    assert [report["total"]["asr_counts"][key] for key in keys] == [2, 5.5, None, None, None]
    assert row(block, "a") == ["a", "2", "5.5", "n/a", "n/a", "n/a"]
    assert "n/a with ctranslate2" in block

    report, _ = render([measured("a", None, translate_only=True)])  # no ASR ran
    assert report["total"]["asr_counts"] == dict.fromkeys(keys)


TWO_CUES = "1\n00:00:00,000 --> 00:00:01,000\nあ\n\n2\n00:00:20,000 --> 00:00:21,000\nい\n"
ANNOTATED = "start_s\tend_s\tkind\ttext\n0\t1\tspeech\tあ\n20\t21\tvocalization\tうわあ\n"


@pytest.mark.parametrize(
    ("args", "vad", "cause"),
    [
        # Fixed windows cover the second cue, the one speech span of the VAD does not.
        (["--no-vad"], (False, 0.5, 30), "text_unmatched"),
        (["--vad-threshold", "0.3", "--vad-pad-ms", "100"], (True, 0.3, 100), "no_vad_span"),
    ],
)
def test_asr_only_scores_the_transcript_without_calling_ollama(tmp_path, monkeypatch, capsys, args, vad, cause):
    clips, media = tmp_path / "clips", tmp_path / "media"
    write_clip(clips, media, "a", ja=TWO_CUES)
    (clips / "a" / "vocalizations.tsv").write_text(ANNOTATED, encoding="utf-8")
    write_clip(clips, media, "b", de=None)  # no German reference is needed
    audio = write_wav(tmp_path / "audio.wav", 30)
    ollama_calls = []

    def ollama(*args, **kwargs):
        ollama_calls.append(args)
        raise OSError("Ollama must not be asked")

    monkeypatch.setattr("urllib.request.urlopen", ollama)
    monkeypatch.setattr(pipeline_module, "check_ollama", ollama)
    monkeypatch.setattr(pipeline_module, "free_ollama_vram", ollama)
    monkeypatch.setattr(translate.Translate, "run", ollama)
    monkeypatch.setattr(bench, "CLIPS_DIR", clips)
    monkeypatch.setattr(bench, "vram_meter", fake_meter({}))
    monkeypatch.setattr(bench, "check_ffmpeg", lambda: "ffmpeg")
    monkeypatch.setattr(bench, "check_asr_model", lambda config: None)
    monkeypatch.setattr(bench.ExtractAudio, "run", lambda self, context: replace(context, audio_path=audio))
    monkeypatch.setattr(asr, "_read_audio", lambda path: range(30 * asr.SAMPLE_RATE))
    monkeypatch.setattr(asr, "_speech_spans", lambda audio, config: [(0.0, 5.0)])
    monkeypatch.setattr(asr, "select_device", lambda requested: "cpu")
    monkeypatch.setattr(asr, "_load_asr", lambda config, device: object())
    monkeypatch.setattr(asr, "_transcribe", lambda *args: [Segment(0.0, 1.0, "あ")])
    monkeypatch.setattr(asr, "release_gpu_memory", lambda: None)

    code = bench.main(["--asr-only", *args, "--media", str(media), "--output", str(tmp_path / "out.json")])
    block = the_block(capsys.readouterr().out)

    assert code == 0
    assert ollama_calls == []
    report = json.loads((tmp_path / "out.json").read_text(encoding="utf-8"))
    settings = report["settings"]
    assert (settings["asr_only"], settings["device"]) == (True, "cuda")
    assert (settings["vad"], settings["vad_threshold"], settings["vad_pad_ms"]) == vad
    a = report["clips"]["a"]
    assert set(report["clips"]) == {"a", "b"} and set(a["steps"]) == {"extract_audio", "transcribe"}
    assert (a["cer"], a["chrf"], report["total"]["chrf"]) == (0.5, None, None)
    assert a["unmatched_cues"] == {"no_vad_span": 0, "empty_span": 0, "text_unmatched": 0, cause: 1}
    assert a["vocalization"]["asr"]["vocalization_recall"] == 1.0
    assert a["vocalization"]["asr"]["speech_false_drop_rate"] == 0.0
    assert a["asr_load_seconds"] is not None and a["asr_decode_seconds"] is not None
    assert [path.name for path in sorted((tmp_path / "out-best").iterdir())] == ["a.ja.srt", "b.ja.srt"]
    assert "あ" in (tmp_path / "out-best" / "a.ja.srt").read_text(encoding="utf-8")

    lines = [line.split() for line in block.splitlines()]
    metrics = lines[next(i for i, line in enumerate(lines) if line[:3] == ["clip", "CER", "chrF"]) + 1]
    assert (metrics[0], metrics[2], metrics[-4:]) == ("a", "n/a", ["n/a"] * 4)
    assert next(line for line in lines if line[:1] == ["best"])[2] == "n/a"  # translation model
    assert timing_rows(block)[1] == ["a", *["n/a"] * 7]
    speed = lines[next(i for i, line in enumerate(lines) if "rt_translate" in line and line[0] == "clip") + 1]
    assert speed[-2] == "n/a"


@pytest.mark.parametrize("other", ["--translate-only", "--vad-only"])
def test_asr_only_excludes_the_other_partial_modes(other, capsys):
    with pytest.raises(SystemExit):
        bench.main(["--asr-only", other])
    assert "not allowed with argument" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("gpu", "translate_only", "device"), [(None, False, "cpu"), ("RX 9070", False, "cuda"), (None, True, None)]
)
def test_settings_record_the_device_speech_recognition_runs_on(gpu, translate_only, device):
    now = datetime(2026, 12, 1, tzinfo=timezone.utc)
    report = bench.build_report(
        Config(input_video=Path()), 8.0, [], {}, {}, {"gpu": gpu}, now, translate_only=translate_only
    )
    assert report["settings"]["asr_device"] == device


def measure_translation(name, stats, seconds):
    def build(config):
        pipeline = fake_pipeline(config)
        pipeline.steps[2] = FakeStep("translate", translated_segments=DE, translate_stats=stats)
        return pipeline

    clip = ClipInput(name, Path("clip.mkv"), JA, DE)
    return bench.benchmark_clip(
        clip, Config(input_video=clip.video), LIMIT, build_pipeline=build, meter=fake_meter({}),
        clock=fake_clock(0, 0, 0, 0, 0, seconds),
    )


def timing_rows(block):
    lines = block.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("Ollama timings of translation"))
    return [line.split() for line in lines[start + 1 : lines.index("", start)]]


TIMING_HEADER = ["clip", "translate_s", "load_s", "prompt_tok", "prompt_s", "output_tok", "output_s", "output_tok/s"]


def test_translation_timings_are_in_the_block_and_the_json_per_clip_and_total():
    a = measure_translation("a", TranslateStats(1, 0, 0, 1, 2.0, 100, 0.5, 90, 3.0), 6)
    b = measure_translation("b", TranslateStats(1, 0, 0, 1, 0.5, 300, 1.5, 110, 2.0), 4)
    report, block = render([a, b])
    report = json.loads(json.dumps(report))
    assert report["clips"]["a"]["translate_timing"] == {
        "load_seconds": 2.0, "prompt_tokens": 100, "prompt_seconds": 0.5,
        "output_tokens": 90, "output_seconds": 3.0, "output_tokens_per_second": 30.0,
    }
    assert report["total"]["translate_timing"] == {
        "load_seconds": 2.5, "prompt_tokens": 400, "prompt_seconds": 2.0,
        "output_tokens": 200, "output_seconds": 5.0, "output_tokens_per_second": 40.0,
    }
    assert timing_rows(block) == [
        TIMING_HEADER,
        ["a", "6.0", "2.0", "100", "0.5", "90", "3.0", "30.0"],
        ["b", "4.0", "0.5", "300", "1.5", "110", "2.0", "55.0"],
        ["TOTAL", "10.0", "2.5", "400", "2.0", "200", "5.0", "40.0"],
    ]


def test_unknown_translation_timings_stay_unknown_in_the_clip_and_the_total():
    # a: no output duration; b: a zero output duration and nothing about load or prompt
    a = measure_translation("a", TranslateStats(1, 0, 0, 1, 1.0, 100, 0.5, 90, None), 6)
    b = measure_translation("b", TranslateStats(1, 0, 0, 1, output_tokens=10, output_seconds=0.0), 4)
    report, block = render([a, b])
    assert [report["clips"][name]["translate_timing"]["output_tokens_per_second"] for name in ("a", "b")] == [None, None]
    assert report["total"]["translate_timing"] == {
        "load_seconds": None, "prompt_tokens": None, "prompt_seconds": None,
        "output_tokens": 100, "output_seconds": None, "output_tokens_per_second": None,
    }
    assert timing_rows(block)[1:] == [
        ["a", "6.0", "1.0", "100", "0.5", "90", "unknown", "unknown"],
        ["b", "4.0", "unknown", "unknown", "unknown", "10", "0.0", "unknown"],
        ["TOTAL", "10.0", "unknown", "unknown", "unknown", "100", "unknown", "unknown"],
    ]


def test_vad_options_reach_the_config_and_the_block(tmp_path, monkeypatch, capsys):
    args = ["--vad-threshold", "0.3", "--vad-pad-ms", "100", "--vad-min-speech-ms", "80"]
    code, out = run_bench(tmp_path, monkeypatch, capsys, args)
    block = the_block(out)
    assert code == 0
    assert "VAD: threshold 0.3, pad 100 ms" in block
    assert "min speech 80 ms" in block
    settings = compact_json(block)["settings"]
    assert (settings["vad_threshold"], settings["vad_pad_ms"], settings["vad_min_speech_ms"]) == (0.3, 100, 80)


def test_vad_defaults_are_unchanged_and_shown_in_the_block(tmp_path, monkeypatch, capsys):
    _, out = run_bench(tmp_path, monkeypatch, capsys, [])
    block = the_block(out)
    assert "VAD: threshold 0.5, pad 30 ms (vad true)" in block
    assert compact_json(block)["settings"]["vad"] is True


def test_no_vad_reaches_transcribe_and_is_recorded(tmp_path, monkeypatch, capsys):
    decoded = []

    def detector(audio, config):
        raise AssertionError("the VAD must not run")

    monkeypatch.setattr(asr, "_read_audio", lambda path: [0.0] * (asr.SAMPLE_RATE * 40))
    monkeypatch.setattr(asr, "_speech_spans", detector)
    monkeypatch.setattr(asr, "select_device", lambda requested: "cpu")
    monkeypatch.setattr(asr, "_load_asr", lambda config, device: object())
    monkeypatch.setattr(asr, "_transcribe", lambda model, audio, spans, config: decoded.append(spans) or [])
    monkeypatch.setattr(asr, "release_gpu_memory", lambda: None)

    def build(config):
        pipeline = fake_pipeline(config)
        pipeline.steps[0] = FakeStep("extract_audio", audio_path=Path("a.wav"))
        pipeline.steps[1] = asr.Transcribe()
        return pipeline

    code, out = run_bench(tmp_path, monkeypatch, capsys, ["--no-vad"], build=build)
    block = the_block(out)
    assert code == 0
    assert decoded == [[(0.0, 30.0), (30.0, 40.0)]] * 2  # clips a and b
    assert "VAD: off (vad false), fixed windows of up to 30 s" in block
    assert compact_json(block)["settings"]["vad"] is False


def test_asr_only_decodes_merged_spans_and_records_the_gap(tmp_path, monkeypatch, capsys):
    decoded = []
    monkeypatch.setattr(asr, "_read_audio", lambda path: [0.0] * (asr.SAMPLE_RATE * 40))
    monkeypatch.setattr(asr, "_speech_spans", lambda audio, config: [(0.0, 2.0), (3.0, 5.0)])
    monkeypatch.setattr(asr, "select_device", lambda requested: "cpu")
    monkeypatch.setattr(asr, "_load_asr", lambda config, device: object())
    monkeypatch.setattr(asr, "_transcribe", lambda model, audio, spans, config: decoded.append(spans) or [])
    monkeypatch.setattr(asr, "release_gpu_memory", lambda: None)
    monkeypatch.setattr(bench, "check_ffmpeg", lambda: "ffmpeg")
    monkeypatch.setattr(bench, "check_asr_model", lambda config: None)
    monkeypatch.setattr(bench.ExtractAudio, "run", lambda self, context: replace(context, audio_path=Path("a.wav")))

    code, out = run_bench(tmp_path, monkeypatch, capsys, ["--asr-only", "--vad-merge-gap-s", "1.5"])
    block = the_block(out)

    assert code == 0
    assert decoded == [[(0.0, 5.0)]] * 2  # clips a and b
    assert "VAD: threshold 0.5, pad 30 ms (vad true), merge gap 1.5 s" in block
    assert compact_json(block)["settings"]["vad_merge_gap_s"] == 1.5


def vocal_pipeline(config):
    pipeline = fake_pipeline(config)
    pipeline.steps[1] = FakeStep(
        "transcribe", segments=[Segment(0.5, 2.0, "こんにちは"), Segment(2.0, 2.5, "あっ", kind="vocalization")]
    )
    pipeline.steps[2] = FakeStep("translate", translated_segments=[Segment(0.5, 2.0, "Hallo")])
    return pipeline


def test_hypothesis_srt_files_keep_timing_text_and_vocalizations(tmp_path):
    clip = ClipInput("a", Path("a.mkv"), JA, DE)
    bench.benchmark_clip(clip, Config(input_video=clip.video), LIMIT, build_pipeline=vocal_pipeline, meter=fake_meter({}), srt_dir=tmp_path / "out-best")
    ja = "1\n00:00:00,500 --> 00:00:02,000\nこんにちは\n\n2\n00:00:02,000 --> 00:00:02,500\nあっ\n"
    de = "1\n00:00:00,500 --> 00:00:02,000\nHallo\n\n2\n00:00:02,000 --> 00:00:02,500\nあっ\n"
    assert (tmp_path / "out-best" / "a.ja.srt").read_text(encoding="utf-8") == ja
    assert (tmp_path / "out-best" / "a.de.srt").read_text(encoding="utf-8") == de


def test_a_failing_step_still_leaves_the_files_that_exist(tmp_path):
    def build(config):
        pipeline = vocal_pipeline(config)
        pipeline.steps[2] = Boom("translate")
        return pipeline

    clip = ClipInput("a", Path("a.mkv"), JA, DE)
    with pytest.raises(RuntimeError):
        bench.benchmark_clip(clip, Config(input_video=clip.video), LIMIT, build_pipeline=build, meter=fake_meter({}), srt_dir=tmp_path / "x")
    assert (tmp_path / "x" / "a.ja.srt").is_file()
    assert not (tmp_path / "x" / "a.de.srt").exists()


def test_run_writes_a_folder_per_preset_next_to_the_json_and_names_it_in_the_block(tmp_path, monkeypatch, capsys):
    _, out = run_bench(tmp_path, monkeypatch, capsys, ["--preset", "fast", "best"])
    block = the_block(out)
    for preset in ("fast", "best"):
        assert f"Subtitles: {tmp_path / f'out-{preset}'}/" in block
        assert {p.name for p in (tmp_path / f"out-{preset}").iterdir()} == {"a.ja.srt", "a.de.srt", "b.ja.srt", "b.de.srt"}


def test_translation_context_option_reaches_the_report(tmp_path, monkeypatch, capsys):
    code, out = run_bench(tmp_path, monkeypatch, capsys, ["--translation-context", "2"])
    assert code == 0
    assert compact_json(the_block(out))["settings"]["translation_context"] == 2


def test_translation_context_mode_option_reaches_the_report(tmp_path, monkeypatch, capsys):
    code, out = run_bench(tmp_path, monkeypatch, capsys, ["--translation-context-mode", "source"])
    assert code == 0
    assert compact_json(the_block(out))["settings"]["translation_context_mode"] == "source"


@pytest.mark.parametrize(("used", "fallback"), [((2, 8), True), ((8, 8), False)])
def test_an_asr_batch_size_fallback_is_shown_in_the_block_and_the_json(used, fallback):
    config = Config(input_video=Path("clip.mkv"), preset="fast")  # batch size 8
    results = []
    for name, size in zip(("a", "b"), used):

        def build(config, size=size):
            pipeline = fake_pipeline(config)
            pipeline.steps[1] = FakeStep("transcribe", asr_stats=AsrStats(batch_size_used=size))
            return pipeline

        clip = ClipInput(name, Path("clip.mkv"), JA, DE)
        results.append(bench.benchmark_clip(clip, config, LIMIT, build_pipeline=build, meter=fake_meter({})))
    report = bench.build_report(config, 8.0, results, {}, {}, {}, datetime(2026, 12, 1, tzinfo=timezone.utc))
    block = bench.render_report(SYSTEM, [report])
    assert [report["clips"][name]["asr_batch_size_used"] for name in ("a", "b")] == list(used)
    assert report["total"]["asr_batch_size_used"] == min(used)
    assert ("8 (fallback 2)" in block) is fallback
    assert ("a 8 -> 2" in block) is fallback
    assert "b 8 ->" not in block
