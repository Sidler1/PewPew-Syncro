import io
import json
import sys
import threading
from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from pewpew_syncro import glossary
from pewpew_syncro.benchmarks import bench
from pewpew_syncro.benchmarks.bench import GIB, ClipInput, Reading
from pewpew_syncro.config import Config
from pewpew_syncro.pipeline import Pipeline
from pewpew_syncro.steps.base import PipelineContext, Segment, TranslateStats

JA = [Segment(0.0, 2.0, "こんにちは"), Segment(3.0, 5.0, "さようなら")]
DE = [Segment(0.0, 2.0, "Hallo"), Segment(3.0, 5.0, "Tschüss")]
LIMIT = 8 * GIB
VIDEO = Path("clip.mkv")


class FakeStep:
    def __init__(self, name, **changes):
        self.name, self.changes, self.ran = name, changes, False

    def run(self, context):
        self.ran = True
        return replace(context, **self.changes)


class SeenSegments(FakeStep):
    """A step that records the segments it received."""

    def __init__(self, name, seen, **changes):
        super().__init__(name, **changes)
        self.seen = seen

    def run(self, context):
        self.seen.append(context.segments)
        return super().run(context)


def fake_pipeline(config):
    steps = [
        FakeStep("extract_audio"),
        FakeStep("transcribe", segments=[Segment(0.5, 2.0, "こんにちは"), Segment(3.0, 5.5, "さようなら")]),
        FakeStep("translate", translated_segments=DE, translate_stats=TranslateStats(3, 1, 2, 9)),
        FakeStep("write_srt"),
    ]
    return Pipeline(steps)


def fake_meter(peaks):
    @contextmanager
    def meter(step_name, config):
        yield Reading("fake", peaks.get(step_name))

    return meter


def fake_clock(*ticks):
    values = iter(ticks)
    return lambda: next(values)


def run_clip(peaks, clock):
    clip = ClipInput("clip-a", VIDEO, JA, DE)
    return bench.benchmark_clip(
        clip, Config(input_video=VIDEO), LIMIT,
        build_pipeline=fake_pipeline, meter=fake_meter(peaks), clock=clock,
    )


def test_benchmark_clip_measures_stage_one_steps_only():
    result = run_clip({"transcribe": 7 * GIB, "translate": 9 * GIB}, fake_clock(0, 1, 1, 4, 4, 10))
    assert [(s.name, s.seconds) for s in result.steps] == [
        ("extract_audio", 1), ("transcribe", 3), ("translate", 6),
    ]
    assert [s.over_limit for s in result.steps] == [False, False, True]
    assert result.steps[2].vram_bytes == 9 * GIB


def test_translate_only_runs_just_translate_on_the_reference_cues():
    steps = []

    def pipeline(config):
        built = fake_pipeline(config)
        built.steps[2] = SeenSegments("translate", steps, translated_segments=DE)
        return built

    clip = ClipInput("clip-a", VIDEO, JA, DE)
    result = bench.benchmark_clip(
        clip, Config(input_video=VIDEO), LIMIT,
        build_pipeline=pipeline, meter=fake_meter({}), clock=fake_clock(0, 1), translate_only=True,
    )
    assert [s.name for s in result.steps] == ["translate"]
    assert steps == [JA]
    assert bench.clip_section(result)["chrf"] == 100.0


def test_benchmark_clip_scores_against_references():
    result = run_clip({}, fake_clock(*range(6)))
    section = bench.clip_section(result)
    assert section["cer"] == 0.0
    assert section["chrf"] == 100.0
    assert section["timing"]["matched"] == 2
    assert section["timing"]["mean_start"] == 0.25
    assert section["timing"]["max_end"] == 0.5


