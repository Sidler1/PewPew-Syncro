from pathlib import Path
from types import SimpleNamespace

import pytest

from pewpew_syncro.config import Config
from pewpew_syncro.pipeline import Pipeline
from pewpew_syncro.skip import SkipRange
from pewpew_syncro.steps import sections
from pewpew_syncro.steps.base import PipelineContext
from pewpew_syncro.tools import ToolError


def probe(*chapters):
    """Read chapters for (title, start, end) tuples."""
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


METADATA = """;FFMETADATA1
title=Episode 1
encoder=Lavf61.7.100
[CHAPTER]
TIMEBASE=1/1000
START=0
END=60000
title=Prologue \\; part \\#1
[CHAPTER]
TIMEBASE=1/1000
START=60000
END=150500
title=OP
[CHAPTER]
TIMEBASE=1/1000000000
START=1300000000000
END=1390000000000
title=ED
"""


def fake_ffmpeg(monkeypatch, stdout="", returncode=0):
    monkeypatch.setattr(sections, "check_ffmpeg", lambda: "ffmpeg")
    monkeypatch.setattr(
        sections.subprocess, "run", lambda *a, **k: SimpleNamespace(stdout=stdout, stderr="boom", returncode=returncode)
    )


def context(**config):
    return PipelineContext(Config(input_video=Path("a.mkv"), **config))


def test_detector_reads_opening_and_ending_from_ffmetadata(monkeypatch):
    fake_ffmpeg(monkeypatch, METADATA)
    assert sections.detect_chapters(context()) == [
        SkipRange(60, 150.5, "opening", "chapter"),
        SkipRange(1300, 1390, "ending", "chapter"),
    ]


def test_escaped_titles_are_unescaped():
    metadata = ";FFMETADATA1\n[CHAPTER]\nTIMEBASE=1/1\nSTART=0\nEND=9\ntitle=a\\=b\\;c\\\\d\\\ne\n"
    assert sections.parse_chapters(metadata)["chapters"][0]["tags"]["title"] == "a=b;c\\d\ne"


def test_detector_gives_no_ranges_and_no_warning_without_chapters(monkeypatch, caplog):
    fake_ffmpeg(monkeypatch, ";FFMETADATA1\ntitle=Episode 1\n")
    assert sections.detect_chapters(context()) == []
    assert caplog.records == []


@pytest.mark.parametrize("stdout, returncode", [("", 1), ("not ffmetadata", 0)])
def test_detector_gives_no_ranges_when_ffmpeg_fails(monkeypatch, stdout, returncode):
    fake_ffmpeg(monkeypatch, stdout, returncode)
    assert sections.detect_chapters(context()) == []


def test_detector_gives_no_ranges_without_ffmpeg(monkeypatch):
    def missing():
        raise ToolError("No ffmpeg binary found")

    monkeypatch.setattr(sections, "check_ffmpeg", missing)
    assert sections.detect_chapters(context()) == []


class Probe:
    name = "probe"

    def run(self, context):
        return context


def test_manual_range_wins_over_chapters_in_the_pipeline(monkeypatch):
    fake_ffmpeg(monkeypatch, METADATA)
    result = Pipeline([Probe()], detectors=[sections.detect_chapters]).run(context(skip_opening=(5, 85)))
    assert result.skip_ranges == [SkipRange(5, 85, "opening", "manual"), SkipRange(1300, 1390, "ending", "chapter")]
