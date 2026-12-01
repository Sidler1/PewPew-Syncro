"""Step interface and the context passed between pipeline steps."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from pewpew_syncro.config import Config


@dataclass(frozen=True)
class Segment:
    start: float
    end: float
    text: str


@dataclass
class PipelineContext:
    config: Config
    audio_path: Path | None = None
    segments: list[Segment] = field(default_factory=list)
    translated_segments: list[Segment] = field(default_factory=list)
    srt_path: Path | None = None
    output_video: Path | None = None
    # Intermediate files of optional steps (e.g. TTS, voice separation), by name.
    artifacts: dict[str, Path] = field(default_factory=dict)


class Step(Protocol):
    name: str

    def run(self, context: PipelineContext) -> PipelineContext:
        """Do the step's work and return the updated context."""
        ...
