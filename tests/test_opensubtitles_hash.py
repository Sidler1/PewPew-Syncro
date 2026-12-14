"""The documented reference file (breakdance.avi, 12,909,756 bytes, 8e245d9679d31e12) cannot be rebuilt or downloaded
here. These tests use synthetic files and hashes worked out by hand from the documented algorithm: file size plus the
little-endian 64-bit words of the first and the last 65536 bytes, modulo 2**64, as 16 lowercase hex digits."""

import pytest

from pewpew_syncro.opensubtitles.hash import FileTooSmallError, moviehash


def make_file(tmp_path, size, words):
    """A zero file of `size` bytes with the 8-byte little-endian `words` written at their offsets."""
    path = tmp_path / "video.bin"
    with path.open("wb") as handle:
        handle.truncate(size)
        for offset, value in words.items():
            handle.seek(offset)
            handle.write(value.to_bytes(8, "little"))
    return path


def test_size_plus_first_and_last_word(tmp_path):
    # 200000 = 0x30d40; first word 1, last word 2; a word in the unread middle is ignored: 0x30d40 + 1 + 2
    path = make_file(tmp_path, 200000, {0: 1, 200000 - 8: 2, 100000: 99})
    assert moviehash(path) == "0000000000030d43"


def test_chunk_boundaries(tmp_path):
    # Counted: the last word of the head (65528) and the first word of the tail (200000 - 65536).
    # Not counted: the word after the head (65536) and the word before the tail. 200000 + 3 + 5 = 0x30d48
    size = 200000
    words = {65528: 3, 65536: 9, size - 65536 - 8: 11, size - 65536: 5}
    assert moviehash(make_file(tmp_path, size, words)) == "0000000000030d48"


def test_sum_wraps_at_64_bits(tmp_path):
    # 200000 + (2**64 - 1) wraps to 199999 = 0x30d3f
    path = make_file(tmp_path, 200000, {0: 2**64 - 1})
    assert moviehash(path) == "0000000000030d3f"


def test_huge_file_reads_only_head_and_tail(tmp_path):
    # A sparse 9 GB file: reading it whole would not finish in a test. 8999999999 + 1 = 0x218711a00
    size = 8_999_999_999
    path = make_file(tmp_path, size, {size - 8: 1})
    assert moviehash(path) == "0000000218711a00"


def test_smallest_accepted_size(tmp_path):
    # 131073 = 0x20001
    assert moviehash(make_file(tmp_path, 131073, {})) == "0000000000020001"


@pytest.mark.parametrize("size", [0, 100, 131072])
def test_too_small_file_is_refused_with_its_size(tmp_path, size):
    path = make_file(tmp_path, size, {})
    with pytest.raises(FileTooSmallError, match=rf"video\.bin is {size} bytes.*larger than 131072"):
        moviehash(path)
