"""Speech recognition: Silero VAD, then Whisper through transformers."""

from __future__ import annotations

import gc
import logging
from dataclasses import replace
from typing import Any

from pewpew_syncro.config import Config
from pewpew_syncro.steps.base import PipelineContext, Segment

log = logging.getLogger(__name__)

SAMPLE_RATE = 16_000
MAX_SPAN_SECONDS = 30  # Whisper window

# Hallucination guards from docs/research/local-ai-stack.md.
HALLUCINATION_GUARDS = {
    "condition_on_prev_tokens": False,
    "compression_ratio_threshold": 1.35,
    "logprob_threshold": -1.0,
    "no_speech_threshold": 0.6,
    "temperature": (0.0, 0.2, 0.4, 0.6, 0.8, 1.0),
}


def to_segments(chunks: list[dict], offset: float, span_end: float) -> list[Segment]:
    """Convert pipeline chunks of one span to segments in video time."""
    segments = []
    for chunk in chunks:
        text = chunk["text"].strip()
        if not text:
            continue
        start, end = chunk["timestamp"]
        end = span_end if end is None else offset + end
        segments.append(Segment(start=offset + start, end=end, text=text))
    return segments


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


def release_gpu_memory() -> None:
    """Free cached GPU memory (CUDA and ROCm builds); a no-op without torch."""
    gc.collect()
    try:
        import torch
    except ImportError:
        return
    if torch.cuda.is_available():
        log.info("Peak GPU memory allocated: %.2f GiB", torch.cuda.max_memory_allocated() / 2**30)
        torch.cuda.empty_cache()


def _read_audio(path: Any) -> Any:
    import soundfile

    audio, rate = soundfile.read(str(path), dtype="float32")
    if rate != SAMPLE_RATE or audio.ndim != 1:
        raise ValueError(f"{path} must be 16 kHz mono WAV; run ExtractAudio first.")
    return audio


def _speech_spans(audio: Any) -> list[tuple[float, float]]:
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
    )
    return [(s["start"], s["end"]) for s in spans]


def _load_asr(config: Config, device: str) -> Any:
    import torch
    from transformers import pipeline

    asr = pipeline(
        "automatic-speech-recognition",
        model=config.asr_model,
        dtype=torch.float16 if device != "cpu" else torch.float32,
        device=device,
    )
    asr.model.generate = _integer_ids(asr.model.generate)
    return asr


def _integer_ids(generate: Any) -> Any:
    """Wrap Whisper's generate so the ids stay integers.

    When Whisper skips spans as no-speech, it pads them with an empty float32 tensor, which turns
    the whole batch float and makes the tokenizer fail to decode.
    """
    import torch

    def generate_ids(*args: Any, **kwargs: Any) -> Any:
        ids = generate(*args, **kwargs)
        if isinstance(ids, torch.Tensor) and ids.is_floating_point():
            return ids.long()
        return ids

    return generate_ids


def _transcribe(asr: Any, audio: Any, spans: list[tuple[float, float]], config: Config) -> list[Segment]:
    import torch

    inputs = [
        {"raw": audio[int(start * SAMPLE_RATE) : int(end * SAMPLE_RATE)], "sampling_rate": SAMPLE_RATE}
        for start, end in spans
    ]
    if not inputs:
        return []
    with torch.inference_mode():
        results = asr(
            inputs,
            batch_size=config.asr_batch_size,
            return_timestamps=True,
            generate_kwargs=generate_kwargs(config),
        )
    segments: list[Segment] = []
    for (start, end), result in zip(spans, results):
        segments.extend(to_segments(result["chunks"], start, end))
    return segments


class Transcribe:
    """Transcribe the extracted audio into timed segments."""

    name = "transcribe"

    def run(self, context: PipelineContext) -> PipelineContext:
        config = context.config
        if context.audio_path is None:
            raise ValueError("Transcribe needs context.audio_path; run ExtractAudio first.")
        audio = _read_audio(context.audio_path)
        spans = _speech_spans(audio)
        asr = None
        try:
            asr = _load_asr(config, select_device(config.device))
            segments = _transcribe(asr, audio, spans, config)
        finally:
            del asr
            release_gpu_memory()
        return replace(context, segments=segments)
