import json
from pathlib import Path

import pytest

from pewpew_syncro.config import Config
from pewpew_syncro.library import Library
from pewpew_syncro.pipeline import default_pipeline
from pewpew_syncro.steps import suggest, translate
from pewpew_syncro.steps.base import PipelineContext, Segment


@pytest.fixture
def library(tmp_path):
    return Library(tmp_path / "library.sqlite3")


def run_suggest(monkeypatch, library, reply, calls=None):
    calls = [] if calls is None else calls

    def post(url, payload):
        calls.append(payload)
        if "messages" not in payload:
            return {}
        if isinstance(reply, Exception):
            raise reply
        return {"message": {"content": reply}}

    monkeypatch.setattr(translate, "_post_json", post)
    config = Config(input_video=Path("a.mp4"), ollama_host="http://x:1", series_id=1, library_path=library.path)
    context = PipelineContext(
        config=config,
        segments=[Segment(0, 1, "桃太郎が来た")],
        translated_segments=[Segment(0, 1, "Momotaro kam")],
    )
    assert suggest.Suggest().run(context) is context
    return [call["messages"][0]["content"] for call in calls if "messages" in call]


def pending(library, series_id):
    return [(s["kind"], s["ja"], s["de"], s["context"]) for s in library.get_series(series_id)["suggestions"]]


def test_valid_json_adds_pending_suggestions(monkeypatch, library):
    library.create_series("Momo")
    reply = json.dumps([
        {"kind": "name", "ja": "桃太郎", "de": "Momotaro", "context": "桃太郎が来た"},
        {"kind": "term", "ja": "鬼", "de": "Dämon", "context": ""},
    ])
    (prompt,) = run_suggest(monkeypatch, library, f"Here you go:\n```json\n{reply}\n```")
    assert "桃太郎が来た | Momotaro kam" in prompt
    assert pending(library, 1) == [
        ("name", "桃太郎", "Momotaro", "桃太郎が来た"),
        ("term", "鬼", "Dämon", ""),
    ]


def test_known_pending_and_rejected_entries_are_skipped(monkeypatch, library):
    series = library.create_series("Momo")
    library.add_glossary_entry(series, "鬼", "Dämon")
    library.add_register_entry(series, "桃太郎", "Momotaro")
    library.add_suggestions(series, [{"kind": "term", "ja": "刀", "de": "Schwert"}])
    library.add_suggestions(series, [{"kind": "name", "ja": "犬", "de": "Hund"}])
    library.reject_suggestion(2)
    reply = json.dumps([
        {"kind": "term", "ja": "鬼", "de": "Oni"},
        {"kind": "name", "ja": "桃太郎", "de": "Momo"},
        {"kind": "term", "ja": "刀", "de": "Klinge"},
        {"kind": "name", "ja": "犬", "de": "Hund"},
        {"kind": "name", "ja": "猿", "de": "Affe"},
    ])
    run_suggest(monkeypatch, library, reply)
    assert [(kind, ja) for kind, ja, _, _ in pending(library, series)] == [("term", "刀"), ("name", "猿")]


@pytest.mark.parametrize("reply", ["not json", "[1, {", '{"kind": "name"}', OSError("connection refused")])
def test_bad_reply_or_failure_stores_nothing_and_does_not_raise(monkeypatch, library, caplog, reply):
    library.create_series("Momo")
    run_suggest(monkeypatch, library, reply)
    assert pending(library, 1) == []
    assert "suggestions skipped" in caplog.text


@pytest.mark.parametrize("reply", ["[]", OSError("connection refused")])
def test_the_last_ollama_call_unloads_the_model_also_after_a_failure(monkeypatch, library, reply):
    library.create_series("Momo")
    calls = []
    run_suggest(monkeypatch, library, reply, calls)
    assert "messages" in calls[0]
    assert calls[-1] == {"model": Config(input_video=Path("a.mp4")).translation_model, "keep_alive": 0}


def test_invalid_entries_are_dropped_but_valid_ones_stay(monkeypatch, library):
    library.create_series("Momo")
    reply = json.dumps([{"kind": "place", "ja": "山", "de": "Berg"}, {"kind": "term", "ja": "", "de": "x"}, {"kind": "term", "ja": "鬼", "de": "Dämon"}])
    run_suggest(monkeypatch, library, reply)
    assert [(kind, ja) for kind, ja, _, _ in pending(library, 1)] == [("term", "鬼")]


def test_pipeline_has_the_suggest_step_only_with_a_series(tmp_path):
    plain = [step.name for step in default_pipeline(Config(input_video=Path("a.mp4"))).steps]
    series = Config(input_video=Path("a.mp4"), series_id=1, library_path=tmp_path / "l.sqlite3")
    with_series = [step.name for step in default_pipeline(series).steps]
    assert "suggest" not in plain
    assert with_series == plain + ["suggest"]
