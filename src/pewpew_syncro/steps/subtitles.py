"""Writing the transcript and the translation as SRT files."""

from __future__ import annotations

import textwrap
from dataclasses import replace
from pathlib import Path

from pewpew_syncro import skip
from pewpew_syncro.steps.base import PipelineContext, Segment
from pewpew_syncro.vocalization import SPEECH

MAX_LINE_CHARS = 42
MAX_LINES = 2
MIN_DURATION = 1.0
# Shortest cue kept when the next cue starts too early to honour MIN_DURATION.
MIN_SQUEEZED_DURATION = 0.2
# Reading speed in visible characters per second, the longest cue after extending, the gap kept before the next cue.
READING_CPS = 17
MAX_DURATION = 7.0
MIN_GAP = 0.08


def format_timestamp(seconds: float) -> str:
    """Format as HH:MM:SS,mmm; hours may exceed two digits."""
    total_ms = max(0, round(seconds * 1000))
    hours, rest = divmod(total_ms, 3_600_000)
    minutes, rest = divmod(rest, 60_000)
    secs, ms = divmod(rest, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def wrap_lines(text: str) -> list[str]:
    return textwrap.wrap(text, MAX_LINE_CHARS)


def split_long(segment: Segment) -> list[Segment]:
    """Split a segment needing more than MAX_LINES lines; time is shared by text length."""
    lines = wrap_lines(segment.text)
    groups = [" ".join(lines[i : i + MAX_LINES]) for i in range(0, len(lines), MAX_LINES)]
    total = sum(len(group) for group in groups)
    parts, start = [], segment.start
    for group in groups:
        end = start + (segment.end - segment.start) * len(group) / total
        parts.append(Segment(start, end, group))
        start = end
    return parts


def build_cues(segments: list[Segment]) -> list[Segment]:
    """Drop empty texts and vocalizations, split long ones, enforce minimum duration and no overlap.

    A cue that is read faster than READING_CPS is extended into the gap before the next cue, never
    past MIN_GAP before it and never to more than MAX_DURATION. Starts stay; no cue gets shorter.
    """
    cues = []
    for segment in sorted(segments, key=lambda s: s.start):
        text = " ".join(segment.text.split())
        if text and segment.kind == SPEECH:
            cues.extend(split_long(replace(segment, text=text)))

    result, previous_end = [], 0.0
    for i, cue in enumerate(cues):
        start = max(cue.start, previous_end)
        end = max(cue.end, start + MIN_DURATION)
        if i + 1 < len(cues):
            end = min(end, max(cues[i + 1].start, start + MIN_SQUEEZED_DURATION))
        wanted = start + min(len(cue.text) / READING_CPS, MAX_DURATION)
        if i + 1 < len(cues):
            wanted = min(wanted, cues[i + 1].start - MIN_GAP)
        end = max(end, wanted)
        result.append(Segment(start, end, cue.text))
        previous_end = end
    return result


def render_srt(cues: list[Segment]) -> str:
    blocks = []
    for number, cue in enumerate(cues, 1):
        text = "\n".join(wrap_lines(cue.text))
        blocks.append(
            f"{number}\n{format_timestamp(cue.start)} --> {format_timestamp(cue.end)}\n{text}\n"
        )
    return "\n".join(blocks)


def _write_srt(path: Path, segments: list[Segment]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_srt(build_cues(segments)), encoding="utf-8")


class WriteSourceSrt:
    """Write the transcript outside the skip ranges to config.source_srt_path."""

    name = "write_source_srt"

    def run(self, context: PipelineContext) -> PipelineContext:
        _write_srt(context.config.source_srt_path, skip.drop_segments(context.segments, context.skip_ranges))
        return context


class WriteSrt:
    """Write the translated segments to config.srt_path."""

    name = "write_srt"

    def run(self, context: PipelineContext) -> PipelineContext:
        path = context.config.srt_path
        _write_srt(path, context.translated_segments)
        return replace(context, srt_path=path)
