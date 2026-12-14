"""Cut the SRT file of a whole episode to a time range, for a clip that starts at zero.

    python -m pewpew_syncro.benchmarks.subtitle_cut EPISODE.srt --start 00:04:10 --end 00:06:40 --output clip.srt [--offset -1.5]

Only SRT is read (the project has no ASS/SSA reader): convert other formats to SRT first, for example with ffmpeg.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from pewpew_syncro.benchmarks.metrics import parse_srt
from pewpew_syncro.skip import parse_time
from pewpew_syncro.steps.base import Segment
from pewpew_syncro.steps.subtitles import format_timestamp

RULES = """\
Times are in seconds, mm:ss or HH:MM:SS (fractions allowed), the stamps of a clip's metadata.json. --offset is added to
every cue time before cutting (positive: later, negative: earlier). A cue is cut to the range [START, END] as follows:
a cue fully outside is dropped; one that only touches an edge (ends exactly at START or starts exactly at END) is
dropped; one that starts before START is clipped to 0; one that ends after END is clipped to the clip length
(END - START); one exactly on the range is kept whole. The cues are renumbered from 1; text, line breaks and the
UTF-8 encoding are kept unchanged. An empty result is an error unless --allow-empty is given. Only SRT is read: convert
ASS/SSA to SRT first.
"""


class CutError(ValueError):
    """A bad argument or file; the message says what to change."""


def millis(seconds: float) -> int:
    return round(seconds * 1000)


def cut_cues(cues: list[Segment], start: float, end: float, offset: float = 0.0) -> list[Segment]:
    """The cues inside [start, end] after shifting by `offset`, with times relative to `start` (milliseconds are exact)."""
    first, last, shift = millis(start), millis(end), millis(offset)
    kept = []
    for cue in cues:
        cue_start, cue_end = millis(cue.start) + shift, millis(cue.end) + shift
        if cue_end <= first or cue_start >= last:
            continue
        kept.append(Segment((max(cue_start, first) - first) / 1000, (min(cue_end, last) - first) / 1000, cue.text))
    return kept


def render(cues: list[Segment]) -> str:
    """SRT text with the cue text exactly as it is (no re-wrapping)."""
    blocks = [
        f"{number}\n{format_timestamp(cue.start)} --> {format_timestamp(cue.end)}\n{cue.text}\n"
        for number, cue in enumerate(cues, 1)
    ]
    return "\n".join(blocks)


def cut_file(source: Path, target: Path, start: float, end: float, offset: float = 0.0, allow_empty: bool = False) -> int:
    """Write the cut of `source` to `target` and return the number of cues; CutError on a bad input."""
    if end <= start:
        raise CutError(f"The range is empty: the end ({end:g} s) must be after the start ({start:g} s).")
    try:
        text = source.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise CutError(f"The subtitle file {source} does not exist.") from None
    except (OSError, UnicodeDecodeError) as err:
        raise CutError(f"The subtitle file {source} cannot be read as UTF-8 SRT: {err}") from None
    if target.resolve() == source.resolve():
        raise CutError("The output must not be the input file.")
    cues = cut_cues(parse_srt(text), start, end, offset)
    if not cues and not allow_empty:
        raise CutError(
            f"No cue of {source} lies in {start:g}-{end:g} s with offset {offset:g} s; check the range and the offset, "
            "or pass --allow-empty to write an empty file."
        )
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="\n") as file:
        file.write(render(cues))
    return len(cues)


def stamp(text: str) -> float:
    try:
        return parse_time(text)
    except ValueError as err:
        raise argparse.ArgumentTypeError(str(err)) from None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Cut an episode's SRT file to a time range; the cue times start at zero in the result.",
        epilog=RULES, formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("subtitles", type=Path, help="SRT file of the whole episode (UTF-8)")
    parser.add_argument("--start", type=stamp, required=True, metavar="TIME", help="start of the range, as 90, 1:30 or 00:01:30.5")
    parser.add_argument("--end", type=stamp, required=True, metavar="TIME", help="end of the range")
    parser.add_argument("--output", type=Path, required=True, metavar="FILE", help="SRT file to write")
    parser.add_argument("--offset", type=float, default=0.0, metavar="SECONDS", help="shift every cue by this before cutting (may be negative; default 0)")
    parser.add_argument("--allow-empty", action="store_true", help="write an empty file instead of failing when no cue is in the range")
    args = parser.parse_args(argv)
    try:
        count = cut_file(args.subtitles, args.output, args.start, args.end, args.offset, args.allow_empty)
    except CutError as err:
        print(err, file=sys.stderr)
        return 2
    print(f"{count} cues written to {args.output}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
