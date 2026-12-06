import json

import pytest
from test_bench import FakeStep, write_clip

from pewpew_syncro import tools
from pewpew_syncro.benchmarks import bench
from pewpew_syncro.pipeline import Pipeline
from pewpew_syncro.skip import SkipRange
from pewpew_syncro.steps import asr


@pytest.fixture(autouse=True)
def no_detectors(monkeypatch):
    """The pipeline of the sweep finds no skip ranges unless a test gives it a detector (no ffmpeg, no chapters)."""
    monkeypatch.setattr(bench, "default_pipeline", lambda config: Pipeline([]))


def detecting(*ranges):
    """A pipeline factory whose only detector (a fake, like the chapter detector) finds `ranges`."""
    return lambda config: Pipeline([], detectors=[lambda context: list(ranges)])


# Cues at 0-1 s and 4-5 s; annotated: speech at both, shouts at 8-9 s and 12-13 s.
JA = "1\n00:00:00,000 --> 00:00:01,000\nあ\n\n2\n00:00:04,000 --> 00:00:05,000\nい\n"
ANNOTATION = "start_s\tend_s\tkind\ttext\n0\t1\tspeech\tあ\n4\t5\tspeech\tい\n8\t9\tvocalization\tうわ\n12\t13\tvocalization\tぐあ\n"
# Synthetic VAD answers per threshold; 5-6 s only touches the second cue.
SPANS = {0.3: [(0.5, 2.0), (4.5, 6.0), (8.0, 9.0)], 0.7: [(0.5, 2.0), (5.0, 6.0)]}


def run_sweep(tmp_path, monkeypatch, capsys, args, spans=None):
    clips, media = tmp_path / "clips", tmp_path / "media"
    write_clip(clips, media, "annotated", ja=JA, de=None)
    (clips / "annotated" / "vocalizations.tsv").write_text(ANNOTATION, encoding="utf-8")
    write_clip(clips, media, "plain", ja=JA)

    def no_ollama(host):
        raise AssertionError("Ollama must not be asked")

    monkeypatch.setattr(bench, "CLIPS_DIR", clips)
    monkeypatch.setattr(bench, "ExtractAudio", lambda: FakeStep("extract_audio", audio_path=tmp_path / "a.wav"))
    monkeypatch.setattr(asr, "_read_audio", lambda path: "audio")
    monkeypatch.setattr(asr, "_speech_spans", spans or (lambda audio, config: SPANS[config.vad_threshold]))
    monkeypatch.setattr(tools, "ollama_version", no_ollama)
    code = bench.main(["--vad-only", *args, "--media", str(media), "--output", str(tmp_path / "vad.json")])
    return code, capsys.readouterr().out


def test_sweep_counts_cues_and_annotated_lines_without_a_span_per_setting(tmp_path, monkeypatch, capsys):
    code, out = run_sweep(tmp_path, monkeypatch, capsys, ["--vad-threshold", "0.3", "0.7", "--vad-pad-ms", "30", "100"])
    report = json.loads((tmp_path / "vad.json").read_text(encoding="utf-8"))
    assert code == 0
    rows = report["clips"]["annotated"]
    assert [(r["vad_threshold"], r["vad_pad_ms"]) for r in rows] == [(0.3, 30), (0.3, 100), (0.7, 30), (0.7, 100)]
    low, high = rows[0], rows[2]
    assert (low["cues"], low["cues_without_span"], low["spans"], low["span_seconds"]) == (2, 0, 3, 4.0)
    assert (high["cues"], high["cues_without_span"], high["spans"], high["span_seconds"]) == (2, 1, 2, 2.5)
    assert low["annotation"] == {
        "speech": 2, "speech_without_span": 0, "speech_false_drop_ratio": 0.0,
        "vocalizations": 2, "vocalizations_without_span": 1, "vocalization_drop_ratio": 0.5,
    }
    assert high["annotation"] == {
        "speech": 2, "speech_without_span": 1, "speech_false_drop_ratio": 0.5,
        "vocalizations": 2, "vocalizations_without_span": 2, "vocalization_drop_ratio": 1.0,
    }
    assert report["clips"]["plain"][2]["annotation"] is None
    total = report["total"][2]
    assert (total["cues"], total["cues_without_span"], total["spans"], total["span_seconds"]) == (4, 2, 4, 5.0)
    assert total["annotation"]["speech"] == 2
    assert out.startswith(bench.BLOCK_START) and out.strip().endswith(bench.BLOCK_END)
    assert "cues without span" in out and "false-drop" in out
    assert json.loads(out.strip().splitlines()[-2]) == report


