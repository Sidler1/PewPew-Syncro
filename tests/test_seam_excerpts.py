"""The seam excerpts of the separation bench script, cut in Python from the background stem (no ffmpeg, no ffprobe)."""

from __future__ import annotations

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

