import json
import sqlite3

import pytest

from pewpew_syncro import characters
from pewpew_syncro.characters import Character
from pewpew_syncro.library import Library

TSV = (
    "name_ja\tname_de\tvariants\tvoice_actor\n"
    "太郎\tTaro\tタロウ|Tarou\t山田 花子\n"
    "\n"
    "花\n"
)


@pytest.fixture
def library(tmp_path):
    return Library(tmp_path / "library.sqlite3")


def write(tmp_path, text, name="characters.tsv"):
    file = tmp_path / name
    file.write_text(text, encoding="utf-8")
    return file


def test_parse_tsv_with_optional_fields():
    assert characters.parse(TSV) == [
        Character("太郎", "Taro", ("タロウ", "Tarou"), "山田 花子"),
        Character("花"),
    ]


def test_parse_csv_and_json_give_the_same_characters():
    csv_text = "name_ja,name_de,variants\n太郎,Taro,タロウ|Tarou\n"
    items = [{"name_ja": "太郎", "name_de": "Taro", "variants": ["タロウ", "Tarou"]}]
    expected = [Character("太郎", "Taro", ("タロウ", "Tarou"))]
    assert characters.parse(csv_text) == expected
    assert characters.parse(json.dumps(items), json_format=True) == expected


@pytest.mark.parametrize(
    ("text", "json_format", "message"),
    [
        ("name_ja\tname_de\n太郎\tTaro\n\tHanako\n", False, r"characters:3: name_ja must not be empty"),
        ("name_de\tvariants\nTaro\tx\n", False, r"characters:1: the header needs a name_ja"),
        ("name_ja\tname_de\n太郎\tTaro\textra\n", False, r"characters:2: 3 fields, the header has 2"),
        ("name_ja\tage\n太郎\t12\n", False, r"characters:2: unknown column age"),
        ('[{"name_ja": "太郎"}, {"name_de": "Hanako"}]', True, r"characters: entry 2: name_ja must not be empty"),
        ('{"name_ja": "太郎"}', True, r"expected a list"),
    ],
)
def test_parse_reports_bad_rows_with_their_position(text, json_format, message):
    with pytest.raises(ValueError, match=message):
        characters.parse(text, json_format=json_format)


def test_import_creates_pending_name_suggestions_only(library, tmp_path):
    series_id = library.create_series("S")
    assert library.import_characters(series_id, write(tmp_path, TSV)) == 2

    series = library.get_series(series_id)
    assert series["register"] == [] and library.terms(series_id) == {}
    taro, hana = series["suggestions"]
    assert (taro["kind"], taro["ja"], taro["de"], taro["variants"], taro["notes"]) == (
        "name", "太郎", "Taro", "タロウ, Tarou", "Voice actor: 山田 花子",
    )
    assert (hana["ja"], hana["de"], hana["variants"], hana["notes"]) == ("花", "", "", "")


def test_confirm_puts_the_character_into_register_and_terms(library, tmp_path):
    series_id = library.create_series("S")
    library.import_characters(series_id, write(tmp_path, TSV))
    taro = library.get_series(series_id)["suggestions"][0]

    library.confirm_suggestion(taro["id"])

    (entry,) = library.get_series(series_id)["register"]
    assert (entry["name_ja"], entry["name_de"], entry["variants"], entry["notes"]) == (
        "太郎", "Taro", "タロウ, Tarou", "Voice actor: 山田 花子",
    )
    assert library.terms(series_id) == {"太郎": "Taro"}
    assert [s["ja"] for s in library.get_series(series_id)["suggestions"]] == ["花"]


def test_reject_keeps_the_character_out(library, tmp_path):
    series_id = library.create_series("S")
    library.import_characters(series_id, write(tmp_path, TSV))
    library.reject_suggestion(library.get_series(series_id)["suggestions"][0]["id"])

    series = library.get_series(series_id)
    assert series["register"] == [] and library.terms(series_id) == {}
    assert [s["ja"] for s in series["suggestions"]] == ["花"]


def test_reimport_skips_known_pending_and_rejected_names(library, tmp_path):
    series_id = library.create_series("S")
    library.add_register_entry(series_id, "次郎", "Jiro")
    file = write(tmp_path, TSV + "次郎\tJiro\n三郎\tSaburo\n")
    assert library.import_characters(series_id, file) == 3  # not 次郎, who is in the register

    suggestions = {s["ja"]: s["id"] for s in library.get_series(series_id)["suggestions"]}
    library.reject_suggestion(suggestions["花"])
    library.confirm_suggestion(suggestions["三郎"])

    assert library.import_characters(series_id, file) == 0  # 太郎 pending, 花 rejected, 三郎 and 次郎 in the register
    assert [s["ja"] for s in library.get_series(series_id)["suggestions"]] == ["太郎"]


def test_import_reports_a_bad_file_and_changes_nothing(library, tmp_path):
    series_id = library.create_series("S")
    file = write(tmp_path, "name_ja\tname_de\n太郎\tTaro\n\tNobody\n")
    with pytest.raises(ValueError, match="characters.tsv:3"):
        library.import_characters(series_id, file)
    assert library.get_series(series_id)["suggestions"] == []


def test_a_library_without_suggestion_variants_is_migrated(tmp_path):
    path = tmp_path / "old.sqlite3"
    with sqlite3.connect(path) as db:
        db.executescript(
            "CREATE TABLE series (id INTEGER PRIMARY KEY, name TEXT NOT NULL);"
            "CREATE TABLE suggestions (id INTEGER PRIMARY KEY, series_id INTEGER NOT NULL, kind TEXT NOT NULL,"
            " ja TEXT NOT NULL, de TEXT NOT NULL, context TEXT NOT NULL DEFAULT '',"
            " job_id TEXT NOT NULL DEFAULT '', UNIQUE (series_id, kind, ja));"
            "INSERT INTO series (name) VALUES ('S');"
            "INSERT INTO suggestions (series_id, kind, ja, de) VALUES (1, 'name', '太郎', 'Taro');"
        )
    library = Library(path)
    assert library.get_series(1)["suggestions"][0]["variants"] == ""
    library.confirm_suggestion(1)
    assert library.terms(1) == {"太郎": "Taro"}
