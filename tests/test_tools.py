import urllib.error
from pathlib import Path

import pytest

from pewpew_syncro import tools


def fake_server(monkeypatch, models):
    def get_json(url):
        if url.endswith("/api/version"):
            return {"version": "0.40.19"}
        return {"models": [{"name": m} for m in models]}

    monkeypatch.setattr(tools, "_get_json", get_json)


def test_error_docs_pages_exist():
    root = Path(__file__).resolve().parent.parent
    for page in ("docs/install-rocm.md", "docs/install-cuda.md", "docs/usage.md"):
        assert page in tools.DOCS_PAGE
        assert (root / page).is_file()


def test_ollama_model_present(monkeypatch):
    fake_server(monkeypatch, ["translategemma:12b"])
    assert tools.check_ollama("localhost:11434", "translategemma:12b") == "0.40.19"
    assert tools.ollama_version("localhost:11434") == "0.40.19"


def test_ollama_model_missing_names_pull_and_docs(monkeypatch):
    fake_server(monkeypatch, ["qwen3:14b"])
    with pytest.raises(tools.ToolError) as err:
        tools.check_ollama("http://localhost:11434", "translategemma:12b")
    assert "ollama pull translategemma:12b" in str(err.value)
    assert tools.DOCS_PAGE in str(err.value)


def test_ollama_loaded_size_reads_size_and_size_vram(monkeypatch):
    ps = {"models": [{"name": "other:1b", "size": 1, "size_vram": 1}, {"name": "translategemma:12b", "size": 8, "size_vram": 5}]}
    monkeypatch.setattr(tools, "_get_json", lambda url: ps)
    assert tools.ollama_loaded_size("http://h:1", "translategemma:12b") == (8, 5)
    assert tools.ollama_loaded_size("http://h:1", "missing:1b") is None


@pytest.mark.parametrize("reply", [{"models": [{"name": "m:1", "size": 8}]}, {"models": "x"}, ["x"]])
def test_ollama_loaded_size_is_none_on_bad_answer(monkeypatch, reply):
    monkeypatch.setattr(tools, "_get_json", lambda url: reply)
    assert tools.ollama_loaded_size("http://h:1", "m:1") is None


def test_ollama_vram_models_lists_models_that_hold_vram(monkeypatch):
    ps = {"models": [{"name": "a:1", "size_vram": 5}, {"name": "cpu:1", "size_vram": 0}, {"model": "b:2", "size_vram": 7}, {"name": "bad"}]}
    monkeypatch.setattr(tools, "_get_json", lambda url: ps)
    assert tools.ollama_vram_models("http://h:1") == [("a:1", 5), ("b:2", 7)]


def test_ollama_vram_models_is_empty_on_error(monkeypatch):
    def refuse(url):
        raise urllib.error.URLError("refused")

    monkeypatch.setattr(tools, "_get_json", refuse)
    assert tools.ollama_vram_models("http://h:1") == []


def test_ollama_unreachable(monkeypatch):
    def refuse(url):
        raise urllib.error.URLError("refused")

    monkeypatch.setattr(tools, "_get_json", refuse)
    with pytest.raises(tools.ToolError) as err:
        tools.check_ollama("http://localhost:11434", "translategemma:12b")
    assert "ollama serve" in str(err.value)
    assert tools.DOCS_PAGE in str(err.value)