def test_sweep_cuts_the_skip_ranges_out_of_the_spans(tmp_path, monkeypatch):
    monkeypatch.setattr(bench, "ExtractAudio", lambda: FakeStep("extract_audio", audio_path=tmp_path / "a.wav"))
    monkeypatch.setattr(asr, "_read_audio", lambda path: "audio")
    monkeypatch.setattr(asr, "_speech_spans", lambda audio, config: [(0.0, 2.0), (4.0, 6.0)])
    clip = bench.ClipInput("a", tmp_path / "a.mkv", [bench.Segment(0.0, 1.0, "あ")], [])
    (result,) = bench.sweep_clip(clip, [bench.Config(input_video=clip.video, skip_opening=(0, 3))])
    assert (result.spans, result.span_seconds, result.cues_without_span) == (1, 2.0, 1)


@pytest.fixture
def two_spans(tmp_path, monkeypatch):
    """A clip with a cue at 0-1 s whose VAD finds the spans 0-2 s and 4-6 s."""
    monkeypatch.setattr(bench, "ExtractAudio", lambda: FakeStep("extract_audio", audio_path=tmp_path / "a.wav"))
    monkeypatch.setattr(asr, "_read_audio", lambda path: "audio")
    monkeypatch.setattr(asr, "_speech_spans", lambda audio, config: [(0.0, 2.0), (4.0, 6.0)])
    return bench.ClipInput("a", tmp_path / "a.mkv", [bench.Segment(0.0, 1.0, "あ")], [])


def test_sweep_applies_the_ranges_of_the_pipeline_detectors_before_counting_the_spans(two_spans):
    opening, ending = SkipRange(0.0, 3.0, "opening", "chapter"), SkipRange(5.0, 6.0, "ending", "chapter")
    config = bench.Config(input_video=two_spans.video)
    (plain,) = bench.sweep_clip(two_spans, [config])
    (cut,) = bench.sweep_clip(two_spans, [config], detecting(opening, ending))
    assert (plain.spans, plain.span_seconds, plain.cues_without_span) == (2, 4.0, 0)
    assert (cut.spans, cut.span_seconds, cut.cues_without_span) == (1, 1.0, 1)
    assert cut.skip_ranges == (opening, ending) and plain.skip_ranges == ()


def test_sweep_uses_the_detectors_of_the_default_pipeline(two_spans, monkeypatch):
    opening = SkipRange(0.0, 3.0, "opening", "chapter")
    monkeypatch.setattr(bench, "default_pipeline", detecting(opening))
    (cut,) = bench.sweep_clip(two_spans, [bench.Config(input_video=two_spans.video)])
    assert (cut.spans, cut.span_seconds, cut.skip_ranges) == (1, 2.0, (opening,))


def test_manual_ranges_still_apply_and_combine_with_the_detectors(two_spans):
    ending = SkipRange(4.5, 6.0, "ending", "chapter")
    config = bench.Config(input_video=two_spans.video, skip_opening=(0, 3))
    # The detector also finds an opening; per kind the manual range wins, as in the pipeline.
    (cut,) = bench.sweep_clip(two_spans, [config], detecting(SkipRange(0.0, 1.0, "opening", "chapter"), ending))
    assert cut.skip_ranges == (SkipRange(0.0, 3.0, "opening", "manual"), ending)
    assert (cut.spans, cut.span_seconds) == (1, 0.5)


def test_a_detector_that_needs_a_series_is_skipped_cleanly_without_one(two_spans):
    from pewpew_syncro.steps import sections

    config = bench.Config(input_video=two_spans.video)
    (result,) = bench.sweep_clip(two_spans, [config], lambda c: Pipeline([], detectors=[sections.detect_recurring]))
    assert (result.spans, result.span_seconds, result.skip_ranges) == (2, 4.0, ())


