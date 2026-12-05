import http.client
import io
import logging
import urllib.error
from pathlib import Path

import pytest

from pewpew_syncro import tools
from pewpew_syncro.config import Config
from pewpew_syncro.steps import translate
from pewpew_syncro.steps.base import PipelineContext, Segment, TranslateStats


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


def test_generic_model_prompt_without_glossary_is_unchanged():
    assert translate.build_prompt(["a"], "qwen3:14b", "ja", "de") == (
        "You are a professional Japanese (ja) to German (de) translator. Your goal is to "
        "accurately convey the meaning and nuances of the original Japanese text while adhering "
        "to German grammar, vocabulary, and cultural sensitivities.\n"
        "Produce only the German translation, without any additional explanations or commentary. "
        "Please translate the following Japanese text into German:\n"
        "The text is a numbered list of subtitle lines. Return the same numbers, "
        "one translated line per number, nothing else.\n\n\n1. a"
    )


def test_glossary_terms_go_before_the_numbered_lines():
    prompt = translate.build_prompt(["鬼だ"], "translategemma:12b", "ja", "de", [("鬼", "Oni")])
    head, lines = prompt.split("\n\n\n", 1)
    assert lines == "1. 鬼だ"
    assert "鬼 = Oni\n" in head


def test_glossary_entries_beyond_the_input_budget_are_dropped():
    terms = [(f"term{i}", "x" * 100) for i in range(100)]
    prompt = translate.build_prompt(["a"], "translategemma:12b", "ja", "de", terms)
    assert len(prompt) <= translate.INPUT_LIMIT_CHARS
    assert "term0 = " in prompt and "term99 = " not in prompt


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
        self.timings: list[dict] = []  # extra fields of the chat replies, in order
        self.ps: dict = {"models": []}
        monkeypatch.setattr(translate, "_post_json", self.post)
        monkeypatch.setattr(translate, "check_ollama", lambda host, model: None)
        monkeypatch.setattr(tools, "_get_json", lambda url: self.ps)

    def post(self, url, payload):
        self.calls.append((url, payload))
        if url.endswith("/api/chat"):
            prompt = payload["messages"][0]["content"]
            extra = self.timings.pop(0) if self.timings else {}
            return {"message": {"content": self.reply(prompt)}, **extra}
        return {}


def numbered_translation(prompt):
    lines = prompt.split("\n\n\n", 1)[1].splitlines()
    return "\n".join(f"{n}. de:{text.split('. ', 1)[1]}" for n, text in enumerate(lines, 1))


def run_step(segments, **settings):
    config = Config(input_video=Path("a.mp4"), ollama_host="http://x:1", translation_model="translategemma:12b", **settings)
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


def context_block(*numbers):
    lines = "".join(f"t{i} = de:t{i}\n" for i in numbers)
    return f"Previous lines (already translated, do not repeat):\n{lines}"


def test_second_batch_gets_previous_translations_as_context_and_numbers_only_new_lines(monkeypatch):
    fake = FakeOllama(monkeypatch, numbered_translation)  # answers exactly the numbered lines
    result = run_step([Segment(i, i + 1, f"t{i}") for i in range(20)], translation_context=3)
    first, second = chat_prompts(fake)
    assert "Previous lines" not in first
    head, lines = second.split("\n\n\n")
    assert f"commentary. {context_block(12, 13, 14)}Please translate" in head
    assert lines == "1. t15\n2. t16\n3. t17\n4. t18\n5. t19"
    assert [s.text for s in result.translated_segments] == [f"de:t{i}" for i in range(20)]
    assert result.translate_stats == TranslateStats(batches=2, requests=2)


def test_without_translation_context_no_prompt_has_previous_lines(monkeypatch):
    fake = FakeOllama(monkeypatch, numbered_translation)
    run_step([Segment(i, i + 1, f"t{i}") for i in range(20)], translation_context=0)
    second = chat_prompts(fake)[1]
    assert "Previous lines" not in second
    assert " = de:" not in second


def test_translation_context_limits_the_block_to_that_many_lines(monkeypatch):
    fake = FakeOllama(monkeypatch, numbered_translation)
    run_step([Segment(i, i + 1, f"t{i}") for i in range(20)], translation_context=2)
    head = chat_prompts(fake)[1].split("\n\n\n")[0]
    assert f"commentary. {context_block(13, 14)}Please translate" in head