def test_cer_leaves_vocalization_segments_out():
    segments = [Segment(0.0, 2.0, "こんにちわ"), Segment(3.0, 30.0, "あ、" * 100, kind="vocalization")]
    clip = ClipInput("clip-a", VIDEO, [Segment(0.0, 2.0, "こんにちは")], [])
    result = bench.benchmark_clip(
        clip, Config(input_video=VIDEO), LIMIT,
        build_pipeline=lambda config: Pipeline([FakeStep("transcribe", segments=segments)]),
        meter=fake_meter({}), clock=fake_clock(0, 1), asr_only=True,
    )
    assert bench.clip_section(result)["cer"] == 0.2  # one wrong character of five


def test_report_has_settings_backend_clips_and_total():
    first = run_clip({"transcribe": 7 * GIB, "translate": 9 * GIB}, fake_clock(0, 1, 1, 4, 4, 10))
    second = run_clip({"transcribe": 6 * GIB}, fake_clock(0, 2, 2, 3, 3, 4))
    report = bench.build_report(
        Config(input_video=VIDEO, preset="fast", asr_num_beams=3), 8.0, [first, second],
        {"clip-c": "not fetched"}, {}, {"torch": "2.15.0"},
        datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc),
    )
    report = json.loads(json.dumps(report))
    assert "label" not in report
    assert report["settings"]["preset"] == "fast"
    assert report["settings"]["asr_model"] == "openai/whisper-large-v3-turbo"
    assert report["timestamp"] == "2026-12-01T12:00:00+00:00"
    assert report["settings"]["asr_num_beams"] == 3
    assert report["settings"]["translation_model"] == "translategemma:4b"
    assert "input_video" not in report["settings"]
    assert report["backend"] == {"torch": "2.15.0"}
    assert set(report["clips"]) == {"clip-a"}
    assert report["skipped"] == {"clip-c": "not fetched"}
    total = report["total"]
    assert total["seconds"] == 10 + 4
    assert total["steps"]["transcribe"]["seconds"] == 3 + 1
    assert total["steps"]["transcribe"]["vram_gib"] == 7.0
    assert total["steps"]["translate"]["vram_source"] == "fake"
    assert total["steps"]["extract_audio"]["vram_bytes"] is None
    assert total["over_limit"] is True
    assert report["over_limit"] is True


def test_translate_counts_are_per_clip_and_summed_in_total():
    results = [run_clip({}, fake_clock(*range(6))) for _ in range(2)]
    report = json.loads(json.dumps(bench.build_report(
        Config(input_video=VIDEO), 8.0, results, {}, {}, {}, datetime(2026, 12, 1, tzinfo=timezone.utc),
    )))
    assert report["clips"]["clip-a"]["translate"] == {
        "batches": 3, "half_retries": 1, "line_fallbacks": 2, "requests": 9,
    }
    assert report["total"]["translate"] == {"batches": 6, "half_retries": 2, "line_fallbacks": 4, "requests": 18}
    header, *rows = bench.format_report(report).split("\n\n")[1].splitlines()
    assert header.split()[-4:] == ["batch", "half", "fb", "req"]
    assert all(row.split()[-4:] == ["3", "1", "2", "9"] for row in rows[:-1])
    assert rows[-1].split()[-4:] == ["6", "2", "4", "18"]


def test_report_records_whether_glossaries_were_used():
    def settings(**kwargs):
        report = bench.build_report(
            Config(input_video=VIDEO), 8.0, [], {}, {}, {}, datetime(2026, 12, 1, tzinfo=timezone.utc), **kwargs
        )
        return json.loads(json.dumps(report))["settings"]

    assert settings()["glossary"] is False
    assert settings(glossary=True)["glossary"] is True
    assert "glossary_path" not in settings()


def test_clip_glossary_goes_to_the_pipeline_config():
    seen = []

    def build(config):
        seen.append(config.glossary_path)
        return fake_pipeline(config)

    glossary = Path("glossary.txt")
    for path in (glossary, None):
        clip = ClipInput("clip-a", VIDEO, JA, DE, path)
        bench.benchmark_clip(clip, Config(input_video=VIDEO), LIMIT, build_pipeline=build, meter=fake_meter({}), clock=fake_clock(*range(6)))
    assert seen == [glossary, None]


