import pytest

from pewpew_syncro.benchmarks.metrics import cer, chrf, parse_srt, timing_deviation
from pewpew_syncro.steps.base import Segment


def test_parse_srt_reads_cues_with_bom_crlf_and_multiline_text():
    text = (
        "﻿1\r\n00:00:01,500 --> 00:00:02,000\r\nこんにちは\r\n\r\n"
        "2\r\n01:02:03,004 --> 01:02:04,000\r\nline one\r\nline two\r\n"
    )
    assert parse_srt(text) == [
        Segment(1.5, 2.0, "こんにちは"),
        Segment(3723.004, 3724.0, "line one\nline two"),
    ]


def test_parse_srt_empty_text_gives_no_cues():
    assert parse_srt("") == []


def test_cer_identical_text_is_zero():
    assert cer("今日は晴れです", "今日は晴れです") == 0.0


def test_cer_one_substitution_in_four_characters():
    assert cer("今日は晴", "今日は雨") == 0.25


def test_cer_ignores_punctuation_whitespace_and_width():
    assert cer("「こんにちは」、世界。", "こんにちは 世界") == 0.0
    assert cer("ＡＢＣ１", "abc1") == 0.0


def test_cer_counts_insertions_and_deletions():
    assert cer("abcd", "abcdef") == 0.5
    assert cer("abcd", "ab") == 0.5


def test_cer_empty_cases():
    assert cer("", "") == 0.0
    assert cer("。、", "") == 0.0
    assert cer("", "あ") == 1.0
    assert cer("あい", "") == 1.0


def test_chrf_identical_text_is_100():
    assert chrf("Guten Morgen", "Guten Morgen") == 100.0


def test_chrf_ignores_whitespace():
    assert chrf("a b c d", "abcd") == 100.0


def test_chrf_one_substitution():
    # n=1: 3/4, n=2: 2/3, n=3: 1/2, n=4: 0; no 5- and 6-grams; precision == recall
    assert chrf("abcd", "abce") == pytest.approx(100 * (0.75 + 2 / 3 + 0.5 + 0) / 4)


def test_chrf_recall_is_weighted_above_precision():
    # hyp "ab" vs ref "abcd": order 1: p=1, r=0.5; order 2: p=1, r=1/3; avg p=1, r=5/12
    # F2 = 5 * 1 * 5/12 / (4 * 1 + 5/12)
    assert chrf("abcd", "ab") == pytest.approx(100 * 5 * (5 / 12) / (4 + 5 / 12))


def test_chrf_empty_cases():
    assert chrf("", "") == 100.0
    assert chrf("abc", "") == 0.0
    assert chrf("", "abc") == 0.0
    assert chrf("abc", "xyz") == 0.0


def test_timing_deviation_with_shifted_segments():
    ref = [Segment(0.0, 2.0, "a"), Segment(4.0, 6.0, "b")]
    hyp = [Segment(0.5, 2.0, "a"), Segment(3.0, 7.0, "b")]
    assert timing_deviation(ref, hyp) == {
        "mean_start": 0.75,
        "max_start": 1.0,
        "mean_end": 0.5,
        "max_end": 1.0,
        "matched": 2,
        "unmatched": 0,
    }


def test_timing_deviation_picks_largest_overlap():
    ref = [Segment(0.0, 4.0, "a")]
    hyp = [Segment(0.0, 1.0, "x"), Segment(1.0, 4.5, "y")]
    result = timing_deviation(ref, hyp)
    assert result["max_start"] == 1.0
    assert result["max_end"] == 0.5


def test_timing_deviation_counts_unmatched_cue():
    ref = [Segment(0.0, 1.0, "a"), Segment(10.0, 11.0, "b")]
    hyp = [Segment(0.0, 1.0, "a"), Segment(1.0, 2.0, "touching only")]
    result = timing_deviation(ref, hyp)
    assert result["unmatched"] == 1
    assert result["matched"] == 1
    assert result["mean_start"] == 0.0


def test_timing_deviation_without_hypothesis():
    result = timing_deviation([Segment(0.0, 1.0, "a")], [])
    assert result["unmatched"] == 1
    assert result["matched"] == 0
    assert result["mean_start"] is None
    assert result["max_end"] is None
