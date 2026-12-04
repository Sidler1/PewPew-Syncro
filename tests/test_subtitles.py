from pathlib import Path

import pytest

from pewpew_syncro.config import Config
from pewpew_syncro.steps.base import PipelineContext, Segment
from pewpew_syncro.steps.subtitles import WriteSourceSrt, WriteSrt, build_cues, format_timestamp, render_srt


@pytest.mark.parametrize(
    "seconds, expected",
    [
        (0, "00:00:00,000"),
        (3661.5, "01:01:01,500"),
        (1.2344, "00:00:01,234"),
        (1.9996, "00:00:02,000"),
        (59.9996, "00:01:00,000"),
        (100 * 3600 + 0.25, "100:00:00,250"),
        (-1, "00:00:00,000"),
    ],
)
def test_format_timestamp(seconds, expected):
    assert format_timestamp(seconds) == expected


def test_short_cue_gets_minimum_duration():
    cues = build_cues([Segment(10.0, 10.2, "Hallo")])
    assert (cues[0].start, cues[0].end) == (10.0, 11.0)


def test_minimum_duration_does_not_overlap_next_cue():
    cues = build_cues([Segment(0.0, 0.2, "a"), Segment(0.5, 3.0, "b")])
    assert [(c.start, c.end) for c in cues] == [(0.0, pytest.approx(0.42)), (0.5, 3.0)]


@pytest.mark.parametrize(
    "times, expected",
    [
        # Gaps of 0.1 s and 0.05 s: the first leaves room for MIN_GAP, the second cue keeps its own end.
        ([(0.0, 0.5), (0.6, 2.0), (2.05, 3.0)], [(0.0, 0.52), (0.6, 2.0), (2.05, 3.05)]),
        # The next cue starts too soon for any stretch.
        ([(0.0, 0.05), (0.1, 2.0)], [(0.0, 0.05), (0.1, 2.0)]),
    ],
)
def test_stretching_short_cues_keeps_the_gap_and_the_starts(times, expected):
    cues = build_cues([Segment(start, end, "a") for start, end in times])
    assert [c.start for c in cues] == [start for start, _ in times]
    assert [c.end for c in cues] == pytest.approx([end for _, end in expected])


def test_split_cue_does_not_push_a_back_to_back_next_cue():
    # 35 Japanese characters need two cues, the second one very short.
    cues = build_cues([Segment(9.37, 11.3, "あ" * 35), Segment(11.3, 13.0, "b")], 16, 7, True)
    assert len(cues) == 3
    assert (cues[1].end, cues[2].start) == (11.3, 11.3)


def test_overlapping_cues_are_trimmed():
    cues = build_cues([Segment(0.0, 5.0, "a"), Segment(3.0, 6.0, "b")])
    assert [(c.start, c.end) for c in cues] == [(0.0, 3.0), (3.0, 6.0)]


def test_cues_starting_together_do_not_overlap():
    cues = build_cues([Segment(2.0, 4.0, "a"), Segment(2.0, 5.0, "b")])
    assert cues[0].end <= cues[1].start
    assert all(c.end > c.start for c in cues)


def test_empty_texts_are_skipped():
    cues = build_cues([Segment(0, 1, "  "), Segment(1, 2, "Hallo"), Segment(2, 3, "")])
    assert [c.text for c in cues] == ["Hallo"]


def test_text_wraps_to_two_lines_of_at_most_42_chars():
    text = "Das ist ein ziemlich langer Untertitel, der umbrochen werden muss"
    srt = render_srt(build_cues([Segment(0, 4, text)]))
    lines = srt.splitlines()[2:]
    assert len(lines) == 2
    assert all(len(line) <= 42 for line in lines)
    assert " ".join(lines) == text


def test_very_long_text_is_split_into_consecutive_cues():
    text = " ".join(["wort"] * 40)
    cues = build_cues([Segment(0, 10, text)])
    assert len(cues) == 3
    assert cues[0].start == 0
    assert cues[-1].end >= 10  # the last cue may be extended for reading speed
    assert all(a.end == b.start for a, b in zip(cues, cues[1:]))
    assert " ".join(c.text for c in cues) == text


def test_write_srt_file(tmp_path):
    config = Config(input_video=Path("clip.mp4"), output_dir=tmp_path / "out")
    context = PipelineContext(
        config=config,
        translated_segments=[Segment(0.0, 1.5, "Grüße!"), Segment(2.0, 3.0, "Tschüss")],
    )
    result = WriteSrt().run(context)
    assert result.srt_path == tmp_path / "out" / "clip.de.srt"
    assert result.srt_path.read_bytes().decode("utf-8") == (
        "1\n00:00:00,000 --> 00:00:01,500\nGrüße!\n\n"
        "2\n00:00:02,000 --> 00:00:03,000\nTschüss\n"
    )


def test_fast_cue_is_extended_to_reading_speed_into_a_free_gap():
    text = " ".join(["wort"] * 13)  # 64 characters
    cues = build_cues([Segment(0.0, 2.0, text), Segment(10.0, 11.0, "b")])
    assert cues[0].start == 0.0
    assert cues[0].end == pytest.approx(64 / 17)


def test_extension_stops_before_the_next_cue():
    text = " ".join(["wort"] * 13)
    cues = build_cues([Segment(0.0, 2.0, text), Segment(3.0, 6.0, "b")])
    assert cues[0].end == pytest.approx(3.0 - 0.08)
    assert (cues[1].start, cues[1].end) == (3.0, 6.0)


def test_readable_cue_is_not_changed():
    cues = build_cues([Segment(0.0, 3.0, "Hallo Welt")])
    assert (cues[0].start, cues[0].end) == (0.0, 3.0)


def test_long_cue_is_capped_unless_its_text_needs_the_time():
    # At 2 characters per second the short text needs 2.5 s and the long one 10 s.
    cues = build_cues([Segment(0.0, 20.0, "Hallo"), Segment(30.0, 39.0, "a" * 20)], reading_cps=2)
    assert [(c.start, c.end) for c in cues] == [(0.0, 7.0), (30.0, 39.0)]


def write_source_srt(tmp_path, text):
    config = Config(input_video=Path("clip.mp4"), output_dir=tmp_path)
    WriteSourceSrt().run(PipelineContext(config=config, segments=[Segment(0.0, 1.0, text)]))
    return config.source_srt_path.read_text(encoding="utf-8")


def test_japanese_lines_have_at_most_16_chars_and_break_after_marks(tmp_path):
    # 11 characters up to the mark, then 18 without any: a break after the mark, then a hard cut at 16.
    first, second, third = "今日はいい天気ですね。", "あ" * 16, "い" * 2
    blocks = write_source_srt(tmp_path, first + second + third).strip().split("\n\n")
    assert [block.split("\n")[2:] for block in blocks] == [[first, second], [third]]


def test_japanese_cue_is_extended_to_7_chars_per_second(tmp_path):
    srt = write_source_srt(tmp_path, "あ" * 21)
    assert srt == "1\n00:00:00,000 --> 00:00:03,000\n" + "あ" * 16 + "\n" + "あ" * 5 + "\n"