def test_context_is_dropped_oldest_first_and_before_glossary_entries():
    previous = [(name, name[0] * 600) for name in ("old", "mid", "new")]

    def prompt(terms=()):
        result = translate.build_prompt(["a"], "translategemma:12b", "ja", "de", terms, previous=previous)
        assert len(result) <= translate.INPUT_LIMIT_CHARS
        return result

    without_terms = prompt()
    assert "old = " not in without_terms
    assert without_terms.index("mid = ") < without_terms.index("new = ")
    with_term = prompt([("term", "x" * 1200)])
    assert "term = " in with_term
    assert "Previous lines" not in with_term


def source_block(*numbers):
    lines = "".join(f"t{i}\n" for i in numbers)
    return f"Previous lines (for context only, do not translate):\n{lines}"


def test_source_context_mode_sends_earlier_source_lines_without_translations(monkeypatch):
    fake = FakeOllama(monkeypatch, numbered_translation)
    result = run_step(
        [Segment(i, i + 1, f"t{i}") for i in range(20)], translation_context=3, translation_context_mode="source"
    )
    first, second = chat_prompts(fake)
    assert "Previous lines" not in first
    head, lines = second.split("\n\n\n")
    assert f"commentary. {source_block(12, 13, 14)}Please translate" in head
    assert "de:" not in second and "already translated" not in second
    assert lines == "1. t15\n2. t16\n3. t17\n4. t18\n5. t19"
    assert [s.text for s in result.translated_segments] == [f"de:t{i}" for i in range(20)]
    assert result.translate_stats == TranslateStats(batches=2, requests=2)


def test_source_context_mode_without_context_lines_adds_no_block(monkeypatch):
    fake = FakeOllama(monkeypatch, numbered_translation)
    run_step([Segment(i, i + 1, f"t{i}") for i in range(20)], translation_context_mode="source")
    assert "Previous lines" not in chat_prompts(fake)[1]


def test_source_context_is_dropped_oldest_first_and_before_glossary_entries():
    previous = [name * 200 for name in ("old", "mid", "new")]

    def prompt(terms=()):
        result = translate.build_prompt(["a"], "translategemma:12b", "ja", "de", terms, previous_sources=previous)
        assert len(result) <= translate.INPUT_LIMIT_CHARS
        return result

    without_terms = prompt()
    assert "oldold" not in without_terms
    assert without_terms.index("midmid") < without_terms.index("newnew")
    with_term = prompt([("term", "x" * 1200)])
    assert "term = " in with_term
    assert "Previous lines" not in with_term


def test_falls_back_to_single_segments_on_mismatch(monkeypatch):
    def reply(prompt):
        lines = prompt.split("\n\n\n", 1)[1].splitlines()
        if len(lines) > 1:
            return "1. only one line"
        return f"1. de:{lines[0].split('. ', 1)[1]}"

    FakeOllama(monkeypatch, reply)
    result = run_step([Segment(0, 1, "a"), Segment(1, 2, "b")])
    assert [s.text for s in result.translated_segments] == ["de:a", "de:b"]


def chat_prompts(fake):
    return [payload["messages"][0]["content"] for url, payload in fake.calls if url.endswith("/api/chat")]


def line_count(prompt):
    return len(prompt.split("\n\n\n", 1)[1].splitlines())


def test_parsing_batches_keep_their_prompt_and_log_nothing(monkeypatch, caplog):
    fake = FakeOllama(monkeypatch, numbered_translation)
    texts = [f"t{i}" for i in range(20)]
    with caplog.at_level(logging.WARNING, logger=translate.log.name):
        result = run_step([Segment(i, i + 1, text) for i, text in enumerate(texts)])
    assert chat_prompts(fake)[0] == translate.build_prompt(texts[:15], "translategemma:12b", "ja", "de")
    assert result.translate_stats == TranslateStats(batches=2, requests=2)
    assert caplog.records == []


GIB = 2**30


def loaded(size_gib, vram_gib):
    return {"models": [{"name": "translategemma:12b", "size": size_gib * GIB, "size_vram": vram_gib * GIB}]}


def run_with_ps(monkeypatch, caplog, ps):
    fake = FakeOllama(monkeypatch, numbered_translation)
    fake.ps = ps
    with caplog.at_level(logging.WARNING, logger=translate.log.name):
        result = run_step([Segment(i, i + 1, f"t{i}") for i in range(20)])
    return result, caplog.records


def test_offloaded_model_warns_once_with_both_sizes_and_hint(monkeypatch, caplog):
    result, records = run_with_ps(monkeypatch, caplog, loaded(8, 6))
    assert result.translate_stats.batches == 2
    assert len(records) == 1
    message = records[0].getMessage()
    assert "6.0 GiB of 8.0 GiB" in message
    assert "--preset fast" in message


