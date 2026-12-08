"""Speech recognition: Silero VAD or fixed windows, then Whisper through transformers or faster-whisper (ctranslate2)."""

from __future__ import annotations

import gc
import logging
import math
import time
import unicodedata
from bisect import bisect_right
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace
from functools import partial
from itertools import groupby
from pathlib import Path
from typing import Any

from pewpew_syncro import skip, vocalization
from pewpew_syncro.config import ASR_BACKENDS, PRESETS, Config
from pewpew_syncro.steps.base import AsrStats, DecodeCounts, PipelineContext, Segment, Word
from pewpew_syncro.tools import GpuMemoryError, _fail

log = logging.getLogger(__name__)

SAMPLE_RATE = 16_000
MAX_SPAN_SECONDS = 30  # Whisper window
_TIME_TOLERANCE = 1e-6  # seconds; float differences of span times must not miss a limit
# seconds; faster-whisper's batched pipeline cuts span starts to samples and rounds segment times to 3 decimals
_CT2_TIME_ROUNDING = 1e-3
MODELS_DOCS = "docs/usage.md#models"

# Hallucination guards from docs/research/local-ai-stack.md.
HALLUCINATION_GUARDS = {
    "condition_on_prev_tokens": False,
    "compression_ratio_threshold": 1.35,
    "logprob_threshold": -1.0,
    "no_speech_threshold": 0.6,
    "temperature": (0.0, 0.2, 0.4, 0.6, 0.8, 1.0),
}
# The opt-in VAD rescue pass: a second-pass span may overlap a first-pass window by this much (seconds) and still
# count as new; after decoding with the normal guards, its segments need these tighter limits (default -1.0 and
# 0.6) on top of the hallucination filter. ctranslate2 also decodes with them; transformers only applies them afterwards.
RESCUE_OVERLAP_MARGIN_S = 0.1
RESCUE_GUARDS = {"logprob_threshold": -0.7, "no_speech_threshold": 0.3}
ASR_SEED = 0  # for the sampling of the temperature fallback
# Where the word chunks of transformers, which come without segments, are cut into segments.
_SENTENCE_ENDS = ("。", "！", "？", ".", "!", "?")
_WORD_PAUSE_SECONDS = 0.5


# faster-whisper names of the guards above, where they differ.
_CT2_GUARD_NAMES = {"condition_on_prev_tokens": "condition_on_previous_text", "logprob_threshold": "log_prob_threshold"}
# transformers takes the ratio over token ids (1.35), faster-whisper over UTF-8 text (its default 2.4).
_CT2_GUARD_VALUES = {"compression_ratio_threshold": 2.4}
# Other model ids are passed on unchanged (a CTranslate2 repository or local directory).
_CT2_MODELS = {"openai/whisper-large-v3": "large-v3", "openai/whisper-large-v3-turbo": "large-v3-turbo"}
# The Hugging Face repositories behind those faster-whisper names.
_CT2_REPOS = {"large-v3": "Systran/faster-whisper-large-v3", "large-v3-turbo": "mobiuslabsgmbh/faster-whisper-large-v3-turbo"}


def _video_times(timestamp: tuple[float, float | None], offset: float, span_end: float) -> tuple[float, float]:
    """A span-relative (start, end) in video time, clamped to the span end; a missing end is the span end.

    Returns plain floats: faster-whisper's word timestamps are numpy values, which spread into the bench report.
    """
    start, end = timestamp
    start = min(offset + start, span_end)
    end = span_end if end is None else min(offset + end, span_end)
    return float(start), float(max(end, start, offset))


def to_segments(chunks: list[dict], offset: float, span_end: float) -> list[Segment]:
    """Convert pipeline chunks of one span, with their `words` if any, to segments in video time."""
    segments = []
    for chunk in chunks:
        text = chunk["text"].strip()
        if not text:
            continue
        words = tuple(
            Word(*_video_times(word["timestamp"], offset, span_end), word["text"]) for word in chunk.get("words", ())
        )
        start, end = _video_times(chunk["timestamp"], offset, span_end)
        segments.append(Segment(start, end, text, vocalization.classify(text), words))
    return segments


def _group_words(words: list[dict]) -> list[dict]:
    """Group word chunks into segment chunks, cut after a sentence end and at a pause."""
    groups: list[list[dict]] = []
    for word in words:
        if groups:
            last = groups[-1][-1]
            end = last["timestamp"][1]
            pause = end is not None and word["timestamp"][0] - end >= _WORD_PAUSE_SECONDS - _TIME_TOLERANCE
            if not pause and not last["text"].rstrip().endswith(_SENTENCE_ENDS):
                groups[-1].append(word)
                continue
        groups.append([word])
    return [
        {
            "text": "".join(word["text"] for word in group),
            "timestamp": (group[0]["timestamp"][0], group[-1]["timestamp"][1]),
            "words": group,
        }
        for group in groups
    ]


def _normalise(text: str) -> str:
    """NFKC without whitespace and punctuation, for comparing texts."""
    text = unicodedata.normalize("NFKC", text).casefold()
    return "".join(char for char in text if not char.isspace() and unicodedata.category(char)[0] != "P")


