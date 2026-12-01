"""Pipeline configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_OLLAMA_HOST = "http://localhost:11434"


def _default_ollama_host() -> str:
    return os.environ.get("OLLAMA_HOST") or DEFAULT_OLLAMA_HOST


@dataclass(frozen=True)
class Config:
    input_video: Path
    source_lang: str = "ja"
    target_lang: str = "de"
    asr_model: str = "openai/whisper-large-v3"
    translation_model: str = "translategemma:12b"
    ollama_host: str = field(default_factory=_default_ollama_host)
    # "cuda" also selects the ROCm build of PyTorch.
    device: str = "cuda"
    output_dir: Path = Path("output")

    @property
    def audio_path(self) -> Path:
        return self.output_dir / f"{self.input_video.stem}.wav"

    @property
    def srt_path(self) -> Path:
        return self.output_dir / f"{self.input_video.stem}.{self.target_lang}.srt"

    @property
    def output_video(self) -> Path:
        return self.output_dir / f"{self.input_video.stem}.{self.target_lang}{self.input_video.suffix}"
