"""The seam excerpts of the separation bench script, cut in Python from the background stem (no ffmpeg, no ffprobe)."""

from __future__ import annotations

import json

import numpy as np
import pytest
import soundfile as sf

from pewpew_syncro.benchmarks.seam_excerpts import (
    cut_seam_excerpts,
    excerpt_start,
    main,
    write_excerpt,
)
from pewpew_syncro.benchmarks.separation_bench import max_seam_excerpt

RATE = 100  # a low sample rate keeps the files small; sample N has the value N, so an excerpt shows where it starts


def write_stem(path, seconds, *, channels=1, subtype="FLOAT"):
    ramp = np.arange(round(seconds * RATE), dtype=np.float32)
    data = ramp if channels == 1 else np.stack([ramp, -ramp], axis=1)
    sf.write(path, data, RATE, subtype=subtype)


@pytest.mark.parametrize(
    ("seam", "duration", "start"),
    [(297.5, 700.0, 287.5), (5.0, 700.0, 0.0), (297.5, 300.5, 280.5), (10.0, 15.0, 0.0)],
)
def test_the_excerpt_is_centred_on_the_seam_and_kept_inside_the_track(seam, duration, start):
    assert excerpt_start(seam, duration) == pytest.approx(start)


@pytest.mark.parametrize(
    ("seams", "diffs", "duration", "start"),
    [
        ([42.5, 82.5], [0.1, 0.35], 90.0, 70.0),  # centred would be 72.5; clipped so that 20 s end at the clip end
        ([42.5, 82.5], [0.1, 0.35], 100.0, 72.5),  # the seam is centred
        ([42.5, 82.5, 122.5], [0.1, 0.05, 0.35], 600.0, 112.5),
        ([42.5, 82.5], [0.2, 0.2], 100.0, None),  # equal: the first seam, which seam1 covers
        ([5.0, 82.5], [0.1, 0.35], 100.0, 72.5),
        ([42.5, 8.0], [0.1, 0.35], 100.0, 0.0),  # never before the clip start
    ],
)
def test_the_max_seam_excerpt_is_centred_on_the_seam_with_the_largest_difference(seams, diffs, duration, start):
    assert max_seam_excerpt(seams, diffs, duration) == start


def test_the_max_seam_excerpt_is_none_when_the_largest_difference_is_at_the_first_seam():
    assert max_seam_excerpt([42.5, 82.5], [0.35, 0.1], 100.0) is None


@pytest.mark.parametrize("seams", [[], [42.5]])
def test_the_max_seam_excerpt_is_none_without_a_second_seam(seams):
    assert max_seam_excerpt(seams, [0.3] * len(seams), 100.0) is None


def test_an_excerpt_has_the_length_and_the_float_samples_of_the_stem(tmp_path):
    write_stem(tmp_path / "stem.wav", 100.0)

    write_excerpt(tmp_path / "stem.wav", tmp_path / "out" / "cut.wav", 30.0)

    data, rate = sf.read(tmp_path / "out" / "cut.wav", dtype="float32")
    assert rate == RATE and sf.info(tmp_path / "out" / "cut.wav").subtype == "FLOAT"
    assert len(data) == 20 * RATE
    assert data[0] == 30 * RATE and data[-1] == 50 * RATE - 1


def test_a_stereo_pcm_stem_keeps_its_channels_and_format(tmp_path):
    sf.write(tmp_path / "stem.wav", np.tile(np.array([[1000, -1000]], dtype=np.int16), (40 * RATE, 1)), RATE, subtype="PCM_16")

    write_excerpt(tmp_path / "stem.wav", tmp_path / "cut.wav", 5.0)

    info = sf.info(tmp_path / "cut.wav")
    data, _ = sf.read(tmp_path / "cut.wav", dtype="int16")
    assert (info.channels, info.subtype, info.frames) == (2, "PCM_16", 20 * RATE)
    assert (data == [1000, -1000]).all()


def test_an_excerpt_is_cut_short_where_the_stem_ends(tmp_path):
    write_stem(tmp_path / "stem.wav", 12.0)

    write_excerpt(tmp_path / "stem.wav", tmp_path / "cut.wav", 0.0)

    assert sf.info(tmp_path / "cut.wav").frames == 12 * RATE


