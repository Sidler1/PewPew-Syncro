"""The opt-in VAD rescue pass: span selection, stricter guards, flag-off identity, first pass unchanged, stats."""

import sys
import types
from dataclasses import replace
from pathlib import Path

import pytest
from test_asr import fake_faster_whisper, fake_torch, fake_torch_version
from test_bench_report import compact_json, run_bench, the_block

from pewpew_syncro.cli import build_parser, config_from_args
from pewpew_syncro.config import Config
from pewpew_syncro.skip import SkipRange
from pewpew_syncro.steps import asr
from pewpew_syncro.steps.base import PipelineContext, Segment

FIRST = [(10.0, 20.0), (40.0, 44.0)]  # spans of the normal pass (threshold 0.5)
SECOND = [(10.0, 20.0), (25.0, 28.0)]  # spans of the rescue pass (threshold 0.3): one known, one new
GOOD = {"avg_logprob": -0.5, "no_speech_prob": 0.1}


@pytest.mark.parametrize(
    ("second", "kept"),
    [
        ([(25.0, 28.0)], True),  # in a gap
        ([(12.0, 15.0)], False),  # inside a first-pass window
        ([(5.0, 10.1)], True),  # overlaps by exactly the margin
        ([(5.0, 10.2)], False),  # overlaps by more than the margin
        ([(19.9, 25.0)], True),  # same on the other side
        ([(19.8, 25.0)], False),
        ([(30.0, 30.25)], True),  # exactly the minimum speech length
        ([(30.0, 30.24)], False),  # shorter than the minimum
    ],
)
def test_rescue_spans_overlap_a_first_pass_window_only_by_the_margin_and_last_the_minimum(second, kept):
    assert asr.rescue_spans([(10.0, 20.0)], second, 250) == (second if kept else [])


def test_rescue_spans_keep_the_order_of_the_second_pass():
    second = [(1.0, 3.0), (10.0, 20.0), (30.0, 32.0), (50.0, 51.0)]
    assert asr.rescue_spans([(10.0, 20.0)], second, 250) == [(1.0, 3.0), (30.0, 32.0), (50.0, 51.0)]


def run_rescue(monkeypatch, decoded, first=FIRST, second=SECOND, skip_ranges=(), **settings):
    """Transcribe on ctranslate2 with a fake VAD and a fake batched decoder.

    `decoded` maps the start of a window to its segments: (text, scores). Returns the result and what happened:
    the VAD thresholds, the windows of each decode call and the number of model loads.
    """
    seen = fake_faster_whisper(monkeypatch, [])
    fake_torch_version(monkeypatch, hip=None)
    events = {"vad": [], "decodes": [], "loads": 0}

    class Batched:
        def __init__(self, model):
            self.model = model

        def transcribe(self, audio, clip_timestamps, log_prob_threshold, **kwargs):
            events["decodes"].append(([clip["start"] for clip in clip_timestamps], log_prob_threshold))
            segments = [
                types.SimpleNamespace(start=clip["start"], end=clip["start"] + 1.0, text=text, compression_ratio=1.0, **scores)
                for clip in clip_timestamps
                for text, scores in decoded.get(clip["start"], [])
            ]
            return iter(segments), None

    def load(config, device):
        events["loads"] += 1
        return seen

    def speech_spans(audio, config):
        events["vad"].append(config.vad_threshold)
        return first if config.vad_threshold == 0.5 else second

    sys.modules["faster_whisper"].BatchedInferencePipeline = Batched
    monkeypatch.setattr(asr, "_read_audio", lambda path: [0.0] * asr.SAMPLE_RATE * 60)
    monkeypatch.setattr(asr, "_speech_spans", speech_spans)
    monkeypatch.setattr(asr, "_load_ct2", load)
    monkeypatch.setattr(asr, "select_device", lambda requested: "cpu")
    monkeypatch.setattr(asr, "release_gpu_memory", lambda: None)
    config = Config(input_video=Path("a.mp4"), asr_backend="ctranslate2", asr_batch_size=4, vad_merge_gap_s=0, **settings)
    context = PipelineContext(config=config, audio_path=Path("a.wav"), skip_ranges=list(skip_ranges))
    return asr.Transcribe().run(context), events


