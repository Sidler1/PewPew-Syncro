"""The subtitle cut command, on small synthetic SRT files (no real episode text)."""

from __future__ import annotations

import pytest

from pewpew_syncro.benchmarks import subtitle_cut

# Range 10-20 s. Each cue is (start, end, text) in whole seconds of the episode.
EPISODE = (
    "1\n00:00:01,000 --> 00:00:05,000\nfar before\n\n"
    "2\n00:00:07,000 --> 00:00:10,000\ntouches the start\n\n"
    "3\n00:00:08,000 --> 00:00:12,500\nstarts before\n\n"
    "4\n00:00:13,000 --> 00:00:14,000\ninside\n\n"
    "5\n00:00:10,000 --> 00:00:20,000\nexactly on the range\n\n"
    "6\n00:00:18,000 --> 00:00:23,000\nends after\n\n"
    "7\n00:00:20,000 --> 00:00:22,000\ntouches the end\n\n"
    "8\n00:00:30,000 --> 00:00:31,000\nfar after\n"
)


def write(tmp_path, text, name="episode.srt"):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def cut(tmp_path, text=EPISODE, start="10", end="20", *extra):
    source = write(tmp_path, text)
    target = tmp_path / "out" / "clip.srt"
    code = subtitle_cut.main([str(source), "--start", start, "--end", end, "--output", str(target), *extra])
    return code, target


def test_the_edges_without_an_offset(tmp_path):
    code, target = cut(tmp_path)

    assert code == 0
    assert target.read_text(encoding="utf-8") == (
        "1\n00:00:00,000 --> 00:00:02,500\nstarts before\n\n"
        "2\n00:00:03,000 --> 00:00:04,000\ninside\n\n"
        "3\n00:00:00,000 --> 00:00:10,000\nexactly on the range\n\n"
        "4\n00:00:08,000 --> 00:00:10,000\nends after\n"
    )


def test_a_positive_offset_moves_the_cues_later(tmp_path):
    # +2 s: touches-the-start becomes 9-12 (clipped 0-2), starts-before 10-14.5, inside 15-16,
    # on-the-range 12-22 (clipped to 2-10), ends-after 20-25 (dropped: starts at the end), touches-the-end dropped.
    code, target = cut(tmp_path, EPISODE, "10", "20", "--offset", "2")

    assert code == 0
    assert target.read_text(encoding="utf-8") == (
        "1\n00:00:00,000 --> 00:00:02,000\ntouches the start\n\n"
        "2\n00:00:00,000 --> 00:00:04,500\nstarts before\n\n"
        "3\n00:00:05,000 --> 00:00:06,000\ninside\n\n"
        "4\n00:00:02,000 --> 00:00:10,000\nexactly on the range\n"
    )


def test_a_negative_offset_moves_the_cues_earlier(tmp_path):
    # -2 s: starts-before 6-10.5 (clipped 0-0.5), inside 11-12, on-the-range 8-18 (0-8), ends-after 16-21 (6-10),
    # touches-the-end 18-20 (8-10); touches-the-start 5-8 and far-before fall out.
    code, target = cut(tmp_path, EPISODE, "10", "20", "--offset", "-2")

    assert code == 0
    assert target.read_text(encoding="utf-8") == (
        "1\n00:00:00,000 --> 00:00:00,500\nstarts before\n\n"
        "2\n00:00:01,000 --> 00:00:02,000\ninside\n\n"
        "3\n00:00:00,000 --> 00:00:08,000\nexactly on the range\n\n"
        "4\n00:00:06,000 --> 00:00:10,000\nends after\n\n"
        "5\n00:00:08,000 --> 00:00:10,000\ntouches the end\n"
    )


def test_a_cue_that_only_touches_an_edge_is_dropped_and_one_on_the_range_is_whole(tmp_path):
    text = (
        "1\n00:00:08,000 --> 00:00:10,000\nends at the start\n\n"
        "2\n00:00:20,000 --> 00:00:21,000\nstarts at the end\n\n"
        "3\n00:00:10,000 --> 00:00:20,000\nwhole\n"
    )

    code, target = cut(tmp_path, text)

    assert code == 0
    assert target.read_text(encoding="utf-8") == "1\n00:00:00,000 --> 00:00:10,000\nwhole\n"


def test_a_cue_one_millisecond_inside_an_edge_is_kept(tmp_path):
    text = "1\n00:00:09,000 --> 00:00:10,001\nlate\n\n2\n00:00:19,999 --> 00:00:21,000\nearly\n"

    code, target = cut(tmp_path, text)

    assert code == 0
    assert target.read_text(encoding="utf-8") == (
        "1\n00:00:00,000 --> 00:00:00,001\nlate\n\n2\n00:00:09,999 --> 00:00:10,000\nearly\n"
    )


def test_a_cue_over_the_whole_range_is_clipped_on_both_sides(tmp_path):
    code, target = cut(tmp_path, "1\n00:00:05,000 --> 00:00:30,000\nlong\n")

    assert code == 0
    assert target.read_text(encoding="utf-8") == "1\n00:00:00,000 --> 00:00:10,000\nlong\n"