def test_fully_loaded_model_does_not_warn(monkeypatch, caplog):
    _, records = run_with_ps(monkeypatch, caplog, loaded(8, 8))
    assert records == []


def test_failing_memory_query_does_not_warn_or_fail_the_job(monkeypatch, caplog):
    def refuse(url):
        raise urllib.error.URLError("refused")

    FakeOllama(monkeypatch, numbered_translation)
    monkeypatch.setattr(tools, "_get_json", refuse)
    with caplog.at_level(logging.WARNING, logger=translate.log.name):
        result = run_step([Segment(i, i + 1, f"t{i}") for i in range(20)])
    assert len(result.translated_segments) == 20
    assert caplog.records == []


def test_unparsable_batch_is_retried_in_halves_with_their_own_context(monkeypatch, caplog):
    def reply(prompt):
        return "garbage" if line_count(prompt) > 10 else numbered_translation(prompt)

    fake = FakeOllama(monkeypatch, reply)
    with caplog.at_level(logging.WARNING, logger=translate.log.name):
        result = run_step([Segment(i, i + 1, f"t{i}") for i in range(20)], translation_context=3)
    prompts = chat_prompts(fake)
    assert [line_count(p) for p in prompts] == [15, 8, 7, 5]
    assert context_block(5, 6, 7) in prompts[2]  # translated by the first half
    assert [s.text for s in result.translated_segments] == [f"de:t{i}" for i in range(20)]
    assert result.translate_stats == TranslateStats(batches=2, half_retries=1, requests=4)
    assert len(caplog.records) == 1
    message = caplog.records[0].getMessage()
    assert "15 lines" in message and "half-size" in message and "expected 15 numbered lines, found 0" in message


def test_halves_that_fail_too_go_line_by_line(monkeypatch, caplog):
    def reply(prompt):
        return numbered_translation(prompt) if line_count(prompt) == 1 else "1. only one line"

    fake = FakeOllama(monkeypatch, reply)
    with caplog.at_level(logging.WARNING, logger=translate.log.name):
        result = run_step([Segment(i, i + 1, f"t{i}") for i in range(4)], translation_context=3)
    prompts = chat_prompts(fake)
    assert [line_count(p) for p in prompts] == [4, 2, 1, 1, 2, 1, 1]
    assert context_block(0, 1) in prompts[4]  # the second half
    assert context_block(0, 1, 2) in prompts[-1]  # a single line
    assert [s.text for s in result.translated_segments] == [f"de:t{i}" for i in range(4)]
    assert result.translate_stats == TranslateStats(batches=1, half_retries=1, line_fallbacks=2, requests=7)
    stages = ["half-size" in r.getMessage() for r in caplog.records]
    assert stages == [True, False, False]
    assert [r.levelno for r in caplog.records] == [logging.WARNING] * 3


def ollama_timings(load, prompt_count, prompt, count, duration):
    fields = {
        "load_duration": load, "prompt_eval_count": prompt_count, "prompt_eval_duration": prompt,
        "eval_count": count, "eval_duration": duration,
    }
    return {name: value for name, value in fields.items() if value is not None}


def test_reply_timings_are_summed_over_all_requests_including_retries(monkeypatch):
    def reply(prompt):
        return "garbage" if line_count(prompt) > 10 else numbered_translation(prompt)

    fake = FakeOllama(monkeypatch, reply)
    fake.timings = [
        ollama_timings(2_000_000_000, 100, 1_000_000_000, 10, 500_000_000),  # the batch that does not parse
        ollama_timings(250_000_000, 50, 500_000_000, 20, 1_000_000_000),
        ollama_timings(None, None, None, 30, 1_500_000_000),
        ollama_timings(250_000_000, 40, 250_000_000, 40, 2_000_000_000),
    ]
    stats = run_step([Segment(i, i + 1, f"t{i}") for i in range(20)]).translate_stats
    assert stats == TranslateStats(
        batches=2, half_retries=1, requests=4,
        load_seconds=2.5, prompt_tokens=190, prompt_seconds=1.75, output_tokens=100, output_seconds=5.0,
    )


def test_a_timing_field_that_no_reply_has_stays_none(monkeypatch):
    fake = FakeOllama(monkeypatch, numbered_translation)
    fake.timings = [{"eval_count": 7}]
    stats = run_step([Segment(i, i + 1, f"t{i}") for i in range(20)]).translate_stats
    assert stats == TranslateStats(batches=2, requests=2, output_tokens=7)
    assert (stats.load_seconds, stats.prompt_tokens, stats.prompt_seconds, stats.output_seconds) == (None,) * 4


