"""Translation of segments through the local Ollama HTTP API."""

from __future__ import annotations

import http.client
import json
import logging
import re
import urllib.error
import urllib.request
from collections.abc import Mapping, Sequence
from dataclasses import replace

from pewpew_syncro import glossary, skip
from pewpew_syncro.library import Library
from pewpew_syncro.steps.base import PipelineContext, Segment, TranslateStats
from pewpew_syncro.tools import (
    _base_url,
    _normalize_model,
    check_ollama,
    fail_message,
    ollama_loaded_size,
    ollama_vram_models,
)
from pewpew_syncro.vocalization import SPEECH

BATCH_SIZE = 15
# Preceding lines searched for glossary and register entries, at least.
TERM_LOOKBACK = 3
NUM_CTX = 4096
REQUEST_TIMEOUT_S = 600
ERROR_TEXT_CHARS = 300
# TranslateGemma reads at most 2K input tokens. One character is counted as one token, which
# is above the real rate for Japanese and German, so the glossary never pushes the prompt over.
INPUT_LIMIT_CHARS = 2048
# TranslateStats field to the field of an Ollama reply; the durations are in nanoseconds.
TIMING_FIELDS = {
    "load_seconds": "load_duration",
    "prompt_tokens": "prompt_eval_count",
    "prompt_seconds": "prompt_eval_duration",
    "output_tokens": "eval_count",
    "output_seconds": "eval_duration",
}

GLOSSARY_TITLE = "Use these fixed translations for the terms:\n"
REGISTER_TITLE = "Character names, spelling and form of address:\n"
CONTEXT_TITLE = "Previous lines (already translated, do not repeat):\n"
SOURCE_CONTEXT_TITLE = "Previous lines (for context only, do not translate):\n"

log = logging.getLogger(__name__)

LANGUAGE_NAMES = {
    "de": "German", "en": "English", "es": "Spanish", "fr": "French", "it": "Italian",
    "ja": "Japanese", "ko": "Korean", "nl": "Dutch", "pt": "Portuguese", "ru": "Russian",
    "zh": "Chinese",
}

_NUMBERED_LINE = re.compile(r"^\s*(\d+)[.)]\s*(.*)$")


class TranslationError(RuntimeError):
    """The model did not return a usable translation."""


def language_name(code: str) -> str:
    return LANGUAGE_NAMES.get(code, code)


def build_prompt(
    texts: list[str],
    model: str,
    source: str,
    target: str,
    terms: Sequence[tuple[str, str]] = (),
    names: Sequence[str] = (),
    previous: Sequence[tuple[str, str]] = (),
    previous_sources: Sequence[str] = (),
) -> str:
    """Numbered lines in one user message; TranslateGemma gets its fixed template.

    `names` are formatted register lines and `terms` glossary entries (longest first). Earlier lines
    (oldest first) come as `previous` with their translation or as `previous_sources` without. Only
    what fits the input limit is added: names, then terms, then the newest earlier lines.
    """
    src, tgt = language_name(source), language_name(target)
    intro = (
        f"You are a professional {src} ({source}) to {tgt} ({target}) translator. "
        f"Your goal is to accurately convey the meaning and nuances of the original {src} text "
        f"while adhering to {tgt} grammar, vocabulary, and cultural sensitivities.\n"
        f"Produce only the {tgt} translation, without any additional explanations or commentary. "
    )
    instruction = f"Please translate the following {src} text into {tgt}:"
    suffix = ""
    if "translategemma" not in model:
        suffix = (
            "\nThe text is a numbered list of subtitle lines. Return the same numbers, "
            "one translated line per number, nothing else."
        )
    lines = "\n".join(f"{i}. {_one_line(text)}" for i, text in enumerate(texts, 1))
    body = f"{suffix}\n\n\n{lines}"
    budget = INPUT_LIMIT_CHARS - len(intro + instruction + body)
    register = _block(REGISTER_TITLE, list(names), budget)
    glossary_lines = [f"{term} = {translation}" for term, translation in terms]
    block = _block(GLOSSARY_TITLE, glossary_lines, budget - len(register))
    if previous_sources:
        title, earlier = SOURCE_CONTEXT_TITLE, [_one_line(text) for text in previous_sources]
    else:
        title = CONTEXT_TITLE
        earlier = [f"{_one_line(text)} = {_one_line(translation)}" for text, translation in previous]
    context = _context_block(title, earlier, budget - len(register) - len(block))
    return f"{intro}{context}{register}{block}{instruction}{body}"


