"""The opt-in extra speech pass (`vad_extra`): span selection, the shared rescue path and drop rule, option-off identity,
dedup with the rescue pass, stats and report. FireRedVAD, Silero and the decoders are faked; no audio model runs."""

import sys
import tomllib
from pathlib import Path

import numpy as np
import pytest
from test_asr import fake_torch
from test_bench_report import compact_json
from test_vad_rescue import (
    FIRST,
    FIRST_PASS,
    GOOD,
    SECONDS,
    FakeWhisper,
    bench_with_rescue,
    fake_scores,
    run_rescue,
)

from pewpew_syncro.cli import build_parser, config_from_args
from pewpew_syncro.config import Config
from pewpew_syncro.skip import SkipRange
from pewpew_syncro.steps import asr
from pewpew_syncro.steps.base import PipelineContext

FIRERED = [(10.0, 20.0), (25.0, 28.0)]  # FireRedVAD's speech: one known window, one new span


def with_firered(monkeypatch, spans):
    """Fake FireRedVAD's speech spans; returns the calls (the audio it was given)."""
    calls = []

    def firered_spans(audio):
        calls.append(audio)
        return spans

    monkeypatch.setattr(asr, "_firered_spans", firered_spans)
    return calls


def run_extra(monkeypatch, decoded, firered=FIRERED, **kwargs):
    with_firered(monkeypatch, firered)
    return run_rescue(monkeypatch, decoded, vad_extra="firered", **kwargs)


# --- span selection ----------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("found", "kept"),
    [
        ([(25.0, 28.0)], True),  # in a gap
        ([(12.0, 15.0)], False),  # inside a first-pass window
        ([(5.0, 10.1)], True),  # overlaps by exactly the margin
        ([(5.0, 10.2)], False),  # overlaps by more than the margin
        ([(19.9, 25.0)], True),
        ([(19.8, 25.0)], False),
        ([(30.0, 30.25)], True),  # exactly the minimum speech length (250 ms)
        ([(30.0, 30.24)], False),  # shorter than the minimum
    ],
)
def test_extra_spans_overlap_a_first_pass_window_only_by_the_margin_and_last_the_minimum(monkeypatch, found, kept):
    with_firered(monkeypatch, found)
    config = Config(input_video=Path("a.mp4"), vad_extra="firered")
    assert asr.extra_spans(config, [], [(10.0, 20.0)], []) == (1, found if kept else [])


def test_extra_spans_are_cut_at_the_skip_ranges_and_a_rescue_span_counts_as_a_window(monkeypatch):
    with_firered(monkeypatch, [(25.0, 28.0), (30.0, 33.0), (50.0, 53.0), (60.0, 62.0)])
    config = Config(input_video=Path("a.mp4"), vad_extra="firered")
    skipped = [SkipRange(26.0, 40.0, "opening", "manual")]
    # (25, 28) is cut to (25, 26), (30, 33) lies inside the range, (50, 53) is a rescue span already.
    found, spans = asr.extra_spans(config, [], [(10.0, 20.0), (50.0, 53.0)], skipped)
    assert (found, spans) == (3, [(25.0, 26.0), (60.0, 62.0)])


def test_extra_spans_without_the_option_import_and_run_nothing(monkeypatch):
    calls = with_firered(monkeypatch, FIRERED)
    monkeypatch.setitem(sys.modules, "fireredvad", None)  # an import of it would raise
    assert asr.extra_spans(Config(input_video=Path("a.mp4")), [], [], []) == (0, [])
    assert calls == []


# --- FireRedVAD adapter ------------------------------------------------------------------------------------------------


