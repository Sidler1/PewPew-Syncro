"""seam_positions: where the separation worker joins its parts (pure arithmetic, no models)."""

import pytest

from pewpew_syncro.separation_seams import check_part_sizes, seam_positions


@pytest.mark.parametrize("duration", [0.0, 10.0, 299.9, 300.0])
def test_a_track_that_fits_in_one_part_has_no_seam(duration):
    assert seam_positions(duration, 300.0, 5.0) == []


def test_a_track_just_over_one_part_has_one_seam_in_the_middle_of_the_overlap():
    # parts 0-300 and 295-300.1: the overlap is 295-300, its middle 297.5
    assert seam_positions(300.1, 300.0, 5.0) == [297.5]


def test_the_1422_second_episode_clip_with_the_default_sizes_has_four_seams():
    # parts start every 295 s: 0, 295, 590, 885, 1180 (the last ends at the track's end); overlaps start at 295 * n
    assert seam_positions(1422.0, 300.0, 5.0) == [297.5, 592.5, 887.5, 1182.5]


def test_a_track_ending_exactly_where_the_second_part_ends_has_one_seam():
    assert seam_positions(595.0, 300.0, 5.0) == [297.5]


def test_small_sizes_match_the_parts_of_the_worker_test():
    # 5.3 s, parts of 2 s every 1.5 s: 0-2, 1.5-3.5, 3-5, 4.5-5.3; overlaps 1.5-2, 3-3.5, 4.5-5
    assert seam_positions(5.3, 2.0, 0.5) == pytest.approx([1.75, 3.25, 4.75])


@pytest.mark.parametrize(("part", "overlap"), [(10.0, 5.0), (10.0, 6.0), (10.0, 0.0), (10.0, -1.0), (0.0, 0.0)])
def test_sizes_that_cannot_be_crossfaded_are_refused_with_a_clear_message(part, overlap):
    with pytest.raises(ValueError, match="longer than twice the overlap"):
        seam_positions(100.0, part, overlap)
    with pytest.raises(ValueError, match="longer than twice the overlap"):
        check_part_sizes(part, overlap)


def test_the_helper_pulls_in_no_model_or_numeric_library():
    import subprocess
    import sys

    code = (
        "import sys; import pewpew_syncro.separation_seams; "
        "bad = [m for m in ('numpy', 'torch', 'soundfile', 'msst') if m in sys.modules]; "
        "sys.exit(1 if bad else 0)"
    )
    assert subprocess.run([sys.executable, "-I", "-c", code], check=False).returncode == 0
