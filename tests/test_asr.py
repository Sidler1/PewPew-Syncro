import contextlib
import sys
import types
from pathlib import Path

import pytest

from pewpew_syncro.config import Config
from pewpew_syncro.steps import asr
from pewpew_syncro.steps.base import PipelineContext, Segment


def fake_torch(monkeypatch, available):
    calls = []
    cuda = types.SimpleNamespace(
        is_available=lambda: available,
        empty_cache=lambda: calls.append("empty"),
        max_memory_allocated=lambda: 3 * 2**30,
    )
    torch = types.SimpleNamespace(cuda=cuda, inference_mode=contextlib.nullcontext)
    monkeypatch.setitem(sys.modules, "torch", torch)
    return calls


def test_to_segments_applies_span_offset_and_drops_empty_text():
    chunks = [
        {"timestamp": (0.0, 2.5), "text": " こんにちは "},
        {"timestamp": (2.5, 3.0), "text": "  "},
        {"timestamp": (3.0, None), "text": "さようなら"},
    ]
    assert asr.to_segments(chunks, offset=10.0, span_end=16.0) == [
        Segment(10.0, 12.5, "こんにちは"),
        Segment(13.0, 16.0, "さようなら"),
    ]


def test_select_device_falls_back_to_cpu(monkeypatch, caplog):
    fake_torch(monkeypatch, available=False)
    assert asr.select_device("cuda") == "cpu"
    assert "CPU" in caplog.text


def test_select_device_uses_gpu_when_available(monkeypatch):
    fake_torch(monkeypatch, available=True)
    assert asr.select_device("cuda") == "cuda"


def test_release_empties_gpu_cache(monkeypatch):
    calls = fake_torch(monkeypatch, available=True)
    asr.release_gpu_memory()
    assert calls == ["empty"]


def test_generate_kwargs_come_from_config_without_duplicate_suppress_args():
    config = Config(input_video=Path("a.mp4"), source_lang="en", asr_num_beams=3)
    kwargs = asr.generate_kwargs(config)
    assert (kwargs["language"], kwargs["task"], kwargs["num_beams"]) == ("en", "transcribe", 3)
    assert "generation_config" not in kwargs
    assert "suppress_tokens" not in kwargs and "begin_suppress_tokens" not in kwargs


def test_transcribe_passes_batch_size_and_generate_kwargs(monkeypatch):
    fake_torch(monkeypatch, available=False)
    seen = {}

    def fake_asr(inputs, **kwargs):
        seen.update(kwargs, count=len(inputs))
        return [{"chunks": [{"timestamp": (0.0, 1.0), "text": "a"}]}]

    config = Config(input_video=Path("a.mp4"), asr_batch_size=4)
    audio = [0.0] * (asr.SAMPLE_RATE * 5)
    segments = asr._transcribe(fake_asr, audio, [(1.0, 4.0)], config)
    assert segments == [Segment(1.0, 2.0, "a")]
    assert seen["batch_size"] == 4
    assert seen["generate_kwargs"] == asr.generate_kwargs(config)


def run_transcribe(monkeypatch, transcribe):
    monkeypatch.setattr(asr, "_read_audio", lambda path: "audio")
    monkeypatch.setattr(asr, "_speech_spans", lambda audio: [(1.0, 4.0)])
    monkeypatch.setattr(asr, "select_device", lambda requested: "cpu")
    monkeypatch.setattr(asr, "_load_asr", lambda config, device: object())
    monkeypatch.setattr(asr, "_transcribe", transcribe)
    released = []
    monkeypatch.setattr(asr, "release_gpu_memory", lambda: released.append(True))
    context = PipelineContext(config=Config(input_video=Path("a.mp4")), audio_path=Path("a.wav"))
    return asr.Transcribe, context, released


def test_transcribe_sets_segments_and_releases_model(monkeypatch):
    step, context, released = run_transcribe(monkeypatch, lambda *a: [Segment(1.0, 2.0, "x")])
    result = step().run(context)
    assert result.segments == [Segment(1.0, 2.0, "x")]
    assert released == [True]


def test_transcribe_releases_model_on_failure(monkeypatch):
    def boom(*args):
        raise RuntimeError("out of memory")

    step, context, released = run_transcribe(monkeypatch, boom)
    with pytest.raises(RuntimeError):
        step().run(context)
    assert released == [True]


def test_transcribe_needs_audio():
    context = PipelineContext(config=Config(input_video=Path("a.mp4")))
    with pytest.raises(ValueError, match="ExtractAudio"):
        asr.Transcribe().run(context)


def tiny_whisper():
    """A random, weightless Whisper in fp16 that runs on the CPU."""
    torch = pytest.importorskip("torch")
    transformers = pytest.importorskip("transformers")
    config = transformers.WhisperConfig(
        vocab_size=51866, d_model=16, encoder_layers=1, decoder_layers=1,
        encoder_attention_heads=2, decoder_attention_heads=2, encoder_ffn_dim=16,
        decoder_ffn_dim=16, num_mel_bins=128, max_target_positions=64,
        decoder_start_token_id=50258, eos_token_id=50257, pad_token_id=50257, bos_token_id=50257,
    )
    model = transformers.WhisperForConditionalGeneration(config).eval().half()
    generation = model.generation_config
    generation.no_timestamps_token_id = 50363
    generation.is_multilingual = True
    generation.lang_to_id = {"<|ja|>": 50266}
    generation.task_to_id = {"transcribe": 50359}
    generation.forced_decoder_ids = None
    generation.suppress_tokens = []
    generation.begin_suppress_tokens = []
    return model, torch.randn(2, 128, 3000).half()


@pytest.mark.parametrize("skipped", [False, True])
def test_fp16_generate_returns_integer_ids_even_when_spans_are_skipped(monkeypatch, skipped):
    """Whisper pads skipped (no-speech) spans with a float tensor; the ids must stay integers."""
    torch = pytest.importorskip("torch")
    model, features = tiny_whisper()
    fake_transformers = types.SimpleNamespace(pipeline=lambda *a, **k: types.SimpleNamespace(model=model))
    monkeypatch.setitem(sys.modules, "transformers", fake_transformers)
    config = Config(input_video=Path("a.mp4"), source_lang="ja")
    asr._load_asr(config, "cuda")  # patched pipeline: no weights are loaded

    kwargs = {**asr.generate_kwargs(config), "return_timestamps": True, "max_new_tokens": 8}
    if skipped:
        kwargs.update(logprob_threshold=100.0, no_speech_threshold=-1.0)
    with torch.inference_mode():
        ids = model.generate(features, **kwargs)
    assert ids.dtype == torch.long
    assert ids.shape[0] == 2


def test_speech_spans_keep_the_torch_thread_count(monkeypatch):
    """Loading Silero VAD sets torch to one thread; Whisper on the CPU must keep its threads."""
    torch = pytest.importorskip("torch")
    import numpy as np

    def load_silero_vad():
        torch.set_num_threads(1)
        return "vad"

    fake_vad = types.SimpleNamespace(
        load_silero_vad=load_silero_vad,
        get_speech_timestamps=lambda audio, model, **kwargs: [{"start": 0.5, "end": 1.5}],
    )
    monkeypatch.setitem(sys.modules, "silero_vad", fake_vad)
    threads = torch.get_num_threads()
    try:
        torch.set_num_threads(2)
        assert asr._speech_spans(np.zeros(16_000, dtype="float32")) == [(0.5, 1.5)]
        assert torch.get_num_threads() == 2
    finally:
        torch.set_num_threads(threads)