FIRST_PASS = {10.0: [("first", GOOD)], 40.0: [("second", GOOD)]}


def test_flag_off_runs_the_vad_and_the_decoder_once_and_reports_no_rescue(monkeypatch):
    result, events = run_rescue(monkeypatch, {**FIRST_PASS, 25.0: [("rescued", GOOD)]})
    assert events["vad"] == [0.5]
    assert events["decodes"] == [([10.0, 40.0], -1.0)]
    assert [(s.start, s.text) for s in result.segments] == [(10.0, "first"), (40.0, "second")]
    assert (result.asr_stats.rescued_spans, result.asr_stats.rescued_segments) == (0, 0)


def test_flag_on_runs_a_second_vad_pass_and_decodes_the_new_span_in_the_same_model_load(monkeypatch):
    result, events = run_rescue(monkeypatch, {**FIRST_PASS, 25.0: [("rescued", GOOD)]}, vad_rescue_threshold=0.3)
    assert events["vad"] == [0.5, 0.3]
    assert events["loads"] == 1
    # The first decode is the normal one; the second has only the span the first pass lacks, with the tighter guard.
    assert events["decodes"] == [([10.0, 40.0], -1.0), ([25.0], asr.RESCUE_GUARDS["logprob_threshold"])]
    assert [(s.start, s.text) for s in result.segments] == [(10.0, "first"), (25.0, "rescued"), (40.0, "second")]


def test_flag_on_leaves_the_first_pass_segments_and_stats_unchanged(monkeypatch):
    off, _ = run_rescue(monkeypatch, {**FIRST_PASS, 25.0: [("rescued", GOOD)]})
    on, _ = run_rescue(monkeypatch, {**FIRST_PASS, 25.0: [("rescued", GOOD)]}, vad_rescue_threshold=0.3)
    assert [s for s in on.segments if s.text != "rescued"] == off.segments
    first_pass = ("vad_spans", "empty_spans", "dropped_segments", "shortened_segments", "batch_size_used")
    assert {name: getattr(on.asr_stats, name) for name in first_pass} == {
        name: getattr(off.asr_stats, name) for name in first_pass
    }
    assert on.asr_stats.vad_spans == FIRST


def test_a_rescued_segment_needs_the_tighter_log_probability_and_no_speech_limits(monkeypatch):
    decoded = {
        **FIRST_PASS,
        25.0: [
            ("kept", GOOD),
            ("unsure", {"avg_logprob": -0.8, "no_speech_prob": 0.1}),  # passes the normal -1.0, not -0.7
            ("noisy", {"avg_logprob": -0.3, "no_speech_prob": 0.4}),  # passes the normal 0.6, not 0.3
            ("edge", {"avg_logprob": -0.7, "no_speech_prob": 0.3}),  # exactly at both limits
        ],
    }
    second = [(25.0, 28.0)]
    result, _ = run_rescue(monkeypatch, decoded, second=second, vad_rescue_threshold=0.3)
    texts = [s.text for s in result.segments if s.start >= 25.0 and s.start < 40.0]
    # The fake gives all segments of a window the window's start, so "kept" and "edge" are told apart by text.
    assert texts == ["kept", "edge"]
    # The same scores pass in the first pass, where the normal guards apply.
    first_pass = {10.0: [("unsure", {"avg_logprob": -0.8, "no_speech_prob": 0.1}), ("noisy", {"avg_logprob": -0.3, "no_speech_prob": 0.4})]}
    normal, _ = run_rescue(monkeypatch, first_pass, first=[(10.0, 20.0)])
    assert [s.text for s in normal.segments] == ["unsure", "noisy"]


def test_a_rescued_segment_also_goes_through_the_hallucination_filter(monkeypatch):
    decoded = {**FIRST_PASS, 25.0: [("ご視聴ありがとうございました", GOOD), ("本物", GOOD)]}
    result, _ = run_rescue(monkeypatch, decoded, vad_rescue_threshold=0.3)
    assert [s.text for s in result.segments if 25.0 <= s.start < 40.0] == ["本物"]
    assert result.asr_stats.rescued_segments == 1