def test_the_first_two_seams_of_a_long_stem_are_cut_with_the_workers_defaults(tmp_path):
    write_stem(tmp_path / "stem.wav", 700.0)

    duration, seams, cuts = cut_seam_excerpts(tmp_path / "stem.wav", tmp_path / "out", "episode")

    assert duration == pytest.approx(700.0)
    assert seams == pytest.approx([297.5, 592.5])  # a part every 295 s, 2.5 s into the 5 s overlap
    assert [(number, start) for number, _, start, _ in cuts] == [(1, 287.5), (2, 582.5)]
    assert [path.name for *_, path in cuts] == ["episode.background_seam1.wav", "episode.background_seam2.wav"]
    assert all(path.is_file() for *_, path in cuts)


def test_a_stem_with_more_than_two_seams_gets_two_excerpts(tmp_path):
    write_stem(tmp_path / "stem.wav", 1000.0)

    _, seams, cuts = cut_seam_excerpts(tmp_path / "stem.wav", tmp_path / "out", "episode")

    assert len(seams) == 3 and len(cuts) == 2


# --- the second excerpt at the worst background seam ---------------------------------------------------------------

FOUR_SEAMS = 1200.0  # seams at 297.5, 592.5, 887.5 and 1182.5 s


def figures(*decibels):
    return [{"seam_s": 0.0, "disagreement_db": db, "max_abs_diff": 0.1} for db in decibels]


def chosen_numbers(tmp_path, seconds, background):
    write_stem(tmp_path / "stem.wav", seconds)
    _, _, cuts = cut_seam_excerpts(tmp_path / "stem.wav", tmp_path / "out", "episode", background)
    return [(number, start, path.name) for number, _, start, path in cuts]


def test_the_second_excerpt_is_cut_at_the_seam_with_the_largest_background_disagreement(tmp_path):
    cuts = chosen_numbers(tmp_path, FOUR_SEAMS, figures(-30.0, -40.0, -20.0, -35.0))

    # The first excerpt is the first seam as before; the second is seam 3 (887.5 s, -20 dB), named after its seam.
    assert cuts == [(1, 287.5, "episode.background_seam1.wav"), (3, 877.5, "episode.background_seam3.wav")]


def test_the_written_second_excerpt_holds_the_samples_around_the_chosen_seam(tmp_path):
    chosen_numbers(tmp_path, FOUR_SEAMS, figures(-30.0, -40.0, -20.0, -35.0))

    data, _ = sf.read(tmp_path / "out" / "episode.background_seam3.wav", dtype="float32")
    assert len(data) == 20 * RATE and data[0] == 877.5 * RATE
    assert not (tmp_path / "out" / "episode.background_seam2.wav").exists()


def test_equal_largest_values_give_the_earliest_seam(tmp_path):
    cuts = chosen_numbers(tmp_path, FOUR_SEAMS, figures(-30.0, -25.0, -40.0, -25.0))

    assert [number for number, *_ in cuts] == [1, 2]


def test_when_the_worst_seam_is_the_first_the_next_largest_is_taken(tmp_path):
    cuts = chosen_numbers(tmp_path, FOUR_SEAMS, figures(-10.0, -30.0, -20.0, -40.0))

    assert [number for number, *_ in cuts] == [1, 3]  # not 1 and 1: seam 3 is the largest of the others


def test_when_the_first_seam_ties_with_the_worst_the_second_excerpt_is_still_another_seam(tmp_path):
    cuts = chosen_numbers(tmp_path, FOUR_SEAMS, figures(-20.0, -20.0, -20.0, -20.0))

    assert [number for number, *_ in cuts] == [1, 2]


def test_a_stem_with_two_seams_gets_both_whatever_the_figures(tmp_path):
    cuts = chosen_numbers(tmp_path, 700.0, figures(-10.0, -30.0))

    assert [(number, start) for number, start, _ in cuts] == [(1, 287.5), (2, 582.5)]


def test_a_stem_with_one_seam_gets_one_excerpt_with_figures(tmp_path):
    cuts = chosen_numbers(tmp_path, 400.0, figures(-10.0))

    assert [number for number, *_ in cuts] == [1]


