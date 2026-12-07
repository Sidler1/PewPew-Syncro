"""Run stage 1 (extract audio, transcribe, translate) or only its ASR on the fetched clips and measure it, or sweep the VAD.

With --episode the whole pipeline runs on one video without references and is only measured; with --vad-only it only sweeps the VAD on that video.
With --separation only the voice separation step runs on the clips and its stems are scored against the cues (docs/benchmarks/bench.md).
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import re
import resource
import sys
import tempfile
import threading
import time
import traceback
from collections.abc import Callable, Iterable, Iterator
from contextlib import AbstractContextManager, contextmanager, nullcontext
from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import partial
from pathlib import Path
from typing import Any

from pewpew_syncro import skip
from pewpew_syncro.benchmarks import separation_metrics
from pewpew_syncro.benchmarks.fetch import BENCHMARKS_DIR, CLIPS_DIR, DEFAULT_DEST
from pewpew_syncro.benchmarks.metrics import cer, chrf, parse_srt, timing_deviation
from pewpew_syncro.benchmarks.sysinfo import collect_system_info
from pewpew_syncro.benchmarks.vocal import (
    ANNOTATION_NAME,
    Annotated,
    VocalScore,
    parse_annotation,
    score_reference,
    score_segments,
)
from pewpew_syncro.cli import EXPECTED_ERRORS, add_model_options, model_options
from pewpew_syncro.config import DEFAULT_SEPARATION_MODEL, SEPARATION_EXTRAS, SEPARATION_MODELS, Config
from pewpew_syncro.pipeline import Pipeline, default_pipeline
from pewpew_syncro.separation import SeparateVoice, SeparationError, check_separation, detect_extra
from pewpew_syncro.separation_seams import check_part_sizes, seam_positions
from pewpew_syncro.separation_worker import OVERLAP_SECONDS, PART_SECONDS, extract_track
from pewpew_syncro.steps import asr
from pewpew_syncro.steps.asr import Transcribe, check_asr_model
from pewpew_syncro.steps.base import AsrStats, PipelineContext, Segment, SeparationStats, Step, TranslateStats
from pewpew_syncro.steps.ffmpeg import ExtractAudio
from pewpew_syncro.steps.subtitles import render_srt
from pewpew_syncro.steps.translate import TIMING_FIELDS
from pewpew_syncro.tools import _base_url, _get_json, _normalize_model, check_ffmpeg
from pewpew_syncro.vocalization import SPEECH

RESULTS_DIR = BENCHMARKS_DIR / "results"
REPO_ROOT = BENCHMARKS_DIR.parent
GLOSSARY_NAME = "glossary.txt"
OWN_VIDEO_SUFFIXES = (".mp4", ".mkv", ".webm")
GIB = 2**30
DEFAULT_VRAM_LIMIT_GB = 8.0
TRANSLATE_COLUMNS = {"batch": "batches", "half": "half_retries", "fb": "line_fallbacks", "req": "requests"}
ASR_STEPS = ("extract_audio", "transcribe")
STAGE_ONE = (*ASR_STEPS, "translate")
UNMATCHED_CLASSES = {"no VAD span": "no_vad_span", "span, empty text": "empty_span", "text, unmatched": "text_unmatched"}
FILTER_COUNTS = ("dropped", "shortened")  # segments the post-ASR hallucination filter removed or collapsed
GUARD_COUNTS = ("silence_dropped", "redecoded")  # spans the guards of the batched ctranslate2 path acted on
# The VAD windows fed to Whisper and, only with transformers, what its generate did with them.
ASR_COUNTS = ("vad_windows", "vad_window_seconds", "windows_decoded", "generate_attempts", "fallback_windows")
TORCH_STEPS = frozenset({"transcribe"})
OLLAMA_STEPS = frozenset({"translate"})
TORCH_SOURCE = "max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)"
VRAM_PARTS = ("allocated", "reserved", "device_used")
OLLAMA_SOURCE = "ollama /api/ps size_vram (maximum seen while polling during the step)"
OLLAMA_PARTS = ("size", "size_vram", "cpu")
POLL_INTERVAL_S = 0.5
EPISODE_S = 24 * 60
BLOCK_START = "===== PEWPEW BENCH REPORT ====="
BLOCK_END = "===== END REPORT ====="
EXCERPT_SECONDS = 20.0  # length of the listening excerpts of --separation
EXCERPT_DIR = "excerpts"
SEAM_WINDOW_S = 2.5  # the background of the two runs is compared this far either side of each seam
SEPARATION_METRICS = ("voice_leakage", "rms_ratio_db", "music_effects_loss_db", "leakage_floor", "voice_rms_in_cues_db")
SEPARATION_STAT_KEYS = (
    "wall_seconds", "extract_seconds", "model_seconds", "mix_seconds",
    "peak_vram_reserved_gib", "peak_vram_allocated_gib", "peak_rss_gib",
)
EPISODE_PRESETS = ("fast", "best")  # of --episode without --preset
REFERENCE_KEYS = ("cer", "chrf", "timing", "unmatched_cues", "vocalization")  # sections of an episode lack them
NOT_COMPARABLE_NOTE = "* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER"

PipelineFactory = Callable[[Config], Pipeline]
# Heading of the skip range lines of the VAD sweep and the episode run.
SKIP_NOTE = "skip ranges in effect (opening and ending, cut out before transcription; removed = merged seconds)"
MeterFactory = Callable[[str, Config], AbstractContextManager["Reading"]]


@dataclass
class Reading:
    """Peak VRAM of one step in bytes; None when it could not be measured.

    `parts` holds the readings behind a torch peak (see VRAM_PARTS).
    """

    source: str | None = None
    bytes: int | None = None
    parts: dict[str, int | None] = field(default_factory=dict)


@dataclass(frozen=True)
class StepResult:
    name: str
    seconds: float
    vram_bytes: int | None
    vram_source: str | None
    over_limit: bool
    vram_parts: dict[str, int | None] = field(default_factory=dict)
    peak_rss_mib: float | None = None  # of the process up to the end of the step, transcribe only

    @property
    def cpu_bytes(self) -> int:
        """Share of the Ollama model that ran on the CPU (size minus size_vram), 0 without offload."""
        return self.vram_parts.get("cpu") or 0

    @property
    def offload(self) -> bool:
        return self.cpu_bytes > 0


@dataclass(frozen=True)
class ClipInput:
    name: str
    video: Path
    ja: list[Segment]
    de: list[Segment]
    glossary: Path | None = None
    annotation: list[Annotated] = field(default_factory=list)
    cer_comparable: bool = True


@dataclass
class ClipResult:
    name: str
    steps: list[StepResult]
    ja_ref: str
    ja_hyp: str
    de_ref: str
    de_hyp: str
    timing: dict[str, Any] = field(default_factory=dict)
    translate: TranslateStats = field(default_factory=TranslateStats)
    vocal_reference: VocalScore | None = None
    vocal_asr: VocalScore | None = None
    audio_seconds: float | None = None
    unmatched_cues: dict[str, int] = field(default_factory=lambda: dict.fromkeys(UNMATCHED_CLASSES.values(), 0))
    asr_filter: dict[str, int] = field(default_factory=lambda: dict.fromkeys(FILTER_COUNTS, 0))
    asr_guards: dict[str, int] = field(default_factory=lambda: dict.fromkeys(GUARD_COUNTS, 0))
    asr_counts: dict[str, float | None] = field(default_factory=lambda: dict.fromkeys(ASR_COUNTS))
    asr_batch_size_used: int | None = None
    asr_load_seconds: float | None = None
    asr_decode_seconds: float | None = None
    cer_comparable: bool = True
    separation_stats: SeparationStats | None = None
    skip_ranges: list[skip.SkipRange] = field(default_factory=list)


def exceeds(vram_bytes: int | None, limit_bytes: int) -> bool:
    return vram_bytes is not None and vram_bytes > limit_bytes


def _cuda_torch() -> Any | None:
    """The torch module when a GPU (CUDA or ROCm build) is usable, else None."""
    try:
        import torch
    except ImportError:
        return None
    return torch if torch.cuda.is_available() else None


@contextmanager
def torch_peak(interval: float = POLL_INTERVAL_S) -> Iterator[Reading]:
    """Peak GPU memory of the block: the larger of torch's reserved peak and the device's used memory.

    The device value (total minus free) also counts the allocator's cache and other processes, so it
    is sampled while the block runs, like ollama_peak. Without a GPU every value stays None.
    """
    reading = Reading(TORCH_SOURCE, parts=dict.fromkeys(VRAM_PARTS))
    torch = _cuda_torch()
    if torch is None:
        yield reading
        return
    torch.cuda.reset_peak_memory_stats()
    stop = threading.Event()

    def sample() -> None:
        try:
            free, total = torch.cuda.mem_get_info()
        except RuntimeError:
            return
        reading.parts["device_used"] = max(reading.parts["device_used"] or 0, total - free)

    def poll() -> None:
        while True:
            sample()
            if stop.wait(interval):
                return

    thread = threading.Thread(target=poll, daemon=True)
    thread.start()
    try:
        yield reading
    finally:
        stop.set()
        thread.join()
        sample()
        reading.parts["allocated"] = torch.cuda.max_memory_allocated()
        reading.parts["reserved"] = torch.cuda.max_memory_reserved()
        reading.bytes = max(v for v in (reading.parts["reserved"], reading.parts["device_used"]) if v is not None)


def ollama_sizes(ps: dict, model: str) -> tuple[int, int] | None:
    """(size, size_vram) of the loaded model in an /api/ps answer, None when it is not loaded.

    A missing size counts as fully in VRAM.
    """
    wanted = _normalize_model(model)
    for entry in ps.get("models", []):
        if _normalize_model(entry.get("name") or entry.get("model") or "") == wanted:
            size_vram = int(entry.get("size_vram", 0))
            return int(entry.get("size", size_vram)), size_vram
    return None


def ollama_vram(ps: dict, model: str) -> int | None:
    """size_vram of the loaded model in an /api/ps answer, None when it is not loaded."""
    sizes = ollama_sizes(ps, model)
    return None if sizes is None else sizes[1]


@contextmanager
def ollama_peak(base: str, model: str, interval: float = POLL_INTERVAL_S) -> Iterator[Reading]:
    """Largest size_vram of `model` seen in /api/ps while the block runs, with its size and CPU share.

    The translation step unloads the model when it ends, so it must be read during the step.
    The parts hold the largest size, size_vram and CPU share (size minus size_vram) seen.
    """
    reading = Reading(OLLAMA_SOURCE)
    stop = threading.Event()

    def poll() -> None:
        while True:
            try:
                sizes = ollama_sizes(_get_json(f"{base}/api/ps"), model)
            except (OSError, ValueError):
                sizes = None
            if sizes is not None:
                size, size_vram = sizes
                reading.bytes = max(reading.bytes or 0, size_vram)
                for part, value in zip(OLLAMA_PARTS, (size, size_vram, max(0, size - size_vram))):
                    reading.parts[part] = max(reading.parts.get(part) or 0, value)
            if stop.wait(interval):
                return

    thread = threading.Thread(target=poll, daemon=True)
    thread.start()
    try:
        yield reading
    finally:
        stop.set()
        thread.join()


def vram_meter(step_name: str, config: Config) -> AbstractContextManager[Reading]:
    if step_name in TORCH_STEPS:
        return torch_peak()
    if step_name in OLLAMA_STEPS:
        return ollama_peak(_base_url(config.ollama_host), config.translation_model)
    return nullcontext(Reading())


def log_peak_rss(clip: str, when: str) -> float:
    """Log the process's peak RSS so far in MiB, flushed so that a killed run keeps it."""
    mib = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024  # KiB on Linux
    print(f"{clip}: peak RSS {when} transcribe {mib:.1f} MiB", file=sys.stderr, flush=True)
    sys.stdout.flush()
    return mib


class MeasuredStep:
    """Run another step and record its runtime and peak VRAM, for transcribe also the peak RSS."""

    def __init__(
        self,
        step: Step,
        results: list[StepResult],
        meter: MeterFactory,
        limit_bytes: int,
        clock: Callable[[], float] = time.perf_counter,
        keep: Callable[[PipelineContext], None] | None = None,
        clip: str = "-",
    ):
        self.step, self.results, self.meter = step, results, meter
        self.limit_bytes, self.clock, self.keep, self.clip = limit_bytes, clock, keep, clip
        self.name = step.name

    def run(self, context: PipelineContext) -> PipelineContext:
        log_rss = self.name == "transcribe"
        peak_rss = None
        if log_rss:
            log_peak_rss(self.clip, "before")
        try:
            with self.meter(self.name, context.config) as reading:
                start = self.clock()
                context = self.step.run(context)
                seconds = self.clock() - start
        finally:
            if log_rss:
                peak_rss = log_peak_rss(self.clip, "after")
        self.results.append(
            StepResult(
                self.name, seconds, reading.bytes, reading.source,
                exceeds(reading.bytes, self.limit_bytes), reading.parts, peak_rss,
            )
        )
        if self.keep:
            self.keep(context)
        return context


