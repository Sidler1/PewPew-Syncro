import contextlib
import subprocess
import sys
import types
from pathlib import Path

import pytest

from pewpew_syncro import fetch
from pewpew_syncro.config import Config
from pewpew_syncro.steps import asr
from pewpew_syncro.tools import ToolError

TRANSFORMERS = ["openai/whisper-large-v3", "openai/whisper-large-v3-turbo"]
CTRANSLATE2 = ["Systran/faster-whisper-large-v3", "mobiuslabsgmbh/faster-whisper-large-v3-turbo"]
TRANSFORMERS_FILES = ["*.json", "*.txt", "model.safetensors", "model-*.safetensors"]
CTRANSLATE2_FILES = ["config.json", "preprocessor_config.json", "model.bin", "tokenizer.json", "vocabulary.*"]


def fake_hub(monkeypatch, fail=()):
    """A huggingface_hub whose snapshot_download records (repo, kwargs) and fails for `fail`."""
    calls = []

    def snapshot_download(repo, **kwargs):
        calls.append((repo, kwargs))
        if repo in fail:
            raise FileNotFoundError(repo)
        return "/cache/" + repo

    monkeypatch.setitem(sys.modules, "huggingface_hub", types.SimpleNamespace(snapshot_download=snapshot_download))
    return calls


def fake_ollama(monkeypatch, returncode=0):
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        if returncode:
            raise subprocess.CalledProcessError(returncode, command)

    monkeypatch.setattr(fetch.shutil, "which", lambda name: "/usr/bin/ollama")
    monkeypatch.setattr(fetch.subprocess, "run", run)
    return calls


def test_model_list_covers_every_backend_and_preset():
    assert asr.asr_models() == [("transformers", m) for m in TRANSFORMERS] + [("ctranslate2", m) for m in CTRANSLATE2]


def test_fetch_downloads_all_models_and_pulls_ollama(monkeypatch, capsys):
    monkeypatch.setattr(fetch, "available_backends", lambda: ["transformers", "ctranslate2"])
    hub = fake_hub(monkeypatch)
    pulls = fake_ollama(monkeypatch)
    assert fetch.main([]) == 0
    assert hub == [(repo, {"allow_patterns": TRANSFORMERS_FILES}) for repo in TRANSFORMERS] + [
        (repo, {"allow_patterns": CTRANSLATE2_FILES}) for repo in CTRANSLATE2
    ]
    assert pulls == [["ollama", "pull", "qwen3.5:9b"], ["ollama", "pull", "translategemma:4b"]]
    assert "[6/6]" in capsys.readouterr().out


def test_fetch_skips_ctranslate2_without_faster_whisper(monkeypatch, capsys):
    monkeypatch.setattr(fetch.importlib.util, "find_spec", lambda name: None)
    hub = fake_hub(monkeypatch)
    fake_ollama(monkeypatch)
    assert fetch.main([]) == 0
    assert [repo for repo, _ in hub] == TRANSFORMERS
    assert "Skipping the ctranslate2 models" in capsys.readouterr().out


def test_fetch_keeps_going_and_exits_non_zero_on_failure(monkeypatch, capsys):
    monkeypatch.setattr(fetch, "available_backends", lambda: ["transformers"])
    hub = fake_hub(monkeypatch, fail=[TRANSFORMERS[0]])
    pulls = fake_ollama(monkeypatch, returncode=1)
    assert fetch.main([]) == 1
    assert len(hub) == 2 and len(pulls) == 2
    assert "FAILED" in capsys.readouterr().out


def test_missing_ollama_fails_the_pull(monkeypatch, capsys):
    monkeypatch.setattr(fetch, "available_backends", lambda: [])
    monkeypatch.setattr(fetch.shutil, "which", lambda name: None)
    assert fetch.main([]) == 1
    assert "Ollama is not installed" in capsys.readouterr().out


