"""Character list of a series: a UTF-8 TSV or CSV file with a header, or a JSON list of objects.

Columns: `name_ja` (required), `name_de`, `variants` (separated by `|`) and `voice_actor`.
A `.json` file is JSON, any other file is delimited text: tab-separated when the header has a tab, else comma.
"""

from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass
from pathlib import Path

COLUMNS = ("name_ja", "name_de", "variants", "voice_actor")


@dataclass(frozen=True)
class Character:
    name_ja: str
    name_de: str = ""
    variants: tuple[str, ...] = ()
    voice_actor: str = ""


def _character(values: dict, where: str) -> Character:
    unknown = set(values) - set(COLUMNS)
    if unknown:
        raise ValueError(f"{where}: unknown column {', '.join(sorted(map(str, unknown)))}; use {', '.join(COLUMNS)}.")
    fields = {}
    for key in COLUMNS:
        value = values.get(key)
        if value is None:
            value = ""
        if key == "variants" and isinstance(value, list):
            value = "|".join(str(item) for item in value)
        if not isinstance(value, str):
            raise ValueError(f"{where}: {key} must be text.")
        fields[key] = value.strip()
    if not fields["name_ja"]:
        raise ValueError(f"{where}: name_ja must not be empty.")
    variants = tuple(part.strip() for part in fields["variants"].split("|") if part.strip())
    return Character(fields["name_ja"], fields["name_de"], variants, fields["voice_actor"])


def _parse_table(text: str, source: str) -> list[Character]:
    header = text.partition("\n")[0]
    reader = csv.reader(io.StringIO(text), delimiter="\t" if "\t" in header else ",")
    columns: list[str] | None = None
    characters = []
    for row in reader:
        if not any(cell.strip() for cell in row):
            continue
        if columns is None:
            columns = [cell.strip() for cell in row]
            if "name_ja" not in columns:
                raise ValueError(f"{source}:{reader.line_num}: the header needs a name_ja column, got: {', '.join(columns)}")
            continue
        where = f"{source}:{reader.line_num}"
        if len(row) > len(columns):
            raise ValueError(f"{where}: {len(row)} fields, the header has {len(columns)}.")
        characters.append(_character(dict(zip(columns, row)), where))
    return characters


def _parse_json(text: str, source: str) -> list[Character]:
    try:
        items = json.loads(text)
    except json.JSONDecodeError as err:
        raise ValueError(f"{source}:{err.lineno}: invalid JSON ({err.msg}).") from None
    if not isinstance(items, list):
        raise ValueError(f"{source}: expected a list of objects.")
    characters = []
    for number, item in enumerate(items, 1):
        if not isinstance(item, dict):
            raise ValueError(f"{source}: entry {number} is not an object.")
        characters.append(_character(item, f"{source}: entry {number}"))
    return characters


def parse(text: str, source: str = "characters", json_format: bool = False) -> list[Character]:
    return _parse_json(text, source) if json_format else _parse_table(text, source)


def load(path: Path) -> list[Character]:
    if not path.is_file():
        raise FileNotFoundError(f"Character list not found: {path}")
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as err:
        raise ValueError(f"{path}: not valid UTF-8 ({err.reason})") from err
    return parse(text, str(path), json_format=path.suffix.lower() == ".json")
