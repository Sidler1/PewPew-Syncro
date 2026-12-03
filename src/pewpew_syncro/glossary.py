"""Glossary of fixed term translations: a UTF-8 file with one `source = target` pair per line."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from pathlib import Path


def parse(text: str, source: str = "glossary") -> dict[str, str]:
    """Parse `ja = de` lines; '#' comments and blank lines are skipped, the last duplicate wins."""
    entries: dict[str, str] = {}
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        term, sep, translation = (part.strip() for part in line.partition("="))
        if not sep:
            raise ValueError(f"{source}:{number}: expected 'term = translation', got: {line}")
        if not term or not translation:
            raise ValueError(f"{source}:{number}: empty term or translation: {line}")
        entries[term] = translation
    return entries


def load(path: Path) -> dict[str, str]:
    if not path.is_file():
        raise FileNotFoundError(f"Glossary not found: {path}")
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as err:
        raise ValueError(f"{path}: not valid UTF-8 ({err.reason})") from err
    return parse(text, str(path))


def select(entries: Mapping[str, str], texts: Iterable[str]) -> list[tuple[str, str]]:
    """Entries whose term occurs in one of `texts`, longer terms first."""
    texts = list(texts)
    found = [(term, target) for term, target in entries.items() if any(term in text for text in texts)]
    return sorted(found, key=lambda entry: len(entry[0]), reverse=True)


def select_register(entries: Iterable[Mapping[str, str]], texts: Iterable[str]) -> list[Mapping[str, str]]:
    """Register entries whose `name_ja` or a variant occurs in one of `texts`, longest match first."""
    texts = list(texts)
    found = []
    for entry in entries:
        # Variants are separated by `|`; those of imported lists are stored comma-separated.
        variants = (part.strip() for part in entry["variants"].replace(",", "|").split("|"))
        forms = (entry["name_ja"], *variants)
        length = max((len(form) for form in forms if form and any(form in text for text in texts)), default=0)
        if length:
            found.append((length, entry))
    return [entry for _, entry in sorted(found, key=lambda match: match[0], reverse=True)]


def format_register(entry: Mapping[str, str]) -> str:
    """`ja = de (spelling: ...; notes)`, the parts in brackets only when set."""
    extra = "; ".join(
        part for part in (f"spelling: {entry['variants']}" if entry["variants"] else "", entry["notes"]) if part
    )
    return f"{entry['name_ja']} = {entry['name_de']}" + (f" ({extra})" if extra else "")
