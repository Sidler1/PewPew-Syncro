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
    assert [repo for repo, _ in hub] == TRANSFORMERS + CTRANSLATE2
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
    assert hub == [("openai/whisper-large-v3-turbo", {"local_files_only": True})]


def test_ctranslate2_check_names_the_ctranslate2_repository(monkeypatch):
    fake_hub(monkeypatch, fail=CTRANSLATE2)
    monkeypatch.setitem(sys.modules, "torch", types.SimpleNamespace(version=types.SimpleNamespace(hip=None)))
    with pytest.raises(ToolError, match="Systran/faster-whisper-large-v3"):
        asr.check_asr_model(Config(input_video=Path("a.mp4"), asr_backend="ctranslate2"))


def test_downloaded_model_passes_the_check(monkeypatch):
    fake_hub(monkeypatch)
    asr.check_asr_model(Config(input_video=Path("a.mp4")))


def test_local_model_directory_needs_no_download(monkeypatch, tmp_path):
    hub = fake_hub(monkeypatch)
    asr.check_asr_model(Config(input_video=Path("a.mp4"), asr_model=str(tmp_path)))
    assert hub == []


def test_both_backends_load_offline(monkeypatch):
    seen = {}

    class WhisperModel:
        def __init__(self, model, **kwargs):
            seen["ctranslate2"] = kwargs

    def pipeline(*args, **kwargs):
        seen["transformers"] = kwargs
        return types.SimpleNamespace(model=types.SimpleNamespace(generate=None))

    monkeypatch.setitem(sys.modules, "faster_whisper", types.SimpleNamespace(WhisperModel=WhisperModel))
    monkeypatch.setitem(sys.modules, "transformers", types.SimpleNamespace(pipeline=pipeline))
    monkeypatch.setitem(sys.modules, "torch", types.SimpleNamespace(float16=1, float32=2, Tensor=int))
    config = Config(input_video=Path("a.mp4"))
    asr._load_ct2(config, "cpu")
    asr._load_asr(config, "cpu")
    assert seen["ctranslate2"]["local_files_only"] is True
    assert seen["transformers"]["local_files_only"] is True