def test_firered_spans_are_the_speech_label_of_the_detector_on_int16_samples_cut_at_one_whisper_window(monkeypatch):
    from pewpew_syncro.benchmarks import cue_events

    seen = {}

    class Detector:
        def __init__(self, folder):
            seen["folder"] = folder

        def label(self, samples):
            seen["samples"] = samples
            return {"singing": [(1.0, 2.0)], "speech": [(70.0, 72.0), (3.0, 5.0), (10.0, 65.0)]}

    monkeypatch.setattr(cue_events, "FireRedEvents", Detector)
    monkeypatch.setattr(cue_events, "ensure_weights", lambda: Path("weights"))
    audio = np.array([0.0, 0.5, -0.5, 1.0, -1.0], dtype="float32")
    spans = asr._firered_spans(audio)
    assert seen["folder"] == Path("weights")
    assert seen["samples"].dtype == np.int16
    assert seen["samples"].tolist() == [0, 16384, -16384, 32767, -32768]
    # Sorted by start; a span longer than 30 s is cut into windows of at most 30 s.
    assert spans == [(3.0, 5.0), (10.0, 40.0), (40.0, 65.0), (70.0, 72.0)]


# --- the shared rescue path ----------------------------------------------------------------------------------------------


def test_option_off_runs_no_firered_and_the_output_is_that_of_the_first_pass(monkeypatch):
    calls = with_firered(monkeypatch, FIRERED)
    monkeypatch.setitem(sys.modules, "fireredvad", None)
    result, events = run_rescue(monkeypatch, {**FIRST_PASS, 25.0: [("extra", GOOD)]})
    assert calls == []
    assert events["decodes"] == [([10.0, 40.0], -1.0)]
    assert [(s.start, s.text) for s in result.segments] == [(10.0, "first"), (40.0, "second")]
    stats = result.asr_stats
    assert (stats.extra_found, stats.extra_spans, stats.extra_segments) == (0, 0, 0)


def test_option_on_decodes_the_new_span_after_the_first_pass_in_the_same_model_load_with_the_rescue_guard(monkeypatch):
    result, events = run_extra(monkeypatch, {**FIRST_PASS, 25.0: [("extra", GOOD)]})
    assert events["vad"] == [0.5]  # no second Silero pass
    assert events["loads"] == 1
    assert events["decodes"] == [([10.0, 40.0], -1.0), ([25.0], asr.RESCUE_GUARDS["logprob_threshold"])]
    assert [(s.start, s.text) for s in result.segments] == [(10.0, "first"), (25.0, "extra"), (40.0, "second")]


def test_option_on_leaves_the_first_pass_segments_and_stats_unchanged(monkeypatch):
    off, _ = run_rescue(monkeypatch, {**FIRST_PASS, 25.0: [("extra", GOOD)]})
    on, _ = run_extra(monkeypatch, {**FIRST_PASS, 25.0: [("extra", GOOD)]})
    assert [s for s in on.segments if s.text != "extra"] == off.segments
    first_pass = ("vad_spans", "empty_spans", "dropped_segments", "shortened_segments", "batch_size_used")
    assert {name: getattr(on.asr_stats, name) for name in first_pass} == {
        name: getattr(off.asr_stats, name) for name in first_pass
    }
    assert on.asr_stats.vad_spans == FIRST


def test_an_extra_segment_needs_the_rescue_limits_on_ctranslate2(monkeypatch):
    decoded = {
        **FIRST_PASS,
        25.0: [
            ("kept", GOOD),
            ("unsure", {"avg_logprob": -0.8, "no_speech_prob": 0.1}),  # passes the normal -1.0, not -0.7
            ("noisy", {"avg_logprob": -0.3, "no_speech_prob": 0.4}),  # passes the normal 0.6, not 0.3
            ("edge", {"avg_logprob": -0.7, "no_speech_prob": 0.3}),  # exactly at both limits
        ],
    }
    result, _ = run_extra(monkeypatch, decoded)
    assert [s.text for s in result.segments if 25.0 <= s.start < 40.0] == ["kept", "edge"]
    assert (result.asr_stats.extra_spans, result.asr_stats.extra_segments) == (1, 2)


def test_an_extra_segment_also_goes_through_the_hallucination_filter(monkeypatch):
    decoded = {**FIRST_PASS, 25.0: [("ご視聴ありがとうございました", GOOD), ("本物", GOOD)]}
    result, _ = run_extra(monkeypatch, decoded)
    assert [s.text for s in result.segments if 25.0 <= s.start < 40.0] == ["本物"]
    assert result.asr_stats.extra_segments == 1