def test_unloads_model_when_translation_fails(monkeypatch):
    fake = FakeOllama(monkeypatch, lambda prompt: "")
    with pytest.raises(translate.TranslationError):
        run_step([Segment(0, 1, "a")])
    assert fake.calls[-1][1] == {"model": "translategemma:12b", "keep_alive": 0}


def test_keep_loaded_skips_the_unload_after_a_successful_translation(monkeypatch):
    fake = FakeOllama(monkeypatch, numbered_translation)
    config = Config(input_video=Path("a.mp4"))
    translate.Translate(keep_loaded=True).run(PipelineContext(config, segments=[Segment(0, 1, "a")]))
    assert [url.rsplit("/", 1)[1] for url, _ in fake.calls] == ["chat"]


def test_keep_loaded_still_unloads_when_translation_fails(monkeypatch):
    fake = FakeOllama(monkeypatch, lambda prompt: "")
    config = Config(input_video=Path("a.mp4"))
    with pytest.raises(translate.TranslationError):
        translate.Translate(keep_loaded=True).run(PipelineContext(config, segments=[Segment(0, 1, "a")]))
    assert fake.calls[-1][1] == {"model": config.translation_model, "keep_alive": 0}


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


def resident(monkeypatch, caplog, models):
    """Run the pre-transcribe check against a faked /api/ps; returns the fake and the warnings."""
    fake = FakeOllama(monkeypatch, numbered_translation)
    fake.ps = {"models": [{"name": name, "size": size_vram, "size_vram": size_vram} for name, size_vram in models]}
    with caplog.at_level(logging.WARNING, logger=translate.log.name):
        translate.free_ollama_vram("http://x:1", "translategemma:12b")
    return fake, caplog.records


def test_foreign_model_in_vram_is_warned_once_and_not_unloaded(monkeypatch, caplog):
    fake, records = resident(monkeypatch, caplog, [("qwen3:14b", 3 * GIB), ("gemma:2b", GIB)])
    assert len(records) == 1
    message = records[0].getMessage()
    assert "'qwen3:14b' 3.0 GiB" in message and "ollama stop qwen3:14b" in message
    assert "'gemma:2b' 1.0 GiB" in message and "ollama stop gemma:2b" in message
    assert fake.calls == []


def test_translation_model_in_vram_is_unloaded_and_foreign_one_is_not(monkeypatch, caplog):
    fake, records = resident(monkeypatch, caplog, [("translategemma:12b", 8 * GIB), ("qwen3:14b", GIB)])
    assert fake.calls == [("http://x:1/api/generate", {"model": "translategemma:12b", "keep_alive": 0})]
    assert len(records) == 1
    assert "'translategemma:12b' 8.0 GiB (unloaded" in records[0].getMessage()
    assert "ollama stop qwen3:14b" in records[0].getMessage()


def test_nothing_in_vram_is_silent(monkeypatch, caplog):
    fake, records = resident(monkeypatch, caplog, [("qwen3:14b", 0)])
    assert records == [] and fake.calls == []


def test_failing_ps_or_unload_is_ignored(monkeypatch, caplog):
    def refuse(url):
        raise urllib.error.URLError("refused")

    FakeOllama(monkeypatch, numbered_translation)
    monkeypatch.setattr(tools, "_get_json", refuse)
    translate.free_ollama_vram("http://x:1", "translategemma:12b")

    fake, _ = resident(monkeypatch, caplog, [])
    fake.ps = {"models": [{"name": "translategemma:12b", "size": 1, "size_vram": 1}]}
    monkeypatch.setattr(tools, "_get_json", lambda url: fake.ps)
    monkeypatch.setattr(translate, "_post_json", refuse)
    caplog.clear()
    with caplog.at_level(logging.WARNING, logger=translate.log.name):
        translate.free_ollama_vram("http://x:1", "translategemma:12b")
    assert "could not unload" in caplog.records[0].getMessage()


def refuse_chat(monkeypatch, code, body):
    def post(url, payload):
        raise urllib.error.HTTPError(url, code, "Internal Server Error", {}, io.BytesIO(body))

    monkeypatch.setattr(translate, "_post_json", post)


