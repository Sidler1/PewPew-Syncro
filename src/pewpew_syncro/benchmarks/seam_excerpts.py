"""Listening excerpts of a background stem around its first part seams; used by scripts/bench-separation.sh.

`python -m pewpew_syncro.benchmarks.seam_excerpts STEM OUTDIR NAME` reads the length of the stem from its WAV header
(`separation_worker.wav_seconds`), takes the seam positions from `separation_seams.seam_positions` with the worker's
own part and overlap defaults and cuts a 20 s excerpt centred on each of the first two seams, as
`OUTDIR/NAME.background_seam<N>.wav`. The excerpt is sliced in Python from the WAV, with the stem's own sample format,
so neither ffmpeg nor ffprobe is needed. It prints tab-separated lines the script turns into its listing and notes:

    info  <stem seconds>  <number of seams>  <part seconds>  <overlap seconds>
    cut   <number>  <seam seconds>  <excerpt start seconds>  <excerpt path>
    error <message>

The exit code is 0 when the stem could be read, whatever the number of seams, and 1 after an `error` line.
"""

from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

from pewpew_syncro.separation import SeparationError
from pewpew_syncro.separation_seams import seam_positions
from pewpew_syncro.separation_worker import OVERLAP_SECONDS, PART_SECONDS, wav_seconds

EXCERPT_SECONDS = 20.0
EXCERPT_COUNT = 2
_WAVE_FORMAT_PCM = 1


def excerpt_start(seam: float, duration: float, length: float = EXCERPT_SECONDS) -> float:
    """Start of the excerpt of `length` seconds centred on `seam`, moved to lie inside a track of `duration` seconds."""
    return max(0.0, min(seam - length / 2, duration - length))


def _read_chunks(source: Path) -> tuple[bytes, int, int]:
    """The body of the `fmt ` chunk and the offset and size of the `data` chunk of a WAV file."""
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
                available = source.stat().st_size - (position + 8)
                return fmt, position + 8, min(size, available)  # a size beyond the file means it was cut short
            position += 8 + size + (size & 1)


def write_excerpt(source: Path, target: Path, start: float, length: float = EXCERPT_SECONDS) -> None:
    """Write `length` seconds of the WAV `source` from `start` seconds as a WAV file with the same sample format.

    The excerpt is cut short where the source ends; a start beyond the end gives an empty one. Only the excerpt is read.
    """
    fmt, data_offset, data_size = _read_chunks(source)
    if len(fmt) < 16:
        raise ValueError("fmt chunk too short")
    format_tag, _channels, rate, _byte_rate, block = struct.unpack("<HHIIH", fmt[:14])
    if rate <= 0 or block <= 0:
        raise ValueError("fmt chunk without a sample rate or frame size")
    first = min(round(start * rate), data_size // block)
    frames = min(round(length * rate), data_size // block - first)
    with source.open("rb") as handle:
        handle.seek(data_offset + first * block)
        data = handle.read(frames * block)
    fact = b"" if format_tag == _WAVE_FORMAT_PCM else b"fact" + struct.pack("<II", 4, len(data) // block)
    fmt_chunk = b"fmt " + struct.pack("<I", len(fmt)) + fmt + (b"\0" if len(fmt) & 1 else b"")
    data_chunk = b"data" + struct.pack("<I", len(data)) + data + (b"\0" if len(data) & 1 else b"")
    body = b"WAVE" + fmt_chunk + fact + data_chunk
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b"RIFF" + struct.pack("<I", len(body)) + body)


def cut_seam_excerpts(stem: Path, out_dir: Path, name: str) -> tuple[float, list[float], list[tuple[int, float, float, Path]]]:
    """Cut the excerpts of the first two seams of `stem`.

    Returns the length of the stem in seconds, all its seam positions and, per excerpt, its number, the seam, the start
    of the excerpt and its path.
    """
    duration = wav_seconds(stem)
    seams = seam_positions(duration, PART_SECONDS, OVERLAP_SECONDS)
    cuts: list[tuple[int, float, float, Path]] = []
    for number, seam in enumerate(seams[:EXCERPT_COUNT], 1):
        start = excerpt_start(seam, duration)
        target = out_dir / f"{name}.background_seam{number}.wav"
        write_excerpt(stem, target, start)
        cuts.append((number, seam, start, target))
    return duration, seams, cuts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("stem", type=Path, help="the background stem (WAV)")
    parser.add_argument("out_dir", type=Path, help="folder of the excerpts")
    parser.add_argument("name", help="name the excerpt files start with")
    args = parser.parse_args(argv)
    try:
        duration, seams, cuts = cut_seam_excerpts(args.stem, args.out_dir, args.name)
    except (SeparationError, OSError, ValueError) as err:
        print(f"error\t{err}")
        return 1
    print(f"info\t{duration:.3f}\t{len(seams)}\t{PART_SECONDS:g}\t{OVERLAP_SECONDS:g}")
    for number, seam, start, target in cuts:
        print(f"cut\t{number}\t{seam:.3f}\t{start:.3f}\t{target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
