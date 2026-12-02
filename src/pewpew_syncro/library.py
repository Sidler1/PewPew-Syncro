"""Series library: glossary, character register, pending suggestions and audio fingerprints per series, in one SQLite file."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Any

from pewpew_syncro import characters, glossary

KINDS = ("name", "term")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS series (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS glossary (
    id INTEGER PRIMARY KEY, series_id INTEGER NOT NULL REFERENCES series(id) ON DELETE CASCADE,
    ja TEXT NOT NULL, de TEXT NOT NULL, note TEXT NOT NULL DEFAULT '', UNIQUE (series_id, ja)
);
CREATE TABLE IF NOT EXISTS register (
    id INTEGER PRIMARY KEY, series_id INTEGER NOT NULL REFERENCES series(id) ON DELETE CASCADE,
    name_ja TEXT NOT NULL, name_de TEXT NOT NULL, variants TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '', UNIQUE (series_id, name_ja)
);
CREATE TABLE IF NOT EXISTS suggestions (
    id INTEGER PRIMARY KEY, series_id INTEGER NOT NULL REFERENCES series(id) ON DELETE CASCADE,
    kind TEXT NOT NULL, ja TEXT NOT NULL, de TEXT NOT NULL, context TEXT NOT NULL DEFAULT '',
    job_id TEXT NOT NULL DEFAULT '', variants TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '',
    UNIQUE (series_id, kind, ja)
);
CREATE TABLE IF NOT EXISTS rejected (
    series_id INTEGER NOT NULL REFERENCES series(id) ON DELETE CASCADE,
    kind TEXT NOT NULL, ja TEXT NOT NULL, PRIMARY KEY (series_id, kind, ja)
);
CREATE TABLE IF NOT EXISTS fingerprints (
    id INTEGER PRIMARY KEY, series_id INTEGER NOT NULL REFERENCES series(id) ON DELETE CASCADE,
    episode TEXT NOT NULL, region TEXT NOT NULL, data BLOB NOT NULL, UNIQUE (series_id, episode, region)
);
"""

# Columns a caller may set per table (everything but the ids).
_FIELDS = {
    "glossary": ("ja", "de", "note"),
    "register": ("name_ja", "name_de", "variants", "notes"),
}