def write_hypothesis_srt(folder: Path, clip: str, context: PipelineContext, translate_only: bool = False) -> None:
    """Write the timed ja and de hypothesis of a clip to `folder`; an empty one is not written.

    The ja cues are the ASR segments, the de cues the translations plus the vocalizations, which the
    translation leaves as they are. Both keep their times and are not wrapped into pipeline cues.
    """
    vocalizations = [segment for segment in context.segments if segment.kind != SPEECH]
    cues = {
        "ja": [] if translate_only else context.segments,
        "de": sorted(context.translated_segments + vocalizations, key=lambda segment: segment.start)
        if context.translated_segments
        else [],
    }
    for lang, segments in cues.items():
        if segments:
            folder.mkdir(parents=True, exist_ok=True)
            (folder / f"{clip}.{lang}.srt").write_text(render_srt(segments), encoding="utf-8")


def _audio_seconds(path: Path | None) -> float | None:
    """Duration of the extracted WAV, None when there is none or it cannot be read."""
    if path is None:
        return None
    try:
        import soundfile

        return float(soundfile.info(str(path)).duration)
    except Exception:  # an unreadable file must not stop the run
        return None


def _join(segments: list[Segment]) -> str:
    return "\n".join(segment.text for segment in segments)


def _overlaps(a_start: float, a_end: float, b_start: float, b_end: float) -> bool:
    return min(a_end, b_end) > max(a_start, b_start)


def classify_unmatched(ref_cues: list[Segment], hyp_segments: list[Segment], stats: AsrStats) -> dict[str, int]:
    """Count the reference cues no ASR segment overlaps, by where the text got lost.

    `no_vad_span`: no VAD span overlaps the cue. `empty_span`: spans overlap it, but all of them
    produced no text. `text_unmatched`: an overlapping span produced text, yet no segment matches.
    """
    counts = dict.fromkeys(UNMATCHED_CLASSES.values(), 0)
    empty = set(stats.empty_spans)
    for cue in ref_cues:
        if any(_overlaps(cue.start, cue.end, seg.start, seg.end) for seg in hyp_segments):
            continue
        spans = [span for span in stats.vad_spans if _overlaps(cue.start, cue.end, *span)]
        if not spans:
            counts["no_vad_span"] += 1
        elif all(span in empty for span in spans):
            counts["empty_span"] += 1
        else:
            counts["text_unmatched"] += 1
    return counts


def asr_pipeline(config: Config) -> Pipeline:
    """The ASR steps with only their own checks, so Ollama is never asked."""
    return Pipeline([ExtractAudio(), Transcribe()], checks=[check_ffmpeg, partial(check_asr_model, config)])


def benchmark_clip(
    clip: ClipInput,
    config: Config,
    limit_bytes: int,
    build_pipeline: PipelineFactory | None = None,
    meter: MeterFactory = vram_meter,
    clock: Callable[[], float] = time.perf_counter,
    progress: Callable[[int, int, str], None] | None = None,
    translate_only: bool = False,
    srt_dir: Path | None = None,
    asr_only: bool = False,
) -> ClipResult:
    """Run the stage 1 steps of the pipeline on one clip and compare with its references.

    With `translate_only` only the translate step runs, on the clip's ja.srt cues; CER and timing
    then compare the reference with itself, and the vocalization score of the ASR is left out.
    With `asr_only` only the ASR steps run, by default those of `asr_pipeline`, and chrF is left out.
    With `srt_dir` the timed ja and de hypothesis is written there, also when a step fails.
    """
    with tempfile.TemporaryDirectory(prefix="pewpew-bench-") as scratch:
        clip_config = dataclasses.replace(
            config, input_video=clip.video, output_dir=Path(scratch), glossary_path=clip.glossary
        )
        build = build_pipeline or (asr_pipeline if asr_only else default_pipeline)
        pipeline = build(clip_config)
        steps: list[StepResult] = []
        wanted = ("translate",) if translate_only else ASR_STEPS if asr_only else STAGE_ONE
        latest: list[PipelineContext] = []
        measured = [
            MeasuredStep(step, steps, meter, limit_bytes, clock, latest.append, clip.name)
            for step in pipeline.steps
            if step.name in wanted
        ]
        context = PipelineContext(clip_config, segments=list(clip.ja) if translate_only else [])
        try:
            context = Pipeline(measured, [] if translate_only else pipeline.checks).run(context, progress)
        finally:
            if srt_dir is not None and latest:
                try:
                    write_hypothesis_srt(srt_dir, clip.name, latest[-1], translate_only)
                except OSError as err:
                    print(f"Subtitles of {clip.name} not written: {err}", file=sys.stderr)
        audio_seconds = _audio_seconds(context.audio_path)
    return ClipResult(
        name=clip.name,
        steps=steps,
        ja_ref=_join(clip.ja),
        ja_hyp=_join([segment for segment in context.segments if segment.kind == SPEECH]),
        de_ref="" if asr_only else _join(clip.de),  # without a reference chrF is n/a
        de_hyp=_join(context.translated_segments),
        timing=timing_deviation(clip.ja, context.segments),
        vocal_reference=score_reference(clip.annotation) if clip.annotation else None,
        vocal_asr=score_segments(clip.annotation, context.segments) if clip.annotation and not translate_only else None,
        audio_seconds=audio_seconds,
        unmatched_cues=classify_unmatched(clip.ja, context.segments, context.asr_stats),
        cer_comparable=clip.cer_comparable,
        **_run_stats(context, transcribed=not translate_only),
    )


def _asr_counts(stats: AsrStats) -> dict[str, float | None]:
    """The values of ASR_COUNTS of a transcribed run; None where the backend does not count."""
    decoded = stats.decode_counts
    return dict(zip(ASR_COUNTS, (
        len(stats.vad_spans),
        sum((end - start for start, end in stats.vad_spans), 0.0),
        decoded.windows if decoded else None,
        decoded.attempts if decoded else None,
        decoded.fallback_windows if decoded else None,
    )))


def _run_stats(context: PipelineContext, transcribed: bool = True) -> dict[str, Any]:
    """The ClipResult fields of a run that need no reference."""
    stats = context.asr_stats
    return {
        "asr_counts": _asr_counts(stats) if transcribed else dict.fromkeys(ASR_COUNTS),
        "translate": context.translate_stats,
        "asr_filter": {"dropped": stats.dropped_segments, "shortened": stats.shortened_segments},
        "asr_guards": {"silence_dropped": stats.silence_dropped_spans, "redecoded": stats.redecoded_spans},
        "asr_batch_size_used": stats.batch_size_used,
        "asr_load_seconds": stats.load_seconds,
        "asr_decode_seconds": stats.decode_seconds,
        "separation_stats": context.separation_stats,
        "skip_ranges": list(context.skip_ranges),
    }


def benchmark_episode(
    video: Path,
    config: Config,
    limit_bytes: int,
    output_dir: Path,
    build_pipeline: PipelineFactory | None = None,
    meter: MeterFactory = vram_meter,
    clock: Callable[[], float] = time.perf_counter,
    progress: Callable[[int, int, str], None] | None = None,
) -> ClipResult:
    """Run and measure every step of the pipeline on one video; its files are written to `output_dir`.

    There are no references, so the reference and hypothesis texts of the result stay empty.
    """
    episode_config = dataclasses.replace(config, input_video=video, output_dir=output_dir)
    pipeline = (build_pipeline or default_pipeline)(episode_config)
    steps: list[StepResult] = []
    measured = [MeasuredStep(step, steps, meter, limit_bytes, clock, clip=video.stem) for step in pipeline.steps]
    context = Pipeline(measured, pipeline.checks, pipeline.detectors).run(PipelineContext(episode_config), progress)
    return ClipResult(
        video.stem, steps, "", "", "", "", audio_seconds=_audio_seconds(context.audio_path), **_run_stats(context)
    )


@dataclass(frozen=True)
class VadResult:
    """What the speech spans of one VAD setting cover of a clip's references.

    In `annotation` a line is dropped when no span overlaps it. `cues` and `cues_without_span` are
    None for a video without reference subtitles.
    """

    cues: int | None
    cues_without_span: int | None
    spans: int
    span_seconds: float
    annotation: VocalScore | None = None
    audio_seconds: float | None = None
    skip_ranges: tuple[skip.SkipRange, ...] = ()  # the ranges cut out of the spans; the same for every setting of a clip

    def as_dict(self) -> dict[str, Any]:
        score = self.annotation
        return {
            "cues": self.cues,
            "cues_without_span": self.cues_without_span,
            "spans": self.spans,
            "span_seconds": round(self.span_seconds, 3),
            "audio_seconds": None if self.audio_seconds is None else round(self.audio_seconds, 3),
            "annotation": None if score is None else {
                "speech": score.speech,
                "speech_without_span": score.speech_without_text,
                "speech_false_drop_ratio": score.as_dict()["speech_false_drop_rate"],
                "vocalizations": score.vocalizations,
                "vocalizations_without_span": score.vocalizations_without_text,
                "vocalization_drop_ratio": score.as_dict()["vocalization_recall"],
            },
        }


def score_spans(clip: ClipInput, spans: list[tuple[float, float]], audio_seconds: float | None = None) -> VadResult:
    """Compare speech spans with the ja cues and, when there is one, the annotation of a clip.

    Without ja cues (an episode) there is nothing to compare: the cue counts are None, not 0.
    """
    unmatched = classify_unmatched(clip.ja, [], AsrStats(vad_spans=spans))
    segments = [Segment(start, end, "") for start, end in spans]
    return VadResult(
        cues=len(clip.ja) if clip.ja else None,
        cues_without_span=unmatched["no_vad_span"] if clip.ja else None,
        spans=len(spans),
        span_seconds=sum(end - start for start, end in spans),
        annotation=score_segments(clip.annotation, segments) if clip.annotation else None,
        audio_seconds=audio_seconds,
    )


def sum_vad(parts: list[VadResult]) -> VadResult:
    return VadResult(
        cues=_sum_known([p.cues for p in parts]),
        cues_without_span=_sum_known([p.cues_without_span for p in parts]),
        spans=sum(p.spans for p in parts),
        span_seconds=sum(p.span_seconds for p in parts),
        annotation=_sum_scores([p.annotation for p in parts if p.annotation]),
        audio_seconds=_sum_known([p.audio_seconds for p in parts]),
    )


def sweep_clip(clip: ClipInput, configs: list[Config], build_pipeline: PipelineFactory | None = None) -> list[VadResult]:
    """One result per config: the audio is extracted once, then only the VAD runs, on the CPU.

    The skip ranges are those Transcribe gets: the manual ranges of the config plus the detectors of the pipeline
    (`default_pipeline`, as in an episode run; one that needs a series finds nothing without it), cut out of the
    spans, so the counts cover the audio that is transcribed. They are kept in each result.
    """
    with tempfile.TemporaryDirectory(prefix="pewpew-bench-") as scratch:
        extract = dataclasses.replace(configs[0], input_video=clip.video, output_dir=Path(scratch))
        detectors = (build_pipeline or default_pipeline)(extract).detectors
        context = Pipeline([ExtractAudio()], detectors=detectors).run(PipelineContext(extract))
        audio = asr._read_audio(context.audio_path)
        spans = (asr.merge_spans(asr._speech_spans(audio, config), max_gap=config.vad_merge_gap_s) for config in configs)
        seconds = _audio_seconds(context.audio_path)
        ranges = tuple(context.skip_ranges)
        return [
            dataclasses.replace(score_spans(clip, skip.clip_spans(found, ranges), seconds), skip_ranges=ranges)
            for found in spans
        ]


def skip_section(ranges: Iterable[skip.SkipRange]) -> dict[str, Any]:
    """The skip ranges of a clip or episode for the report and the JSON, and the seconds they remove together.

    Times are seconds, rounded to 3 decimals. Overlapping ranges count once in `removed_seconds`.
    """
    ordered = sorted(ranges, key=lambda r: (r.start, r.end))
    removed, reached = 0.0, 0.0
    for r in ordered:
        removed += max(0.0, r.end - max(r.start, reached))
        reached = max(reached, r.end)
    return {
        "ranges": [
            {"kind": r.kind, "source": r.source, "start": round(r.start, 3), "end": round(r.end, 3)} for r in ordered
        ],
        "removed_seconds": round(removed, 3),
    }