def test_japanese_and_german_text_and_line_breaks_are_kept_unchanged(tmp_path):
    text = (
        "1\n00:00:11,000 --> 00:00:12,000\nこれは、テストです。\n二行目 ！\n\n"
        "2\n00:00:13,000 --> 00:00:14,500\nGrüße, Äpfel und Straße – „zitiert“\n   eingerückt\n"
    )

    code, target = cut(tmp_path, text)

    assert code == 0
    assert target.read_bytes() == (
        "1\n00:00:01,000 --> 00:00:02,000\nこれは、テストです。\n二行目 ！\n\n"
        "2\n00:00:03,000 --> 00:00:04,500\nGrüße, Äpfel und Straße – „zitiert“\n   eingerückt\n"
    ).encode()


def test_the_cues_are_renumbered_from_one_whatever_the_input_numbers(tmp_path):
    text = "41\n00:00:11,000 --> 00:00:12,000\na\n\n7\n00:00:13,000 --> 00:00:14,000\nb\n"

    code, target = cut(tmp_path, text)

    assert code == 0
    assert target.read_text(encoding="utf-8") == "1\n00:00:01,000 --> 00:00:02,000\na\n\n2\n00:00:03,000 --> 00:00:04,000\nb\n"


def test_a_bom_and_windows_line_ends_in_the_input_are_read(tmp_path):
    text = "﻿1\r\n00:00:11,000 --> 00:00:12,000\r\nHallo\r\n"

    code, target = cut(tmp_path, text)

    assert code == 0
    assert target.read_text(encoding="utf-8") == "1\n00:00:01,000 --> 00:00:02,000\nHallo\n"


@pytest.mark.parametrize(("start", "end"), [("00:00:10", "00:00:20"), ("0:10", "0:20"), ("10", "20"), ("10.0", "20.0")])
def test_the_range_takes_the_stamp_formats_of_the_clip_metadata(tmp_path, start, end):
    code, target = cut(tmp_path, "1\n00:00:12,000 --> 00:00:30,000\nx\n", start, end)

    assert code == 0
    assert target.read_text(encoding="utf-8") == "1\n00:00:02,000 --> 00:00:10,000\nx\n"


def test_a_range_with_a_fraction_cuts_at_the_fraction(tmp_path):
    code, target = cut(tmp_path, "1\n00:00:12,000 --> 00:00:30,000\nx\n", "00:00:10.5", "00:00:20.5")

    assert code == 0
    assert target.read_text(encoding="utf-8") == "1\n00:00:01,500 --> 00:00:10,000\nx\n"


def test_an_empty_result_is_an_error_with_a_message_and_writes_nothing(tmp_path, capsys):
    code, target = cut(tmp_path, EPISODE, "100", "110")

    assert code == 2
    assert "No cue" in capsys.readouterr().err
    assert not target.exists()


def test_an_empty_result_is_written_when_it_is_allowed(tmp_path):
    code, target = cut(tmp_path, EPISODE, "100", "110", "--allow-empty")

    assert code == 0
    assert target.read_text(encoding="utf-8") == ""


def test_an_offset_that_moves_every_cue_out_of_the_range_is_an_empty_result(tmp_path, capsys):
    code, _ = cut(tmp_path, "1\n00:00:11,000 --> 00:00:12,000\nx\n", "10", "20", "--offset", "-5")

    assert code == 2
    assert "offset -5" in capsys.readouterr().err


@pytest.mark.parametrize(("start", "end"), [("20", "10"), ("10", "10")])
def test_an_end_that_is_not_after_the_start_fails_clearly(tmp_path, capsys, start, end):
    code, target = cut(tmp_path, EPISODE, start, end)

    assert code == 2
    assert "must be after the start" in capsys.readouterr().err
    assert not target.exists()


def test_a_missing_input_file_fails_clearly(tmp_path, capsys):
    code = subtitle_cut.main([str(tmp_path / "none.srt"), "--start", "0", "--end", "5", "--output", str(tmp_path / "o.srt")])

    assert code == 2
    assert "none.srt does not exist" in capsys.readouterr().err
    assert not (tmp_path / "o.srt").exists()


def test_an_input_that_is_not_utf8_fails_clearly(tmp_path, capsys):
    source = tmp_path / "latin.srt"
    source.write_bytes("1\n00:00:01,000 --> 00:00:02,000\nGrüße\n".encode("latin-1"))

    code = subtitle_cut.main([str(source), "--start", "0", "--end", "5", "--output", str(tmp_path / "o.srt")])

    assert code == 2
    assert "UTF-8" in capsys.readouterr().err


def test_the_output_may_not_be_the_input(tmp_path, capsys):
    source = write(tmp_path, EPISODE)

    code = subtitle_cut.main([str(source), "--start", "10", "--end", "20", "--output", str(source)])

    assert code == 2
    assert "must not be the input" in capsys.readouterr().err
    assert source.read_text(encoding="utf-8") == EPISODE


def test_a_bad_stamp_is_refused_by_the_parser(tmp_path, capsys):
    source = write(tmp_path, EPISODE)

    with pytest.raises(SystemExit) as stopped:
        subtitle_cut.main([str(source), "--start", "soon", "--end", "20", "--output", str(tmp_path / "o.srt")])

    assert stopped.value.code == 2 and "Invalid time 'soon'" in capsys.readouterr().err


def test_the_help_states_the_rules_and_that_only_srt_is_read(capsys):
    with pytest.raises(SystemExit):
        subtitle_cut.main(["--help"])

    text = " ".join(capsys.readouterr().out.split())
    for phrase in ("fully outside is dropped", "only touches an edge", "clipped to 0", "clipped to the clip length",
                   "renumbered from 1", "--allow-empty", "convert ASS/SSA to SRT first", "negative: earlier"):
        assert phrase in text
