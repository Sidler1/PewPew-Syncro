"""Writing the transcript and the translation as SRT files."""

from __future__ import annotations

import math
import textwrap
from dataclasses import replace
from pathlib import Path

from pewpew_syncro import skip
from pewpew_syncro.steps.base import PipelineContext, Segment
from pewpew_syncro.vocalization import SPEECH

MAX_LINE_CHARS = 42
MAX_LINES = 2
MIN_DURATION = 1.0
# Shortest cue kept where input cues overlap.
MIN_SQUEEZED_DURATION = 0.2
# Reading speed in visible characters per second, the longest cue after extending, the gap kept before the next cue.
READING_CPS = 17
MAX_DURATION = 7.0
MIN_GAP = 0.08
# Japanese: full-width characters per line, reading speed, and the marks a line is preferably cut after.
JA_LINE_CHARS = 16
JA_READING_CPS = 7
JA_BREAK_AFTER = "。、！？!?」』）】〕］｝〉》)]}"
# Layout per language of the file as (max_line_chars, reading_cps, by_chars); others use DEFAULT_LAYOUT.
DEFAULT_LAYOUT = (MAX_LINE_CHARS, READING_CPS, False)
LAYOUTS = {"ja": (JA_LINE_CHARS, JA_READING_CPS, True)}


def format_timestamp(seconds: float) -> str:
    """Format as HH:MM:SS,mmm; hours may exceed two digits."""
    total_ms = max(0, round(seconds * 1000))
    hours, rest = divmod(total_ms, 3_600_000)
    minutes, rest = divmod(rest, 60_000)
    secs, ms = divmod(rest, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def cut_chars(text: str, max_line_chars: int) -> list[str]:
    """Pieces of at most `max_line_chars` that add up to `text`, cut after a break mark where possible."""
    pieces = []
    while len(text) > max_line_chars:
        cut = next((i for i in range(max_line_chars, 0, -1) if text[i - 1] in JA_BREAK_AFTER), max_line_chars)
        pieces.append(text[:cut])
        text = text[cut:]
    return [*pieces, text] if text else pieces


def wrap_lines(text: str, max_line_chars: int, by_chars: bool) -> list[str]:
    """Wrap at spaces, or `by_chars` for text written without them."""
    if by_chars:
        return [piece.strip() for piece in cut_chars(text, max_line_chars)]
    return textwrap.wrap(text, max_line_chars)


def split_long(segment: Segment, max_line_chars: int, by_chars: bool) -> list[Segment]:
    """Split a segment needing more than MAX_LINES lines; time is shared by text length."""
    # Uncut pieces keep the spaces inside a cue when joining by characters.
    if by_chars:
        lines, joiner = cut_chars(segment.text, max_line_chars), ""
    else:
        lines, joiner = textwrap.wrap(segment.text, max_line_chars), " "
    groups = [joiner.join(lines[i : i + MAX_LINES]).strip() for i in range(0, len(lines), MAX_LINES)]
    total = sum(len(group) for group in groups)
    parts, start = [], segment.start
    for group in groups:
        end = start + (segment.end - segment.start) * len(group) / total
        parts.append(Segment(start, end, group))
        start = end
    # Rounding must not make the last part overlap a back-to-back next segment.
    parts[-1] = replace(parts[-1], end=segment.end)
    return parts


def build_cues(
    segments: list[Segment],
    max_line_chars: int = MAX_LINE_CHARS,
    reading_cps: float = READING_CPS,
    by_chars: bool = False,
) -> list[Segment]:
    """Drop empty texts and vocalizations, split long ones, limit durations and remove overlaps.

    A cue lasts at most MAX_DURATION, or its reading time at reading_cps if that is longer. A cue shorter
    than MIN_DURATION, or read faster than reading_cps, is extended into the gap before the next cue,
    never past MIN_GAP before it and never to more than MAX_DURATION. Starts stay, except where input
    cues overlap.
    """
    cues = []
    for segment in sorted(segments, key=lambda s: s.start):
        text = " ".join(segment.text.split())
        if text and segment.kind == SPEECH:
            cues.extend(split_long(replace(segment, text=text), max_line_chars, by_chars))

    result, previous_end = [], 0.0
    for i, cue in enumerate(cues):
        start = max(cue.start, previous_end)
        next_start = cues[i + 1].start if i + 1 < len(cues) else math.inf
        reading_time = len(cue.text) / reading_cps
        own_end = min(cue.end, start + max(MAX_DURATION, reading_time))
        wanted = start + max(MIN_DURATION, min(reading_time, MAX_DURATION))
        end = max(min(own_end, next_start), min(wanted, next_start - MIN_GAP))
        # Only input cues that overlap, or have no duration and no room, may move the next start.
        if cue.end > next_start:
            end = max(end, start + MIN_SQUEEZED_DURATION)
        elif end <= start:
            end = next_start if next_start > start else start + MIN_SQUEEZED_DURATION
        result.append(Segment(start, end, cue.text))
        previous_end = end
    return result


def render_srt(cues: list[Segment], max_line_chars: int = MAX_LINE_CHARS, by_chars: bool = False) -> str:
    blocks = []
    for number, cue in enumerate(cues, 1):
        text = "\n".join(wrap_lines(cue.text, max_line_chars, by_chars))
        blocks.append(
            f"{number}\n{format_timestamp(cue.start)} --> {format_timestamp(cue.end)}\n{text}\n"
        )
    return "\n".join(blocks)


def _write_srt(path: Path, segments: list[Segment], language: str) -> None:
    max_line_chars, reading_cps, by_chars = LAYOUTS.get(language, DEFAULT_LAYOUT)
    cues = build_cues(segments, max_line_chars, reading_cps, by_chars)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_srt(cues, max_line_chars, by_chars), encoding="utf-8")


class WriteSourceSrt:
    """Write the transcript outside the skip ranges to config.source_srt_path."""

    name = "write_source_srt"

    def run(self, context: PipelineContext) -> PipelineContext:
        config = context.config
        segments = skip.drop_segments(context.segments, context.skip_ranges)
        _write_srt(config.source_srt_path, segments, config.source_lang)
        return context


class WriteSrt:
    """Write the translated segments to config.srt_path."""

    name = "write_srt"

    def run(self, context: PipelineContext) -> PipelineContext:
        path = context.config.srt_path
        _write_srt(path, context.translated_segments, context.config.target_lang)
        return replace(context, srt_path=path)