def test_missing_model_names_the_model_and_the_fetch_command(monkeypatch):
    hub = fake_hub(monkeypatch, fail=TRANSFORMERS)
    with pytest.raises(ToolError) as err:
        asr.check_asr_model(Config(input_video=Path("a.mp4"), preset="fast"))
    assert "openai/whisper-large-v3-turbo" in str(err.value)
    assert "pewpew-syncro-fetch-models" in str(err.value)
    assert hub == [("openai/whisper-large-v3-turbo", {"local_files_only": True, "allow_patterns": TRANSFORMERS_FILES})]


def test_ctranslate2_check_names_the_ctranslate2_repository(monkeypatch):
    hub = fake_hub(monkeypatch, fail=CTRANSLATE2)
    monkeypatch.setitem(sys.modules, "torch", types.SimpleNamespace(version=types.SimpleNamespace(hip=None)))
    with pytest.raises(ToolError, match="Systran/faster-whisper-large-v3"):
        asr.check_asr_model(Config(input_video=Path("a.mp4"), asr_backend="ctranslate2"))
    assert hub == [(CTRANSLATE2[0], {"local_files_only": True, "allow_patterns": CTRANSLATE2_FILES})]


def test_downloaded_model_passes_the_check(monkeypatch):
    fake_hub(monkeypatch)
    asr.check_asr_model(Config(input_video=Path("a.mp4")))


def test_local_model_directory_needs_no_download(monkeypatch, tmp_path):
    hub = fake_hub(monkeypatch)
    asr.check_asr_model(Config(input_video=Path("a.mp4"), asr_model=str(tmp_path)))
    assert hub == []


def test_both_backends_load_offline_and_keep_it_out_of_generation(monkeypatch):
    """local_files_only belongs to the load calls only; in generate or model kwargs Whisper rejects it."""
    loads, calls = {}, {}

    class WhisperModel:
        def __init__(self, model, **kwargs):
            loads["ctranslate2"] = kwargs

        def transcribe(self, audio, **kwargs):
            calls["ctranslate2"] = kwargs
            return [], None

    def load(name):
        def from_pretrained(model, **kwargs):
            loads[name] = kwargs
            return types.SimpleNamespace(tokenizer=None, feature_extractor=None, generate=None)

        return types.SimpleNamespace(from_pretrained=from_pretrained)

    class Pipeline:
        model = types.SimpleNamespace(generate=None)

        def __call__(self, inputs, **kwargs):
            calls["run"] = kwargs
            return [{"chunks": []}]

    def pipeline(*args, **kwargs):
        calls["pipeline"] = kwargs
        return Pipeline()

    transformers = types.SimpleNamespace(
        pipeline=pipeline, AutoModelForSpeechSeq2Seq=load("model"), AutoProcessor=load("processor")
    )
    monkeypatch.setitem(sys.modules, "faster_whisper", types.SimpleNamespace(WhisperModel=WhisperModel))
    monkeypatch.setitem(sys.modules, "transformers", transformers)
    monkeypatch.setitem(
        sys.modules,
        "torch",
        types.SimpleNamespace(float16=1, float32=2, Tensor=int, inference_mode=contextlib.nullcontext),
    )
    config = Config(input_video=Path("a.mp4"))
    spans = [(0.0, 1.0)]
    audio = [0.0] * asr.SAMPLE_RATE

    ct2 = asr._load_ct2(config, "cpu")
    asr._transcribe_ct2(ct2, audio, spans, config)
    asr._transcribe(asr._load_asr(config, "cpu"), audio, spans, config)

    assert loads["ctranslate2"]["local_files_only"] is True
    assert loads["model"]["local_files_only"] is True
    assert loads["processor"]["local_files_only"] is True
    for kwargs in (calls["ctranslate2"], calls["pipeline"], calls["run"], calls["run"]["generate_kwargs"]):
        assert "local_files_only" not in kwargs
    assert "model_kwargs" not in calls["pipeline"]