def _skip_lines(sections: dict[str, dict[str, Any]]) -> list[str]:
    """One line per clip with its skip ranges (kind, source, start-end) and the seconds they removed."""
    lines = []
    for name, section in sections.items():
        ranges = ", ".join(f"{r['kind']} {r['source']} {r['start']:.1f}-{r['end']:.1f} s" for r in section["ranges"])
        lines.append(f"skip ranges {name}: {ranges or 'none'}; removed {section['removed_seconds']:.1f} s")
    return lines


def combine_timing(parts: list[dict[str, Any]]) -> dict[str, Any]:
    """Merge timing_deviation results: means weighted by matched cues, maxima of maxima."""
    matched = sum(part["matched"] for part in parts)

    def mean(key: str) -> float | None:
        return sum(p[key] * p["matched"] for p in parts if p["matched"]) / matched if matched else None

    def largest(key: str) -> float | None:
        return max((p[key] for p in parts if p[key] is not None), default=None)

    return {
        "mean_start": mean("mean_start"),
        "max_start": largest("max_start"),
        "mean_end": mean("mean_end"),
        "max_end": largest("max_end"),
        "matched": matched,
        "unmatched": sum(part["unmatched"] for part in parts),
    }


def _step_dict(result: StepResult) -> dict[str, Any]:
    return {
        "seconds": round(result.seconds, 3),
        "vram_bytes": result.vram_bytes,
        "vram_gib": None if result.vram_bytes is None else round(result.vram_bytes / GIB, 3),
        "vram_source": result.vram_source,
        **{f"vram_{part}_bytes": result.vram_parts.get(part) for part in VRAM_PARTS},
        "over_limit": result.over_limit,
        "ollama_size_bytes": result.vram_parts.get("size"),
        "ollama_size_vram_bytes": result.vram_parts.get("size_vram"),
        "cpu_bytes": result.cpu_bytes,
        "cpu_gib": round(result.cpu_bytes / GIB, 3),
        "offload": result.offload,
        "peak_rss_mib": None if result.peak_rss_mib is None else round(result.peak_rss_mib, 1),
    }


def aggregate_steps(per_clip: list[list[StepResult]]) -> list[StepResult]:
    """Sum runtime per step over the clips; VRAM, CPU share and RSS are the maximum, the limit flag is any."""
    merged: dict[str, StepResult] = {}
    for steps in per_clip:
        for step in steps:
            old = merged.get(step.name)
            if old is None:
                merged[step.name] = step
                continue
            vram = [v for v in (old.vram_bytes, step.vram_bytes) if v is not None]
            rss = [v for v in (old.peak_rss_mib, step.peak_rss_mib) if v is not None]
            parts = {
                part: max((v for v in (old.vram_parts.get(part), step.vram_parts.get(part)) if v is not None), default=None)
                for part in dict.fromkeys([*VRAM_PARTS, *old.vram_parts, *step.vram_parts])
            }
            merged[step.name] = StepResult(
                step.name,
                old.seconds + step.seconds,
                max(vram, default=None),
                old.vram_source or step.vram_source,
                old.over_limit or step.over_limit,
                parts,
                max(rss, default=None),
            )
    return list(merged.values())


def sum_translate(parts: list[TranslateStats]) -> TranslateStats:
    """Field by field; a timing is unknown when it is unknown in any part."""
    return TranslateStats(*(_sum_known([getattr(p, f.name) for p in parts]) for f in dataclasses.fields(TranslateStats)))


def _vocal_section(reference: VocalScore | None, asr: VocalScore | None) -> dict[str, Any] | None:
    """Vocalization recall and speech false-drop rate; `reference` is the classifier on the annotated text."""
    if reference is None:
        return None
    return {"reference": reference.as_dict(), "asr": asr.as_dict() if asr else None}


def _per_second(amount: float | None, seconds: float | None) -> float | None:
    """`amount` per second, for audio seconds the realtime factor; None when either is unknown or zero."""
    if amount is None or not seconds or seconds <= 0:
        return None
    return round(amount / seconds, 3)


def _translate_timing(stats: TranslateStats) -> dict[str, float | None]:
    """Ollama's summed load, prompt and output figures, with the derived output tokens per second."""
    values = {name: getattr(stats, name) for name in TIMING_FIELDS}
    return {
        **{name: None if value is None else round(value, 3) for name, value in values.items()},
        "output_tokens_per_second": _per_second(stats.output_tokens, stats.output_seconds),
    }


def _section(
    steps: list[StepResult],
    cer_value: float | None,
    chrf_value: float | None,
    timing: dict,
    translate: TranslateStats,
    vocal: dict[str, Any] | None,
    audio_seconds: float | None,
    unmatched_cues: dict[str, int],
    asr_filter: dict[str, int],
    asr_guards: dict[str, int],
    asr_counts: dict[str, float | None],
    asr_batch_size_used: int | None,
    asr_load_seconds: float | None,
    asr_decode_seconds: float | None,
) -> dict[str, Any]:
    seconds = {step.name: step.seconds for step in steps}
    total = sum(seconds.values())
    return {
        "cer": None if cer_value is None else round(cer_value, 4),
        "chrf": None if chrf_value is None else round(chrf_value, 2),
        "timing": timing,
        "unmatched_cues": unmatched_cues,
        "asr_filter": asr_filter,
        "asr_guards": asr_guards,
        "asr_counts": {key: None if value is None else round(value, 3) for key, value in asr_counts.items()},
        "asr_batch_size_used": asr_batch_size_used,
        "asr_load_seconds": None if asr_load_seconds is None else round(asr_load_seconds, 3),
        "asr_decode_seconds": None if asr_decode_seconds is None else round(asr_decode_seconds, 3),
        "translate": {name: getattr(translate, name) for name in TRANSLATE_COLUMNS.values()},
        "translate_timing": _translate_timing(translate),
        "vocalization": vocal,
        "seconds": round(total, 3),
        "audio_seconds": None if audio_seconds is None else round(audio_seconds, 3),
        "realtime": {
            "transcribe": _per_second(audio_seconds, asr_decode_seconds),
            "translate": _per_second(audio_seconds, seconds.get("translate")),
            "total": _per_second(audio_seconds, total),
        },
        "over_limit": any(step.over_limit for step in steps),
        "offload": any(step.offload for step in steps),
        "steps": {step.name: _step_dict(step) for step in steps},
    }


def clip_section(result: ClipResult) -> dict[str, Any]:
    section = _section(
        result.steps,
        cer(result.ja_ref, result.ja_hyp),
        chrf(result.de_ref, result.de_hyp) if result.de_ref else None,
        result.timing,
        result.translate,
        _vocal_section(result.vocal_reference, result.vocal_asr),
        result.audio_seconds,
        result.unmatched_cues,
        result.asr_filter,
        result.asr_guards,
        result.asr_counts,
        result.asr_batch_size_used,
        result.asr_load_seconds,
        result.asr_decode_seconds,
    )
    return {**section, "cer_comparable": result.cer_comparable}


def episode_section(result: ClipResult) -> dict[str, Any]:
    """The section of an episode: that of a clip without the values that need a reference."""
    section = _section(
        result.steps, None, None, {}, result.translate, None, result.audio_seconds, {},
        result.asr_filter, result.asr_guards, result.asr_counts, result.asr_batch_size_used,
        result.asr_load_seconds, result.asr_decode_seconds,
    )
    section = {key: value for key, value in section.items() if key not in REFERENCE_KEYS}
    return {**section, "skip": skip_section(result.skip_ranges)}


def _sum_scores(scores: list[VocalScore]) -> VocalScore | None:
    return sum(scores[1:], scores[0]) if scores else None


def _sum_known(values: list[float | None]) -> float | None:
    """The sum, or None when any value is unknown."""
    return None if any(value is None for value in values) else sum(values)


def total_section(results: list[ClipResult]) -> dict[str, Any]:
    """Totals over all clips; CER and chrF are computed over the concatenated texts.

    Clips marked as not comparable on CER are left out of the CER, which is None without another one.
    Clips without a German reference are left out of chrF; vocalization counts are summed over the
    clips that have an annotation. Audio, ASR load and ASR decode seconds are summed only when every
    clip has them, so the realtime factors are total audio over total processing seconds.
    """
    german = [r for r in results if r.de_ref]
    comparable = [r for r in results if r.cer_comparable]
    asr = _sum_scores([r.vocal_asr for r in results if r.vocal_asr])
    return _section(
        aggregate_steps([r.steps for r in results]),
        cer("\n".join(r.ja_ref for r in comparable), "\n".join(r.ja_hyp for r in comparable)) if comparable else None,
        chrf("\n".join(r.de_ref for r in german), "\n".join(r.de_hyp for r in german)) if german else None,
        combine_timing([r.timing for r in results]),
        sum_translate([r.translate for r in results]),
        _vocal_section(_sum_scores([r.vocal_reference for r in results if r.vocal_reference]), asr),
        _sum_known([r.audio_seconds for r in results]),
        {key: sum(r.unmatched_cues[key] for r in results) for key in UNMATCHED_CLASSES.values()},
        {key: sum(r.asr_filter[key] for r in results) for key in FILTER_COUNTS},
        {key: sum(r.asr_guards[key] for r in results) for key in GUARD_COUNTS},
        {key: _sum_known([r.asr_counts[key] for r in results]) for key in ASR_COUNTS},
        min((r.asr_batch_size_used for r in results if r.asr_batch_size_used is not None), default=None),
        _sum_known([r.asr_load_seconds for r in results]),
        _sum_known([r.asr_decode_seconds for r in results]),
    )


def backend_info(config: Config) -> dict[str, Any]:
    """Which torch build and GPU ran the benchmark, and which Ollama model translated."""
    info: dict[str, Any] = {
        "torch": None, "torch_hip": None, "torch_cuda": None, "gpu": None,
        "ollama_model": config.translation_model, "ollama_host": config.ollama_host,
    }
    try:
        import torch

        info.update(torch=torch.__version__, torch_hip=torch.version.hip, torch_cuda=torch.version.cuda)
        if torch.cuda.is_available():
            info["gpu"] = torch.cuda.get_device_name(0)
    except Exception:  # a broken torch or GPU must not stop the report
        pass
    return info


def build_report(
    config: Config,
    limit_gb: float,
    results: list[ClipResult],
    skipped: dict[str, str],
    failed: dict[str, str],
    backend: dict[str, Any],
    timestamp: datetime,
    glossary: bool = False,
    translate_only: bool = False,
    system: dict[str, str] | None = None,
    asr_only: bool = False,
) -> dict[str, Any]:
    settings = dataclasses.asdict(config)
    for per_clip in ("input_video", "output_dir", "glossary_path", "series_id", "library_path"):
        del settings[per_clip]
    total = total_section(results) if results else None
    # Without a GPU in torch, speech recognition falls back to the CPU whatever `device` asks for.
    asr_device = None if translate_only else config.device if backend.get("gpu") else "cpu"
    return {
        "timestamp": timestamp.isoformat(timespec="seconds"),
        "settings": {**settings, "asr_device": asr_device, "glossary": glossary, "translate_only": translate_only, "asr_only": asr_only, "vram_limit_gb": limit_gb, "vram_unit": "GiB (2^30 bytes)"},
        "backend": backend,
        "system": system or {},
        "clips": {result.name: clip_section(result) for result in results},
        "total": total,
        "skipped": skipped,
        "failed": failed,
        "over_limit": bool(total and total["over_limit"]),
        "offload": bool(total and total["offload"]),
    }


def build_episode_report(
    video: Path,
    config: Config,
    limit_gb: float,
    results: list[ClipResult],
    failed: dict[str, str],
    backend: dict[str, Any],
    timestamp: datetime,
    system: dict[str, str] | None = None,
) -> dict[str, Any]:
    """The report of one preset on one episode; `results` is empty when the episode failed."""
    report = build_report(config, limit_gb, [], {}, failed, backend, timestamp, system=system)
    sections = {result.name: episode_section(result) for result in results}
    if config.separate_voice:  # n/a (None) when the worker's figures were unreadable
        for result in results:
            stats = result.separation_stats
            sections[result.name]["separation"] = None if stats is None else dataclasses.asdict(stats)
    total = next(iter(sections.values()), None)
    return {
        **report,
        "mode": "episode",
        "episode": video.name,
        "clips": sections,
        "total": total,
        "over_limit": bool(total and total["over_limit"]),
        "offload": bool(total and total["offload"]),
    }