def test_the_block_and_the_json_record_the_skip_ranges_and_the_seconds_they_removed(tmp_path, monkeypatch, capsys):
    # Two overlapping openings: 4 s together, not 5 s; plus a 1 s ending.
    found = [
        SkipRange(0.0, 3.0, "opening", "chapter"), SkipRange(2.0, 4.0, "opening", "chapter"),
        SkipRange(10.0, 11.0, "ending", "chapter"),
    ]
    monkeypatch.setattr(bench, "default_pipeline", detecting(*found))
    code, out = run_sweep(tmp_path, monkeypatch, capsys, ["--vad-threshold", "0.3"])
    report = json.loads((tmp_path / "vad.json").read_text(encoding="utf-8"))
    assert code == 0
    expected = {
        "ranges": [
            {"kind": "opening", "source": "chapter", "start": 0.0, "end": 3.0},
            {"kind": "opening", "source": "chapter", "start": 2.0, "end": 4.0},
            {"kind": "ending", "source": "chapter", "start": 10.0, "end": 11.0},
        ],
        "removed_seconds": 5.0,
    }
    assert report["skip"] == {"annotated": expected, "plain": expected}
    row = report["clips"]["annotated"][0]  # the span 0.5-2.0 s lies inside the openings
    assert (row["spans"], row["span_seconds"]) == (2, 2.5)
    line = "skip ranges annotated: opening chapter 0.0-3.0 s, opening chapter 2.0-4.0 s, ending chapter 10.0-11.0 s; removed 5.0 s"
    assert line in out.splitlines()
    assert json.loads(out.strip().splitlines()[-2]) == report


def test_without_skip_ranges_the_report_says_none_removed(tmp_path, monkeypatch, capsys):
    code, out = run_sweep(tmp_path, monkeypatch, capsys, ["--vad-threshold", "0.3"])
    report = json.loads((tmp_path / "vad.json").read_text(encoding="utf-8"))
    assert code == 0
    assert report["skip"]["plain"] == {"ranges": [], "removed_seconds": 0.0}
    assert "skip ranges plain: none; removed 0.0 s" in out.splitlines()


def test_sweep_merges_the_spans_for_every_gap(tmp_path, monkeypatch, capsys):
    code, out = run_sweep(tmp_path, monkeypatch, capsys, ["--vad-threshold", "0.3", "--vad-merge-gap-s", "0", "2.5"])
    rows = json.loads((tmp_path / "vad.json").read_text(encoding="utf-8"))["clips"]["annotated"]
    assert code == 0
    assert [(r["vad_merge_gap_s"], r["spans"], r["span_seconds"]) for r in rows] == [(0.0, 3, 4.0), (2.5, 1, 8.5)]
    assert "gap s" in out


def test_sweep_runs_every_min_speech_value(tmp_path, monkeypatch, capsys):
    def spans(audio, config):
        return [(0.5, 2.0)] if config.vad_min_speech_ms == 250 else [(0.5, 2.0), (4.5, 4.6)]

    code, out = run_sweep(tmp_path, monkeypatch, capsys, ["--vad-min-speech-ms", "250", "50"], spans)
    rows = json.loads((tmp_path / "vad.json").read_text(encoding="utf-8"))["clips"]["annotated"]
    assert code == 0
    assert [(r["vad_min_speech_ms"], r["cues_without_span"]) for r in rows] == [(250, 1), (50, 0)]
    assert "min speech ms" in out


def test_a_failing_clip_is_reported_and_the_sweep_goes_on(tmp_path, monkeypatch, capsys):
    answers = iter([OSError("unreadable audio"), [(0.0, 1.0)]])

    def spans(audio, config):
        answer = next(answers)
        if isinstance(answer, Exception):
            raise answer
        return answer

    code, out = run_sweep(tmp_path, monkeypatch, capsys, [], spans)
    assert code == 1
    assert "failed annotated: unreadable audio" in out
    report = json.loads((tmp_path / "vad.json").read_text(encoding="utf-8"))
    assert list(report["clips"]) == ["plain"]


def test_no_vad_is_rejected_with_vad_only(capsys):
    with pytest.raises(SystemExit):
        bench.main(["--vad-only", "--no-vad"])
    assert "--no-vad cannot be used with --vad-only" in capsys.readouterr().err


@pytest.mark.parametrize(
    "args",
    [
        ["--vad-threshold", "0.3", "0.7"], ["--vad-pad-ms", "30", "100"], ["--vad-merge-gap-s", "0", "1"],
        ["--vad-min-speech-ms", "100", "250"], ["--vad-only", "--vad-min-speech-ms", "-1"],
        ["--vad-only", "--vad-threshold", "0.3", "1"], ["--vad-only", "--vad-merge-gap-s", "-1"],
    ],
)
def test_lists_need_vad_only_and_every_value_is_checked(args):
    with pytest.raises(SystemExit):
        bench.main(args)
