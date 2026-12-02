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


def test_ollama_unreachable(monkeypatch):
    def refuse(url):
        raise urllib.error.URLError("refused")

    monkeypatch.setattr(tools, "_get_json", refuse)
    with pytest.raises(tools.ToolError) as err:
        tools.check_ollama("http://localhost:11434", "translategemma:12b")
    assert "ollama serve" in str(err.value)
    assert tools.DOCS_PAGE in str(err.value)