def _is_episode(report: dict[str, Any]) -> bool:
    return report.get("mode") == "episode"


def format_table(header: list[str], rows: list[list[str]]) -> str:
    """Aligned text table; the first column is left-aligned, the others right-aligned."""
    table = [header, *rows]
    widths = [max(len(row[i]) for row in table) for i in range(len(header))]
    lines = [
        "  ".join(cell.ljust(w) if i == 0 else cell.rjust(w) for i, (cell, w) in enumerate(zip(row, widths)))
        for row in table
    ]
    return "\n".join(lines)


def _pair(timing: dict, mean_key: str, max_key: str) -> str:
    if timing["mean_start"] is None:
        return "n/a"
    return f"{timing[mean_key]:.2f}/{timing[max_key]:.2f}"


def _rate(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.3f}"


def _cer_cell(section: dict[str, Any]) -> str:
    """The CER, marked with * for a clip that is not comparable on it."""
    mark = "" if section.get("cer_comparable", True) else "*"
    return _rate(section["cer"]) + mark


def _not_comparable_line(reports: list[dict[str, Any]]) -> str:
    """The footnote of the * marks; empty without any."""
    marked = any(not s["cer_comparable"] for r in reports for s in r["clips"].values())
    return NOT_COMPARABLE_NOTE if marked else ""


def _seconds_cell(value: float | None) -> str:
    return "unknown" if value is None else f"{value:.1f}"


def _speed_table(sections: dict[str, dict[str, Any]], asr_only: bool) -> str:
    rows = [
        [
            name, *(_seconds_cell(s[key]) for key in ("audio_seconds", "asr_load_seconds", "asr_decode_seconds")),
            _seconds_cell(s["realtime"]["transcribe"]),
            "n/a" if asr_only else _seconds_cell(s["realtime"]["translate"]),
            _seconds_cell(s["realtime"]["total"]),
        ]
        for name, s in sections.items()
    ]
    return format_table(["clip", "audio_s", "asr_load_s", "asr_decode_s", "rt_transcribe", "rt_translate", "rt_total"], rows)


def _count_cell(value: int | None) -> str:
    return "unknown" if value is None else str(value)


def _timing_table(sections: dict[str, dict[str, Any]], asr_only: bool) -> str:
    header = ["clip", "translate_s", "load_s", "prompt_tok", "prompt_s", "output_tok", "output_s", "output_tok/s"]
    if asr_only:
        return format_table(header, [[name, *["n/a"] * (len(header) - 1)] for name in sections])
    rows = []
    for name, section in sections.items():
        timing = section["translate_timing"]
        rows.append([
            name, _step_cell(section, "translate", "seconds"), _seconds_cell(timing["load_seconds"]),
            _count_cell(timing["prompt_tokens"]), _seconds_cell(timing["prompt_seconds"]),
            _count_cell(timing["output_tokens"]), _seconds_cell(timing["output_seconds"]),
            _seconds_cell(timing["output_tokens_per_second"]),
        ])
    return format_table(header, rows)


def _unmatched_table(sections: dict[str, dict[str, Any]]) -> str:
    rows = [[name, *(str(s["unmatched_cues"][key]) for key in UNMATCHED_CLASSES.values())] for name, s in sections.items()]
    return format_table(["clip", *UNMATCHED_CLASSES], rows)


def _counts_table(sections: dict[str, dict[str, Any]], group: str, keys: tuple[str, ...]) -> str:
    rows = [[name, *(str(s[group][key]) for key in keys)] for name, s in sections.items()]
    return format_table(["clip", *keys], rows)


def _asr_counts_table(sections: dict[str, dict[str, Any]]) -> str:
    def cell(value: float | None) -> str:
        if value is None:
            return "n/a"
        return f"{value:.1f}" if isinstance(value, float) else str(value)

    rows = [[name, *(cell(s["asr_counts"][key]) for key in ASR_COUNTS)] for name, s in sections.items()]
    return format_table(["clip", *ASR_COUNTS], rows)


def _fallback_size(report: dict[str, Any], section: dict[str, Any] | None) -> int | None:
    """The lower ASR batch size a GPU out-of-memory forced in a section, None without a fallback."""
    used = section["asr_batch_size_used"] if section else None
    return used if used is not None and used < report["settings"]["asr_batch_size"] else None


def _fallback_line(report: dict[str, Any]) -> str:
    """Which clips were transcribed with a lower batch size than configured; empty without any."""
    configured = report["settings"]["asr_batch_size"]
    clips = [
        f"{name} {configured} -> {size}"
        for name, section in report["clips"].items()
        if (size := _fallback_size(report, section)) is not None
    ]
    if not clips:
        return ""
    return f"ASR batch size lowered after GPU out of memory (transcribe time and VRAM include the failed attempts): {', '.join(clips)}"


def _batch_cell(report: dict[str, Any]) -> str:
    """The configured ASR batch size, with the smallest one used when a clip fell back."""
    size = _fallback_size(report, report["total"])
    configured = str(report["settings"]["asr_batch_size"])
    return configured if size is None else f"{configured} (fallback {size})"


def _episode_minutes(total: dict[str, Any] | None) -> float | None:
    """Minutes to process a 24-minute episode at the measured total realtime factor."""
    factor = total["realtime"]["total"] if total else None
    return EPISODE_S / factor / 60 if factor else None


def _vocal_cells(scores: dict[str, Any]) -> list[str]:
    return [
        str(scores["vocalizations"]), _rate(scores["vocalization_recall"]),
        str(scores["speech"]), _rate(scores["speech_false_drop_rate"]),
    ]


def _step_rows(report: dict[str, Any], name: str, section: dict[str, Any]) -> list[list[str]]:
    """Runtime, peak memory and flags of every step of a section."""
    flag = f"!! >{report['settings']['vram_limit_gb']:g}GB"
    rows = []
    for step, values in section["steps"].items():
        rss = "n/a" if values["peak_rss_mib"] is None else f"{values['peak_rss_mib']:.0f}"
        vram = "n/a" if values["vram_gib"] is None else f"{values['vram_gib']:.2f}"
        flags = [flag] if values["over_limit"] else []
        if values["offload"]:
            flags.append(f"!! offload {values['cpu_gib']:.2f}GiB on CPU")
        rows.append([name, step, f"{values['seconds']:.1f}", rss, vram, " ".join(flags)])
    return rows


def _steps_table(rows: list[list[str]]) -> str:
    return format_table(["clip", "step", "time s", "peak RSS MiB", "VRAM GiB", ""], rows)


def _stats_tables(sections: dict[str, dict[str, Any]]) -> str:
    return f"ASR filter: segments dropped and shortened\n{_counts_table(sections, 'asr_filter', FILTER_COUNTS)}\n\nASR guards of the batched ctranslate2 path: spans dropped as silence and decoded again\n{_counts_table(sections, 'asr_guards', GUARD_COUNTS)}\n\nASR counts: VAD windows fed to Whisper; windows decoded, generate attempts and windows retried at temperature > 0 (transformers only, n/a with ctranslate2)\n{_asr_counts_table(sections)}"


def _runtime_tables(sections: dict[str, dict[str, Any]], asr_only: bool) -> str:
    return f"Ollama timings of translation, summed over its chat requests\n{_timing_table(sections, asr_only)}\n\nrealtime factor = audio seconds / step seconds (rt_transcribe: audio seconds / asr_decode_s)\n{_speed_table(sections, asr_only)}"


def _separation_table(sections: dict[str, dict[str, Any]]) -> str:
    """Runtime and peak memory measured inside the voice separation worker, n/a where it gave none."""

    def cell(value: float | None, digits: int) -> str:
        return "n/a" if value is None else f"{value:.{digits}f}"

    keys = [
        ("wall_seconds", 1), ("extract_seconds", 1), ("model_seconds", 1), ("mix_seconds", 1),
        ("peak_vram_reserved_gib", 2), ("peak_vram_allocated_gib", 2), ("peak_rss_gib", 2),
    ]
    rows = [
        [name, *(cell((section["separation"] or {}).get(key), digits) for key, digits in keys)]
        for name, section in sections.items()
        if "separation" in section
    ]
    header = ["clip", "total s", "extract s", "model s", "mix s", "VRAM reserved GiB", "VRAM allocated GiB", "peak RAM GiB"]
    return f"voice separation (worker process; VRAM n/a on the CPU)\n{format_table(header, rows)}"


def _format_episode(report: dict[str, Any]) -> str:
    """The console output of an episode report: runtime and memory per step, no scores."""
    sections = report["clips"]
    rows = []
    for name, section in sections.items():
        rows += [*_step_rows(report, name, section), [name, "total", f"{section['seconds']:.1f}", "", "", ""]]
    counts = format_table(
        ["clip", *TRANSLATE_COLUMNS],
        [[name, *(str(s["translate"][key]) for key in TRANSLATE_COLUMNS.values())] for name, s in sections.items()],
    )
    preset = "\n".join(filter(None, [f"preset: {report['settings']['preset']}", _fallback_line(report)]))
    text = f"{preset}\n\n{_steps_table(rows)}\n\ntranslation counts\n{counts}\n\n{_stats_tables(sections)}\n\n{_runtime_tables(sections, False)}"
    if any("separation" in s for s in sections.values()):
        text += f"\n\n{_separation_table(sections)}"
    skipped = {name: s["skip"] for name, s in sections.items() if "skip" in s}
    return f"{text}\n\n{SKIP_NOTE}\n" + "\n".join(_skip_lines(skipped)) if skipped else text


def format_report(report: dict[str, Any]) -> str:
    """The console output of a report: the preset, metrics per clip, then runtime and memory per step."""
    if _is_episode(report):
        return _format_episode(report)
    sections = {**report["clips"]}
    if report["total"]:
        sections["TOTAL"] = report["total"]
    asr_only = report["settings"]["asr_only"]
    metric_rows = [
        [
            name, _cer_cell(s), "n/a" if s["chrf"] is None else f"{s['chrf']:.1f}",
            _pair(s["timing"], "mean_start", "max_start"), _pair(s["timing"], "mean_end", "max_end"),
            str(s["timing"]["unmatched"]), f"{s['seconds']:.1f}",
            *("n/a" if asr_only else str(s["translate"][key]) for key in TRANSLATE_COLUMNS.values()),
        ]
        for name, s in sections.items()
    ]
    metrics = format_table(
        ["clip", "CER", "chrF", "start dev mean/max s", "end dev mean/max s", "unmatched", "time s", *TRANSLATE_COLUMNS],
        metric_rows,
    )
    steps = _steps_table([row for name, section in sections.items() for row in _step_rows(report, name, section)])
    heading = [f"preset: {report['settings']['preset']}", _fallback_line(report), _not_comparable_line([report])]
    preset = "\n".join(filter(None, heading))
    text = f"{preset}\n\n{metrics}\n\nunmatched cues by cause\n{_unmatched_table(sections)}\n\n{_stats_tables(sections)}\n\n{steps}\n\n{_runtime_tables(sections, asr_only)}"
    vocal_rows = [
        [name, source, *_vocal_cells(scores)]
        for name, section in sections.items()
        if section["vocalization"]
        for source, scores in section["vocalization"].items()
        if scores
    ]
    if vocal_rows:
        header = ["clip", "source", "vocalizations", "recall", "speech", "false-drop"]
        text += f"\n\n{format_table(header, vocal_rows)}"
    return text


@dataclass
class Crash:
    """An unexpected error: where it happened and its traceback."""

    preset: str
    clip: str
    step: str
    trace: str


@dataclass
class PresetRun:
    config: Config
    results: list[ClipResult] = field(default_factory=list)
    failed: dict[str, str] = field(default_factory=dict)
    started: bool = False
    srt_dir: Path | None = None


class Position:
    """Progress callback that remembers the preset, clip and step being run, for the crash report."""

    def __init__(self) -> None:
        self.preset = self.clip = self.step = "-"

    def __call__(self, number: int, total: int, name: str) -> None:
        self.step = name
        print(f"[{number}/{total}] {name}", file=sys.stderr, flush=True)


def _step_cell(total: dict[str, Any], step: str, key: str) -> str:
    values = total["steps"].get(step)
    if values is None or values[key] is None:
        return "n/a"
    return f"{values[key]:.1f}" if key == "seconds" else f"{values[key]:.2f}"


def _offloaded(total: dict[str, Any], step: str) -> bool:
    return bool(total["steps"].get(step, {}).get("offload"))


