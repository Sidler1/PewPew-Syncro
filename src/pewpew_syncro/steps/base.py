"""Step interface and the context passed between pipeline steps."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from pewpew_syncro.config import Config
from pewpew_syncro.skip import SkipRange
from pewpew_syncro.vocalization import SPEECH


@dataclass(frozen=True)
class Word:
    start: float
    end: float
    # As Whisper returns it, including any leading space.
    text: str


@dataclass(frozen=True)
class Segment:
    start: float
    end: float
    text: str
    # `speech` or `vocalization`, see vocalization.py; data without it is speech.
    kind: str = SPEECH
    # Word timestamps in video time; empty when none were decoded.
    words: tuple[Word, ...] = ()


@dataclass
class TranslateStats:
    """Counts of the translate step; `requests` are chat requests.

    The timings and token counts sum Ollama's reply fields over those requests, None when no reply had the field.
    """

    batches: int = 0
    half_retries: int = 0
    line_fallbacks: int = 0
    requests: int = 0
    load_seconds: float | None = None
    prompt_tokens: int | None = None
    prompt_seconds: float | None = None
    output_tokens: int | None = None
    output_seconds: float | None = None


@dataclass
class DecodeCounts:
    """What Whisper's generate did on the transformers path.

    `windows` are the windows of up to 30 s it decoded; one span can need more than one. `attempts` are
    its decoding calls, one per batch of windows and temperature. `fallback_windows` of the windows were
    decoded again at a temperature above 0.
    """

    windows: int = 0
    attempts: int = 0
    fallback_windows: int = 0


@dataclass
class AsrStats:
    """Spans of the transcribe step in seconds on the source timeline.

    `vad_spans` are the spans given to Whisper, from the VAD (merged if set) or fixed windows, skip ranges cut out;
    `empty_spans` are those of them that produced no text. `dropped_segments` and `shortened_segments`
    count what the hallucination filter removed or collapsed. `batch_size_used` is the ASR batch size
    that decoded the spans, lower than configured after a GPU out-of-memory. `load_seconds` is the time
    to load the Whisper model, `decode_seconds` the time to decode the spans, retries included.
    On the batched ctranslate2 path `silence_dropped_spans` lost all their segments as silence and
    `redecoded_spans` were decoded again by the span loop (only with `asr_redecode`); both are 0 on the other paths.
    `decode_counts` is None on ctranslate2, which does not count; a retry after out of memory starts it over.
    With the opt-in VAD rescue pass, `rescued_spans` are the extra windows it decoded and `rescued_segments` the
    segments of them that passed its guards and the hallucination filter. With the opt-in extra speech pass (`vad_extra`),
    `extra_found` are the speech spans of the second detector, `extra_spans` those of them decoded as extra windows
    (outside the first-pass and rescue windows) and `extra_segments` the segments of them kept by the same rules.
    All other figures are those of the first pass.
    """

    vad_spans: list[tuple[float, float]] = field(default_factory=list)
    empty_spans: list[tuple[float, float]] = field(default_factory=list)
    dropped_segments: int = 0
    shortened_segments: int = 0
    batch_size_used: int | None = None
    load_seconds: float | None = None
    decode_seconds: float | None = None
    silence_dropped_spans: int = 0
    redecoded_spans: int = 0
    decode_counts: DecodeCounts | None = None
    rescued_spans: int = 0
    rescued_segments: int = 0
    extra_found: int = 0
    extra_spans: int = 0
    extra_segments: int = 0


# The `SeparationStats` fields the pipeline sets after the worker; the worker does not print them.
PIPELINE_FIGURES = ("voice_rms_in_cues_db", "voice_warning")


@dataclass
class SeparationStats:
    """What the voice separation worker measured over its whole run, in seconds and GiB.

    The phases are the ffmpeg extraction, the model run (loading included) and the ffmpeg mix of the background.
    The VRAM peaks are None on the CPU. `peak_rss_gib` is that of the worker process.
    `seams` is, per stem (`voice`, `background`), one entry per join of two parts in order, each
    `{"seam_s": middle of the crossfade in seconds, "disagreement_db": 10 * log10(energy(tail - head) / energy(crossfaded
    overlap)) with a floor of -120, "max_abs_diff": largest |tail - head|}` of the two versions of the overlap before they
    are mixed; an empty list for a track that fits in one part, None when the worker did not report them.
    The pipeline sets the last two after the worker: `voice_rms_in_cues_db` is the RMS of the voice stem relative to
    the original track inside the subtitle cues (None when it could not be measured), `voice_warning` the warning text
    when that is below the threshold (None otherwise).
    """

    wall_seconds: float
    extract_seconds: float | None = None
    model_seconds: float | None = None
    mix_seconds: float | None = None
    peak_vram_reserved_gib: float | None = None
    peak_vram_allocated_gib: float | None = None
    peak_rss_gib: float | None = None
    seams: dict[str, list[dict[str, float]]] | None = None
    voice_rms_in_cues_db: float | None = None
    voice_warning: str | None = None


@dataclass
class PipelineContext:
    config: Config
    audio_path: Path | None = None
    segments: list[Segment] = field(default_factory=list)
    translated_segments: list[Segment] = field(default_factory=list)
    translate_stats: TranslateStats = field(default_factory=TranslateStats)
    asr_stats: AsrStats = field(default_factory=AsrStats)
    # Opening and ending ranges kept out of recognition and translation, set by the pipeline.
    skip_ranges: list[SkipRange] = field(default_factory=list)
    srt_path: Path | None = None
    output_video: Path | None = None
    # Intermediate files of optional steps (e.g. TTS, voice separation), by name.
    artifacts: dict[str, Path] = field(default_factory=dict)
    # Set by the voice separation step; None when it did not run or its figures were unreadable.
    separation_stats: SeparationStats | None = None


class Step(Protocol):
    name: str

    def run(self, context: PipelineContext) -> PipelineContext:
        """Do the step's work and return the updated context."""
        ...