def test_stats_count_the_decoded_rescue_windows_and_the_kept_segments(monkeypatch):
    second = [(25.0, 28.0), (30.0, 33.0), (50.0, 53.0), (12.0, 15.0)]  # the last lies inside a first-pass window
    decoded = {**FIRST_PASS, 25.0: [("a", GOOD)], 30.0: [("b", {"avg_logprob": -0.9, "no_speech_prob": 0.0})]}
    result, events = run_rescue(monkeypatch, decoded, second=second, vad_rescue_threshold=0.3)
    assert events["decodes"][1][0] == [25.0, 30.0, 50.0]
    assert (result.asr_stats.rescued_spans, result.asr_stats.rescued_segments) == (3, 1)


def test_rescue_spans_are_cut_at_the_skip_ranges_before_they_are_decoded(monkeypatch):
    second = [(25.0, 28.0), (30.0, 33.0)]
    skipped = [SkipRange(26.0, 40.0, "opening", "manual")]
    result, events = run_rescue(
        monkeypatch, {**FIRST_PASS, 25.0: [("rescued", GOOD)]}, second=second, vad_rescue_threshold=0.3, skip_ranges=skipped
    )
    assert events["decodes"][1][0] == [25.0]  # (25, 28) is cut to (25, 26); (30, 33) lies inside the range
    assert result.asr_stats.rescued_spans == 1


def test_the_loop_path_applies_the_rescue_guard_to_the_segments_of_a_span(monkeypatch):
    seen = {}

    class Model:
        def transcribe(self, audio, **kwargs):
            seen.update(kwargs)
            return iter([
                types.SimpleNamespace(start=0.0, end=1.0, text="kept", words=None, **GOOD),
                types.SimpleNamespace(start=1.0, end=2.0, text="unsure", words=None, avg_logprob=-0.8, no_speech_prob=0.1),
            ]), None

    config = Config(input_video=Path("a.mp4"), asr_batch_size=1)
    audio = [0.0] * asr.SAMPLE_RATE * 10
    assert [s.text for s in asr._transcribe_ct2_loop(Model(), audio, [(2.0, 6.0)], config, rescue=True)] == ["kept"]
    assert (seen["log_prob_threshold"], seen["no_speech_threshold"]) == (-0.7, 0.3)
    assert [s.text for s in asr._transcribe_ct2_loop(Model(), audio, [(2.0, 6.0)], config)] == ["kept", "unsure"]
    assert (seen["log_prob_threshold"], seen["no_speech_threshold"]) == (-1.0, 0.6)


def test_transformers_decodes_rescued_windows_with_the_tighter_generate_guards(monkeypatch):
    fake_torch(monkeypatch, available=False)
    calls = []

    def whisper(inputs, batch_size, **kwargs):
        calls.append(kwargs["generate_kwargs"])
        return [{"chunks": []} for _ in inputs]

    config = Config(input_video=Path("a.mp4"))
    audio = [0.0] * asr.SAMPLE_RATE * 10
    asr._transcribe(whisper, audio, [(1.0, 3.0)], config)
    asr._transcribe(whisper, audio, [(1.0, 3.0)], config, rescue=True)
    normal, rescued = calls
    assert (normal["logprob_threshold"], normal["no_speech_threshold"]) == (-1.0, 0.6)
    assert (rescued["logprob_threshold"], rescued["no_speech_threshold"]) == (-0.7, 0.3)
    assert {k: v for k, v in rescued.items() if k not in asr.RESCUE_GUARDS} == {
        k: v for k, v in normal.items() if k not in asr.RESCUE_GUARDS
    }


def test_the_rescue_guards_are_tighter_than_the_normal_ones():
    assert asr.RESCUE_GUARDS["logprob_threshold"] > asr.HALLUCINATION_GUARDS["logprob_threshold"]
    assert asr.RESCUE_GUARDS["no_speech_threshold"] < asr.HALLUCINATION_GUARDS["no_speech_threshold"]
    assert asr.generate_kwargs(Config(input_video=Path("a.mp4")))["logprob_threshold"] == -1.0


# --- setting and CLI -------------------------------------------------------------------------------------------------


