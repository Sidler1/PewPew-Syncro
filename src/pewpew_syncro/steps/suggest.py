"""Candidate names and terms of an episode, stored as pending suggestions in its series."""

from __future__ import annotations

import json
import logging

from pewpew_syncro.library import KINDS, Library
from pewpew_syncro.steps.base import PipelineContext
from pewpew_syncro.steps.translate import _chat, unload_model
from pewpew_syncro.tools import _base_url
from pewpew_syncro.vocalization import SPEECH

# Input characters of one call; it shares the context window with the answer.
INPUT_LIMIT_CHARS = 2500

log = logging.getLogger(__name__)

_INSTRUCTION = (
    "Below are Japanese subtitle lines with their German translation, as 'ja | de'. List names of "
    "characters and places and recurring special terms that need a fixed translation across episodes. "
    'Answer only with a JSON list of {"kind": "name" or "term", "ja": ..., "de": ..., "context": '
    "the Japanese line it occurs in}. Answer [] when there are none.\n\n"
)


def build_prompts(sources: list[str], translations: list[str]) -> list[str]:
    """The instruction with consecutive `ja | de` lines, one prompt per chunk within the input limit.

    A line that exceeds the limit on its own gets its own chunk.
    """
    chunks: list[list[str]] = []
    size = 0
    for source, translation in zip(sources, translations, strict=True):
        line = f"{' '.join(source.split())} | {' '.join(translation.split())}"
        if not chunks or size + len(line) + 1 > INPUT_LIMIT_CHARS:
            chunks.append([])
            size = len(_INSTRUCTION)
        chunks[-1].append(line)
        size += len(line) + 1
    return [_INSTRUCTION + "\n".join(chunk) for chunk in chunks]


def parse_suggestions(reply: str) -> list[dict[str, str]]:
    """The valid entries of the JSON list in `reply`; ValueError when there is no list."""
    start, end = reply.find("["), reply.rfind("]")
    if start < 0 or end < start:
        raise ValueError("no JSON list in the reply")
    items = json.loads(reply[start : end + 1])
    if not isinstance(items, list):
        raise ValueError("the reply is not a list")
    found = []
    for item in items:
        if not isinstance(item, dict) or item.get("kind") not in KINDS:
            continue
        ja, de, note = (item.get(key) for key in ("ja", "de", "context"))
        if isinstance(ja, str) and isinstance(de, str) and ja.strip() and de.strip():
            found.append({"kind": item["kind"], "ja": ja, "de": de, "context": note if isinstance(note, str) else ""})
    return found


class Suggest:
    """Store new names and terms found by the translation model, then unload it; a failure is only logged.

    The lines are sent in chunks; a failed chunk does not lose the suggestions of the others.
    """

    name = "suggest"

    def run(self, context: PipelineContext) -> PipelineContext:
        config = context.config
        base = _base_url(config.ollama_host)
        try:
            try:
                prompts = build_prompts(
                    [segment.text for segment in context.segments if segment.kind == SPEECH],
                    [segment.text for segment in context.translated_segments],
                )
                found: dict[tuple[str, str], dict[str, str]] = {}
                for number, prompt in enumerate(prompts, 1):
                    try:
                        items = parse_suggestions(_chat(base, config.translation_model, prompt))
                    except Exception as err:
                        log.warning(
                            "Name and term suggestions skipped for part %d of %d: %s: %s",
                            number, len(prompts), type(err).__name__, err,
                        )
                        continue
                    for item in items:
                        found.setdefault((item["kind"], item["ja"].strip()), item)
                added = Library(config.library_path).add_suggestions(config.series_id, list(found.values()))
                log.info("%d new suggestions for the series", added)
            finally:
                unload_model(base, config.translation_model)
        except Exception as err:
            log.warning("Name and term suggestions skipped: %s: %s", type(err).__name__, err)
        return context