def _block(title: str, lines: list[str], budget: int) -> str:
    """`lines` that fit into `budget` characters below `title`, '' when none does."""
    budget -= len(title)
    chosen: list[str] = []
    for line in lines:
        if len(line) + 1 > budget:
            log.debug("Prompt entry dropped, prompt budget exhausted: %s", line)
            continue
        budget -= len(line) + 1
        chosen.append(line + "\n")
    return title + "".join(chosen) if chosen else ""


def _context_block(title: str, lines: list[str], budget: int) -> str:
    """`lines` below `title`, oldest dropped until it fits `budget`, '' when none does."""
    kept = [line + "\n" for line in lines]
    while kept and len(title) + sum(map(len, kept)) > budget:
        del kept[0]
    return title + "".join(kept) if kept else ""


def _one_line(text: str) -> str:
    return " ".join(text.split())


def parse_numbered(content: str, expected: int) -> list[str] | None:
    """Parse '1. text' lines into exactly `expected` translations, else None."""
    entries: list[list[str]] = []
    for line in content.splitlines():
        match = _NUMBERED_LINE.match(line)
        if match:
            if int(match.group(1)) != len(entries) + 1:
                return None
            entries.append([match.group(2).strip()])
        elif line.strip() and entries:
            entries[-1].append(line.strip())
    texts = [" ".join(part for part in entry if part) for entry in entries]
    if len(texts) != expected or not all(texts):
        return None
    return texts


