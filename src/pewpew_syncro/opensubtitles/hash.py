"""The OpenSubtitles file hash: file size plus the 64-bit sums of the first and last 64 KiB.

See docs/features/opensubtitles.md. Only the head and the tail of the file are read.
"""

from __future__ import annotations

import os
import struct
from pathlib import Path

CHUNK_BYTES = 65536
# OpenSubtitles accepts files with 131072 < size < 9000000000 bytes.
MIN_FILE_BYTES = 2 * CHUNK_BYTES
_MASK = 0xFFFFFFFFFFFFFFFF
_WORDS = struct.Struct(f"<{CHUNK_BYTES // 8}Q")


class FileTooSmallError(ValueError):
    """The file is not larger than 128 KiB, so OpenSubtitles has no hash for it."""


def moviehash(path: str | os.PathLike[str]) -> str:
    """The hash of the file as 16 lowercase hex digits (zero padded)."""
    path = Path(path)
    size = path.stat().st_size
    if size <= MIN_FILE_BYTES:
        raise FileTooSmallError(
            f"{path.name} is {size} bytes; the OpenSubtitles hash needs a file larger than {MIN_FILE_BYTES} bytes"
        )
    with path.open("rb") as handle:
        head = handle.read(CHUNK_BYTES)
        handle.seek(size - CHUNK_BYTES)
        tail = handle.read(CHUNK_BYTES)
    if len(head) != CHUNK_BYTES or len(tail) != CHUNK_BYTES:
        raise OSError(f"{path.name} changed while it was read")
    total = size + sum(_WORDS.unpack(head)) + sum(_WORDS.unpack(tail))
    return f"{total & _MASK:016x}"