def test_transformers_drops_an_extra_window_below_the_rescue_limits_and_counts_only_the_kept_ones(monkeypatch):
    fake_torch(monkeypatch, available=False)
    fake_scores(monkeypatch, {" kept": asr.WindowScore(-0.2, 0.0), " dropped": asr.WindowScore(-0.9, 0.0)})
    whisper = FakeWhisper({2 * SECONDS: " kept", 3 * SECONDS: " dropped", 10 * SECONDS: " first"})
    with_firered(monkeypatch, [(10.0, 20.0), (25.0, 27.0), (30.0, 33.0), (12.0, 15.0)])
    monkeypatch.setattr(asr, "_read_audio", lambda path: [0.0] * SECONDS * 60)
    monkeypatch.setattr(asr, "_speech_spans", lambda audio, config: [(10.0, 20.0)])
    monkeypatch.setattr(asr, "_load_asr", lambda config, device: whisper)
    monkeypatch.setattr(asr, "_seed_sampling", lambda ctranslate2: None)
    monkeypatch.setattr(asr, "select_device", lambda requested: "cpu")
    monkeypatch.setattr(asr, "release_gpu_memory", lambda: None)
    config = Config(input_video=Path("a.mp4"), vad_merge_gap_s=0, vad_extra="firered")
    result = asr.Transcribe().run(PipelineContext(config=config, audio_path=Path("a.wav")))
    assert [(s.start, s.text) for s in result.segments] == [(10.0, "first"), (25.0, "kept")]
    stats = result.asr_stats
    assert (stats.extra_found, stats.extra_spans, stats.extra_segments) == (4, 2, 1)


def test_transformers_option_off_scores_nothing(monkeypatch):
    fake_torch(monkeypatch, available=False)
    scored = fake_scores(monkeypatch, {})
    whisper = FakeWhisper({10 * SECONDS: " first"})
    calls = with_firered(monkeypatch, FIRERED)
    monkeypatch.setattr(asr, "_read_audio", lambda path: [0.0] * SECONDS * 60)
    monkeypatch.setattr(asr, "_speech_spans", lambda audio, config: [(10.0, 20.0)])
    monkeypatch.setattr(asr, "_load_asr", lambda config, device: whisper)
    monkeypatch.setattr(asr, "_seed_sampling", lambda ctranslate2: None)
    monkeypatch.setattr(asr, "select_device", lambda requested: "cpu")
    monkeypatch.setattr(asr, "release_gpu_memory", lambda: None)
    config = Config(input_video=Path("a.mp4"), vad_merge_gap_s=0)
    result = asr.Transcribe().run(PipelineContext(config=config, audio_path=Path("a.wav")))
    assert [s.text for s in result.segments] == ["first"]
    assert scored == [] and calls == []


def test_extra_spans_are_cut_at_the_skip_ranges_before_they_are_decoded(monkeypatch):
    firered = [(25.0, 28.0), (30.0, 33.0)]
    skipped = [SkipRange(26.0, 40.0, "opening", "manual")]
    result, events = run_extra(
        monkeypatch, {**FIRST_PASS, 25.0: [("extra", GOOD)]}, firered=firered, skip_ranges=skipped
    )
    assert events["decodes"][1][0] == [25.0]
    assert (result.asr_stats.extra_found, result.asr_stats.extra_spans) == (1, 1)


# --- with the rescue pass ------------------------------------------------------------------------------------------------


def test_with_the_rescue_pass_an_extra_span_that_a_rescue_span_covers_is_not_decoded_twice(monkeypatch):
    second = [(10.0, 20.0), (25.0, 28.0), (50.0, 53.0)]  # the rescue pass finds (25, 28) and (50, 53)
    firered = [(25.5, 27.5), (30.0, 33.0), (50.0, 53.0)]  # (25.5, 27.5) and (50, 53) lie in rescue spans
    decoded = {**FIRST_PASS, 25.0: [("rescued", GOOD)], 30.0: [("extra", GOOD)], 50.0: [("rescued 2", GOOD)]}
    result, events = run_extra(monkeypatch, decoded, firered=firered, second=second, vad_rescue_threshold=0.3)
    assert events["vad"] == [0.5, 0.3]
    assert [windows for windows, _ in events["decodes"]] == [[10.0, 40.0], [25.0, 50.0], [30.0]]
    assert [(s.start, s.text) for s in result.segments] == [
        (10.0, "first"), (25.0, "rescued"), (30.0, "extra"), (40.0, "second"), (50.0, "rescued 2"),
    ]
    stats = result.asr_stats
    assert (stats.rescued_spans, stats.rescued_segments) == (2, 2)
    assert (stats.extra_found, stats.extra_spans, stats.extra_segments) == (3, 1, 1)