def _clip_cell(section: dict[str, Any] | None) -> str:
    if section is None:
        return "n/a"
    return f"{_cer_cell(section)} / {'n/a' if section['chrf'] is None else format(section['chrf'], '.1f')}"


def _episode_line(report: dict[str, Any]) -> str:
    """Derived line: minutes per 24-minute episode, from the measured total realtime factor."""
    minutes = _episode_minutes(report["total"])
    factor = report["total"]["realtime"]["total"]
    value = "unknown" if minutes is None else f"{minutes:.1f}"
    basis = "unknown" if factor is None else f"{factor:.1f}"
    scope = ", ASR only" if report["settings"]["asr_only"] else ""
    return f"{report['settings']['preset']}: minutes per 24-min episode {value} (derived: 24 min / measured total realtime factor {basis}{scope})"


def _models_table(reports: list[dict[str, Any]]) -> str:
    models = [
        [
            r["settings"]["preset"], str(r["settings"]["asr_model"]),
            "n/a" if r["settings"]["asr_only"] else str(r["settings"]["translation_model"]),
            str(r["settings"]["asr_num_beams"]), _batch_cell(r),
        ]
        for r in reports
    ]
    return format_table(["Preset", "ASR model", "Translation model", "Beams", "Batch"], models)


def _vram_cells(total: dict[str, Any]) -> list[str]:
    """Peak VRAM of transcription and translation, the latter marked when Ollama offloaded."""
    offload = " (CPU offload)" if _offloaded(total, "translate") else ""
    return [_step_cell(total, "transcribe", "vram_gib"), _step_cell(total, "translate", "vram_gib") + offload]


def _episode_summary(reports: list[dict[str, Any]]) -> str:
    """Models and runtime tables of the presets on an episode."""
    parts = [_models_table(reports)]
    done = [r for r in reports if r["total"]]
    if done:
        header = [
            "Preset", "audio_s", "ASR runtime (s)", "Translation runtime (s)", "Total runtime (s)", "rt_total",
            "Peak VRAM ASR (GiB)", "Peak VRAM translation (GiB)", "Ollama offload",
        ]
        rows = [
            [
                r["settings"]["preset"], _seconds_cell(r["total"]["audio_seconds"]),
                _step_cell(r["total"], "transcribe", "seconds"), _step_cell(r["total"], "translate", "seconds"),
                f"{r['total']['seconds']:.1f}", _seconds_cell(r["total"]["realtime"]["total"]),
                *_vram_cells(r["total"]), "yes" if r["offload"] else "no",
            ]
            for r in done
        ]
        parts += [format_table(header, rows), "\n".join(_episode_line(r) for r in done)]
    return "\n\n".join(parts)


def _summary_tables(reports: list[dict[str, Any]]) -> str:
    """Models and results tables with the columns of docs/benchmarks/presets.md."""
    parts = [_models_table(reports)]
    done = [r for r in reports if r["total"]]
    if done:
        header = [
            "Preset", "CER", "chrF", "ASR runtime (s)", "Translation runtime (s)", "Total runtime (s)",
            "Peak VRAM ASR (GiB)", "Peak VRAM translation (GiB)",
        ]
        rows = [
            [
                r["settings"]["preset"], _cer_cell(r["total"]),
                "n/a" if r["total"]["chrf"] is None else f"{r['total']['chrf']:.1f}",
                _step_cell(r["total"], "transcribe", "seconds"), _step_cell(r["total"], "translate", "seconds"),
                f"{r['total']['seconds']:.1f}", *_vram_cells(r["total"]),
            ]
            for r in done
        ]
        parts.append(format_table(header, rows))
        names = list(dict.fromkeys(name for r in done for name in r["clips"]))
        clip_rows = [
            [name, *(_clip_cell(r["clips"].get(name)) for r in done)] for name in names
        ] + [["TOTAL", *(_clip_cell(r["total"]) for r in done)]]
        per_clip = format_table(["Clip", *(r["settings"]["preset"] for r in done)], clip_rows)
        parts.append("\n".join(filter(None, ["CER / chrF per clip", per_clip, _not_comparable_line(done)])))
        parts.append("\n".join(_episode_line(r) for r in done))
    return "\n\n".join(parts)


def _vad_line(settings: dict[str, Any]) -> str:
    if not settings["vad"]:
        return f"VAD: off (vad false), fixed windows of up to {asr.MAX_SPAN_SECONDS} s"
    gap = settings["vad_merge_gap_s"]
    merge = f", merge gap {gap:g} s" if gap else ""
    shortest = f", min speech {settings['vad_min_speech_ms']} ms"
    return f"VAD: threshold {settings['vad_threshold']}, pad {settings['vad_pad_ms']} ms (vad true){merge}{shortest}"


def display_path(path: Path | str) -> str:
    """A path as the report shows it: relative to the repository root, else with the home folder as `~`, else as is."""
    given = Path(path)
    if not given.is_absolute():
        return str(path)
    for root, mark in ((REPO_ROOT, ""), (Path.home(), "~")):
        try:
            rest = given.relative_to(root).as_posix()
        except ValueError:
            continue
        if not mark:
            return rest
        return mark if rest == "." else f"{mark}/{rest}"
    return str(path)


def redact_paths(text: str) -> str:
    """`text` with the absolute repository prefix removed and the home prefix written as `~`."""
    for root, mark in ((REPO_ROOT, ""), (Path.home(), "~")):
        prefix = root.as_posix().rstrip("/")
        if prefix:
            text = re.sub(re.escape(prefix) + r"/", f"{mark}/" if mark else "", text)
            text = re.sub(re.escape(prefix) + r"(?![\w.\-/])", mark or ".", text)
    return text


def _commit_lines(system: dict[str, str]) -> list[str]:
    modified = system.get("modified")
    return [f"commit: {system.get('commit') or 'unknown'}", *([f"modified: {modified}"] if modified else [])]


def render_report(
    system: dict[str, str],
    reports: list[dict[str, Any]],
    files: list[Path] = (),
    notes: list[str] = (),
    crash: Crash | None = None,
    subtitle_folders: list[Path] = (),
) -> str:
    """The one block a run ends with: settings, machine, result tables, skipped and failed clips, JSON."""

    def info(key: str) -> str:
        return system.get(key) or "unknown"

    failed = [(r["settings"]["preset"], clip, why) for r in reports for clip, why in r["failed"].items()]
    status = "CRASHED" if crash else "completed with failed clips" if failed else "ok"
    episode = reports[0]["episode"] if reports and _is_episode(reports[0]) else None
    lines = [
        BLOCK_START,
        f"status: {status}",
        *_commit_lines(system),
        f"date: {info('date')}",
        f"presets: {', '.join(r['settings']['preset'] for r in reports) or 'unknown'}",
        _vad_line(reports[0]["settings"]) if reports else "VAD: unknown",
        *(["mode: ASR only (no translation, no Ollama)"] if reports and reports[0]["settings"]["asr_only"] else []),
        *([f"mode: episode {episode} (full pipeline, no references, output not scored)"] if episode else []),
        f"GPU: {info('gpu')}, VRAM {info('vram_total')}",
        f"torch: {info('torch')} (HIP {info('torch_hip')}, CUDA {info('torch_cuda')}), system ROCm {info('rocm')} (/opt/rocm, not the torch HIP)",
        f"env: {info('env')}",
        f"CPU: {info('cpu_model')}, cores {info('cpu_cores')}, RAM {info('ram_total')}",
        f"OS: {info('os')}",
        f"Ollama: {info('ollama')}",
    ]
    if reports:
        lines += ["", _episode_summary(reports) if episode else _summary_tables(reports)]
    for report in reports:
        if report["clips"]:
            lines += ["", format_report(report)]
    skipped = {clip: why for r in reports[:1] for clip, why in r["skipped"].items()}
    problems = [f"skipped {clip}: {why}" for clip, why in skipped.items()]
    problems += [f"failed {preset}/{clip}: {why}" for preset, clip, why in failed]
    if problems:
        lines += ["", *problems]
    if crash:
        lines += [
            "", f"CRASH in preset {crash.preset}, clip {crash.clip}, step {crash.step}; results above are partial.",
            crash.trace.rstrip(),
        ]
    lines += ["", *notes, *(f"Results: {display_path(path)}" for path in files), *(f"Subtitles: {display_path(path)}/" for path in subtitle_folders), "", "result JSON (one line per preset):"]
    lines += [json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in reports]
    lines.append(BLOCK_END)
    return "\n".join(lines)


def build_vad_report(
    configs: list[Config],
    results: dict[str, list[VadResult]],
    skipped: dict[str, str],
    failed: dict[str, str],
    timestamp: datetime,
    system: dict[str, str],
    episode: str | None = None,
) -> dict[str, Any]:
    """The result of a VAD sweep; every list of settings is in the order of `configs`.

    `episode` is the file name of the video of an episode sweep, which has no reference subtitles.
    """

    def rows(parts: list[VadResult]) -> list[dict[str, Any]]:
        return [
            {
                "vad_threshold": c.vad_threshold, "vad_pad_ms": c.vad_pad_ms, "vad_min_speech_ms": c.vad_min_speech_ms,
                "vad_merge_gap_s": c.vad_merge_gap_s, **part.as_dict(),
            }
            for c, part in zip(configs, parts, strict=True)
        ]

    return {
        "timestamp": timestamp.isoformat(timespec="seconds"),
        "mode": "vad_only",
        **({"episode": episode} if episode else {}),
        "system": system,
        "clips": {name: rows(parts) for name, parts in results.items()},
        "total": rows([sum_vad(list(parts)) for parts in zip(*results.values())]) if results else [],
        "skip": {name: skip_section(parts[0].skip_ranges) for name, parts in results.items()},
        "skipped": skipped,
        "failed": failed,
    }


def render_vad_report(
    report: dict[str, Any], files: list[Path] = (), notes: list[str] = (), crash: Crash | None = None
) -> str:
    """The one block a VAD sweep ends with: machine, result tables, skipped and failed clips, JSON."""
    system = report["system"]

    def info(key: str) -> str:
        return system.get(key) or "unknown"

    def count(value: int | None) -> str:
        return "n/a" if value is None else str(value)

    sections = {**report["clips"], **({"TOTAL": report["total"]} if report["total"] else {})}
    rows, annotated = [], []
    for name, settings in sections.items():
        for values in settings:
            key = [
                name, f"{values['vad_threshold']:g}", str(values["vad_pad_ms"]), str(values["vad_min_speech_ms"]),
                f"{values['vad_merge_gap_s']:g}",
            ]
            rows.append([
                *key, count(values["cues"]), count(values["cues_without_span"]), str(values["spans"]),
                f"{values['span_seconds']:.1f}", _seconds_cell(values["audio_seconds"]),
            ])
            score = values["annotation"]
            if score:
                annotated.append([
                    *key, str(score["speech"]), str(score["speech_without_span"]), _rate(score["speech_false_drop_ratio"]),
                    str(score["vocalizations"]), str(score["vocalizations_without_span"]), _rate(score["vocalization_drop_ratio"]),
                ])
    status = "CRASHED" if crash else "completed with failed clips" if report["failed"] else "ok"
    lines = [
        BLOCK_START,
        f"status: {status}",
        "mode: VAD only (CPU, no ASR, no translation)",
        *([f"episode: {report['episode']} (no references: cues n/a)"] if report.get("episode") else []),
        *_commit_lines(system),
        f"date: {info('date')}",
        f"CPU: {info('cpu_model')}, cores {info('cpu_cores')}, RAM {info('ram_total')}",
        f"OS: {info('os')}",
    ]
    if rows:
        header = ["clip", "threshold", "pad ms", "min speech ms", "gap s", "cues", "cues without span", "spans", "span s", "audio s"]
        lines += ["", format_table(header, rows)]
    if annotated:
        header = [
            "clip", "threshold", "pad ms", "min speech ms", "gap s",
            "speech", "no span", "false-drop", "vocalizations", "no span", "drop ratio",
        ]
        lines += ["", "annotated lines without a span", format_table(header, annotated)]
    if report.get("skip"):
        lines += ["", SKIP_NOTE, *_skip_lines(report["skip"])]
    problems = [f"skipped {clip}: {why}" for clip, why in report["skipped"].items()]
    problems += [f"failed {clip}: {why}" for clip, why in report["failed"].items()]
    if problems:
        lines += ["", *problems]
    if crash:
        lines += ["", f"CRASH in clip {crash.clip}; results above are partial.", crash.trace.rstrip()]
    lines += ["", *notes, *(f"Results: {display_path(path)}" for path in files), "", "result JSON (one line):"]
    lines.append(json.dumps(report, ensure_ascii=False, separators=(",", ":")))
    lines.append(BLOCK_END)
    return "\n".join(lines)