# Known Whisper outro hallucinations on Japanese audio, in normalised form.
_OUTRO_HALLUCINATIONS = {
    _normalise(text)
    for text in (
        "ご視聴ありがとうございました",
        "ご視聴ありがとうございます",
        "ご清聴ありがとうございました",
        "最後までご視聴いただきありがとうございました",
        "チャンネル登録",
        "チャンネル登録お願いします",
    )
}
DUPLICATE_GAP_SECONDS = 2.5  # same text this close after the previous segment is a repeat
_NUMBER_SEPARATORS = frozenset(",.，．")


def _kept_ranges(text: str) -> list[tuple[int, int]]:
    """The character ranges left after collapsing a phrase repeated 3+ times in a row to one copy, shortest first.

    A phrase needs 2+ characters, two of them different, and more than digits and number separators,
    so numbers and drawn-out sounds stay.
    """
    kept: list[tuple[int, int]] = []
    start = 0
    while start < len(text):
        for size in range(2, (len(text) - start) // 3 + 1):
            phrase = text[start : start + size]
            numeric = all(char.isdigit() or char in _NUMBER_SEPARATORS for char in phrase)
            if numeric or len(set(phrase)) == 1:
                continue
            end = start + size
            while text.startswith(phrase, end):
                end += size
            if end - start >= 3 * size:
                kept.append((start, start + size))
                start = end
                break
        else:
            kept.append((start, start + 1))
            start += 1
    return kept


def _cut_words(words: tuple[Word, ...], text: str, kept: list[tuple[int, int]]) -> tuple[Word, ...]:
    """The words cut to the `kept` ranges of the segment text; none if they do not spell that text."""
    joined = "".join(word.text for word in words)
    if joined.strip() != text:
        return ()
    position = len(joined.lstrip()) - len(joined)  # of the word in `text`
    cut = []
    for word in words:
        part = "".join(char for start, end in kept for char in word.text[max(start - position, 0) : max(end - position, 0)])
        position += len(word.text)
        if part:
            cut.append(replace(word, text=part))
    return tuple(cut)


def filter_hallucinations(segments: list[Segment]) -> tuple[list[Segment], int, int]:
    """Collapse phrases repeated 3+ times, drop outro hallucinations and repeats of the previous segment.

    Returns the kept segments and the counts of dropped and shortened segments. Vocalizations stay as they are.
    """
    kept: list[Segment] = []
    dropped = shortened = 0
    for segment in segments:
        if segment.kind != vocalization.VOCALIZATION:
            ranges = _kept_ranges(segment.text)
            text = "".join(segment.text[start:end] for start, end in ranges)
            key = _normalise(text)
            repeat = bool(kept) and key == _normalise(kept[-1].text) and segment.start - kept[-1].end <= DUPLICATE_GAP_SECONDS
            if key in _OUTRO_HALLUCINATIONS or repeat:
                dropped += 1
                continue
            if text != segment.text:
                shortened += 1
                segment = replace(segment, text=text, words=_cut_words(segment.words, segment.text, ranges))
        kept.append(segment)
    return kept, dropped, shortened


def select_device(requested: str) -> str:
    """Use the GPU when requested and available, else the CPU."""
    if requested.startswith("cuda"):
        import torch

        if torch.cuda.is_available():
            return requested
        log.warning("No GPU available, running speech recognition on the CPU (slow).")
    return "cpu"


def generate_kwargs(config: Config) -> dict[str, Any]:
    """The only generation arguments passed to Whisper."""
    return {
        **HALLUCINATION_GUARDS,
        "task": "transcribe",
        "language": config.source_lang,
        "num_beams": config.asr_num_beams,
    }


def ct2_kwargs(config: Config, rescue: bool = False) -> dict[str, Any]:
    """The transcribe arguments of faster-whisper: the guards and settings of generate_kwargs, by its names and ratio."""
    guards = {
        _CT2_GUARD_NAMES.get(name, name): _CT2_GUARD_VALUES.get(name, value)
        for name, value in {**HALLUCINATION_GUARDS, **(RESCUE_GUARDS if rescue else {})}.items()
    }
    return {
        **guards,
        "task": "transcribe",
        "language": config.source_lang,
        "beam_size": config.asr_num_beams,
        **({"word_timestamps": True} if config.asr_split_at_gaps else {}),
    }


def ct2_compute_type(config: Config, device: str) -> str:
    """int8_float16 for the fast preset, float16 for the others; the CPU has no float16 kernels."""
    if device == "cpu":
        return "int8"
    return "int8_float16" if config.preset == "fast" else "float16"


def resolve_backend(config: Config) -> str:
    """The ASR backend to use: ROCm builds of torch always run transformers."""
    if config.asr_backend == "ctranslate2":
        import torch

        if getattr(torch.version, "hip", None):
            log.warning("ctranslate2 is not available on ROCm, using transformers.")
            return "transformers"
    return config.asr_backend


def model_repo(backend: str, model: str) -> str:
    """The Hugging Face repository or local directory that holds `model` for the backend."""
    repo = model
    if backend == "ctranslate2":
        name = _CT2_MODELS.get(model, model)
        repo = _CT2_REPOS.get(name, name)
    # A repository id never starts with these, ends with "/" or has two of them.
    path_like = repo.startswith((".", "/", "~")) or repo.endswith("/") or repo.count("/") > 1
    if path_like and not Path(repo).is_dir():
        raise _fail(
            f"'{model}' looks like a path, but is not an existing directory.",
            "pass an existing model directory (the program does not expand `~`) or a Hugging Face repository id, "
            f"see {MODELS_DOCS}.",
        )
    if "/" not in repo and not Path(repo).is_dir():
        example = "Systran/faster-whisper-medium" if backend == "ctranslate2" else "openai/whisper-medium"
        raise _fail(
            f"'{model}' is neither a Whisper repository id nor a local model directory.",
            f"pass a Hugging Face repository id to --asr-model, for example '{example}'.",
        )
    return repo


def asr_models(backends: Iterable[str] = ASR_BACKENDS) -> list[tuple[str, str]]:
    """(backend, repository) of the ASR model of every preset; used to fetch and to check the models."""
    found: list[tuple[str, str]] = []
    for backend in backends:
        for preset in PRESETS.values():
            entry = (backend, model_repo(backend, str(preset["asr_model"])))
            if entry not in found:
                found.append(entry)
    return found


def check_asr_model(config: Config) -> None:
    """Fail early when the Whisper model is not downloaded; runs load it offline."""
    backend = resolve_backend(config)
    repo = model_repo(backend, config.asr_model)
    if Path(repo).is_dir():
        return
    from huggingface_hub import snapshot_download

    from pewpew_syncro.fetch import allow_patterns  # here, because fetch imports this module

    patterns = allow_patterns(backend)
    try:
        # Without the patterns, a snapshot that lacks the skipped files counts as incomplete.
        snapshot_download(repo, local_files_only=True, allow_patterns=patterns)
    except FileNotFoundError as err:  # LocalEntryNotFoundError: not in the local cache
        if (backend, repo) in asr_models([backend]):
            fix = "run `pewpew-syncro-fetch-models`."
        else:  # the fetch command only downloads the preset models
            fix = (
                'download it once with `uv run --extra <extra> python -c "'
                f'from huggingface_hub import snapshot_download; snapshot_download({repo!r}, allow_patterns={patterns})"` '
                f"(see {MODELS_DOCS})."
            )
        raise _fail(f"Whisper model '{repo}' is not downloaded.", fix) from err


def _empty_gpu_cache(log_peak: bool = False) -> None:
    """Free cached GPU memory (CUDA and ROCm builds); a no-op without torch or a GPU."""
    gc.collect()
    try:
        import torch
    except ImportError:
        return
    if torch.cuda.is_available():
        if log_peak:
            log.info("Peak GPU memory allocated: %.2f GiB", torch.cuda.max_memory_allocated() / 2**30)
        torch.cuda.empty_cache()


def release_gpu_memory() -> None:
    """Log the peak and free the cached GPU memory once the model is dropped."""
    _empty_gpu_cache(log_peak=True)


def _read_audio(path: Any) -> Any:
    import soundfile

    audio, rate = soundfile.read(str(path), dtype="float32")
    if rate != SAMPLE_RATE or audio.ndim != 1:
        raise ValueError(f"{path} must be 16 kHz mono WAV; run ExtractAudio first.")
    return audio


def _speech_spans(audio: Any, config: Config) -> list[tuple[float, float]]:
    """Speech spans in seconds, each at most one Whisper window long."""
    import torch
    from silero_vad import get_speech_timestamps, load_silero_vad

    threads = torch.get_num_threads()
    model = load_silero_vad()
    torch.set_num_threads(threads)  # loading the VAD sets torch to one thread, which slows Whisper on the CPU
    spans = get_speech_timestamps(
        torch.from_numpy(audio),
        model,
        sampling_rate=SAMPLE_RATE,
        return_seconds=True,
        max_speech_duration_s=MAX_SPAN_SECONDS,
        threshold=config.vad_threshold,
        speech_pad_ms=config.vad_pad_ms,
        min_speech_duration_ms=config.vad_min_speech_ms,
    )
    return [(s["start"], s["end"]) for s in spans]


def merge_spans(
    spans: list[tuple[float, float]], max_seconds: float = MAX_SPAN_SECONDS, max_gap: float = 0.0
) -> list[tuple[float, float]]:
    """Join neighbouring spans up to `max_gap` seconds apart into windows of at most `max_seconds`, gaps included.

    A `max_gap` of 0 returns the spans unchanged.
    """
    if max_gap <= 0:
        return spans
    merged: list[tuple[float, float]] = []
    for start, end in spans:
        if merged:
            first, last = merged[-1]
            if start - last <= max_gap + _TIME_TOLERANCE and end - first <= max_seconds + _TIME_TOLERANCE:
                merged[-1] = (first, end)
                continue
        merged.append((start, end))
    return merged


def rescue_spans(
    first: list[tuple[float, float]], second: list[tuple[float, float]], min_speech_ms: int
) -> list[tuple[float, float]]:
    """The second-pass spans that overlap no first-pass window by more than RESCUE_OVERLAP_MARGIN_S.

    Spans shorter than `min_speech_ms` are dropped.
    """
    shortest = min_speech_ms / 1000 - _TIME_TOLERANCE
    limit = RESCUE_OVERLAP_MARGIN_S + _TIME_TOLERANCE
    return [
        (start, end)
        for start, end in second
        if end - start >= shortest and all(min(end, last) - max(start, begin) <= limit for begin, last in first)
    ]


def _firered_spans(audio: Any) -> list[tuple[float, float]]:
    """The speech spans of FireRedVAD's audio-event detector on the CPU, each at most one Whisper window long.

    The module is imported here, so nothing of FireRedVAD loads unless the extra speech pass is on.
    """
    import numpy as np

    # here, because cue_events imports this module
    from pewpew_syncro.benchmarks import cue_events

    detector = cue_events.FireRedEvents(cue_events.ensure_weights())
    samples = np.clip(np.asarray(audio) * 32768, -32768, 32767).astype("int16")
    found = sorted(detector.label(samples).get("speech", []))
    del detector
    spans = []
    for start, end in found:
        while end - start > MAX_SPAN_SECONDS:
            spans.append((start, start + MAX_SPAN_SECONDS))
            start += MAX_SPAN_SECONDS
        spans.append((start, end))
    return spans


def extra_spans(
    config: Config,
    audio: Any,
    windows: list[tuple[float, float]],
    skip_ranges: Sequence[skip.SkipRange],
) -> tuple[int, list[tuple[float, float]]]:
    """The spans of the extra speech pass (`config.vad_extra`) to decode: how many it found, and the new ones.

    `windows` are the first-pass windows and the rescue spans; the same rule as for the rescue pass keeps a span that
    overlaps none of them by more than RESCUE_OVERLAP_MARGIN_S and lasts at least `vad_min_speech_ms`, so spans already
    decoded are not decoded twice. Nothing is imported or run without the option.
    """
    if config.vad_extra is None:
        return 0, []
    found = skip.clip_spans(_firered_spans(audio), skip_ranges)
    return len(found), rescue_spans(windows, found, config.vad_min_speech_ms)


def snap_to_spans(segments: list[Segment], spans: list[tuple[float, float]]) -> list[Segment]:
    """Move segment edges that lie outside the ordered speech spans inwards to the speech they enclose.

    A segment that overlaps no span, e.g. one entirely in a gap, keeps its times.
    """
    snapped = []
    for segment in segments:
        speech = [(start, end) for start, end in spans if start < segment.end and end > segment.start]
        if speech:
            segment = replace(segment, start=max(segment.start, speech[0][0]), end=min(segment.end, speech[-1][1]))
        snapped.append(segment)
    return snapped


def split_at_gaps(segments: list[Segment], spans: list[tuple[float, float]]) -> list[Segment]:
    """Split segments whose words lie on both sides of a gap between the ordered speech spans.

    A word belongs after a gap when its midpoint is at or past the middle of the gap. Each part takes its times
    and text from its words. Segments without words or with all words on one side stay as they are.
    """
    cuts = [(end + start) / 2 for (_, end), (start, _) in zip(spans, spans[1:]) if start - end > _TIME_TOLERANCE]
    split = []
    for segment in segments:
        groups = [
            tuple(words)
            for _, words in groupby(segment.words, key=lambda word: bisect_right(cuts, (word.start + word.end) / 2))
        ]
        if len(groups) < 2:
            split.append(segment)
            continue
        for words in groups:
            text = "".join(word.text for word in words).strip()
            if text:
                kind = vocalization.classify(text)
                split.append(Segment(words[0].start, words[-1].end, text, kind, words))
    return split


def fixed_windows(duration: float) -> list[tuple[float, float]]:
    """Consecutive spans of one Whisper window over `duration` seconds; the last one may be shorter.

    A near-empty last one is dropped: the window before it is full, so it cannot take the remainder.
    """
    return [
        (float(start), float(min(start + MAX_SPAN_SECONDS, duration)))
        for start in range(0, math.ceil(duration), MAX_SPAN_SECONDS)
        if duration - start >= skip.MIN_PIECE_SECONDS
    ]


def _load_asr(config: Config, device: str) -> Any:
    import torch
    from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor, pipeline

    # The parts are loaded offline here: pipeline() would pass local_files_only on to generate().
    dtype = torch.float16 if device != "cpu" else torch.float32
    model = AutoModelForSpeechSeq2Seq.from_pretrained(config.asr_model, dtype=dtype, local_files_only=True)
    processor = AutoProcessor.from_pretrained(config.asr_model, local_files_only=True)
    asr = pipeline(
        "automatic-speech-recognition",
        model=model,
        tokenizer=processor.tokenizer,
        feature_extractor=processor.feature_extractor,
        device=device,
    )
    asr.model.generate = _integer_ids(asr.model.generate)
    if hasattr(asr.model, "_extract_token_timestamps"):  # only used with word timestamps
        asr.model._extract_token_timestamps = _guard_token_timestamps(asr.model._extract_token_timestamps)
        _skip_encoder_attentions(asr.model)
    if hasattr(asr.model, "_need_fallback"):  # without it the decoding is not counted
        _count_decoding(asr)
    return asr


def _skip_encoder_attentions(model: Any) -> None:
    """Keep the encoder from returning its self-attention weights, which word timestamps never read.

    Word timestamps make `generate` run with `output_attentions`, so the encoder returns the attention of
    every layer and head over all 1500 frames: layers x heads x 1500 x 1500 x 2 bytes per window, 2.7 GiB
    for large-v3 in fp16, and the attention falls back from sdpa to the eager kernel. The timestamps come
    from the cross attention of the decoder alone, which stays. Only the encoder is called without
    `output_attentions`; the decoder, the ids and the timestamps are unchanged.
    """
    encoder = getattr(getattr(model, "model", None), "encoder", None)
    if encoder is None:
        return
    forward = encoder.forward

    def without_attentions(*args: Any, **kwargs: Any) -> Any:
        kwargs["output_attentions"] = False
        return forward(*args, **kwargs)

    encoder.forward = without_attentions


def _guard_token_timestamps(extract: Any) -> Any:
    """Wrap Whisper's word-timestamp extraction so that a batch it cannot handle never ends the run.

    Whisper's temperature fallback decodes again only the windows of a batch that failed its checks, but
    hands `num_frames` of the whole batch to the extraction. With fewer retried windows than `num_frames`
    entries (and different window lengths) transformers repeats `num_frames` zero times and fails with
    `IndexError` in `_extract_token_timestamps`. For such a batch the window lengths are left out: the
    timestamps then come from the whole 30 s of cross attention, as without `num_frames`. A batch without
    any window gets no timestamps. If the extraction fails all the same, the batch gets zero timestamps, so
    its words stay in one piece instead of being split at gaps; a GPU out-of-memory is raised instead, for
    the batch-size fallback. Each case logs its reason; other batches are extracted as transformers does.
    """
    import torch

    def sequences_of(outputs: Any) -> Any:
        return outputs["sequences"] if isinstance(outputs, dict) else outputs.sequences

    def guarded(generate_outputs: Any, alignment_heads: Any, *args: Any, **kwargs: Any) -> Any:
        sequences = sequences_of(generate_outputs)
        windows = sequences.shape[0]
        if windows == 0:
            log.warning("Word timestamps skipped: the decoding returned no window.")
            return torch.zeros((0, sequences.shape[-1]), dtype=torch.float32)
        num_frames = kwargs.get("num_frames", args[1] if len(args) > 1 else None)
        if num_frames is not None and not isinstance(num_frames, int):
            lengths = len(num_frames)
            if lengths == 0 or lengths > windows or windows % lengths:
                log.warning(
                    "Word timestamps of %d retried window(s) are taken without the window lengths: "
                    "the decoding gave %d window length(s).",
                    windows,
                    lengths,
                )
                if "num_frames" in kwargs:
                    kwargs["num_frames"] = None
                else:
                    args = (*args[:1], None, *args[2:])
        try:
            return extract(generate_outputs, alignment_heads, *args, **kwargs)
        except (IndexError, RuntimeError) as error:
            if _is_out_of_memory(error):
                raise  # not a shape problem: the batch-size fallback and GpuMemoryError handle it
            log.warning(
                "Word timestamps skipped for %d window(s), their words stay in one piece: %s: %s",
                windows,
                type(error).__name__,
                error,
            )
            return torch.zeros(sequences.shape, dtype=torch.float32)

    return guarded


def _integer_ids(generate: Any) -> Any:
    """Wrap Whisper's generate so the ids stay integers.

    When Whisper skips spans as no-speech, it pads them with an empty float32 tensor, which turns
    the whole batch float and makes the tokenizer fail to decode.
    """
    import torch

    def integers(ids: Any) -> Any:
        return ids.long() if isinstance(ids, torch.Tensor) and ids.is_floating_point() else ids

    def generate_ids(*args: Any, **kwargs: Any) -> Any:
        result = generate(*args, **kwargs)
        if isinstance(result, dict):  # with word timestamps: the ids next to the token times
            result["sequences"] = integers(result["sequences"])
            return result
        return integers(result)

    return generate_ids


def _count_decoding(asr: Any) -> None:
    """Count the decoding of Whisper's generate into `asr.decode_counts`.

    The temperature fallback runs inside generate, out of reach of a wrapper around it. After every
    attempt generate checks each of its windows with `_need_fallback`, passing the attempt's temperature.
    """
    need_fallback = asr.model._need_fallback
    previous = 0.0  # temperature of the last attempt
    first_retry = False  # the attempt is the first above temperature 0 for its windows

    def counted(*args: Any) -> Any:
        nonlocal previous, first_retry
        index, temperature = args[2], args[-1]
        if index == 0:  # the first window of an attempt
            asr.decode_counts.attempts += 1
            first_retry = temperature > 0 and previous == 0
            previous = temperature
        asr.decode_counts.windows += temperature == 0
        asr.decode_counts.fallback_windows += first_retry
        return need_fallback(*args)

    asr.decode_counts = DecodeCounts()
    asr.model._need_fallback = counted


def _longest_first(spans: list[tuple[float, float]]) -> list[int]:
    """The indices of `spans`, longest span first; equal lengths keep their time order."""
    return sorted(range(len(spans)), key=lambda i: spans[i][0] - spans[i][1])


def _transcribe(
    asr: Any, audio: Any, spans: list[tuple[float, float]], config: Config, rescue: bool = False
) -> list[Segment]:
    import torch

    if hasattr(asr, "decode_counts"):
        asr.decode_counts = DecodeCounts()  # a retry after out of memory starts over
    # The pipeline may pop "raw" and "sampling_rate" from the dicts it gets, so the audio is kept in its own list.
    windows = [audio[int(start * SAMPLE_RATE) : int(end * SAMPLE_RATE)] for start, end in spans]
    # Longest first, so that a batch holds windows of similar length; the results go back to time order.
    order = []
    for i in _longest_first(spans):
        if len(windows[i]) == 0:  # no audio to decode; Whisper cannot take it
            log.warning("Window %.3f-%.3f s has no audio and is not decoded.", *spans[i])
        else:
            order.append(i)
    if not order:
        return []
    with torch.inference_mode():
        results = asr(
            [{"raw": windows[i], "sampling_rate": SAMPLE_RATE} for i in order],
            batch_size=config.asr_batch_size,
            return_timestamps="word" if config.asr_split_at_gaps else True,
            generate_kwargs=generate_kwargs(config),
        )
    chunks_per_span: list[list[dict]] = [[] for _ in spans]
    for i, result in zip(order, results):
        chunks = result["chunks"]
        if rescue and chunks and not _rescued_window_keeps(asr, windows[i], chunks, config):
            chunks = []
        chunks_per_span[i] = chunks
    if config.asr_split_at_gaps:
        chunks_per_span = [_group_words(words) for words in chunks_per_span]
    return collect_segments(spans, chunks_per_span)


@dataclass(frozen=True)
class WindowScore:
    """What `_rescue_keeps` reads of a decoded window: the confidence of faster-whisper's segments."""

    avg_logprob: float
    no_speech_prob: float


_NO_SPEECH_TOKENS = ("<|nospeech|>", "<|nocaptions|>")  # the name depends on the Whisper vocabulary


def _token_id(tokenizer: Any, token: str) -> int | None:
    """The id of a special token, or None where the vocabulary does not have it (it maps to the unknown token)."""
    token_id = tokenizer.convert_tokens_to_ids(token)
    missing = token_id is None or (token_id == tokenizer.unk_token_id and token != tokenizer.unk_token)
    return None if missing else token_id


def score_window(
    model: Any, features: Any, prompt: list[int], text_ids: list[int], eos_id: int, no_speech_id: int | None
) -> WindowScore:
    """Score decoded text with one teacher-forced pass, as openai-whisper and faster-whisper define it.

    `avg_logprob` is the mean log-probability of the text tokens and the end token, `no_speech_prob` the
    probability of the no-speech token after the first prompt token; both come from the raw logits.
    """
    import torch

    ids = torch.tensor([[*prompt, *text_ids, eos_id]], device=model.device)
    with torch.inference_mode():
        features = features.to(device=model.device, dtype=model.dtype)
        logits = model(input_features=features, decoder_input_ids=ids[:, :-1]).logits[0].float()
    first = len(prompt) - 1  # logits[first + k] predict the k-th target
    targets = ids[0, len(prompt) :]
    logprobs = logits[first:].log_softmax(-1).gather(1, targets[:, None])
    no_speech = 0.0 if no_speech_id is None else logits[0].softmax(-1)[no_speech_id].item()
    return WindowScore(logprobs.mean().item(), no_speech)


def _rescued_window_keeps(asr: Any, raw: Any, chunks: list[dict], config: Config) -> bool:
    """Whether a rescued window passes the rescue limits; the whole window is kept or dropped.

    The transformers pipeline reports no confidence, so the decoded text is scored again. Faster-whisper
    scores each segment; here a window (a rescue span is at most one) has one score.
    """
    text = "".join(chunk["text"] for chunk in chunks)
    if not text.strip():
        return True  # no segment comes of it
    tokenizer = asr.tokenizer
    names = ("<|startoftranscript|>", f"<|{config.source_lang}|>", "<|transcribe|>", "<|notimestamps|>")
    prompt = [_token_id(tokenizer, name) for name in names]
    eos_id = _token_id(tokenizer, "<|endoftext|>")
    if None in prompt or eos_id is None:
        log.warning("A rescued window cannot be scored (unknown prompt tokens) and is kept.")
        return True
    no_speech_id = next((i for i in (_token_id(tokenizer, name) for name in _NO_SPEECH_TOKENS) if i is not None), None)
    features = asr.feature_extractor(raw, sampling_rate=SAMPLE_RATE, return_tensors="pt").input_features
    text_ids = tokenizer.encode(text, add_special_tokens=False)
    score = score_window(asr.model, features, prompt, text_ids, eos_id, no_speech_id)
    keep = _rescue_keeps(score)
    if not keep:
        log.info("Rescued window dropped: avg_logprob %.2f, no_speech_prob %.2f.", score.avg_logprob, score.no_speech_prob)
    return keep


def collect_segments(spans: list[tuple[float, float]], chunks_per_span: list[list[dict]]) -> list[Segment]:
    """Segments of all spans in video time; shared by both backends."""
    segments: list[Segment] = []
    for (start, end), chunks in zip(spans, chunks_per_span):
        segments.extend(to_segments(chunks, start, end))
    return segments


def empty_spans(spans: list[tuple[float, float]], segments: list[Segment]) -> list[tuple[float, float]]:
    """The spans that no segment starts in, i.e. that produced no text."""
    return [(s, e) for s, e in spans if not any(s <= segment.start <= e for segment in segments)]


def _load_ct2(config: Config, device: str) -> Any:
    from faster_whisper import WhisperModel

    return WhisperModel(
        _CT2_MODELS.get(config.asr_model, config.asr_model),
        device=device,
        compute_type=ct2_compute_type(config, device),
        local_files_only=True,
    )


def _transcribe_ct2(
    model: Any,
    audio: Any,
    spans: list[tuple[float, float]],
    config: Config,
    stats: AsrStats | None = None,
    rescue: bool = False,
) -> list[Segment]:
    """Decode with faster-whisper, in batches above batch size 1; only the batched path counts into `stats`."""
    if config.asr_batch_size > 1:
        try:
            from faster_whisper import BatchedInferencePipeline
        except ImportError:
            log.warning("This faster-whisper has no batched pipeline, transcribing span by span.")
        else:
            return _transcribe_ct2_batched(BatchedInferencePipeline(model), audio, spans, config, stats, rescue)
    return _transcribe_ct2_loop(model, audio, spans, config, rescue)


def _ct2_chunk(segment: Any, earliest: float = 0.0) -> dict:
    """A faster-whisper segment and its words, if decoded, as a chunk; starts are raised to `earliest`."""
    words = getattr(segment, "words", None) or ()
    return {
        "text": segment.text,
        "timestamp": (max(segment.start, earliest), segment.end),
        "words": [{"text": word.word, "timestamp": (max(word.start, earliest), word.end)} for word in words],
    }


def _rescue_keeps(segment: Any) -> bool:
    """A rescued segment must pass the tighter average log-probability and no-speech limits."""
    return (
        segment.avg_logprob >= RESCUE_GUARDS["logprob_threshold"]
        and segment.no_speech_prob <= RESCUE_GUARDS["no_speech_threshold"]
    )


def _transcribe_ct2_loop(
    model: Any, audio: Any, spans: list[tuple[float, float]], config: Config, rescue: bool = False
) -> list[Segment]:
    """One transcribe call per span, where faster-whisper applies the guards and the temperature fallback."""
    kwargs = ct2_kwargs(config, rescue)
    chunks_per_span = []
    for start, end in spans:
        found, _info = model.transcribe(audio[int(start * SAMPLE_RATE) : int(end * SAMPLE_RATE)], **kwargs)
        chunks_per_span.append([_ct2_chunk(s) for s in found if not rescue or _rescue_keeps(s)])
    return collect_segments(spans, chunks_per_span)


def _is_silence(segment: Any, guards: dict[str, Any]) -> bool:
    return segment.no_speech_prob > guards["no_speech_threshold"] and segment.avg_logprob < guards["log_prob_threshold"]


def _needs_fallback(segment: Any, guards: dict[str, Any]) -> bool:
    return (
        segment.compression_ratio > guards["compression_ratio_threshold"]
        or segment.avg_logprob < guards["log_prob_threshold"]
    )


def _transcribe_ct2_batched(
    pipeline: Any,
    audio: Any,
    spans: list[tuple[float, float]],
    config: Config,
    stats: AsrStats | None = None,
    rescue: bool = False,
) -> list[Segment]:
    """Decode the spans in batches, then apply the guards the batched pipeline ignores.

    Segments judged silence are dropped. With `asr_redecode`, a span with another segment failing a guard is
    decoded again by the span loop. The pipeline returns segments in video time.
    """
    if not spans:
        return []  # without clips the pipeline would run VAD itself
    guards = ct2_kwargs(config, rescue)
    found, _info = pipeline.transcribe(
        audio,
        **guards,
        without_timestamps=False,  # the pipeline's default would give one segment per span
        vad_filter=False,
        # Seconds, not samples. The pipeline batches in this order, so longest first; the segments are
        # matched to their spans by start time below, which restores the time order.
        clip_timestamps=[{"start": spans[i][0], "end": spans[i][1]} for i in _longest_first(spans)],
        batch_size=config.asr_batch_size,
    )
    found_per_span: list[list[Any]] = [[] for _ in spans]
    for s in found:  # finishes the batched decode before any span is decoded again
        # A segment belongs to the last span that starts at or before it.
        index = max((i for i, (start, _end) in enumerate(spans) if start - _CT2_TIME_ROUNDING <= s.start), default=0)
        found_per_span[index].append(s)
    segments: list[Segment] = []
    silent = redecoded = 0
    for span, found_in_span in zip(spans, found_per_span):
        speech = [s for s in found_in_span if not _is_silence(s, guards)]
        if rescue:
            speech = [s for s in speech if _rescue_keeps(s)]
        if config.asr_redecode and any(_needs_fallback(s, guards) for s in speech):
            redecoded += 1
            segments.extend(_transcribe_ct2_loop(pipeline.model, audio, [span], config, rescue))
            continue
        silent += bool(found_in_span and not speech)
        chunks = [_ct2_chunk(s, span[0]) for s in speech]
        segments.extend(to_segments(chunks, 0.0, span[1]))
    if stats is not None:  # set, not added: a retry after out of memory starts over
        stats.silence_dropped_spans, stats.redecoded_spans = silent, redecoded
    return segments


def _seed_sampling(ctranslate2: bool) -> None:
    """Seed the random generators of the backend, which the temperature fallback samples from."""
    if ctranslate2:
        from ctranslate2 import set_random_seed
    else:
        from transformers import set_seed as set_random_seed
    set_random_seed(ASR_SEED)


def _is_out_of_memory(err: Exception) -> bool:
    """torch's OutOfMemoryError (CUDA and HIP; matched by name so torch need not be imported) or ctranslate2's."""
    if any(cls.__name__ == "OutOfMemoryError" for cls in type(err).__mro__):
        return True
    return isinstance(err, RuntimeError) and "out of memory" in str(err).lower()


def _memory_error(config: Config, decoding: bool) -> GpuMemoryError:
    options = ["--preset fast"] if config.preset != "fast" else []
    if decoding and config.asr_num_beams > 1:
        options.append("--asr-beams 1")
    run_with = f"run with {' or '.join(options)}, or " if options else ""
    return _fail(
        f"The GPU ran out of memory in the transcribe step (model {config.asr_model}, preset {config.preset}, "
        f"batch size {config.asr_batch_size}).",
        f"{run_with}free GPU memory used by other programs.",
        GpuMemoryError,
    )


def _decode_with_fallback(
    transcribe: Callable[..., list[Segment]], model: Any, audio: Any, spans: list[tuple[float, float]], config: Config
) -> tuple[list[Segment], int]:
    """Decode all spans, starting over with half the batch size after a GPU out-of-memory, down to 1.

    Returns the segments and the batch size that worked.
    """
    attempt = config
    while True:
        try:
            segments = transcribe(model, audio, spans, attempt)
        except Exception as err:
            if attempt.asr_batch_size == 1 or not _is_out_of_memory(err):
                raise
        else:
            break
        _empty_gpu_cache()  # outside the except block, where the traceback no longer holds the failed batch
        attempt = replace(attempt, asr_batch_size=attempt.asr_batch_size // 2)
    if attempt.asr_batch_size != config.asr_batch_size:
        log.warning(
            "The GPU ran out of memory at ASR batch size %d, transcribed with batch size %d.",
            config.asr_batch_size, attempt.asr_batch_size,
        )
    return segments, attempt.asr_batch_size


def _finish_rescued(segments: list[Segment], spans: list[tuple[float, float]], config: Config) -> list[Segment]:
    """The rescued segments after the hallucination filter, split at gaps and snapped to the rescue spans."""
    segments, _dropped, _shortened = filter_hallucinations(segments)
    if config.asr_split_at_gaps:
        segments = split_at_gaps(segments, spans)
    return snap_to_spans(segments, spans)


class Transcribe:
    """Transcribe the extracted audio into timed segments."""

    name = "transcribe"

    def run(self, context: PipelineContext) -> PipelineContext:
        config = context.config
        if context.audio_path is None:
            raise ValueError("Transcribe needs context.audio_path; run ExtractAudio first.")
        audio = _read_audio(context.audio_path)
        if config.vad:
            speech = _speech_spans(audio, config)
            spans = merge_spans(speech, max_gap=config.vad_merge_gap_s)
        else:
            speech = spans = fixed_windows(len(audio) / SAMPLE_RATE)
        # Clipped spans keep their absolute times, so the segments need no shift.
        spans = skip.clip_spans(spans, context.skip_ranges)
        speech = skip.clip_spans(speech, context.skip_ranges)
        rescue: list[tuple[float, float]] = []
        if config.vad_rescue_threshold is not None:  # the only second Silero pass
            lower = replace(config, vad_threshold=config.vad_rescue_threshold, vad_rescue_threshold=None)
            second = skip.clip_spans(_speech_spans(audio, lower), context.skip_ranges)
            rescue = rescue_spans(spans, second, config.vad_min_speech_ms)
        found_extra, extra = extra_spans(config, audio, [*spans, *rescue], context.skip_ranges)
        ctranslate2 = resolve_backend(config) == "ctranslate2"
        asr = None
        try:
            device = select_device(config.device)
            load_start = time.perf_counter()
            asr = _load_ct2(config, device) if ctranslate2 else _load_asr(config, device)
            _seed_sampling(ctranslate2)
            decode_start = time.perf_counter()
            guard_stats = AsrStats()
            decode = (lambda *args: _transcribe_ct2(*args, guard_stats)) if ctranslate2 else _transcribe
            segments, batch_size = _decode_with_fallback(decode, asr, audio, spans, config)
            decode_counts = getattr(asr, "decode_counts", None)  # of the first pass only
            rescued: list[Segment] = []
            extras: list[Segment] = []
            decode_rescue = partial(_transcribe_ct2 if ctranslate2 else _transcribe, rescue=True)
            if rescue:  # in the same model load, from the batch size that worked
                rescued, batch_size = _decode_with_fallback(
                    decode_rescue, asr, audio, rescue, replace(config, asr_batch_size=batch_size)
                )
            if extra:  # the same way, with the same rescue guards and drop rule
                extras, batch_size = _decode_with_fallback(
                    decode_rescue, asr, audio, extra, replace(config, asr_batch_size=batch_size)
                )
            decode_end = time.perf_counter()
        except Exception as err:
            if _is_out_of_memory(err):
                raise _memory_error(config, decoding=asr is not None) from err
            raise
        finally:
            del asr
            release_gpu_memory()
        if not config.vad:  # fixed windows over non-speech can yield zero-length segments
            segments = [segment for segment in segments if segment.end > segment.start]
        segments, dropped, shortened = filter_hallucinations(segments)
        # Split and snap after the filter, which compares Whisper's own times.
        if config.asr_split_at_gaps:
            segments = split_at_gaps(segments, speech)
        segments = snap_to_spans(segments, speech)
        stats = replace(
            guard_stats, vad_spans=spans, empty_spans=empty_spans(spans, segments),
            dropped_segments=dropped, shortened_segments=shortened, batch_size_used=batch_size,
            load_seconds=decode_start - load_start, decode_seconds=decode_end - decode_start,
            decode_counts=decode_counts,
        )
        if rescue:
            rescued = _finish_rescued(rescued, rescue, config)
            segments = sorted([*segments, *rescued], key=lambda segment: segment.start)
            stats = replace(stats, rescued_spans=len(rescue), rescued_segments=len(rescued))
        if config.vad_extra is not None:
            extras = _finish_rescued(extras, extra, config)
            segments = sorted([*segments, *extras], key=lambda segment: segment.start)
            stats = replace(stats, extra_found=found_extra, extra_spans=len(extra), extra_segments=len(extras))
        return replace(context, segments=segments, asr_stats=stats)