def test_table_flags_steps_above_the_limit_and_shows_na():
    result = run_clip({"translate": 9 * GIB}, fake_clock(0, 1, 1, 4, 4, 10))
    report = bench.build_report(
        Config(input_video=VIDEO), 8.0, [result], {}, {}, {},
        datetime(2026, 12, 1, tzinfo=timezone.utc),
    )
    lines = bench.format_report(report).splitlines()
    assert lines[0] == "preset: best"
    translate = [line for line in lines if " translate " in line]
    assert len(translate) == 2  # the clip and TOTAL
    assert all(line.endswith("9.00  !! >8GB") for line in translate)
    extract = next(line for line in lines if " extract_audio " in line)
    assert "n/a" in extract and "!!" not in extract
    assert lines[-1].startswith("TOTAL")


def test_clip_below_limit_is_not_flagged():
    result = run_clip({"transcribe": 8 * GIB}, fake_clock(*range(6)))
    assert not any(step.over_limit for step in result.steps)
    assert "!!" not in bench.format_report(
        bench.build_report(Config(input_video=VIDEO), 8.0, [result], {}, {}, {},
                           datetime(2026, 12, 1, tzinfo=timezone.utc))
    )


def test_peak_rss_is_flushed_around_transcribe_and_lands_in_the_report(monkeypatch):
    peaks = iter([300 * 1024, 900 * 1024])  # ru_maxrss is in KiB
    monkeypatch.setattr(bench.resource, "getrusage", lambda who: SimpleNamespace(ru_maxrss=next(peaks)))
    written = io.BytesIO()  # holds only what was flushed
    monkeypatch.setattr(sys, "stderr", io.TextIOWrapper(written, encoding="utf-8"))
    flushed_during_transcribe = []

    class Transcribe(FakeStep):
        def run(self, context):
            flushed_during_transcribe.extend(written.getvalue().decode().splitlines())
            return super().run(context)

    result = bench.benchmark_clip(
        ClipInput("clip-a", VIDEO, JA, DE), Config(input_video=VIDEO), LIMIT,
        build_pipeline=lambda config: Pipeline([Transcribe("transcribe")]),
        meter=fake_meter({}), clock=fake_clock(0, 1), asr_only=True,
    )
    before = "clip-a: peak RSS before transcribe 300.0 MiB"
    assert flushed_during_transcribe == [before]
    assert written.getvalue().decode().splitlines() == [before, "clip-a: peak RSS after transcribe 900.0 MiB"]
    report = bench.build_report(
        Config(input_video=VIDEO), 8.0, [result], {}, {}, {}, datetime(2026, 12, 1, tzinfo=timezone.utc)
    )
    for section in (report["clips"]["clip-a"], report["total"]):
        assert section["steps"]["transcribe"]["peak_rss_mib"] == 900.0
    rows = [line.split() for line in bench.format_report(report).splitlines() if " transcribe  " in line]
    assert [row[-2:] for row in rows] == [["900", "n/a"]] * 2  # peak RSS next to VRAM, clip and TOTAL


def test_combine_timing_weights_means_by_matched_cues():
    one = {"mean_start": 1.0, "max_start": 2.0, "mean_end": 0.0, "max_end": 0.0, "matched": 1, "unmatched": 1}
    three = {"mean_start": 3.0, "max_start": 4.0, "mean_end": 1.0, "max_end": 3.0, "matched": 3, "unmatched": 0}
    none = {"mean_start": None, "max_start": None, "mean_end": None, "max_end": None, "matched": 0, "unmatched": 2}
    assert bench.combine_timing([one, three, none]) == {
        "mean_start": 2.5, "max_start": 4.0, "mean_end": 0.75, "max_end": 3.0, "matched": 4, "unmatched": 3,
    }


def test_ollama_vram_reads_the_configured_model():
    ps = {"models": [
        {"name": "other:7b", "size_vram": 1},
        {"name": "llama3:latest", "size_vram": 5 * GIB},
    ]}
    assert bench.ollama_vram(ps, "llama3") == 5 * GIB
    assert bench.ollama_vram(ps, "translategemma:12b") is None
    assert bench.ollama_vram({}, "llama3") is None