def _clip_video(folder: Path, media_dir: Path) -> Path:
    """The fetched cut of a clip, else the one video file kept in the clip's own folder."""
    cut = media_dir / folder.name / "clip.mkv"
    own = sorted(path for path in folder.iterdir() if path.suffix in OWN_VIDEO_SUFFIXES)
    return cut if cut.is_file() or len(own) != 1 else own[0]


def find_clips(
    clips_dir: Path,
    media_dir: Path,
    only: list[str] | None = None,
    use_glossary: bool = False,
    translate_only: bool = False,
    asr_only: bool = False,
) -> tuple[list[ClipInput], dict[str, str]]:
    """Clips with a video and a non-empty ja.srt, and why the others are skipped.

    A clip needs de.srt too, unless `asr_only` or it has a `vocalizations.tsv` annotation (then chrF
    is n/a). With `use_glossary` a clip's glossary.txt is attached when it exists. With
    `translate_only` the video is not needed.
    """
    found, skipped = [], {}
    for metadata in sorted(clips_dir.glob("*/metadata.json")):
        name = metadata.parent.name
        if only and name not in only:
            continue
        video = _clip_video(metadata.parent, media_dir)
        refs = {}
        for lang in ("ja", "de"):
            path = metadata.parent / f"{lang}.srt"
            refs[lang] = parse_srt(path.read_text(encoding="utf-8")) if path.is_file() else []
        annotation_path = metadata.parent / ANNOTATION_NAME
        annotation = parse_annotation(annotation_path.read_text(encoding="utf-8")) if annotation_path.is_file() else []
        needed = ("ja",) if annotation or asr_only else ("ja", "de")
        if not translate_only and not video.is_file():
            skipped[name] = f"not fetched (<media>/{video.relative_to(media_dir).as_posix()} missing); run pewpew-syncro-fetch-clips"
        elif any(not refs[lang] for lang in needed):
            missing = [f"{lang}.srt" for lang in needed if not refs[lang]]
            skipped[name] = f"{' and '.join(missing)} missing or empty"
        else:
            glossary = metadata.parent / GLOSSARY_NAME
            comparable = json.loads(metadata.read_text(encoding="utf-8")).get("cer_comparable", True)
            found.append(
                ClipInput(
                    name, video, refs["ja"], refs["de"], glossary if use_glossary and glossary.is_file() else None,
                    annotation, comparable,
                )
            )
    return found, skipped


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pewpew-syncro-bench",
        description="Benchmark transcription and translation on the fetched clips.",
    )
    add_model_options(parser, several_presets=True)
    parser.set_defaults(presets=None)
    defaults = Config(input_video=Path())
    parser.add_argument(
        "--vad-threshold", type=float, nargs="+", default=[defaults.vad_threshold], metavar="P",
        help=f"Silero VAD speech threshold, 0 to 1 exclusive; several with --vad-only (default: {defaults.vad_threshold})",
    )
    parser.add_argument(
        "--vad-pad-ms", type=int, nargs="+", default=[defaults.vad_pad_ms], metavar="MS",
        help=f"padding around each speech span in ms; several with --vad-only (default: {defaults.vad_pad_ms})",
    )
    parser.add_argument(
        "--vad-min-speech-ms", type=int, nargs="+", default=[defaults.vad_min_speech_ms], metavar="MS",
        help=f"drop speech spans shorter than this in ms; several with --vad-only (default: {defaults.vad_min_speech_ms})",
    )
    parser.add_argument(
        "--vad-merge-gap-s", type=float, nargs="+", default=[defaults.vad_merge_gap_s], metavar="S",
        help=f"merge speech spans at most S seconds apart, 0 = off; several with --vad-only (default: {defaults.vad_merge_gap_s})",
    )
    chosen = parser.add_mutually_exclusive_group()
    chosen.add_argument("--clips", nargs="+", metavar="NAME", help="benchmark only these clips")
    chosen.add_argument(
        "--episode", type=Path, metavar="FILE",
        help=f"run the whole pipeline on this video instead of the clips and measure it, without references; presets default to {' and '.join(EPISODE_PRESETS)}; with --vad-only only the VAD runs, on the CPU",
    )
    parser.add_argument("--media", type=Path, default=DEFAULT_DEST, help="folder of the fetched clips (default: %(default)s)")
    parser.add_argument("--output", type=Path, help="JSON result file (default: benchmarks/results/<timestamp>.json)")
    parser.add_argument(
        "--glossary", action=argparse.BooleanOptionalAction, default=False,
        help="use each clip's glossary.txt in the translation prompt (default: off)",
    )
    only = parser.add_mutually_exclusive_group()
    only.add_argument(
        "--translate-only", action="store_true",
        help="skip audio and ASR; translate each clip's ja.srt cues (no fetched media needed)",
    )
    only.add_argument(
        "--asr-only", action="store_true",
        help="run only audio extraction and ASR; Ollama is neither needed nor asked",
    )
    only.add_argument(
        "--vad-only", action="store_true",
        help="run only the VAD on the CPU, for every combination of the --vad-* value lists",
    )
    only.add_argument(
        "--separation", action="store_true",
        help="run only the voice separation step on the clips with a ja.srt and score the stems against the cues "
        "(voice leakage, RMS ratio, music and effects loss); writes 20 s listening excerpts next to the result file",
    )
    parser.add_argument(
        "--seam-part-seconds", type=float, metavar="N",
        help="with --separation: separate each clip a second time in parts of N seconds and compare it with the normal "
        "run (metric deltas, background difference around the seams, a 20 s excerpt at the first seam)",
    )
    parser.add_argument(
        "--seam-overlap-seconds", type=float, metavar="S",
        help=f"with --seam-part-seconds: overlap of the parts, crossfaded (default: {OVERLAP_SECONDS:g})",
    )
    parser.add_argument(
        "--separate-voice", action="store_true",
        help="with --episode: also run the voice separation step (needs a separation extra) and report its runtime and peak memory",
    )
    parser.add_argument(
        "--separation-extra", choices=SEPARATION_EXTRAS,
        help="extra of the separation environment (default: from the installed torch)",
    )
    parser.add_argument(
        "--separation-model", choices=SEPARATION_MODELS, default=DEFAULT_SEPARATION_MODEL,
        help="voice separation model, with --separation or --episode --separate-voice; bandit-v2-multi needs its weights "
        "fetched first with `pewpew-syncro-fetch-models --separation-model bandit-v2-multi` (default: %(default)s)",
    )
    parser.add_argument("--vram-limit-gb", type=float, default=DEFAULT_VRAM_LIMIT_GB, help="flag steps above this peak VRAM in GiB (default: %(default)s)")
    parser.add_argument("--fail-over-limit", action="store_true", help="exit with 1 when a step is above the VRAM limit or Ollama offloads to the CPU")
    return parser


def _run(args: argparse.Namespace, runs: list[PresetRun], skipped: dict[str, str], notes: list[str], where: Position) -> int:
    """Benchmark every preset on every clip or on the episode.

    Expected errors fail a clip, anything else propagates.
    """
    if args.episode:
        inputs = {args.episode.stem: args.episode}
    else:
        clips, found_skipped = find_clips(CLIPS_DIR, args.media, args.clips, args.glossary, args.translate_only, args.asr_only)
        skipped.update(found_skipped)
        inputs = {clip.name: clip for clip in clips}
    if not inputs:
        notes.append("No clip to benchmark.")
        return 1
    limit_bytes = int(args.vram_limit_gb * GIB)
    for run in runs:
        run.started = True
        where.preset = run.config.preset
        for name, item in inputs.items():
            where.clip, where.step = name, "checks"
            print(f"{where.preset}: {name}", file=sys.stderr, flush=True)
            try:
                if args.episode:
                    result = benchmark_episode(item, run.config, limit_bytes, run.srt_dir, meter=vram_meter, progress=where)
                else:
                    result = benchmark_clip(
                        item, run.config, limit_bytes,
                        build_pipeline=asr_pipeline if args.asr_only else default_pipeline, meter=vram_meter,
                        progress=where, translate_only=args.translate_only, srt_dir=run.srt_dir, asr_only=args.asr_only,
                    )
                run.results.append(result)
            except EXPECTED_ERRORS as err:
                run.failed[name] = redact_paths(str(err))
                print(f"Error in {name}: {err}", file=sys.stderr)
    return 0


def _result_base(output: Path | None, now: datetime) -> Path:
    return output or RESULTS_DIR / f"{now:%Y%m%dT%H%M%SZ}.json"


def _write_results(reports: list[dict[str, Any]], output: Path | None, now: datetime, notes: list[str]) -> list[Path]:
    """Write one JSON file per report; a file that cannot be written is noted, not raised."""
    files = []
    for report in reports:
        path = _result_base(output, now)
        if len(reports) > 1:
            path = path.with_name(f"{path.stem}-{report['settings']['preset']}{path.suffix}")
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            files.append(path)
        except OSError as err:
            notes.append(f"Result file {display_path(path)} not written: {redact_paths(str(err))}")
    return files


def _vad_only(args: argparse.Namespace, configs: list[Config]) -> int:
    """Sweep the VAD settings over the clips or the episode; expected errors fail it, anything else ends the sweep."""
    now = datetime.now(timezone.utc)
    results: dict[str, list[VadResult]] = {}
    skipped: dict[str, str] = {}
    failed: dict[str, str] = {}
    notes: list[str] = []
    crash, name = None, "-"
    try:
        if args.episode:
            clips = [ClipInput(args.episode.stem, args.episode, [], [])]  # no references
        else:
            clips, found_skipped = find_clips(CLIPS_DIR, args.media, args.clips)
            skipped.update(found_skipped)
        if not clips:
            notes.append("No clip to benchmark.")
        for clip in clips:
            name = clip.name
            print(f"vad: {name}", file=sys.stderr, flush=True)
            try:
                results[name] = sweep_clip(clip, configs)
            except EXPECTED_ERRORS as err:
                failed[name] = redact_paths(str(err))
                print(f"Error in {name}: {err}", file=sys.stderr)
    except (Exception, KeyboardInterrupt):
        crash = Crash("-", name, "vad", redact_paths(traceback.format_exc()))
    system = {k: redact_paths(v) for k, v in collect_system_info(ollama=False).items()}
    report = build_vad_report(configs, results, skipped, failed, now, system, args.episode.name if args.episode else None)
    if crash:
        report["crash"] = dataclasses.asdict(crash)
    files = _write_results([report], args.output, now, notes)
    print(render_vad_report(report, files, notes, crash), flush=True)
    return 1 if crash or failed or not results else 0


def excerpt_offset(cues: list[tuple[float, float]], duration: float) -> float:
    """Start of the listening excerpt: the start of the first cue (0 without cues), kept so that it fits the clip."""
    first = cues[0][0] if cues else 0.0
    return max(0.0, min(first, duration - EXCERPT_SECONDS))


def write_excerpts(folder: Path, name: str, offset: float, rate: int, stems: dict[str, Any]) -> dict[str, str]:
    """Write `EXCERPT_SECONDS` (or what the clip has left) from `offset` of each signal as `<folder>/<name>.<kind>.wav`.

    Returns the file names of the kinds relative to the folder's parent, which holds the result file.
    """
    import soundfile

    folder.mkdir(parents=True, exist_ok=True)
    first, last = round(offset * rate), round((offset + EXCERPT_SECONDS) * rate)
    written = {}
    for kind, signal in stems.items():
        path = folder / f"{name}.{kind}.wav"
        soundfile.write(str(path), signal[first:last], rate, subtype="FLOAT")
        written[kind] = f"{folder.name}/{path.name}"
    return written


def _stem_metrics(
    background: Any, voice: Any, mix: Any, rate: int, cues: list[tuple[float, float]], duration: float
) -> dict[str, Any]:
    """The metrics of one pair of stems; leakage and its floor on the whole background stem, one VAD run for both.

    `leakage_floor` is the same judge outside the cues, `voice_rms_in_cues_db` the voice stem against the mix inside them.
    """
    outside = separation_metrics.complement_intervals(cues, duration)
    spans = separation_metrics.silero_speech_spans(background, rate)

    def judge(signal: Any, sample_rate: int) -> list[tuple[float, float]]:
        return spans

    return {
        "voice_leakage": separation_metrics.voice_leakage(background, rate, cues, vad=judge),
        "rms_ratio_db": separation_metrics.rms_ratio_db(background, mix, rate, cues),
        "music_effects_loss_db": separation_metrics.music_effects_loss_db(mix, background, rate, outside),
        "leakage_floor": separation_metrics.leakage_floor(background, rate, cues, vad=judge),
        "voice_rms_in_cues_db": separation_metrics.voice_rms_in_cues_db(voice, mix, rate, cues),
    }