def _post_json(url: str, payload: dict) -> dict:
    request = urllib.request.Request(
        url, json.dumps(payload).encode(), {"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_S) as response:
        return json.load(response)


def _add_timings(stats: TranslateStats, reply: dict) -> None:
    for name, key in TIMING_FIELDS.items():
        value = reply.get(key)
        if value is not None:
            if name.endswith("_seconds"):
                value /= 1e9
            setattr(stats, name, (getattr(stats, name) or 0) + value)


def _chat(
    base: str, model: str, prompt: str, batch_size: int | None = None, stats: TranslateStats | None = None
) -> str:
    """The model's reply; `batch_size` is the number of subtitle lines in the prompt, for errors.

    The reply's timings are added to `stats`.
    """
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        "think": False,
        "options": {"temperature": 0, "num_ctx": NUM_CTX},
    }
    try:
        try:
            reply = _post_json(f"{base}/api/chat", payload)
        except urllib.error.HTTPError as err:
            body = _error_body(err)
            # Models without a thinking mode reject the `think` field.
            if err.code != 400 or "think" not in body:
                raise _chat_error(model, err, body) from err
            del payload["think"]
            try:
                reply = _post_json(f"{base}/api/chat", payload)
            except urllib.error.HTTPError as retry:
                raise _chat_error(model, retry, _error_body(retry)) from retry
    # Outside, so that it covers the retry too. Errors while reading the reply are not URLErrors.
    except (urllib.error.URLError, TimeoutError, ConnectionError, http.client.HTTPException) as err:
        raise _connection_error(base, model, batch_size, err) from err
    if stats is not None:
        _add_timings(stats, reply)
    return reply["message"]["content"]


def _connection_error(
    base: str, model: str, batch_size: int | None, err: OSError | http.client.HTTPException
) -> TranslationError:
    reason = getattr(err, "reason", err)
    batch = f"batch of {batch_size} lines, " if batch_size else ""
    problem = (
        f"Ollama at {base} did not answer the request for '{model}' "
        f"({batch}timeout {REQUEST_TIMEOUT_S} s): {str(reason) or type(reason).__name__}"
    )
    fix = "check that `ollama serve` is running; with --preset fast the model answers faster."
    return TranslationError(fail_message(problem, fix))


def _error_body(err: urllib.error.HTTPError) -> str:
    return err.read().decode("utf-8", errors="replace")


def _chat_error(model: str, err: urllib.error.HTTPError, body: str) -> TranslationError:
    """Name the model, the status and Ollama's own error text; memory errors get a fix."""
    try:
        text = json.loads(body)["error"]
    except (ValueError, TypeError, KeyError):
        text = body
    text = " ".join(str(text).split())[:ERROR_TEXT_CHARS] or str(err.reason)
    problem = f"Ollama could not translate with '{model}' (HTTP {err.code}): {text}"
    if "memory" in text.lower():
        return TranslationError(fail_message(problem, "run with --preset fast, or free GPU memory used by other programs."))
    return TranslationError(problem)


class _Translator:
    """Translates ranges of `sources`; a batch that does not parse is retried in halves, then per line."""

    def __init__(
        self,
        base: str,
        model: str,
        source: str,
        target: str,
        sources: list[str],
        terms: Mapping[str, str],
        stats: TranslateStats,
        register: Sequence[Mapping[str, str]] = (),
        context_lines: int = 0,
        context_mode: str = "translated",
    ) -> None:
        self.base, self.model, self.source, self.target = base, model, source, target
        self.sources, self.terms, self.stats, self.register = sources, terms, stats, register
        self.context_lines, self.context_mode = context_lines, context_mode
        self.translations: dict[int, str] = {}

    def _ask(self, start: int, end: int) -> str:
        texts = self.sources[start:end]
        earlier = range(max(0, start - self.context_lines), start)
        previous: list[tuple[str, str]] = []
        previous_sources: list[str] = []
        if self.context_mode == "source":
            previous_sources = [self.sources[i] for i in earlier]
        else:
            previous = [(self.sources[i], self.translations[i]) for i in earlier if i in self.translations]
        # Entries are also selected for terms in the preceding lines.
        nearby = self.sources[max(0, start - max(self.context_lines, TERM_LOOKBACK)) : end]
        names = [glossary.format_register(entry) for entry in glossary.select_register(self.register, nearby)]
        prompt = build_prompt(
            texts, self.model, self.source, self.target, glossary.select(self.terms, nearby), names,
            previous, previous_sources,
        )
        self.stats.requests += 1
        return _chat(self.base, self.model, prompt, len(texts), self.stats)

    def batch(self, start: int, end: int, halve: bool = True) -> list[str]:
        """Translate `sources[start:end]`."""
        size = end - start
        reply = self._ask(start, end)
        parsed = parse_numbered(reply, size)
        if parsed is not None:
            self.translations.update(enumerate(parsed, start))
            return parsed
        found = sum(bool(_NUMBERED_LINE.match(line)) for line in reply.splitlines())
        reason = f"expected {size} numbered lines, found {found}"
        if halve and size > 1:
            log.warning("Batch of %d lines did not parse (%s); retry stage: half-size", size, reason)
            self.stats.half_retries += 1
            middle = start + (size + 1) // 2
            return self.batch(start, middle, halve=False) + self.batch(middle, end, halve=False)
        log.warning("Batch of %d lines did not parse (%s); retry stage: line-by-line", size, reason)
        self.stats.line_fallbacks += 1
        return [self.single(index) for index in range(start, end)]

    def single(self, index: int) -> str:
        reply = self._ask(index, index + 1)
        parsed = parse_numbered(reply, 1)
        result = parsed[0] if parsed else reply.strip()
        if not result:
            raise TranslationError(f"Model '{self.model}' returned an empty translation for: {self.sources[index]}")
        self.translations[index] = result
        return result


def unload_model(base: str, model: str) -> None:
    """Free the model's VRAM."""
    _post_json(f"{base}/api/generate", {"model": model, "keep_alive": 0})


def free_ollama_vram(host: str, model: str) -> None:
    """Before Whisper loads: warn about Ollama models that hold VRAM and unload `model`, the translation model.

    Other models are never unloaded. Errors are ignored.
    """
    base = _base_url(host)
    held = []
    for name, size_vram in ollama_vram_models(base):
        if _normalize_model(name) == _normalize_model(model):
            try:
                unload_model(base, name)
                action = "unloaded, it is loaded again for the translation"
            except Exception:  # noqa: BLE001 - a diagnostic must never fail the job
                action = f"could not unload it, run `ollama stop {name}`"
        else:
            action = f"run `ollama stop {name}`"
        held.append(f"'{name}' {size_vram / 2**30:.1f} GiB ({action})")
    if held:
        log.warning("Ollama holds VRAM that speech recognition needs: %s.", "; ".join(held))


def _warn_if_offloaded(base: str, model: str) -> None:
    """Warn when Ollama keeps part of the loaded model out of VRAM."""
    loaded = ollama_loaded_size(base, model)
    if loaded is not None and loaded[1] < loaded[0]:
        size, size_vram = (value / 2**30 for value in loaded)
        log.warning(
            "Ollama runs '%s' partly on the CPU (%.1f GiB of %.1f GiB in VRAM), so translation is slow. "
            "Use --preset fast or close other GPU programs.",
            model, size_vram, size,
        )


class Translate:
    """Translate the segments 1:1 into the target language, then unload the model.

    With `keep_loaded` it stays loaded after a successful translation, for a following step that unloads it.
    """

    name = "translate"

    def __init__(self, keep_loaded: bool = False) -> None:
        self.keep_loaded = keep_loaded

    def run(self, context: PipelineContext) -> PipelineContext:
        config = context.config
        check_ollama(config.ollama_host, config.translation_model)
        terms = glossary.load(config.glossary_path) if config.glossary_path else {}
        register: list[dict] = []
        if config.series_id is not None:
            try:
                library = Library(config.library_path)
                terms |= library.glossary(config.series_id)  # the series wins over the file
                register = library.register(config.series_id)
            except KeyError as err:
                raise TranslationError(err.args[0]) from None
        base = _base_url(config.ollama_host)
        segments = skip.drop_segments(context.segments, context.skip_ranges)
        spoken = [segment for segment in segments if segment.kind == SPEECH]  # vocalizations stay as they are
        sources = [segment.text for segment in spoken]
        stats = TranslateStats()
        translator = _Translator(
            base, config.translation_model, config.source_lang, config.target_lang, sources, terms, stats, register,
            config.translation_context, config.translation_context_mode,
        )
        translated: list[str] = []
        succeeded = False
        try:
            for start in range(0, len(sources), BATCH_SIZE):
                stats.batches += 1
                translated += translator.batch(start, min(start + BATCH_SIZE, len(sources)))
                if start == 0:
                    _warn_if_offloaded(base, config.translation_model)
            succeeded = True
        finally:
            if not (succeeded and self.keep_loaded):
                try:
                    unload_model(base, config.translation_model)
                except Exception as err:  # noqa: BLE001 - must not replace the first error
                    log.warning(
                        "Could not unload '%s' from Ollama (%s); run `ollama stop %s`.",
                        config.translation_model, err, config.translation_model,
                    )
        translated_segments = [
            Segment(segment.start, segment.end, text) for segment, text in zip(spoken, translated, strict=True)
        ]
        return replace(context, segments=segments, translated_segments=translated_segments, translate_stats=stats)
