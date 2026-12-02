"""Step interface and the context passed between pipeline steps."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from pewpew_syncro.config import Config
from pewpew_syncro.skip import SkipRange
from pewpew_syncro.vocalization import SPEECH


@dataclass(frozen=True)
class Segment:
    start: float
    end: float
    text: str
    # `speech` or `vocalization`, see vocalization.py; data without it is speech.
    kind: str = SPEECH


@dataclass
class TranslateStats:
    """Counts of the translate step; `requests` are chat requests."""

    batches: int = 0
    half_retries: int = 0
    line_fallbacks: int = 0
    requests: int = 0


@dataclass
class PipelineContext:
    config: Config
    audio_path: Path | None = None
    segments: list[Segment] = field(default_factory=list)
    translated_segments: list[Segment] = field(default_factory=list)
    translate_stats: TranslateStats = field(default_factory=TranslateStats)
    # Opening and ending ranges kept out of recognition and translation, set by the pipeline.
    skip_ranges: list[SkipRange] = field(default_factory=list)
    srt_path: Path | None = None
    output_video: Path | None = None
    # Intermediate files of optional steps (e.g. TTS, voice separation), by name.
    artifacts: dict[str, Path] = field(default_factory=dict)


class Step(Protocol):
    name: str

    def run(self, context: PipelineContext) -> PipelineContext:
        """Do the step's work and return the updated context."""
        ...