def test_the_setting_is_off_by_default_and_set_by_the_cli():
    parser = build_parser()
    assert Config(input_video=Path("a.mp4")).vad_rescue_threshold is None
    assert config_from_args(parser.parse_args(["clip.mp4"])).vad_rescue_threshold is None
    assert config_from_args(parser.parse_args(["clip.mp4", "--vad-rescue-threshold", "0.3"])).vad_rescue_threshold == 0.3


@pytest.mark.parametrize("value", [0, -0.1, 0.5, 0.7, 1])
def test_the_rescue_threshold_must_be_above_zero_and_below_the_vad_threshold(value):
    with pytest.raises(ValueError, match="vad_rescue_threshold"):
        Config(input_video=Path("a.mp4"), vad_rescue_threshold=value)


def test_the_rescue_threshold_is_relative_to_the_configured_vad_threshold():
    assert Config(input_video=Path("a.mp4"), vad_threshold=0.8, vad_rescue_threshold=0.6).vad_rescue_threshold == 0.6


def test_the_rescue_threshold_needs_the_vad():
    with pytest.raises(ValueError, match="needs the VAD"):
        Config(input_video=Path("a.mp4"), vad=False, vad_rescue_threshold=0.3)


# --- bench report ----------------------------------------------------------------------------------------------------


def bench_with_rescue(tmp_path, monkeypatch, capsys, args):
    from pewpew_syncro.benchmarks import bench

    rescue_calls = []

    def transcribe(model, audio, spans, config, rescue=False):
        rescue_calls.append((rescue, spans))
        return [Segment(start, start + 1.0, "x") for start, _ in spans]

    monkeypatch.setattr(asr, "_read_audio", lambda path: [0.0] * (asr.SAMPLE_RATE * 40))
    monkeypatch.setattr(asr, "_speech_spans", lambda audio, config: [(0.0, 2.0)] if config.vad_threshold == 0.5 else [(0.0, 2.0), (10.0, 12.0)])
    monkeypatch.setattr(asr, "select_device", lambda requested: "cpu")
    monkeypatch.setattr(asr, "_load_asr", lambda config, device: object())
    monkeypatch.setattr(asr, "_transcribe", transcribe)
    monkeypatch.setattr(asr, "release_gpu_memory", lambda: None)
    monkeypatch.setattr(bench, "check_ffmpeg", lambda: "ffmpeg")
    monkeypatch.setattr(bench, "check_asr_model", lambda config: None)
    monkeypatch.setattr(bench.ExtractAudio, "run", lambda self, context: replace(context, audio_path=Path("a.wav")))
    code, out = run_bench(tmp_path, monkeypatch, capsys, ["--asr-only", *args])
    return code, the_block(out), rescue_calls


def test_the_bench_option_reaches_the_step_and_the_report_shows_the_counters(tmp_path, monkeypatch, capsys):
    code, block, calls = bench_with_rescue(tmp_path, monkeypatch, capsys, ["--vad-rescue-threshold", "0.3"])
    assert code == 0
    assert calls == [(False, [(0.0, 2.0)]), (True, [(10.0, 12.0)])] * 2  # clips a and b
    report = compact_json(block)
    assert report["settings"]["vad_rescue_threshold"] == 0.3
    assert report["clips"]["a"]["asr_rescue"] == {"rescued_spans": 1, "rescued_segments": 1}
    assert report["total"]["asr_rescue"] == {"rescued_spans": 2, "rescued_segments": 2}
    assert "rescue threshold 0.3" in block
    assert "VAD rescue pass: extra windows decoded and segments kept" in block


def test_a_bench_run_without_the_option_has_no_rescue_section(tmp_path, monkeypatch, capsys):
    code, block, calls = bench_with_rescue(tmp_path, monkeypatch, capsys, [])
    assert code == 0
    assert calls == [(False, [(0.0, 2.0)])] * 2
    report = compact_json(block)
    assert report["settings"]["vad_rescue_threshold"] is None
    assert "asr_rescue" not in report["clips"]["a"] and "asr_rescue" not in report["total"]
    assert "rescue" not in block.replace('"vad_rescue_threshold":null', "")
