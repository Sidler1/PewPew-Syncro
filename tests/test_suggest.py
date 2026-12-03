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


def run_suggest(monkeypatch, library, reply, calls=None, lines=(("桃太郎が来た", "Momotaro kam"),)):
    """Run the step on `lines`; a list `reply` answers one chat call per item. Returns the prompts."""
    calls = [] if calls is None else calls

    def post(url, payload):
        calls.append(payload)
        if "messages" not in payload:
            return {}
        answer = reply.pop(0) if isinstance(reply, list) else reply
        if isinstance(answer, Exception):
            raise answer
        return {"message": {"content": answer}}

    monkeypatch.setattr(translate, "_post_json", post)
    config = Config(input_video=Path("a.mp4"), ollama_host="http://x:1", series_id=1, library_path=library.path)
    context = PipelineContext(
        config=config,
        segments=[Segment(0, 1, ja) for ja, _ in lines],
        translated_segments=[Segment(0, 1, de) for _, de in lines],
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


def test_long_input_is_sent_completely_in_consecutive_chunks(monkeypatch, library):
    library.create_series("Momo")
    lines = [(f"{i}" + "あ" * 700, f"Zeile {i}") for i in range(7)]
    lines.insert(2, ("長" * 3000, "lang"))
    calls = []
    prompts = run_suggest(monkeypatch, library, "[]", calls, lines)

    chunks = [prompt.split("\n\n", 1)[1].split("\n") for prompt in prompts]
    assert len(chunks) > 2
    assert [line for chunk in chunks for line in chunk] == [f"{ja} | {de}" for ja, de in lines]
    assert [f"{'長' * 3000} | lang"] in chunks
    assert all(len(prompt) <= 2500 for prompt in prompts if "長" not in prompt)
    assert [call for call in calls if "messages" not in call] == [calls[-1]]
    assert calls[-1]["keep_alive"] == 0


def test_a_failing_chunk_keeps_the_suggestions_of_the_others(monkeypatch, library, caplog):
    library.create_series("Momo")
    first = json.dumps([{"kind": "term", "ja": "鬼", "de": "Dämon"}])
    last = json.dumps([{"kind": "term", "ja": "鬼", "de": "Oni"}, {"kind": "name", "ja": "猿", "de": "Affe"}])
    calls = []
    lines = [(character * 1500, "x") for character in "あいう"]
    prompts = run_suggest(monkeypatch, library, [first, OSError("connection reset"), last], calls, lines)

    assert len(prompts) == 3
    assert [(kind, ja, de) for kind, ja, de, _ in pending(library, 1)] == [("term", "鬼", "Dämon"), ("name", "猿", "Affe")]
    assert "part 2 of 3" in caplog.text and "connection reset" in caplog.text
    assert [call for call in calls if "messages" not in call] == [calls[-1]]


def test_pipeline_has_the_suggest_step_only_with_a_series(tmp_path):
    plain = [step.name for step in default_pipeline(Config(input_video=Path("a.mp4"))).steps]
    series = Config(input_video=Path("a.mp4"), series_id=1, library_path=tmp_path / "l.sqlite3")
    with_series = [step.name for step in default_pipeline(series).steps]
    assert "suggest" not in plain
    after = plain.index("translate") + 1
    assert with_series == plain[:after] + ["suggest"] + plain[after:]
