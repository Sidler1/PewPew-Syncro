import io
import urllib.error
from pathlib import Path

import pytest

from pewpew_syncro.config import Config
from pewpew_syncro.steps import translate
from pewpew_syncro.steps.base import PipelineContext, Segment


def test_translategemma_prompt_uses_fixed_template_and_numbered_lines():
    prompt = translate.build_prompt(["こんにちは", "元気？"], "translategemma:12b", "ja", "de")
    assert prompt == (
        "You are a professional Japanese (ja) to German (de) translator. Your goal is to "
        "accurately convey the meaning and nuances of the original Japanese text while adhering "
        "to German grammar, vocabulary, and cultural sensitivities.\n"
        "Produce only the German translation, without any additional explanations or commentary. "
        "Please translate the following Japanese text into German:\n\n\n"
        "1. こんにちは\n2. 元気？"
    )


def test_generic_model_prompt_asks_for_numbered_output():
    prompt = translate.build_prompt(["a"], "qwen3:14b", "ja", "de")
    assert "same numbers" in prompt


def test_parse_numbered_accepts_wrapped_lines():
    assert translate.parse_numbered("1. Hallo\n2. Wie geht\nes dir?\n", 2) == ["Hallo", "Wie geht es dir?"]


@pytest.mark.parametrize(
    "reply",
    ["1. Hallo", "1. Hallo\n3. Tschüss", "1. Hallo\n2. ", "Hallo\nTschüss"],
)
def test_parse_numbered_rejects_mismatch(reply):
    assert translate.parse_numbered(reply, 2) is None


class FakeOllama:
    """Fake HTTP layer: answers chat requests with `reply(prompt)`, records all calls."""

    def __init__(self, monkeypatch, reply):
        self.reply = reply
        self.calls = []
        monkeypatch.setattr(translate, "_post_json", self.post)
        monkeypatch.setattr(translate, "check_ollama", lambda host, model: None)

    def post(self, url, payload):
        self.calls.append((url, payload))
        if url.endswith("/api/chat"):
            prompt = payload["messages"][0]["content"]
            return {"message": {"content": self.reply(prompt)}}
        return {}


def numbered_translation(prompt):
    lines = prompt.split("\n\n\n", 1)[1].splitlines()
    return "\n".join(f"{n}. de:{text.split('. ', 1)[1]}" for n, text in enumerate(lines, 1))


def run_step(segments):
    config = Config(input_video=Path("a.mp4"), ollama_host="http://x:1")
    return translate.Translate().run(PipelineContext(config=config, segments=segments))


def test_translates_one_to_one_and_unloads_model(monkeypatch):
    fake = FakeOllama(monkeypatch, numbered_translation)
    segments = [Segment(i, i + 1, f"t{i}") for i in range(20)]
    result = run_step(segments)
    assert [s.text for s in result.translated_segments] == [f"de:t{i}" for i in range(20)]
    assert [(s.start, s.end) for s in result.translated_segments] == [(i, i + 1) for i in range(20)]
    url, payload = fake.calls[-1]
    assert url == "http://x:1/api/generate"
    assert payload == {"model": "translategemma:12b", "keep_alive": 0}


def test_second_batch_gets_previous_segments_as_context(monkeypatch):
    fake = FakeOllama(monkeypatch, numbered_translation)
    run_step([Segment(i, i + 1, f"t{i}") for i in range(20)])
    second = fake.calls[1][1]["messages"][0]["content"]
    assert "1. t12\n2. t13\n3. t14\n4. t15" in second


def test_falls_back_to_single_segments_on_mismatch(monkeypatch):
    def reply(prompt):
        lines = prompt.split("\n\n\n", 1)[1].splitlines()
        if len(lines) > 1:
            return "1. only one line"
        return f"1. de:{lines[0].split('. ', 1)[1]}"

    FakeOllama(monkeypatch, reply)
    result = run_step([Segment(0, 1, "a"), Segment(1, 2, "b")])
    assert [s.text for s in result.translated_segments] == ["de:a", "de:b"]


def test_unloads_model_when_translation_fails(monkeypatch):
    fake = FakeOllama(monkeypatch, lambda prompt: "")
    with pytest.raises(translate.TranslationError):
        run_step([Segment(0, 1, "a")])
    assert fake.calls[-1][1] == {"model": "translategemma:12b", "keep_alive": 0}


def test_retries_without_think_when_model_has_no_thinking_mode(monkeypatch):
    seen = []

    def post(url, payload):
        seen.append("think" in payload)
        if "think" in payload:
            body = io.BytesIO(b'{"error":"model does not support thinking"}')
            raise urllib.error.HTTPError(url, 400, "Bad Request", {}, body)
        return {"message": {"content": "1. Hallo"}}

    monkeypatch.setattr(translate, "_post_json", post)
    assert translate._chat("http://x:1", "translategemma:12b", "p") == "1. Hallo"
    assert seen == [True, False]