def test_ollama_peak_keeps_the_largest_value_polled(monkeypatch):
    sizes = iter([5 * GIB, 3 * GIB])
    polled = threading.Event()

    def fake_get_json(url):
        assert url == "http://ollama/api/ps"
        value = next(sizes, 3 * GIB)
        polled.set()
        return {"models": [{"name": "m:1", "size_vram": value}]}

    monkeypatch.setattr(bench, "_get_json", fake_get_json)
    with bench.ollama_peak("http://ollama", "m:1", interval=0.001) as reading:
        polled.wait()
    assert reading.bytes == 5 * GIB
    assert reading.source == bench.OLLAMA_SOURCE


def test_ollama_peak_is_none_when_the_model_is_never_seen(monkeypatch):
    seen = threading.Event()

    def fake_get_json(url):
        seen.set()
        return {"models": []}

    monkeypatch.setattr(bench, "_get_json", fake_get_json)
    with bench.ollama_peak("http://ollama", "m:1", interval=0.001) as reading:
        seen.wait()
    assert reading.bytes is None


def ollama_ps_polls(monkeypatch, entry):
    polled = threading.Event()

    def fake_get_json(url):
        polled.set()
        return {"models": [{"name": "m:1", **entry}]}

    monkeypatch.setattr(bench, "_get_json", fake_get_json)
    return polled


def test_ollama_peak_records_size_vram_and_cpu_share(monkeypatch):
    polled = ollama_ps_polls(monkeypatch, {"size": 8 * GIB, "size_vram": 6 * GIB})
    with bench.ollama_peak("http://ollama", "m:1", interval=0.001) as reading:
        polled.wait()
    assert reading.bytes == 6 * GIB
    assert reading.parts == {"size": 8 * GIB, "size_vram": 6 * GIB, "cpu": 2 * GIB}


def test_ollama_peak_without_offload_has_no_cpu_share(monkeypatch):
    polled = ollama_ps_polls(monkeypatch, {"size": 5 * GIB, "size_vram": 5 * GIB})
    with bench.ollama_peak("http://ollama", "m:1", interval=0.001) as reading:
        polled.wait()
    assert reading.bytes == 5 * GIB
    assert reading.parts["cpu"] == 0


def offload_meter(size_gib, vram_gib):
    @contextmanager
    def meter(step_name, config):
        if step_name != "translate":
            yield Reading("fake")
            return
        size, vram = size_gib * GIB, vram_gib * GIB
        yield Reading("ollama", vram, {"size": size, "size_vram": vram, "cpu": size - vram})

    return meter


def offload_report(size_gib, vram_gib):
    clip = ClipInput("clip-a", VIDEO, JA, DE)
    result = bench.benchmark_clip(
        clip, Config(input_video=VIDEO), LIMIT, build_pipeline=fake_pipeline,
        meter=offload_meter(size_gib, vram_gib), clock=fake_clock(*range(6)),
    )
    return bench.build_report(
        Config(input_video=VIDEO), 8.0, [result], {}, {}, {}, datetime(2026, 12, 1, tzinfo=timezone.utc)
    )


def test_offload_is_flagged_in_the_block_and_the_json_with_the_cpu_share():
    report = offload_report(10, 6)
    for section in (report["clips"]["clip-a"], report["total"]):
        step = section["steps"]["translate"]
        assert (step["offload"], step["cpu_bytes"], step["cpu_gib"]) == (True, 4 * GIB, 4.0)
        assert (step["ollama_size_bytes"], step["ollama_size_vram_bytes"]) == (10 * GIB, 6 * GIB)
        assert step["vram_gib"] == 6.0 and step["over_limit"] is False
        assert section["offload"] is True and section["over_limit"] is False
    assert report["offload"] is True
    translate = [line for line in bench.format_report(report).splitlines() if " translate " in line]
    assert len(translate) == 2 and all(line.endswith("!! offload 4.00GiB on CPU") for line in translate)


