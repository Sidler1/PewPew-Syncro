import sys
import types
from pathlib import Path

import pytest

from pewpew_syncro.config import Config
from pewpew_syncro.steps import asr
from pewpew_syncro.steps.base import PipelineContext, Segment


def fake_torch(monkeypatch, available):
    calls = []
    cuda = types.SimpleNamespace(is_available=lambda: available, empty_cache=lambda: calls.append("empty"))
    monkeypatch.setitem(sys.modules, "torch", types.SimpleNamespace(cuda=cuda))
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
