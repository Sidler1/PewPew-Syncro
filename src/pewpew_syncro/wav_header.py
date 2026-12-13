"""The one parser of RIFF/WAVE chunk headers; stdlib only, so the worker and the benchmarks can both import it."""

from __future__ import annotations

import os
import struct
from pathlib import Path


def read_wav_header(source: Path) -> tuple[bytes, int, int]:
    """The body of the `fmt ` chunk and the offset and size in bytes of the `data` chunk of a WAV file.

    Only the chunk headers and the `fmt ` body are read, never the data. A data size beyond the end of the file (a file
    that was cut short) is cut to what the file holds. Raises ValueError for a file that is not RIFF/WAVE, has no `data`
    chunk or has none after a `fmt ` chunk.
    """
    with source.open("rb") as handle:
        head = handle.read(12)
        if head[:4] != b"RIFF" or head[8:12] != b"WAVE":
            raise ValueError("not a RIFF/WAVE file")
        fmt = None
        position = 12
        while True:
            handle.seek(position)
            header = handle.read(8)
            if len(header) < 8:
                raise ValueError("no data chunk")
            name, size = header[:4], struct.unpack("<I", header[4:])[0]
            if name == b"fmt ":
                fmt = handle.read(size)
            elif name == b"data":
                if fmt is None:
                    raise ValueError("no fmt chunk before the data")
                available = os.fstat(handle.fileno()).st_size - (position + 8)
                return fmt, position + 8, min(size, available)
            position += 8 + size + (size & 1)