@pytest.mark.parametrize(
    "background",
    [
        None,
        [],
        figures(-30.0, -40.0),  # two figures for four seams: other part sizes than the defaults
        figures(-30.0, -40.0, -20.0, -35.0, -10.0),
        [{"seam_s": 1.0}] * 4,  # an older run without disagreement_db
        [{"disagreement_db": "a"}] * 4,
        [{"disagreement_db": True}] * 4,
        ["x"] * 4,
        {"voice": []},
        "none",
    ],
    ids=["none", "empty", "too-few", "too-many", "no-db", "text", "bool", "not-dicts", "dict", "string"],
)
def test_without_usable_figures_the_choice_is_the_first_two_seams_as_before(tmp_path, background):
    cuts = chosen_numbers(tmp_path, FOUR_SEAMS, background)

    assert cuts == [(1, 287.5, "episode.background_seam1.wav"), (2, 582.5, "episode.background_seam2.wav")]


def test_the_fallback_cuts_exactly_what_the_call_without_figures_cut(tmp_path):
    write_stem(tmp_path / "stem.wav", FOUR_SEAMS)
    before = cut_seam_excerpts(tmp_path / "stem.wav", tmp_path / "before", "episode")
    after = cut_seam_excerpts(tmp_path / "stem.wav", tmp_path / "after", "episode", None)

    assert before[:2] == after[:2]
    assert [cut[:3] for cut in before[2]] == [cut[:3] for cut in after[2]]
    for (*_, old), (*_, new) in zip(before[2], after[2], strict=True):
        assert old.read_bytes() == new.read_bytes()


def write_report(path, background):
    path.write_text(json.dumps({"total": {"separation": {"seams": {"voice": [], "background": background}}}}), encoding="utf-8")


def test_main_with_a_report_cuts_the_worst_seam_and_prints_a_worst_line(tmp_path, capsys):
    write_stem(tmp_path / "stem.wav", FOUR_SEAMS)
    write_report(tmp_path / "episode.json", figures(-30.0, -40.0, -20.04, -35.0))

    code = main([str(tmp_path / "stem.wav"), str(tmp_path / "out"), "episode", "--report", str(tmp_path / "episode.json")])

    lines = capsys.readouterr().out.splitlines()
    assert code == 0
    assert lines[0] == "info\t1200.000\t4\t300\t5"
    assert lines[1] == f"cut\t1\t297.500\t287.500\t{tmp_path / 'out' / 'episode.background_seam1.wav'}"
    assert lines[2] == f"cut\t3\t887.500\t877.500\t{tmp_path / 'out' / 'episode.background_seam3.wav'}"
    assert lines[3:] == ["worst\t3\t-20.0"]


@pytest.mark.parametrize("report", ["missing", "garbled", "no-seams"])
def test_main_with_an_unusable_report_falls_back_to_the_second_seam(tmp_path, capsys, report):
    write_stem(tmp_path / "stem.wav", FOUR_SEAMS)
    path = tmp_path / "episode.json"
    if report == "garbled":
        path.write_text("{not json", encoding="utf-8")
    elif report == "no-seams":
        path.write_text(json.dumps({"total": {"separation": {"wall_seconds": 5.0}}}), encoding="utf-8")

    code = main([str(tmp_path / "stem.wav"), str(tmp_path / "out"), "episode", "--report", str(path)])

    lines = capsys.readouterr().out.splitlines()
    assert code == 0
    assert [line.split("\t")[:2] for line in lines[1:]] == [["cut", "1"], ["cut", "2"]]  # no worst line


def test_main_prints_the_info_and_cut_lines_the_script_reads(tmp_path, capsys):
    write_stem(tmp_path / "stem.wav", 400.0)

    code = main([str(tmp_path / "stem.wav"), str(tmp_path / "out"), "episode"])

    lines = capsys.readouterr().out.splitlines()
    assert code == 0
    assert lines[0] == "info\t400.000\t1\t300\t5"
    assert lines[1] == f"cut\t1\t297.500\t287.500\t{tmp_path / 'out' / 'episode.background_seam1.wav'}"
    assert len(lines) == 2


def test_main_reports_an_unreadable_stem_as_an_error_line(tmp_path, capsys):
    (tmp_path / "stem.wav").write_bytes(b"not a wav file")

    code = main([str(tmp_path / "stem.wav"), str(tmp_path / "out"), "episode"])

    assert code == 1
    assert capsys.readouterr().out.startswith("error\t")
    assert not (tmp_path / "out").exists()

