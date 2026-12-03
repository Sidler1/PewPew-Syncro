import io
from dataclasses import replace
from pathlib import Path

import pytest

from pewpew_syncro import cli, skip
from pewpew_syncro.config import Config
from pewpew_syncro.pipeline import Pipeline
from pewpew_syncro.skip import SkipRange
from pewpew_syncro.steps import asr, translate
from pewpew_syncro.steps.base import PipelineContext, Segment
from pewpew_syncro.web.jobs import JobQueue
from test_translate import FakeOllama, numbered_translation

OPENING = SkipRange(10, 40, "opening", "manual")


@pytest.mark.parametrize(
    ("text", "seconds"),
    [("90", 90), ("90.5", 90.5), ("1:30", 90), ("0:05", 5), ("1:02:03", 3723)],
)
def test_parse_time(text, seconds):
    assert skip.parse_time(text) == seconds


@pytest.mark.parametrize("text", ["", "abc", "1:", "1:2:3:4", "-5"])
def test_parse_time_rejects_bad_input(text):
    with pytest.raises(ValueError, match="Invalid time"):
        skip.parse_time(text)


def test_parse_range():
    assert skip.parse_range("0-90") == (0, 90)
    assert skip.parse_range("0:05-1:35") == (5, 95)
    for bad in ("90", "50-10", "5-5"):
        with pytest.raises(ValueError, match="Invalid range"):
            skip.parse_range(bad)


def test_resolve_prefers_manual_over_chapter_over_auto_per_kind():
    found = [
        SkipRange(0, 80, "opening", "auto"),
        SkipRange(0, 90, "opening", "chapter"),
        SkipRange(5, 85, "opening", "manual"),
        SkipRange(1300, 1400, "ending", "auto"),
        SkipRange(1310, 1410, "ending", "chapter"),
    ]
    assert skip.resolve(found) == [found[2], found[4]]
    assert skip.resolve(found[:2]) == [found[1]]
    assert skip.resolve([found[3]]) == [found[3]]


def test_clip_spans_cuts_at_the_range_and_keeps_absolute_times():
    spans = [(0.0, 5.0), (8.0, 20.0), (15.0, 30.0), (35.0, 50.0), (60.0, 70.0)]
    assert skip.clip_spans(spans, [OPENING]) == [(0.0, 5.0), (8.0, 10), (40, 50.0), (60.0, 70.0)]


def test_clip_spans_keeps_both_sides_of_a_range_inside_one_span():
    assert skip.clip_spans([(0.0, 30.0)], [SkipRange(10, 20, "opening", "auto")]) == [(0.0, 10), (20, 30.0)]


def test_clip_spans_drops_tiny_pieces_of_a_cut_but_keeps_short_uncut_spans():
    assert skip.clip_spans([(9.9, 40.0), (50.0, 50.1)], [OPENING]) == [(50.0, 50.1)]


def test_drop_segments_inside_a_range_only():
    segments = [Segment(5, 8, "before"), Segment(12, 15, "inside"), Segment(38, 50, "mostly after"), Segment(41, 44, "after")]
    assert [s.text for s in skip.drop_segments(segments, [OPENING])] == ["before", "mostly after", "after"]


def test_transcribe_gets_no_audio_inside_a_range_and_keeps_absolute_times(monkeypatch):
    seen = []

    def transcribe(model, audio, spans, config):
        seen.extend(spans)
        # The recognizer reports times relative to each span, as Whisper does.
        return asr.collect_segments(spans, [[{"text": "t", "timestamp": (0.5, 1.5)}] for _ in spans])

    monkeypatch.setattr(asr, "_read_audio", lambda path: "audio")
    monkeypatch.setattr(asr, "_speech_spans", lambda audio, config: [(8.0, 20.0), (35.0, 50.0)])
    monkeypatch.setattr(asr, "select_device", lambda requested: "cpu")
    monkeypatch.setattr(asr, "_load_asr", lambda config, device: object())
    monkeypatch.setattr(asr, "_transcribe", transcribe)
    monkeypatch.setattr(asr, "release_gpu_memory", lambda: None)
    context = PipelineContext(Config(input_video=Path("a.mp4")), audio_path=Path("a.wav"), skip_ranges=[OPENING])
    result = asr.Transcribe().run(context)
    assert seen == [(8.0, 10), (40, 50.0)]
    assert result.segments == [Segment(8.5, 9.5, "t"), Segment(40.5, 41.5, "t")]


