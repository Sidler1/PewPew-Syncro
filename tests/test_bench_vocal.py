import json
from contextlib import nullcontext
from dataclasses import replace
from pathlib import Path

import pytest

from pewpew_syncro.benchmarks import bench
from pewpew_syncro.benchmarks.bench import GIB, ClipInput, Reading
from pewpew_syncro.benchmarks import vocal
from pewpew_syncro.benchmarks.metrics import parse_srt
from pewpew_syncro.benchmarks.vocal import Annotated, parse_annotation, score_reference, score_segments
from pewpew_syncro.config import Config
from pewpew_syncro.pipeline import Pipeline
from pewpew_syncro.steps.base import Segment

TSV = (
    "start_s\tend_s\tkind\ttext\n"
    "0.0\t1.0\tvocalization\tあー\n"
    "2.0\t3.0\tvocalization\tぐあああっ\n"
    "4.0\t5.0\tvocalization\tくそ\n"
    "6.0\t8.0\tspeech\t待て！\n"
    "9.0\t11.0\tspeech\tはぁ？\n"
    "12.0\t13.0\tspeech\t行くぞ\n"
)
ANNOTATION = parse_annotation(TSV)


def test_parse_annotation_reads_kind_times_and_text():
    assert ANNOTATION[1] == Annotated(2.0, 3.0, "vocalization", "ぐあああっ")
    assert [a.kind for a in ANNOTATION] == ["vocalization"] * 3 + ["speech"] * 3


def test_parse_annotation_rejects_an_unknown_kind():
    with pytest.raises(ValueError, match="kind"):
        parse_annotation("start_s\tend_s\tkind\ttext\n0\t1\tshout\tあー\n")


def test_segments_are_scored_by_time_overlap():
    segments = [
        Segment(0.1, 0.9, "あー", "vocalization"),  # dropped
        Segment(1.9, 3.2, "ひどい", "speech"),  # shout kept as speech
        # nothing near 4-5: the shout is dropped without text
        Segment(6.5, 7.5, "待て", "speech"),  # kept
        Segment(9.0, 10.0, "はぁ", "vocalization"),  # speech line wrongly dropped
        # nothing near 12-13: the speech line is lost without text
    ]
    score = score_segments(ANNOTATION, segments)
    assert (score.vocalizations, score.vocalizations_dropped, score.vocalizations_without_text) == (3, 2, 1)
    assert (score.speech, score.speech_dropped, score.speech_without_text) == (3, 2, 1)
    assert score.recall == 2 / 3
    assert score.false_drop_rate == 2 / 3


def test_the_classifier_is_scored_on_the_annotated_text():
    score = score_reference(ANNOTATION)
    # あー and ぐあああっ are dropped, くそ is not; 待て！ and はぁ？ (a question) and 行くぞ stay speech.
    assert (score.vocalizations_dropped, score.speech_dropped) == (2, 0)
    assert score.recall == 2 / 3
    assert score.false_drop_rate == 0.0


def test_rates_are_none_without_lines_of_that_kind():
    score = score_reference(parse_annotation("start_s\tend_s\tkind\ttext\n0\t1\tspeech\t待て\n"))
    assert score.recall is None
    assert score.false_drop_rate == 0.0


def test_command_prints_the_reference_scores(tmp_path, capsys):
    path = tmp_path / "vocalizations.tsv"
    path.write_text(TSV, encoding="utf-8")
    assert vocal.main([str(path)]) == 0
    printed = json.loads(capsys.readouterr().out)
    assert (printed["vocalization_recall"], printed["speech_false_drop_rate"]) == (0.6667, 0.0)


class FakeStep:
    def __init__(self, name, **changes):
        self.name, self.changes = name, changes

    def run(self, context):
        return replace(context, **self.changes)


def fake_pipeline(config):
    heard = [Segment(0.1, 0.9, "あー", "vocalization"), Segment(6.5, 7.5, "待て", "speech")]
    return Pipeline([FakeStep("extract_audio"), FakeStep("transcribe", segments=heard), FakeStep("translate")])


def run_clip(annotation, translate_only=False):
    clip = ClipInput("fight", Path("clip.mp4"), [Segment(6.0, 8.0, "待て")], [], annotation=annotation)
    return bench.benchmark_clip(
        clip, Config(input_video=clip.video), 8 * GIB, build_pipeline=fake_pipeline,
        meter=lambda name, config: nullcontext(Reading()), translate_only=translate_only,
    )


def test_report_stores_both_numbers_per_clip_and_in_total():
    results = [run_clip(ANNOTATION[:1] + ANNOTATION[3:4]), run_clip(ANNOTATION[2:4])]
    clip = bench.clip_section(results[0])["vocalization"]["asr"]
    assert (clip["vocalization_recall"], clip["speech_false_drop_rate"]) == (1.0, 0.0)
    total = bench.total_section(results)["vocalization"]["asr"]
    # second clip: くそ has no segment (dropped), 待て！ is kept; total over both clips
    assert (total["vocalizations"], total["vocalizations_dropped"], total["speech"], total["speech_dropped"]) == (2, 2, 2, 0)
    assert total["vocalization_recall"] == 1.0
    assert bench.clip_section(results[0])["chrf"] is None


def test_translate_only_has_no_asr_score_and_a_clip_without_annotation_none():
    assert bench.clip_section(run_clip(ANNOTATION, translate_only=True))["vocalization"]["asr"] is None
    assert bench.clip_section(run_clip([]))["vocalization"] is None


def test_find_clips_runs_an_annotated_clip_without_german_reference(tmp_path):
    folder = tmp_path / "clips" / "fight"
    folder.mkdir(parents=True)
    (folder / "metadata.json").write_text("{}")
    (folder / "ja.srt").write_text("1\n00:00:06,000 --> 00:00:08,000\n待て！\n", encoding="utf-8")
    (folder / "vocalizations.tsv").write_text(TSV, encoding="utf-8")
    (folder / "fight.mp4").write_bytes(b"")
    found, skipped = bench.find_clips(tmp_path / "clips", tmp_path / "media")
    assert skipped == {}
    assert found[0].video == folder / "fight.mp4"
    assert len(found[0].annotation) == 6
    assert found[0].de == []


CLIPS = sorted((Path(__file__).resolve().parent.parent / "benchmarks" / "clips").glob("*/vocalizations.tsv"))


@pytest.mark.parametrize("path", CLIPS, ids=lambda p: p.parent.name)
def test_committed_annotation_covers_every_cue_of_ja_srt(path):
    cues = parse_srt((path.parent / "ja.srt").read_text(encoding="utf-8"))
    rows = [line.split("\t") for line in path.read_text(encoding="utf-8").splitlines()[1:]]
    assert len(rows) == len(cues) > 0
    for cue, row in zip(cues, rows):
        assert (float(row[1]), float(row[2]), row[4]) == (pytest.approx(cue.start, abs=0.01), pytest.approx(cue.end, abs=0.01), cue.text)
        assert row[3] in ("speech", "vocalization") and row[5] in ("0", "1")