def test_without_offload_the_report_numbers_are_unchanged():
    report = offload_report(6, 6)
    step = report["total"]["steps"]["translate"]
    assert (step["vram_bytes"], step["vram_gib"], step["over_limit"]) == (6 * GIB, 6.0, False)
    assert (step["offload"], step["cpu_bytes"], step["cpu_gib"]) == (False, 0, 0.0)
    assert report["offload"] is False and report["total"]["offload"] is False
    assert "!!" not in bench.format_report(report)


def fake_torch(allocated, reserved, device_used, total=16 * GIB):
    cuda = SimpleNamespace(
        reset_peak_memory_stats=lambda: None,
        max_memory_allocated=lambda: allocated,
        max_memory_reserved=lambda: reserved,
        mem_get_info=lambda: (total - device_used, total),
    )
    return SimpleNamespace(cuda=cuda)


def measure_transcribe(monkeypatch, torch):
    monkeypatch.setattr(bench, "_cuda_torch", lambda: torch)
    results = []
    step = bench.MeasuredStep(FakeStep("transcribe"), results, lambda name, config: bench.torch_peak(0.001), LIMIT, fake_clock(0, 1))
    step.run(PipelineContext(Config(input_video=VIDEO)))
    return results[0]


@pytest.mark.parametrize(
    ("reserved", "device_used", "peak"),
    [(6 * GIB, 9 * GIB, 9 * GIB), (7 * GIB, 3 * GIB, 7 * GIB)],
)
def test_torch_peak_is_the_larger_of_reserved_and_device_used(monkeypatch, reserved, device_used, peak):
    result = measure_transcribe(monkeypatch, fake_torch(4 * GIB, reserved, device_used))
    assert result.vram_bytes == peak
    assert result.vram_parts == {"allocated": 4 * GIB, "reserved": reserved, "device_used": device_used}


def test_limit_check_uses_device_used_when_allocated_is_under_the_limit(monkeypatch):
    result = measure_transcribe(monkeypatch, fake_torch(4 * GIB, 5 * GIB, 9 * GIB))
    assert result.over_limit is True
    step = bench._step_dict(result)
    assert step["vram_allocated_bytes"] == 4 * GIB
    assert step["vram_gib"] == 9.0


def test_torch_peak_without_a_gpu_has_null_fields(monkeypatch):
    result = measure_transcribe(monkeypatch, None)
    assert result.over_limit is False
    step = bench._step_dict(result)
    assert [step[k] for k in ("vram_bytes", "vram_allocated_bytes", "vram_reserved_bytes", "vram_device_used_bytes")] == [None] * 4


def write_clip(clips, media, name, ja="1\n00:00:00,000 --> 00:00:01,000\nあ\n", de="1\n00:00:00,000 --> 00:00:01,000\nA\n", fetched=True):
    folder = clips / name
    folder.mkdir(parents=True)
    (folder / "metadata.json").write_text("{}")
    if ja is not None:
        (folder / "ja.srt").write_text(ja, encoding="utf-8")
    if de is not None:
        (folder / "de.srt").write_text(de, encoding="utf-8")
    if fetched:
        (media / name).mkdir(parents=True)
        (media / name / "clip.mkv").write_bytes(b"")


def test_find_clips_skips_unfetched_and_clips_without_references(tmp_path):
    clips, media = tmp_path / "clips", tmp_path / "media"
    write_clip(clips, media, "good")
    write_clip(clips, media, "not-fetched", fetched=False)
    write_clip(clips, media, "empty-ja", ja="")
    write_clip(clips, media, "no-de", de=None)
    found, skipped = bench.find_clips(clips, media)
    assert [clip.name for clip in found] == ["good"]
    assert found[0].ja == [Segment(0.0, 1.0, "あ")]
    assert set(skipped) == {"not-fetched", "empty-ja", "no-de"}
    assert "fetched" in skipped["not-fetched"]
    assert "ja.srt" in skipped["empty-ja"]
    assert "de.srt" in skipped["no-de"]