# --- setting and CLI -------------------------------------------------------------------------------------------------


def test_the_setting_is_off_by_default_and_set_by_the_cli():
    parser = build_parser()
    assert Config(input_video=Path("a.mp4")).vad_extra is None
    assert config_from_args(parser.parse_args(["clip.mp4"])).vad_extra is None
    assert config_from_args(parser.parse_args(["clip.mp4", "--vad-extra", "firered"])).vad_extra == "firered"
    with pytest.raises(SystemExit):
        parser.parse_args(["clip.mp4", "--vad-extra", "other"])


def test_the_setting_must_name_a_known_detector_and_needs_the_vad():
    with pytest.raises(ValueError, match="Unknown vad_extra"):
        Config(input_video=Path("a.mp4"), vad_extra="other")
    with pytest.raises(ValueError, match="needs the VAD"):
        Config(input_video=Path("a.mp4"), vad=False, vad_extra="firered")


# --- bench report ----------------------------------------------------------------------------------------------------


def test_the_bench_option_reaches_the_step_and_the_report_shows_the_counters(tmp_path, monkeypatch, capsys):
    with_firered(monkeypatch, [(0.0, 2.0), (10.0, 12.0), (20.0, 22.0)])
    code, block, calls = bench_with_rescue(tmp_path, monkeypatch, capsys, ["--vad-extra", "firered"])
    assert code == 0
    assert calls == [(False, [(0.0, 2.0)]), (True, [(10.0, 12.0), (20.0, 22.0)])] * 2  # clips a and b
    report = compact_json(block)
    assert report["settings"]["vad_extra"] == "firered"
    assert report["clips"]["a"]["asr_extra"] == {"extra_found": 3, "extra_spans": 2, "extra_segments": 2}
    assert report["total"]["asr_extra"] == {"extra_found": 6, "extra_spans": 4, "extra_segments": 4}
    assert "asr_rescue" not in report["total"]
    assert "extra pass firered" in block
    assert "Extra speech pass: spans found, extra windows decoded and segments kept" in block


def test_a_bench_run_without_the_option_has_no_extra_section(tmp_path, monkeypatch, capsys):
    calls_firered = with_firered(monkeypatch, FIRERED)
    code, block, calls = bench_with_rescue(tmp_path, monkeypatch, capsys, [])
    assert code == 0
    assert calls == [(False, [(0.0, 2.0)])] * 2
    assert calls_firered == []
    report = compact_json(block)
    assert report["settings"]["vad_extra"] is None
    assert "asr_extra" not in report["clips"]["a"] and "asr_extra" not in report["total"]
    assert "Extra speech pass" not in block and "extra pass" not in block


def test_the_bench_rejects_the_option_with_vad_only(tmp_path, monkeypatch, capsys):
    from test_bench_report import run_bench

    with pytest.raises(SystemExit):
        run_bench(tmp_path, monkeypatch, capsys, ["--vad-only", "--vad-extra", "firered"])
    assert "--vad-extra" in capsys.readouterr().err


# --- installation ----------------------------------------------------------------------------------------------------


def test_the_gpu_extras_of_the_documented_install_list_fireredvad_with_the_pin_of_the_cue_events_extra():
    root = Path(__file__).resolve().parent.parent
    extras = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]["optional-dependencies"]
    pin = extras["cue-events"]
    assert pin == ["fireredvad==0.0.2"]
    for extra in ("rocm", "rocm-gfx110x", "cuda"):
        assert pin[0] in extras[extra]
