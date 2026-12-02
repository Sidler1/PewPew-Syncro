from pathlib import Path
from types import SimpleNamespace

import pytest

from pewpew_syncro.config import Config
from pewpew_syncro.pipeline import Pipeline
from pewpew_syncro.skip import SkipRange
from pewpew_syncro.steps import sections
from pewpew_syncro.steps.base import PipelineContext


def probe(*chapters):
    """ffprobe `-show_chapters -of json` output for (title, start, end) chapters."""
    return {
        "chapters": [
            {"id": i, "start_time": f"{start:.6f}", "end_time": f"{end:.6f}", "tags": {"title": title}}
            for i, (title, start, end) in enumerate(chapters)
        ]
    }


@pytest.mark.parametrize(
    "title, kind",
    [
        ("Opening", "opening"), ("OP", "opening"), ("op1", "opening"), ("Intro", "opening"),
        ("  Opening Theme ", "opening"), ("オープニング", "opening"),
        ("Ending", "ending"), ("ED", "ending"), ("ED 2", "ending"), ("Outro", "ending"),
        ("Credits", "ending"), ("End Credits", "ending"), ("エンディング", "ending"),
    ],
)
def test_matched_titles(title, kind):
    found = sections.chapter_ranges(probe((title, 10, 100)))
    assert found == [SkipRange(10, 100, kind, "chapter")]


def test_unrelated_titles_are_ignored():
    titles = ["Prologue", "Part A", "Part B", "Preview", "Episode", "Opening Scene", "Chapter 3"]
    assert sections.chapter_ranges(probe(*((t, i * 100, i * 100 + 90) for i, t in enumerate(titles)))) == []


def test_opening_and_ending_of_an_episode():
    found = sections.chapter_ranges(
        probe(("Prologue", 0, 60), ("OP", 60, 150), ("Part A", 150, 700), ("ED", 1300, 1390), ("Preview", 1390, 1420))
    )
    assert found == [SkipRange(60, 150, "opening", "chapter"), SkipRange(1300, 1390, "ending", "chapter")]


def test_no_chapters_gives_no_ranges():
    assert sections.chapter_ranges({"chapters": []}) == []
    assert sections.chapter_ranges({}) == []


def test_chapters_without_usable_times_are_ignored():
    broken = {"chapters": [{"tags": {"title": "OP"}}, {"start_time": "9", "end_time": "9", "tags": {"title": "ED"}}]}
    assert sections.chapter_ranges(broken) == []


def fake_ffprobe(monkeypatch, stdout="", returncode=0):
    monkeypatch.setattr(sections, "find_ffprobe", lambda: "ffprobe")
    monkeypatch.setattr(
        sections.subprocess, "run", lambda *a, **k: SimpleNamespace(stdout=stdout, stderr="boom", returncode=returncode)
    )


def context(**config):
    return PipelineContext(Config(input_video=Path("a.mkv"), **config))


def test_detector_reads_the_ffprobe_json(monkeypatch):
    fake_ffprobe(monkeypatch, '{"chapters": [{"start_time": "0.0", "end_time": "90.0", "tags": {"title": "OP"}}]}')
    assert sections.detect_chapters(context()) == [SkipRange(0, 90, "opening", "chapter")]


@pytest.mark.parametrize("stdout, returncode", [("", 1), ("not json", 0)])
def test_detector_gives_no_ranges_when_ffprobe_fails(monkeypatch, stdout, returncode):
    fake_ffprobe(monkeypatch, stdout, returncode)
    assert sections.detect_chapters(context()) == []


def test_detector_gives_no_ranges_without_ffprobe(monkeypatch):
    monkeypatch.setattr(sections, "find_ffprobe", lambda: None)
    assert sections.detect_chapters(context()) == []


class Probe:
    name = "probe"

    def run(self, context):
        return context


def test_manual_range_wins_over_chapters_in_the_pipeline(monkeypatch):
    fake_ffprobe(
        monkeypatch,
        '{"chapters": [{"start_time": "0", "end_time": "90", "tags": {"title": "OP"}},'
        ' {"start_time": "1300", "end_time": "1390", "tags": {"title": "ED"}}]}',
    )
    result = Pipeline([Probe()], detectors=[sections.detect_chapters]).run(context(skip_opening=(5, 85)))
    assert result.skip_ranges == [SkipRange(5, 85, "opening", "manual"), SkipRange(1300, 1390, "ending", "chapter")]
