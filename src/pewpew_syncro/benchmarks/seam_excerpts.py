"""Listening excerpts of a background stem around its part seams; used by scripts/bench-separation.sh.

`python -m pewpew_syncro.benchmarks.seam_excerpts STEM OUTDIR NAME [--report EPISODE.json]` reads the length of the stem
from its WAV header (`separation_worker.wav_seconds`), takes the seam positions from `separation_seams.seam_positions`
with the worker's own part and overlap defaults and cuts a 20 s excerpt centred on the first seam and on a second seam,
as `OUTDIR/NAME.background_seam<N>.wav` (N = the 1-based number of the seam). The second seam is the second one, or, when
the episode result JSON of `--report` has the per-seam figures of the background stem (`total.separation.seams.background`,
one per seam), the seam with the largest `disagreement_db` after the first (equal values: the earliest). The excerpt is
sliced in Python from the WAV, with the stem's own sample format, so neither ffmpeg nor ffprobe is needed. It prints
tab-separated lines the script turns into its listing and notes:

    info  <stem seconds>  <number of seams>  <part seconds>  <overlap seconds>
    cut   <number>  <seam seconds>  <excerpt start seconds>  <excerpt path>
    worst <seam number of the second excerpt>  <its disagreement in dB>     (only when the figures chose it)
    error <message>

The exit code is 0 when the stem could be read, whatever the number of seams, and 1 after an `error` line.
"""

from __future__ import annotations

import argparse
import json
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


def usable_background_seams(seams: list[float], background: object) -> list[dict[str, float]] | None:
    """The background seam figures of the run (`SeparationStats.seams["background"]`) when they fit the seams of `seams`.

    Usable means a list with one dict per seam, in order, each with a number under `disagreement_db`; anything else
    (no figures, an older run, other part sizes than the defaults) gives None.
    """
    if not isinstance(background, list) or len(background) != len(seams):
        return None
    for entry in background:
        value = entry.get("disagreement_db") if isinstance(entry, dict) else None
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None
    return background


def choose_seams(seams: list[float], background: object = None) -> list[int]:
    """The 0-based indexes of the seams whose excerpts are cut, in order.

    The first excerpt is always the first seam. The second is the seam with the largest background `disagreement_db`
    (equal values: the earliest) among the others, so it never repeats the first; without usable figures it is the
    second seam, as before.
    """
    chosen = list(range(min(len(seams), EXCERPT_COUNT)))
    figures = usable_background_seams(seams, background)
    if figures is not None and len(seams) >= 2:  # EXCERPT_COUNT is 2: the first seam and one more
        worst = max(range(1, len(seams)), key=lambda index: figures[index]["disagreement_db"])  # the first of equals
        chosen = [0, worst]
    return chosen


def cut_seam_excerpts(
    stem: Path, out_dir: Path, name: str, background: object = None
) -> tuple[float, list[float], list[tuple[int, float, float, Path]]]:
    """Cut the excerpts of the first seam of `stem` and of its worst background seam (the second seam without figures).

    `background` is the list of per-seam figures of the background stem (see `choose_seams`). Returns the length of the
    stem in seconds, all its seam positions and, per excerpt, the number of its seam (1-based, also in the file name
    `<name>.background_seam<N>.wav`), the seam, the start of the excerpt and its path.
    """
    duration = wav_seconds(stem)
    seams = seam_positions(duration, PART_SECONDS, OVERLAP_SECONDS)
    cuts: list[tuple[int, float, float, Path]] = []
    for index in choose_seams(seams, background):
        number, seam = index + 1, seams[index]
        start = excerpt_start(seam, duration)
        target = out_dir / f"{name}.background_seam{number}.wav"
        write_excerpt(stem, target, start)
        cuts.append((number, seam, start, target))
    return duration, seams, cuts


def read_background_seams(report: Path) -> object:
    """The background seam figures of the episode result JSON (`total.separation.seams.background`); None if unreadable."""
    try:
        return json.loads(report.read_text(encoding="utf-8"))["total"]["separation"]["seams"]["background"]
    except (OSError, ValueError, KeyError, TypeError):
        return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("stem", type=Path, help="the background stem (WAV)")
    parser.add_argument("out_dir", type=Path, help="folder of the excerpts")
    parser.add_argument("name", help="name the excerpt files start with")
    parser.add_argument(
        "--report", type=Path, help="result JSON of the episode run: its background seam figures choose the second seam"
    )
    args = parser.parse_args(argv)
    background = None if args.report is None else read_background_seams(args.report)
    try:
        duration, seams, cuts = cut_seam_excerpts(args.stem, args.out_dir, args.name, background)
    except (SeparationError, OSError, ValueError) as err:
        print(f"error\t{err}")
        return 1
    print(f"info\t{duration:.3f}\t{len(seams)}\t{PART_SECONDS:g}\t{OVERLAP_SECONDS:g}")
    for number, seam, start, target in cuts:
        print(f"cut\t{number}\t{seam:.3f}\t{start:.3f}\t{target}")
    figures = usable_background_seams(seams, background)
    if figures is not None and len(cuts) == EXCERPT_COUNT:
        print(f"worst\t{cuts[-1][0]}\t{figures[cuts[-1][0] - 1]['disagreement_db']:.1f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
