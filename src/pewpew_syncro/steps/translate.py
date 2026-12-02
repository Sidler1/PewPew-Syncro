"""Translation of segments through the local Ollama HTTP API."""

from __future__ import annotations

import json
import logging
import re
import urllib.error
import urllib.request
from collections.abc import Mapping, Sequence
from dataclasses import replace

from pewpew_syncro import glossary
from pewpew_syncro.steps.base import PipelineContext, Segment
from pewpew_syncro.tools import _base_url, check_ollama

BATCH_SIZE = 15
CONTEXT_SEGMENTS = 3
NUM_CTX = 4096
REQUEST_TIMEOUT_S = 600
# TranslateGemma reads at most 2K input tokens. One character is counted as one token, which
# is above the real rate for Japanese and German, so the glossary never pushes the prompt over.
INPUT_LIMIT_CHARS = 2048

GLOSSARY_TITLE = "Use these fixed translations for the terms:\n"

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
) -> str:
    """Numbered lines in one user message; TranslateGemma gets its fixed template.

    `terms` are glossary entries (longest first); only those that fit the input limit are added.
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
    lines = "\n".join(f"{i}. {' '.join(text.split())}" for i, text in enumerate(texts, 1))
    body = f"{suffix}\n\n\n{lines}"
    block = _glossary_block(terms, INPUT_LIMIT_CHARS - len(intro + instruction + body))
    return f"{intro}{block}{instruction}{body}"


def _glossary_block(terms: Sequence[tuple[str, str]], budget: int) -> str:
    """Glossary lines that fit into `budget` characters, '' when none does."""
    budget -= len(GLOSSARY_TITLE)
    chosen: list[str] = []
    for term, translation in terms:
        line = f"{term} = {translation}\n"
        if len(line) > budget:
            log.debug("Glossary entry dropped, prompt budget exhausted: %s", term)
            continue
        budget -= len(line)
        chosen.append(line)
    return GLOSSARY_TITLE + "".join(chosen) if chosen else ""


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


def _chat(base: str, model: str, prompt: str) -> str:
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        "think": False,
        "options": {"temperature": 0, "num_ctx": NUM_CTX},
    }
    try:
        reply = _post_json(f"{base}/api/chat", payload)
    except urllib.error.HTTPError as err:
        # Models without a thinking mode reject the `think` field.
        if err.code != 400 or b"think" not in err.read():
            raise
        del payload["think"]
        reply = _post_json(f"{base}/api/chat", payload)
    return reply["message"]["content"]


def _translate_batch(
    base: str,
    model: str,
    source: str,
    target: str,
    context: list[str],
    batch: list[str],
    terms: Mapping[str, str],
) -> list[str]:
    """Translate `batch`; the preceding `context` lines go along but are dropped."""
    texts = context + batch
    prompt = build_prompt(texts, model, source, target, glossary.select(terms, texts))
    parsed = parse_numbered(_chat(base, model, prompt), len(texts))
    if parsed is not None:
        return parsed[len(context):]
    return [_translate_single(base, model, source, target, text, terms) for text in batch]


def _translate_single(
    base: str, model: str, source: str, target: str, text: str, terms: Mapping[str, str]
) -> str:
    prompt = build_prompt([text], model, source, target, glossary.select(terms, [text]))
    reply = _chat(base, model, prompt)
    parsed = parse_numbered(reply, 1)
    result = parsed[0] if parsed else reply.strip()
    if not result:
        raise TranslationError(f"Model '{model}' returned an empty translation for: {text}")
    return result


def unload_model(base: str, model: str) -> None:
    """Free the model's VRAM."""
    _post_json(f"{base}/api/generate", {"model": model, "keep_alive": 0})


class Translate:
    """Translate the segments 1:1 into the target language."""

    name = "translate"

    def run(self, context: PipelineContext) -> PipelineContext:
        config = context.config
        check_ollama(config.ollama_host, config.translation_model)
        terms = glossary.load(config.glossary_path) if config.glossary_path else {}
        base = _base_url(config.ollama_host)
        sources = [segment.text for segment in context.segments]
        translated: list[str] = []
        try:
            for start in range(0, len(sources), BATCH_SIZE):
                end = start + BATCH_SIZE
                translated += _translate_batch(
                    base,
                    config.translation_model,
                    config.source_lang,
                    config.target_lang,
                    sources[max(0, start - CONTEXT_SEGMENTS) : start],
                    sources[start:end],
                    terms,
                )
        finally:
            unload_model(base, config.translation_model)
        segments = [
            Segment(segment.start, segment.end, text)
            for segment, text in zip(context.segments, translated, strict=True)
        ]
        return replace(context, translated_segments=segments)