def test_memory_error_of_ollama_names_model_status_text_and_fix(monkeypatch):
    refuse_chat(monkeypatch, 500, b'{"error":"model requires more system memory (9.1 GiB) than is available (5.0 GiB)"}')
    with pytest.raises(translate.TranslationError) as raised:
        translate._chat("http://x:1", "translategemma:12b", "p")
    message = str(raised.value)
    assert "'translategemma:12b'" in message and "HTTP 500" in message
    assert "model requires more system memory (9.1 GiB) than is available (5.0 GiB)" in message
    assert "--preset fast" in message and "free GPU memory" in message
    assert isinstance(raised.value.__cause__, urllib.error.HTTPError)


def test_other_http_error_keeps_its_text_without_a_memory_hint(monkeypatch):
    refuse_chat(monkeypatch, 500, b"llama runner crashed")
    with pytest.raises(translate.TranslationError) as raised:
        translate._chat("http://x:1", "translategemma:12b", "p")
    assert "(HTTP 500): llama runner crashed" in str(raised.value)
    assert "--preset fast" not in str(raised.value)


def refuse_connection(*args):
    raise urllib.error.URLError(ConnectionRefusedError())


def time_out(*args):
    raise TimeoutError("timed out")


@pytest.mark.parametrize("chat", [refuse_connection, time_out])
def test_unanswered_chat_names_model_host_batch_timeout_and_fix(monkeypatch, chat):
    FakeOllama(monkeypatch, chat)
    with pytest.raises(translate.TranslationError) as raised:
        run_step([Segment(0, 1, "a"), Segment(1, 2, "b")])
    message = str(raised.value)
    assert "'translategemma:12b'" in message and "http://x:1" in message
    assert "batch of 2 lines" in message and "timeout 600 s" in message
    assert "`ollama serve`" in message and "--preset fast" in message
    assert isinstance(raised.value.__cause__, (urllib.error.URLError, TimeoutError))


def test_failing_unload_is_logged_and_keeps_the_chat_error(monkeypatch, caplog):
    FakeOllama(monkeypatch, numbered_translation)
    monkeypatch.setattr(translate, "_post_json", refuse_connection)  # chat and unload
    with caplog.at_level(logging.WARNING, logger=translate.log.name):
        with pytest.raises(translate.TranslationError, match="batch of 1 lines"):
            run_step([Segment(0, 1, "a")])
    assert [r.levelno for r in caplog.records] == [logging.WARNING]
    assert "Could not unload 'translategemma:12b'" in caplog.records[0].getMessage()


@pytest.mark.parametrize(
    "error",
    [
        http.client.RemoteDisconnected("Remote end closed connection without response"),
        http.client.IncompleteRead(b""),
        ConnectionResetError(),
    ],
)
def test_dropped_connection_is_a_translation_error_naming_model_and_host(monkeypatch, error):
    def drop(url, payload):
        raise error

    FakeOllama(monkeypatch, numbered_translation)
    monkeypatch.setattr(translate, "_post_json", drop)  # chat and unload
    with pytest.raises(translate.TranslationError) as raised:
        run_step([Segment(0, 1, "a")])
    message = str(raised.value)
    assert "'translategemma:12b'" in message and "http://x:1" in message
    assert raised.value.__cause__ is error


def prompts_with_glossary(monkeypatch, tmp_path, texts, glossary_text):
    path = tmp_path / "g.txt"
    path.write_text(glossary_text, encoding="utf-8")
    fake = FakeOllama(monkeypatch, numbered_translation)
    config = Config(input_video=Path("a.mp4"), ollama_host="http://x:1", translation_model="translategemma:12b", glossary_path=path)
    segments = [Segment(i, i + 1, text) for i, text in enumerate(texts)]
    translate.Translate().run(PipelineContext(config=config, segments=segments))
    return [payload["messages"][0]["content"] for url, payload in fake.calls if url.endswith("/api/chat")]


def test_glossary_block_only_for_batches_with_matching_terms(monkeypatch, tmp_path):
    texts = ["鬼が来た"] + [f"t{i}" for i in range(1, 20)]
    first, second = prompts_with_glossary(monkeypatch, tmp_path, texts, "鬼 = Oni\n犬 = Hund\n")
    assert "鬼 = Oni" in first and "犬" not in first
    assert translate.GLOSSARY_TITLE not in second


def test_glossary_term_in_context_segments_is_included(monkeypatch, tmp_path):
    texts = [f"t{i}" for i in range(14)] + ["鬼"] + [f"u{i}" for i in range(6)]
    _, second = prompts_with_glossary(monkeypatch, tmp_path, texts, "鬼 = Oni\n")
    assert "鬼 = Oni" in second