class Library:
    """Series and their data in the SQLite file `path`; every call is its own transaction."""

    def __init__(self, path: Path) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            db.executescript(_SCHEMA)
            # Libraries made before names carried variants and notes.
            have = {row["name"] for row in db.execute("PRAGMA table_info(suggestions)")}
            for column in ("variants", "notes"):
                if column not in have:
                    db.execute(f"ALTER TABLE suggestions ADD COLUMN {column} TEXT NOT NULL DEFAULT ''")

    @contextmanager
    def _db(self) -> Iterator[sqlite3.Connection]:
        with closing(sqlite3.connect(self.path)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys = ON")
            yield db

    def _rows(self, db: sqlite3.Connection, sql: str, *args: Any) -> list[dict[str, Any]]:
        return [dict(row) for row in db.execute(sql, args)]

    def _require_series(self, db: sqlite3.Connection, series_id: int) -> None:
        if db.execute("SELECT 1 FROM series WHERE id = ?", (series_id,)).fetchone() is None:
            raise KeyError(f"Unknown series {series_id}.")

    # Series

    def create_series(self, name: str) -> int:
        name = _required(name, "name")
        with self._db() as db:
            return db.execute("INSERT INTO series (name) VALUES (?)", (name,)).lastrowid

    def list_series(self) -> list[dict[str, Any]]:
        with self._db() as db:
            return self._rows(db, "SELECT id, name FROM series ORDER BY name, id")

    def get_series(self, series_id: int) -> dict[str, Any]:
        """The series with its `glossary`, `register` and `suggestions`."""
        with self._db() as db:
            self._require_series(db, series_id)
            series = self._rows(db, "SELECT id, name FROM series WHERE id = ?", series_id)[0]
            series["glossary"] = self._rows(db, "SELECT * FROM glossary WHERE series_id = ? ORDER BY id", series_id)
            series["register"] = self._rows(db, "SELECT * FROM register WHERE series_id = ? ORDER BY id", series_id)
            series["suggestions"] = self._rows(db, "SELECT * FROM suggestions WHERE series_id = ? ORDER BY id", series_id)
            return series

    def rename_series(self, series_id: int, name: str) -> None:
        name = _required(name, "name")
        with self._db() as db:
            self._require_series(db, series_id)
            db.execute("UPDATE series SET name = ? WHERE id = ?", (name, series_id))

    # Glossary and register entries

    def add_glossary_entry(self, series_id: int, ja: str, de: str, note: str = "") -> int:
        return self._add("glossary", series_id, ja=ja, de=de, note=note)

    def add_register_entry(self, series_id: int, name_ja: str, name_de: str, variants: str = "", notes: str = "") -> int:
        return self._add("register", series_id, name_ja=name_ja, name_de=name_de, variants=variants, notes=notes)

    def update_glossary_entry(self, entry_id: int, **fields: str) -> None:
        self._update("glossary", entry_id, fields)

    def update_register_entry(self, entry_id: int, **fields: str) -> None:
        self._update("register", entry_id, fields)

    def delete_glossary_entry(self, entry_id: int) -> None:
        self._delete("glossary", entry_id)

    def delete_register_entry(self, entry_id: int) -> None:
        self._delete("register", entry_id)

    def _add(self, table: str, series_id: int, **values: str) -> int:
        required = _FIELDS[table][:2]
        values = {key: _required(value, key) if key in required else value.strip() for key, value in values.items()}
        with self._db() as db:
            self._require_series(db, series_id)
            try:
                return db.execute(
                    f"INSERT INTO {table} (series_id, {', '.join(values)}) VALUES (?{', ?' * len(values)})",
                    (series_id, *values.values()),
                ).lastrowid
            except sqlite3.IntegrityError:
                raise ValueError(f"'{values[required[0]]}' is already in the {table} of series {series_id}.") from None

    def _update(self, table: str, entry_id: int, fields: dict[str, str]) -> None:
        unknown = set(fields) - set(_FIELDS[table])
        if unknown or not fields:
            raise ValueError(f"Give some of: {', '.join(_FIELDS[table])}.")
        fields = {key: _required(value, key) if key in _FIELDS[table][:2] else value.strip() for key, value in fields.items()}
        with self._db() as db:
            try:
                changed = db.execute(
                    f"UPDATE {table} SET {', '.join(f'{key} = ?' for key in fields)} WHERE id = ?",
                    (*fields.values(), entry_id),
                ).rowcount
            except sqlite3.IntegrityError:
                raise ValueError(f"That term is already in the {table} of this series.") from None
            if not changed:
                raise KeyError(f"Unknown {table} entry {entry_id}.")

    def _delete(self, table: str, entry_id: int) -> None:
        with self._db() as db:
            if not db.execute(f"DELETE FROM {table} WHERE id = ?", (entry_id,)).rowcount:
                raise KeyError(f"Unknown {table} entry {entry_id}.")

    def import_glossary(self, series_id: int, path: Path) -> int:
        """Add the entries of a glossary file that the series does not have yet; returns how many."""
        entries = glossary.load(path)
        with self._db() as db:
            self._require_series(db, series_id)
            added = 0
            for ja, de in entries.items():
                added += db.execute(
                    "INSERT OR IGNORE INTO glossary (series_id, ja, de) VALUES (?, ?, ?)", (series_id, ja, de)
                ).rowcount
            return added

    def import_characters(self, series_id: int, path: Path) -> int:
        """Add the characters of a list file as pending name suggestions; returns how many.

        Nothing reaches the register before it is confirmed. The voice actor is kept as a note.
        Skipped: names the series already has, that are already pending or were rejected before.
        """
        suggestions = [
            {
                "kind": "name",
                "ja": character.name_ja,
                "de": character.name_de,
                "variants": ", ".join(character.variants),
                "notes": f"Voice actor: {character.voice_actor}" if character.voice_actor else "",
            }
            for character in characters.load(path)
        ]
        return self.add_suggestions(series_id, suggestions)

    # Suggestions

    def add_suggestions(self, series_id: int, suggestions: list[dict[str, str]], job_id: str = "") -> int:
        """Store suggestions (`kind`, `ja`, `de`, optional `context`, `variants`, `notes`) that are new; returns how many.

        Skipped: ones already in the glossary or register, already pending, or rejected before.
        """
        for item in suggestions:
            if item.get("kind") not in KINDS:
                raise ValueError(f"A suggestion kind must be one of: {', '.join(KINDS)}.")
        with self._db() as db:
            self._require_series(db, series_id)
            added = 0
            for item in suggestions:
                ja = _required(item.get("ja", ""), "ja")
                known = db.execute(
                    "SELECT 1 FROM glossary WHERE series_id = :s AND ja = :ja"
                    " UNION SELECT 1 FROM register WHERE series_id = :s AND name_ja = :ja"
                    " UNION SELECT 1 FROM rejected WHERE series_id = :s AND kind = :kind AND ja = :ja",
                    {"s": series_id, "ja": ja, "kind": item["kind"]},
                ).fetchone()
                if known:
                    continue
                added += db.execute(
                    "INSERT OR IGNORE INTO suggestions (series_id, kind, ja, de, context, job_id, variants, notes)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        series_id, item["kind"], ja, item.get("de", "").strip(), item.get("context", ""), job_id,
                        item.get("variants", "").strip(), item.get("notes", "").strip(),
                    ),
                ).rowcount
            return added

    def confirm_suggestion(self, suggestion_id: int, de: str | None = None) -> None:
        """Move a suggestion into the glossary (term) or the register (name, with its variants and notes), with `de` if edited."""
        with self._db() as db:
            row = self._suggestion(db, suggestion_id)
            de = _required(row["de"] if de is None else de, "de")
            if row["kind"] == "name":
                db.execute(
                    "INSERT OR IGNORE INTO register (series_id, name_ja, name_de, variants, notes)"
                    " VALUES (?, ?, ?, ?, ?)",
                    (row["series_id"], row["ja"], de, row["variants"], row["notes"]),
                )
            else:
                db.execute(
                    "INSERT OR IGNORE INTO glossary (series_id, ja, de) VALUES (?, ?, ?)",
                    (row["series_id"], row["ja"], de),
                )
            db.execute("DELETE FROM suggestions WHERE id = ?", (suggestion_id,))

    def reject_suggestion(self, suggestion_id: int) -> None:
        """Remove a suggestion and remember it, so it is not suggested again for the series."""
        with self._db() as db:
            row = self._suggestion(db, suggestion_id)
            db.execute(
                "INSERT OR IGNORE INTO rejected (series_id, kind, ja) VALUES (?, ?, ?)",
                (row["series_id"], row["kind"], row["ja"]),
            )
            db.execute("DELETE FROM suggestions WHERE id = ?", (suggestion_id,))

    def _suggestion(self, db: sqlite3.Connection, suggestion_id: int) -> dict[str, Any]:
        rows = self._rows(db, "SELECT * FROM suggestions WHERE id = ?", suggestion_id)
        if not rows:
            raise KeyError(f"Unknown suggestion {suggestion_id}.")
        return rows[0]

    # Audio fingerprints, see fingerprint.py

    def save_fingerprint(self, series_id: int, episode: str, region: str, data: bytes) -> None:
        """Store the fingerprint of a region of an episode; an earlier one of the same episode is replaced."""
        with self._db() as db:
            self._require_series(db, series_id)
            db.execute(
                "INSERT OR REPLACE INTO fingerprints (series_id, episode, region, data) VALUES (?, ?, ?, ?)",
                (series_id, episode, region, data),
            )

    def fingerprints(self, series_id: int, region: str, exclude_episode: str, limit: int) -> list[bytes]:
        """The newest fingerprints of a region of the series, not those of `exclude_episode`."""
        with self._db() as db:
            self._require_series(db, series_id)
            rows = db.execute(
                "SELECT data FROM fingerprints WHERE series_id = ? AND region = ? AND episode != ?"
                " ORDER BY id DESC LIMIT ?",
                (series_id, region, exclude_episode, limit),
            )
            return [bytes(row["data"]) for row in rows]

    # Translation

    def glossary(self, series_id: int) -> dict[str, str]:
        """The glossary entries as `ja -> de`."""
        with self._db() as db:
            self._require_series(db, series_id)
            rows = self._rows(db, "SELECT ja, de FROM glossary WHERE series_id = ? ORDER BY id", series_id)
        return {row["ja"]: row["de"] for row in rows}

    def register(self, series_id: int) -> list[dict[str, Any]]:
        """The character register entries."""
        with self._db() as db:
            self._require_series(db, series_id)
            return self._rows(db, "SELECT * FROM register WHERE series_id = ? ORDER BY id", series_id)

    def terms(self, series_id: int) -> dict[str, str]:
        """Glossary and register names as `ja -> de`, the mapping the translate step takes."""
        with self._db() as db:
            self._require_series(db, series_id)
            names = self._rows(db, "SELECT name_ja AS ja, name_de AS de FROM register WHERE series_id = ?", series_id)
            terms = self._rows(db, "SELECT ja, de FROM glossary WHERE series_id = ?", series_id)
        return {row["ja"]: row["de"] for row in names + terms}  # an explicit glossary entry wins


def _required(value: str, name: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError(f"{name} must not be empty.")
    return value