def seam_excerpt_offset(seam: float, duration: float) -> float:
    """Start of the 20 s excerpt centred on `seam`, kept inside the clip."""
    return max(0.0, min(seam - EXCERPT_SECONDS / 2, duration - EXCERPT_SECONDS))


def max_seam_index(seam_diffs: list[float | None]) -> int | None:
    """Index of the seam with the largest background difference (the first of equal ones); None if none is known."""
    known = [(diff, index) for index, diff in enumerate(seam_diffs) if diff is not None]
    if not known:
        return None
    largest = max(diff for diff, _ in known)
    return min(index for diff, index in known if diff == largest)


def max_seam_excerpt(
    seams_s: list[float], seam_diffs: list[float | None], duration_s: float, length_s: float = EXCERPT_SECONDS
) -> float | None:
    """Start of the excerpt centred on the seam with the largest background difference, kept inside the clip.

    None without seams or when the largest difference is at the first seam (the `background_seam1` excerpt covers
    it). The start is computed like that of `seam_excerpt_offset`.
    """
    index = max_seam_index(seam_diffs[: len(seams_s)])
    if index is None or index == 0:
        return None
    return max(0.0, min(seams_s[index] - length_s / 2, duration_s - length_s))


def _seam_comparison(
    one_part: Any, parted: Any, voices: tuple[Any, Any], mix: Any, rate: int, cues: list[tuple[float, float]],
    duration: float, part_seconds: float, overlap_seconds: float, parted_stats: dict[str, Any],
) -> dict[str, Any]:
    """The fields of a clip's `seam` block: both runs' metrics, their deltas and the background difference at the seams.

    `voices` are the voice stems of the one-part and of the parted run.
    """
    baseline = _stem_metrics(one_part, voices[0], mix, rate, cues, duration)
    split = _stem_metrics(parted, voices[1], mix, rate, cues, duration)
    seams = seam_positions(duration, part_seconds, overlap_seconds)
    differences = separation_metrics.max_seam_difference(one_part, parted, rate, seams, SEAM_WINDOW_S)
    return {
        "part_seconds": part_seconds,
        "overlap_seconds": overlap_seconds,
        "one_part": baseline,
        "parted": {**split, "wall_seconds": parted_stats.get("wall_seconds")},
        "delta": separation_metrics.metric_deltas(split, baseline, SEPARATION_METRICS),
        "seams_s": seams,
        "max_background_difference": differences,
        "max_background_difference_overall": separation_metrics.overall_seam_difference(differences),
    }


def separate_clip(
    clip: ClipInput, config: Config, excerpt_folder: Path, seam: tuple[float, float] | None = None
) -> dict[str, Any]:
    """Run the separation step on one clip and score the stems against the cues of its ja.srt.

    The step is the one of the pipeline (its worker process, parts and stats); the mix is the same extracted track
    the worker separates, so both are aligned with the video. Leakage is measured on the whole background stem
    and counted inside the cues; the RMS ratio inside the cues, the loss outside them.
    With `seam` = (part seconds, overlap seconds) the worker runs a second time with those parts and the clip's row gets
    a `seam` block comparing that run with the normal one, and a 20 s excerpt of the parted background at the first seam (and one at
    the seam with the largest background difference, unless that is the first).
    """
    import soundfile

    def read_stem(context: PipelineContext, rate: int, kind: str) -> Any:
        stem, stem_rate = soundfile.read(str(context.artifacts[kind]), dtype="float32", always_2d=True)
        if stem_rate != rate:
            raise SeparationError(f"The {kind} stem has {stem_rate} Hz, the extracted track {rate} Hz.")
        return stem

    parted = parted_voice = parted_stats = None
    with tempfile.TemporaryDirectory(prefix="pewpew-bench-") as scratch:
        clip_config = dataclasses.replace(config, input_video=clip.video, output_dir=Path(scratch))
        context = SeparateVoice().run(PipelineContext(clip_config))
        mix_path = Path(scratch) / "mix.wav"
        extract_track(check_ffmpeg(), clip.video, mix_path, config.source_lang)
        mix, rate = soundfile.read(str(mix_path), dtype="float32", always_2d=True)
        background, voice = read_stem(context, rate, "background"), read_stem(context, rate, "voice")
        if seam:
            parted_config = dataclasses.replace(clip_config, output_dir=Path(scratch) / "parted")
            parted_step = SeparateVoice(["--part-seconds", f"{seam[0]:g}", "--overlap-seconds", f"{seam[1]:g}"])
            parted_context = parted_step.run(PipelineContext(parted_config))
            parted, parted_voice = read_stem(parted_context, rate, "background"), read_stem(parted_context, rate, "voice")
            parted_stats = dataclasses.asdict(parted_context.separation_stats) if parted_context.separation_stats else {}
    duration = len(mix) / rate
    cues = separation_metrics.merge_intervals(((cue.start, cue.end) for cue in clip.ja), duration)
    offset = excerpt_offset(cues, duration)
    stats = dataclasses.asdict(context.separation_stats) if context.separation_stats else {}
    row = {
        "audio_seconds": round(duration, 3),
        "cues": len(cues),
        "cue_seconds": round(separation_metrics.total_seconds(cues), 3),
        **_stem_metrics(background, voice, mix, rate, cues, duration),
        **{key: stats.get(key) for key in SEPARATION_STAT_KEYS},
        "excerpt_start_s": round(offset, 3),
        "excerpts": write_excerpts(excerpt_folder, clip.name, offset, rate, {"mix": mix, "background": background}),
    }
    if parted is not None:
        row["seam"] = _seam_comparison(
            background, parted, (voice, parted_voice), mix, rate, cues, duration, *seam, parted_stats
        )
        if row["seam"]["seams_s"]:
            first = seam_excerpt_offset(row["seam"]["seams_s"][0], duration)
            row["seam"]["excerpt_start_s"] = round(first, 3)
            row["seam"]["excerpt"] = write_excerpts(
                excerpt_folder, clip.name, first, rate, {"background_seam1": parted}
            )["background_seam1"]
            largest = max_seam_index(row["seam"]["max_background_difference"])
            peak = max_seam_excerpt(row["seam"]["seams_s"], row["seam"]["max_background_difference"], duration)
            row["seam"]["max_seam_index"] = None if largest is None else largest + 1  # 1-based like background_seamN
            row["seam"]["max_seam_s"] = None if largest is None else row["seam"]["seams_s"][largest]
            row["seam"]["max_excerpt_start_s"] = None if peak is None else round(peak, 3)
            if peak is not None:
                row["seam"]["max_excerpt"] = write_excerpts(
                    excerpt_folder, clip.name, peak, rate, {"background_seam_max": parted}
                )["background_seam_max"]
    return row


def _mean(values: list[float | None]) -> float | None:
    known = [value for value in values if value is not None]
    return sum(known) / len(known) if known else None


def _max(values: list[float | None]) -> float | None:
    known = [value for value in values if value is not None]
    return max(known) if known else None


def separation_total(clips: dict[str, dict[str, Any]]) -> dict[str, Any] | None:
    """The TOTAL row: the metrics are means over the clips, audio and runtime sums, the peaks maxima."""
    if not clips:
        return None
    rows = list(clips.values())
    wall = [row["wall_seconds"] for row in rows]
    return {
        "clips": len(rows),
        "audio_seconds": sum(row["audio_seconds"] for row in rows),
        "cues": sum(row["cues"] for row in rows),
        **{key: _mean([row[key] for row in rows]) for key in SEPARATION_METRICS},
        "wall_seconds": None if None in wall else sum(wall),
        "peak_vram_reserved_gib": _max([row["peak_vram_reserved_gib"] for row in rows]),
        "peak_vram_allocated_gib": _max([row["peak_vram_allocated_gib"] for row in rows]),
        "peak_rss_gib": _max([row["peak_rss_gib"] for row in rows]),
    }


def build_separation_report(
    config: Config,
    results: dict[str, dict[str, Any]],
    skipped: dict[str, str],
    failed: dict[str, str],
    timestamp: datetime,
    system: dict[str, str],
    seam: tuple[float, float] | None = None,
) -> dict[str, Any]:
    """The result of a separation run; the excerpt paths in it are relative to the folder of the result file.

    `seam` = (part seconds, overlap seconds) of the comparison run adds its settings; without it no key is added.
    """
    return {
        "timestamp": timestamp.isoformat(timespec="seconds"),
        "mode": "separation",
        "settings": {
            "separation_extra": config.separation_extra or detect_extra(),
            **({} if config.separation_model == DEFAULT_SEPARATION_MODEL else {"separation_model": config.separation_model}),
            "language": config.source_lang,
            "part_seconds": PART_SECONDS,
            "overlap_seconds": OVERLAP_SECONDS,
            "excerpt_seconds": EXCERPT_SECONDS,
            **({} if seam is None else {
                "seam_part_seconds": seam[0], "seam_overlap_seconds": seam[1], "seam_window_seconds": SEAM_WINDOW_S,
            }),
        },
        "system": system,
        "clips": results,
        "total": separation_total(results),
        "skipped": skipped,
        "failed": failed,
    }


def _seam_lines(report: dict[str, Any]) -> list[str]:
    """The seam comparison of a run with --seam-part-seconds: a table of both runs and their deltas, the seams."""
    settings = report["settings"]

    def cell(value: float | None, digits: int, sign: bool = False) -> str:
        return "n/a" if value is None else f"{value:{'+' if sign else ''}.{digits}f}"

    first_three = (("voice_leakage", 3), ("rms_ratio_db", 1), ("music_effects_loss_db", 1))
    floor_and_voice = (("leakage_floor", 3), ("voice_rms_in_cues_db", 1))
    rows, seam_lines, max_lines = [], [], []
    for name, clip in report["clips"].items():
        seam = clip["seam"]
        one, split, delta = seam["one_part"], seam["parted"], seam["delta"]
        rows.append([
            name,
            *(cell(one[key], digits) for key, digits in first_three),
            *(cell(split[key], digits) for key, digits in first_three),
            *(cell(delta[key], digits, True) for key, digits in first_three),
            *(cell(one[key], digits) for key, digits in floor_and_voice),
            *(cell(split[key], digits) for key, digits in floor_and_voice),
            *(cell(delta[key], digits, True) for key, digits in floor_and_voice),
            str(len(seam["seams_s"])), cell(seam["max_background_difference_overall"], 4),
        ])
        pairs = ", ".join(
            f"{position:g} s: {difference:.4f}"
            for position, difference in zip(seam["seams_s"], seam["max_background_difference"], strict=True)
        )
        seam_lines.append(f"seams {name} (position: max background difference): {pairs or 'none, the clip fits in one part'}")
        if seam.get("max_seam_index") is not None:
            where = f"seam {seam['max_seam_index']} at {seam['max_seam_s']:g} s"
            if seam.get("max_excerpt_start_s") is None:
                max_lines.append(f"seam_max excerpt {name}: the largest difference is at the first seam, seam1 covers it; no seam_max file")
            else:
                max_lines.append(
                    f"seam_max excerpt {name}: the largest difference is at {where}, "
                    f"{EXCERPT_DIR}/{name}.background_seam_max.wav from {seam['max_excerpt_start_s']:g} s"
                )
    header = [
        "clip", "leakage 1p", "RMS dB 1p", "loss dB 1p", "leakage parted", "RMS dB parted", "loss dB parted",
        "leakage delta", "RMS dB delta", "loss dB delta",
        "leak_floor 1p", "voice_dB 1p", "leak_floor parted", "voice_dB parted", "leak_floor delta", "voice_dB delta",
        "seams", "max seam diff",
    ]
    return [
        "",
        (
            f"seam comparison: each clip separated again in parts of {settings['seam_part_seconds']:g} s with "
            f"{settings['seam_overlap_seconds']:g} s overlap (parted) against the normal run (1p: parts of "
            f"{settings['part_seconds']:g} s, so one part for shorter clips)"
        ),
        format_table(header, rows), "",
        (
            "delta: parted minus 1p; leak_floor and voice_dB as in the table above; max seam diff: largest absolute sample difference of the two background stems "
            f"within {settings['seam_window_seconds']:g} s either side of a seam (full scale = 1.0)"
        ),
        *seam_lines,
        (
            f"seam excerpt: {settings['excerpt_seconds']:g} s of the parted background centred on the first seam as "
            f"{EXCERPT_DIR}/<clip>.background_seam1.wav"
        ),
        (
            "seam_max excerpt: the same, centred on the seam with the largest difference as "
            f"{EXCERPT_DIR}/<clip>.background_seam_max.wav, written only when that seam is not the first"
        ),
        *max_lines,
    ]