def test_find_clips_translate_only_needs_no_media(tmp_path):
    clips, media = tmp_path / "clips", tmp_path / "media"
    write_clip(clips, media, "not-fetched", fetched=False)
    assert bench.find_clips(clips, media)[0] == []
    found, skipped = bench.find_clips(clips, media, translate_only=True)
    assert [clip.name for clip in found] == ["not-fetched"]
    assert skipped == {}


def test_find_clips_honours_the_subset(tmp_path):
    clips, media = tmp_path / "clips", tmp_path / "media"
    write_clip(clips, media, "a")
    write_clip(clips, media, "b")
    found, skipped = bench.find_clips(clips, media, ["b"])
    assert [clip.name for clip in found] == ["b"]
    assert skipped == {}


def test_find_clips_attaches_glossary_only_when_asked(tmp_path):
    clips, media = tmp_path / "clips", tmp_path / "media"
    write_clip(clips, media, "with")
    (clips / "with" / "glossary.txt").write_text("あ = A\n", encoding="utf-8")
    write_clip(clips, media, "without")
    assert [c.glossary for c in bench.find_clips(clips, media)[0]] == [None, None]
    found, _ = bench.find_clips(clips, media, use_glossary=True)
    assert [c.glossary for c in found] == [clips / "with" / "glossary.txt", None]


def test_every_clip_has_a_parsing_glossary():
    # The Overlord clips (`ranges_file`) keep no committed files but metadata.json (copyrighted, see .gitignore): no glossary.txt.
    folders = [
        path.parent for path in bench.CLIPS_DIR.glob("*/metadata.json")
        if "ranges_file" not in json.loads(path.read_text(encoding="utf-8"))
    ]
    assert folders
    for folder in folders:
        assert glossary.load(folder / "glossary.txt"), folder.name
    assert glossary.load(bench.CLIPS_DIR / "mr-thank-you-1936" / "glossary.txt")["ありがとうさん"] == "Mr. Thank You"


def test_main_rejects_unknown_clip():
    with pytest.raises(SystemExit):
        bench.main(["--clips", "no-such-clip"])


@pytest.mark.parametrize("args, redecode", [([], False), (["--asr-redecode"], True)])
def test_bench_settings_record_asr_redecode(args, redecode):
    options = bench.model_options(bench.build_parser().parse_args(args))
    config = Config(input_video=VIDEO, **options)
    report = bench.build_report(config, 8.0, [], {}, {}, {}, datetime(2026, 12, 1, tzinfo=timezone.utc))
    assert report["settings"]["asr_redecode"] is redecode


@pytest.mark.parametrize("args, split", [([], False), (["--asr-split-at-gaps"], True)])
def test_bench_runs_and_records_asr_split_at_gaps(monkeypatch, args, split):
    runs = []
    monkeypatch.setattr(bench, "_run", lambda args, presets, *rest: runs.extend(presets) or 0)
    monkeypatch.setattr(bench, "collect_system_info", lambda *a, **k: {})
    monkeypatch.setattr(bench, "backend_info", lambda config: {})
    reports = []
    monkeypatch.setattr(bench, "_write_results", lambda found, *rest: reports.extend(found) or [])
    bench.main(args)
    assert [run.config.asr_split_at_gaps for run in runs] == [split]
    assert [report["settings"]["asr_split_at_gaps"] for report in reports] == [split]


def test_bench_parser_takes_the_preset_and_has_no_label():
    parser = bench.build_parser()
    args = parser.parse_args(["--preset", "fast", "--asr-beams", "3"])
    config = Config(input_video=Path(), **bench.model_options(args))
    assert (config.preset, config.asr_model, config.asr_num_beams) == ("fast", "openai/whisper-large-v3-turbo", 3)
    with pytest.raises(SystemExit):
        parser.parse_args(["--label", "x"])
