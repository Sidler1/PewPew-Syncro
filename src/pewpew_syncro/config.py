"""Pipeline configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_OLLAMA_HOST = "http://localhost:11434"
DEFAULT_PRESET = "best"
# "ctranslate2" runs Whisper through faster-whisper; ROCm always uses "transformers", see steps/asr.py.
ASR_BACKENDS = ("transformers", "ctranslate2")
VAD_EXTRAS = ("firered",)  # second voice detectors of the opt-in extra speech pass
DEFAULT_ASR_BACKEND = ASR_BACKENDS[0]
# What the translation context holds: the earlier lines with their translations, or the source lines only.
TRANSLATION_CONTEXT_MODES = ("translated", "source")
# The extras of the voice separation (separation-rocm, separation-cuda, separation-cpu), see separation.py.
SEPARATION_EXTRAS = ("rocm", "cuda", "cpu")
# The separation models: BandIt Plus (default) and the opt-in Bandit v2 `multi`, see separation.py.
SEPARATION_MODELS = ("bandit-plus", "bandit-v2-multi")
DEFAULT_SEPARATION_MODEL = SEPARATION_MODELS[0]
# Greedy decoding keeps VRAM use low; beams multiply the decoder cache.
# Batch sizes keep recognition below about 7 GiB, see docs/benchmarks/presets.md.
# Both translation models fit 8 GB with their KV cache; translategemma:12b does not and is opt-in.
PRESETS: dict[str, dict[str, str | int]] = {
    "best": {
        "asr_model": "openai/whisper-large-v3",
        "asr_num_beams": 1,
        "asr_batch_size": 4,
        "translation_model": "qwen3.5:9b",
    },
    "fast": {
        "asr_model": "openai/whisper-large-v3-turbo",
        "asr_num_beams": 1,
        "asr_batch_size": 8,
        "translation_model": "translategemma:4b",
    },
}


def _default_ollama_host() -> str:
    return os.environ.get("OLLAMA_HOST") or DEFAULT_OLLAMA_HOST


@dataclass(frozen=True)
class Config:
    input_video: Path
    source_lang: str = "ja"
    target_lang: str = "de"
    preset: str = DEFAULT_PRESET
    # None takes the value of the preset; __post_init__ replaces it with the resolved one.
    asr_model: str | None = None
    asr_num_beams: int | None = None
    asr_batch_size: int | None = None
    translation_model: str | None = None
    asr_backend: str = DEFAULT_ASR_BACKEND
    # Batched ctranslate2 only: decode spans that fail a guard again, span by span.
    asr_redecode: bool = False
    # Decode word timestamps, which splitting segments at speech gaps needs.
    asr_split_at_gaps: bool = False
    # Earlier lines passed to the translator as context, 0 = none.
    translation_context: int = 0
    translation_context_mode: str = TRANSLATION_CONTEXT_MODES[0]
    # False decodes fixed windows over the whole audio instead of the speech spans of the VAD.
    vad: bool = True
    # Silero VAD speech threshold (0 to 1, exclusive), padding around each span and shortest span kept, in ms.
    vad_threshold: float = 0.5
    vad_pad_ms: int = 30
    vad_min_speech_ms: int = 250
    # Speech spans at most this many seconds apart are decoded as one window, 0 = off.
    vad_merge_gap_s: float = 1.0
    # Opt-in: a second Silero pass at this lower threshold decodes the spans the first pass missed, None = off.
    vad_rescue_threshold: float | None = None
    # Opt-in: speech spans of this second detector (CPU) outside the first-pass windows are decoded like the rescue
    # spans, None = off.
    vad_extra: str | None = None
    ollama_host: str = field(default_factory=_default_ollama_host)
    # "cuda" also selects the ROCm build of PyTorch.
    device: str = "cuda"
    output_dir: Path = Path("output")
    # Optional file of fixed term translations, see glossary.py.
    glossary_path: Path | None = None
    # Series of the library at `library_path` whose glossary and character register the translation uses.
    series_id: int | None = None
    library_path: Path | None = None
    # Manual skip ranges (start, end) in seconds; they replace detected ranges of the same kind, see skip.py.
    skip_opening: tuple[float, float] | None = None
    skip_ending: tuple[float, float] | None = None
    # Opt-in: also write the voice and the background of the source-language audio as two stems, see separation.py.
    separate_voice: bool = False
    # Which separation extra the stems are made with; None takes the one that fits the installed torch.
    separation_extra: str | None = None
    # Which model separates; the web jobs keep the default.
    separation_model: str = DEFAULT_SEPARATION_MODEL

    def __post_init__(self) -> None:
        if self.preset not in PRESETS:
            raise ValueError(f"Unknown preset '{self.preset}'; choose one of: {', '.join(PRESETS)}.")
        if self.asr_backend not in ASR_BACKENDS:
            raise ValueError(f"Unknown ASR backend '{self.asr_backend}'; choose one of: {', '.join(ASR_BACKENDS)}.")
        if self.series_id is not None and self.library_path is None:
            raise ValueError("A series needs a library_path.")
        for name, value in PRESETS[self.preset].items():
            if getattr(self, name) is None:
                object.__setattr__(self, name, value)
        for name in ("asr_num_beams", "asr_batch_size"):
            if getattr(self, name) < 1:
                raise ValueError(f"{name} must be at least 1.")
        if self.translation_context < 0:
            raise ValueError("translation_context must not be negative.")
        if self.translation_context_mode not in TRANSLATION_CONTEXT_MODES:
            raise ValueError(
                f"Unknown translation_context_mode '{self.translation_context_mode}'; "
                f"choose one of: {', '.join(TRANSLATION_CONTEXT_MODES)}."
            )
        if not 0 < self.vad_threshold < 1:
            raise ValueError("vad_threshold must be between 0 and 1 (exclusive).")
        if self.vad_pad_ms < 0:
            raise ValueError("vad_pad_ms must not be negative.")
        if self.vad_min_speech_ms < 0:
            raise ValueError("vad_min_speech_ms must not be negative.")
        if not self.vad_merge_gap_s >= 0:  # also rejects NaN
            raise ValueError("vad_merge_gap_s must not be negative.")
        if self.vad_rescue_threshold is not None:
            if not 0 < self.vad_rescue_threshold < self.vad_threshold:
                raise ValueError("vad_rescue_threshold must be above 0 and below vad_threshold.")
            if not self.vad:
                raise ValueError("vad_rescue_threshold needs the VAD (vad).")
        if self.vad_extra is not None:
            if self.vad_extra not in VAD_EXTRAS:
                raise ValueError(f"Unknown vad_extra '{self.vad_extra}'; choose one of: {', '.join(VAD_EXTRAS)}.")
            if not self.vad:
                raise ValueError("vad_extra needs the VAD (vad).")
        if self.separation_extra is not None and self.separation_extra not in SEPARATION_EXTRAS:
            raise ValueError(
                f"Unknown separation_extra '{self.separation_extra}'; choose one of: {', '.join(SEPARATION_EXTRAS)}."
            )
        if self.separation_model not in SEPARATION_MODELS:
            raise ValueError(
                f"Unknown separation_model '{self.separation_model}'; choose one of: {', '.join(SEPARATION_MODELS)}."
            )

    @property
    def audio_path(self) -> Path:
        return self.output_dir / f"{self.input_video.stem}.wav"

    @property
    def srt_path(self) -> Path:
        return self.output_dir / f"{self.input_video.stem}.{self.target_lang}.srt"

    @property
    def source_srt_path(self) -> Path:
        return self.output_dir / f"{self.input_video.stem}.{self.source_lang}.srt"

    @property
    def voice_path(self) -> Path:
        return self.output_dir / f"{self.input_video.stem}.{self.source_lang}.voice.wav"

    @property
    def background_path(self) -> Path:
        return self.output_dir / f"{self.input_video.stem}.{self.source_lang}.background.wav"

    @property
    def output_video(self) -> Path:
        return self.output_dir / f"{self.input_video.stem}.{self.target_lang}{self.input_video.suffix}"