def _separation_model_name(settings: dict[str, Any]) -> str:
    """The model of a separation report; reports without a `separation_model` setting are BandIt Plus runs."""
    return "Bandit v2 multi" if settings.get("separation_model") == "bandit-v2-multi" else "BandIt Plus"


def render_separation_report(
    report: dict[str, Any], files: list[Path] = (), notes: list[str] = (), crash: Crash | None = None
) -> str:
    """The one block a separation run ends with: machine, result table, skipped and failed clips, JSON."""
    system, settings = report["system"], report["settings"]

    def info(key: str) -> str:
        return system.get(key) or "unknown"

    def cell(value: float | None, digits: int) -> str:
        return "n/a" if value is None else f"{value:.{digits}f}"

    sections = {**report["clips"], **({"TOTAL": report["total"]} if report["total"] else {})}
    rows = [
        [
            name, cell(values["audio_seconds"], 1), str(values["cues"]), cell(values["voice_leakage"], 3),
            cell(values["rms_ratio_db"], 1), cell(values["music_effects_loss_db"], 1),
            cell(values["leakage_floor"], 3), cell(values["voice_rms_in_cues_db"], 1), cell(values["wall_seconds"], 1),
            cell(values["peak_vram_reserved_gib"], 2), cell(values["peak_rss_gib"], 2),
        ]
        for name, values in sections.items()
    ]
    status = "CRASHED" if crash else "completed with failed clips" if report["failed"] else "ok"
    lines = [
        BLOCK_START,
        f"status: {status}",
        f"mode: separation quality ({_separation_model_name(settings)} worker of the pipeline step; metrics with Silero VAD on the CPU)",
        f"separation: extra {settings['separation_extra']}, parts of {settings['part_seconds']:g} s "
        f"with {settings['overlap_seconds']:g} s overlap, language {settings['language']}",
        *_commit_lines(system),
        f"date: {info('date')}",
        f"GPU: {info('gpu')}, VRAM {info('vram_total')}",
        f"CPU: {info('cpu_model')}, cores {info('cpu_cores')}, RAM {info('ram_total')}",
        f"OS: {info('os')}",
    ]
    if rows:
        header = [
            "clip", "audio s", "cues", "leakage", "RMS in cues dB", "loss out of cues dB", "leak_floor", "voice_dB",
            "wall s", "peak VRAM GiB", "peak RSS GiB",
        ]
        lines += [
            "", format_table(header, rows), "",
            "leakage: share of the cue time with VAD speech in the background stem (0 = none left)",
            "RMS in cues: background relative to the mix inside the cues in dB (the voice removed lowers it)",
            f"loss out of cues: energy of mix - background relative to the mix outside the cues in dB "
            f"({separation_metrics.DB_FLOOR:g} = floor, nothing lost; 0 = all lost)",
            "leak_floor: share of the time outside the cues with VAD speech in the background stem (the judge's false alarms)",
            "voice_dB: voice stem relative to the mix inside the cues in dB (very negative = the voice stem is near silent)",
            "TOTAL: the metrics are means over the clips, audio s and wall s sums, the peaks maxima; n/a = not measured",
            f"excerpts: {settings['excerpt_seconds']:g} s of mix and background per clip from the start of its first cue "
            f"(kept inside the clip) as {EXCERPT_DIR}/<clip>.mix.wav and <clip>.background.wav next to the result file",
        ]
    if any("seam" in row for row in report["clips"].values()):
        lines += _seam_lines(report)
    problems = [f"skipped {clip}: {why}" for clip, why in report["skipped"].items()]
    problems += [f"failed {clip}: {why}" for clip, why in report["failed"].items()]
    if problems:
        lines += ["", *problems]
    if crash:
        lines += ["", f"CRASH in clip {crash.clip}; results above are partial.", crash.trace.rstrip()]
    lines += ["", *notes, *(f"Results: {display_path(path)}" for path in files), "", "result JSON (one line):"]
    lines.append(json.dumps(report, ensure_ascii=False, separators=(",", ":")))
    lines.append(BLOCK_END)
    return "\n".join(lines)


def _separation_only(args: argparse.Namespace, config: Config) -> int:
    """Separate every clip with a ja.srt and score the stems; expected errors fail a clip, anything else ends the run."""
    now = datetime.now(timezone.utc)
    results: dict[str, dict[str, Any]] = {}
    failed: dict[str, str] = {}
    notes: list[str] = []
    crash, name = None, "-"
    clips, skipped = find_clips(CLIPS_DIR, args.media, args.clips, asr_only=True)  # only ja.srt is needed
    excerpt_folder = _result_base(args.output, now).parent / EXCERPT_DIR
    seam = None if args.seam_part_seconds is None else (args.seam_part_seconds, args.seam_overlap_seconds)
    try:
        if not clips:
            notes.append("No clip to benchmark.")
        else:
            try:
                check_separation(config)
            except EXPECTED_ERRORS as err:
                failed.update({clip.name: redact_paths(str(err)) for clip in clips})
                print(f"Error: {err}", file=sys.stderr)
                clips = []
        for clip in clips:
            name = clip.name
            print(f"separation: {name}", file=sys.stderr, flush=True)
            try:
                results[name] = separate_clip(clip, config, excerpt_folder, seam)
            except EXPECTED_ERRORS as err:
                failed[name] = redact_paths(str(err))
                print(f"Error in {name}: {err}", file=sys.stderr)
    except (Exception, KeyboardInterrupt):
        crash = Crash("-", name, "separation", redact_paths(traceback.format_exc()))
    system = {k: redact_paths(v) for k, v in collect_system_info(ollama=False).items()}
    report = build_separation_report(config, results, skipped, failed, now, system, seam)
    if crash:
        report["crash"] = dataclasses.asdict(crash)
    files = _write_results([report], args.output, now, notes)
    print(render_separation_report(report, files, notes, crash), flush=True)
    return 1 if crash or failed or not results else 0


def main(argv: list[str] | None = None) -> int:
    """Run the benchmark; stdout gets exactly one report block, also after an unexpected error."""
    parser = build_parser()
    args = parser.parse_args(argv)
    value_lists = (args.vad_threshold, args.vad_pad_ms, args.vad_min_speech_ms, args.vad_merge_gap_s)
    if not args.vad_only and max(map(len, value_lists)) > 1:
        parser.error("several --vad-threshold, --vad-pad-ms, --vad-min-speech-ms or --vad-merge-gap-s values need --vad-only")
    if args.vad_only and not args.vad:
        parser.error("--no-vad cannot be used with --vad-only, which measures the VAD")
    if args.separation:
        excluded = [
            name for name, given in {
                "--episode": args.episode, "--glossary": args.glossary, "--separate-voice": args.separate_voice,
                "--preset": args.presets,
            }.items() if given
        ]
        if excluded:
            parser.error(f"--separation runs only the separation step and cannot be used with {', '.join(excluded)}")
    elif args.seam_part_seconds is not None or args.seam_overlap_seconds is not None:
        parser.error("--seam-part-seconds and --seam-overlap-seconds need --separation")
    elif (args.separate_voice or args.separation_extra) and not args.episode:
        parser.error("--separate-voice and --separation-extra need --episode (or --separation for --separation-extra)")
    if args.separation_model != DEFAULT_SEPARATION_MODEL and not (args.separation or args.separate_voice):
        parser.error("--separation-model needs --separation, or --episode with --separate-voice")
    if args.episode:
        partial_modes = {"--translate-only": args.translate_only, "--asr-only": args.asr_only}
        excluded = [name for name, given in {**partial_modes, "--glossary": args.glossary}.items() if given]
        if excluded:
            parser.error(f"--episode runs the full pipeline (or only the VAD with --vad-only) and cannot be used with {', '.join(excluded)}")
        if not args.episode.is_file():
            parser.error(f"--episode: file not found: {args.episode}")
    names = [path.parent.name for path in sorted(CLIPS_DIR.glob("*/metadata.json"))]
    unknown = set(args.clips or ()) - set(names)
    if unknown:
        parser.error(f"unknown clip(s) {', '.join(sorted(unknown))}; available: {', '.join(names)}")
    if args.separation:
        if args.seam_overlap_seconds is not None and args.seam_part_seconds is None:
            parser.error("--seam-overlap-seconds needs --seam-part-seconds")
        if args.seam_overlap_seconds is None:
            args.seam_overlap_seconds = OVERLAP_SECONDS
        if args.seam_part_seconds is not None:
            try:
                check_part_sizes(args.seam_part_seconds, args.seam_overlap_seconds)
            except ValueError as err:
                parser.error(f"--seam-part-seconds/--seam-overlap-seconds: {err}")
        try:
            separation_config = Config(
                input_video=Path(), source_lang=args.source_lang, separation_extra=args.separation_extra,
                separation_model=args.separation_model,
            )
        except ValueError as err:
            parser.error(str(err))
        return _separation_only(args, separation_config)
    if args.vad_only:
        try:
            configs = [
                Config(input_video=Path(), vad_threshold=threshold, vad_pad_ms=pad, vad_min_speech_ms=shortest, vad_merge_gap_s=gap)
                for threshold in dict.fromkeys(args.vad_threshold)
                for pad in dict.fromkeys(args.vad_pad_ms)
                for shortest in dict.fromkeys(args.vad_min_speech_ms)
                for gap in dict.fromkeys(args.vad_merge_gap_s)
            ]
        except ValueError as err:
            parser.error(str(err))
        return _vad_only(args, configs)
    runs = []
    for preset in dict.fromkeys(args.presets or (EPISODE_PRESETS if args.episode else [args.preset])):
        try:
            runs.append(PresetRun(Config(
                    input_video=Path(),
                    **{**model_options(args), "preset": preset, "vad_threshold": args.vad_threshold[0], "vad_pad_ms": args.vad_pad_ms[0]},
                    vad_min_speech_ms=args.vad_min_speech_ms[0],
                    vad_merge_gap_s=args.vad_merge_gap_s[0],
                    separate_voice=args.separate_voice,
                    separation_extra=args.separation_extra,
                    separation_model=args.separation_model,
                )))
        except ValueError as err:
            parser.error(str(err))
    now = datetime.now(timezone.utc)
    base = _result_base(args.output, now)
    for run in runs:
        run.srt_dir = base.with_name(f"{base.stem}-{run.config.preset}")

    skipped: dict[str, str] = {}
    notes: list[str] = []
    where = Position()
    crash = None
    try:
        code = _run(args, runs, skipped, notes, where)
    except (Exception, KeyboardInterrupt):
        crash = Crash(where.preset, where.clip, where.step, redact_paths(traceback.format_exc()))
        code = 1

    system = collect_system_info(ollama=False) if args.asr_only else collect_system_info(runs[0].config.ollama_host)
    system = {key: redact_paths(value) for key, value in system.items()}  # e.g. OLLAMA_MODELS in `env`
    reports = []
    for run in [r for r in runs if r.started] or runs:
        if args.episode:
            report = build_episode_report(
                args.episode, run.config, args.vram_limit_gb, run.results, run.failed, backend_info(run.config), now, system
            )
        else:
            report = build_report(
                run.config, args.vram_limit_gb, run.results, skipped, run.failed, backend_info(run.config), now,
                args.glossary, args.translate_only, system, args.asr_only,
            )
        if crash and crash.preset == run.config.preset:
            report["crash"] = dataclasses.asdict(crash)
        reports.append(report)
    if any(r["over_limit"] for r in reports):
        notes.append(f"Warning: a step used more than {args.vram_limit_gb:g} GiB of VRAM.")
    if any(r["offload"] for r in reports):
        notes.append("Warning: Ollama ran the translation model partly on the CPU; its VRAM figure is not what the model needs.")
    files = _write_results(reports, args.output, now, notes)
    folders = [run.srt_dir for run in runs if run.srt_dir and run.srt_dir.is_dir()]
    print(render_report(system, reports, files, notes, crash, folders), flush=True)
    failed = any(run.failed for run in runs)
    return 1 if code or failed or (args.fail_over_limit and any(r["over_limit"] or r["offload"] for r in reports)) else 0


if __name__ == "__main__":
    sys.exit(main())