def test_translate_gets_no_segments_inside_a_range_and_keeps_timing(monkeypatch):
    fake = FakeOllama(monkeypatch, numbered_translation)
    config = Config(input_video=Path("a.mp4"), ollama_host="http://x:1", translation_model="translategemma:12b")
    segments = [Segment(5, 8, "before"), Segment(12, 15, "opening song"), Segment(50, 53, "after")]
    result = translate.Translate().run(PipelineContext(config, segments=segments, skip_ranges=[OPENING]))
    prompts = [payload["messages"][0]["content"] for url, payload in fake.calls if url.endswith("/api/chat")]
    assert "opening song" not in prompts[0]
    assert [(s.start, s.end) for s in result.translated_segments] == [(5, 8), (50, 53)]
    assert result.segments == [segments[0], segments[2]]


class Detector:
    def __init__(self, *ranges):
        self.ranges = list(ranges)

    def __call__(self, context):
        return self.ranges


class Probe:
    name = "probe"

    def run(self, context):
        return context


def run_pipeline(detectors, **config):
    context = PipelineContext(Config(input_video=Path("a.mp4"), **config))
    return Pipeline([Probe()], detectors=detectors).run(context).skip_ranges


def test_manual_ranges_replace_detected_ones_of_the_same_kind():
    chapter = SkipRange(0, 90, "opening", "chapter")
    ending = SkipRange(1300, 1400, "ending", "auto")
    ranges = run_pipeline([Detector(chapter, ending)], skip_opening=(5, 85))
    assert ranges == [SkipRange(5, 85, "opening", "manual"), ending]


def test_detected_ranges_are_used_without_a_manual_one():
    auto, chapter = SkipRange(0, 80, "opening", "auto"), SkipRange(0, 90, "opening", "chapter")
    assert run_pipeline([Detector(auto), Detector(chapter)]) == [chapter]
    assert run_pipeline([]) == []


def test_cli_parses_the_manual_ranges_into_the_config():
    args = cli.build_parser().parse_args(["a.mp4", "--opening", "0:05-1:35", "--ending", "1300-1400"])
    config = cli.config_from_args(args)
    assert (config.skip_opening, config.skip_ending) == ((5, 95), (1300, 1400))


def test_cli_rejects_a_bad_range(capsys):
    with pytest.raises(SystemExit) as exit_info:
        cli.build_parser().parse_args(["a.mp4", "--opening", "50-10"])
    assert exit_info.value.code == 2
    assert "start must be before the end" in capsys.readouterr().err


def test_cli_prints_the_skipped_ranges(monkeypatch, tmp_path, capsys):
    video = tmp_path / "clip.mp4"
    video.touch()
    monkeypatch.setattr(cli, "default_pipeline", lambda config: Pipeline([Probe()]))
    assert cli.main([str(video), "--opening", "0-90"]) == 0
    assert "Skipped opening: 0-90 s (manual)" in capsys.readouterr().out


def test_job_data_has_the_ranges_with_their_source(tmp_path):
    class Finish:
        name = "finish"

        def run(self, context):
            return replace(context, srt_path=Path("a.srt"), output_video=Path("a.mkv"))

    jobs = JobQueue(tmp_path, lambda config: Pipeline([Finish()]), Config(input_video=Path(), skip_ending=(1300, 1400)))
    try:
        job = jobs.wait(jobs.submit("a.mp4", "ja", "de", io.BytesIO(b"x")).id, timeout=10)
    finally:
        jobs.close()
    assert job.to_dict()["skip_ranges"] == [{"start": 1300, "end": 1400, "kind": "ending", "source": "manual"}]
