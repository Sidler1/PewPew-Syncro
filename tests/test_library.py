import pytest

from pewpew_syncro.library import Library


@pytest.fixture
def library(tmp_path):
    return Library(tmp_path / "data" / "library.sqlite3")


def test_series_roundtrip_survives_reopening(tmp_path):
    path = tmp_path / "library.sqlite3"
    library = Library(path)
    series_id = library.create_series(" Sisters ")
    library.rename_series(series_id, "Sisters of the Gion")
    library.add_glossary_entry(series_id, "祇園", "Gion", note="district")
    library.add_register_entry(series_id, "梅吉", "Umekichi", variants="Umekiti", notes="Sie")

    series = Library(path).get_series(series_id)
    assert series["name"] == "Sisters of the Gion"
    assert [(e["ja"], e["de"], e["note"]) for e in series["glossary"]] == [("祇園", "Gion", "district")]
    assert [(e["name_ja"], e["name_de"], e["variants"], e["notes"]) for e in series["register"]] == [
        ("梅吉", "Umekichi", "Umekiti", "Sie")
    ]
    assert [s["name"] for s in library.list_series()] == ["Sisters of the Gion"]


def test_entries_can_be_updated_and_deleted(library):
    series_id = library.create_series("S")
    entry = library.add_glossary_entry(series_id, "犬", "Hund")
    name = library.add_register_entry(series_id, "太郎", "Taro")
    library.update_glossary_entry(entry, de="Hunde", note="plural")
    library.update_register_entry(name, notes="du")
    series = library.get_series(series_id)
    assert (series["glossary"][0]["de"], series["glossary"][0]["note"]) == ("Hunde", "plural")
    assert series["register"][0]["notes"] == "du"

    library.delete_glossary_entry(entry)
    library.delete_register_entry(name)
    series = library.get_series(series_id)
    assert series["glossary"] == [] and series["register"] == []


def test_duplicates_empty_values_and_unknown_ids_are_rejected(library):
    series_id = library.create_series("S")
    library.add_glossary_entry(series_id, "犬", "Hund")
    with pytest.raises(ValueError, match="already"):
        library.add_glossary_entry(series_id, "犬", "Hund 2")
    with pytest.raises(ValueError, match="empty"):
        library.add_glossary_entry(series_id, "猫", " ")
    with pytest.raises(ValueError, match="empty"):
        library.create_series("")
    with pytest.raises(KeyError):
        library.get_series(999)
    with pytest.raises(KeyError):
        library.delete_glossary_entry(999)


def test_import_glossary_file_skips_entries_the_series_has(library, tmp_path):
    series_id = library.create_series("S")
    library.add_glossary_entry(series_id, "犬", "Hund")
    file = tmp_path / "glossary.txt"
    file.write_text("# animals\n犬 = Köter\n猫 = Katze\n", encoding="utf-8")

    assert library.import_glossary(series_id, file) == 1
    assert library.import_glossary(series_id, file) == 0
    assert {e["ja"]: e["de"] for e in library.get_series(series_id)["glossary"]} == {"犬": "Hund", "猫": "Katze"}


def test_import_glossary_reports_a_bad_file(library, tmp_path):
    series_id = library.create_series("S")
    file = tmp_path / "glossary.txt"
    file.write_text("no separator\n", encoding="utf-8")
    with pytest.raises(ValueError, match="glossary.txt:1"):
        library.import_glossary(series_id, file)


def suggest(library, series_id, *items):
    return library.add_suggestions(series_id, [dict(kind=k, ja=ja, de=de, context="ctx") for k, ja, de in items], "job-1")


def test_suggestions_skip_known_and_pending_entries(library):
    series_id = library.create_series("S")
    library.add_glossary_entry(series_id, "犬", "Hund")
    library.add_register_entry(series_id, "太郎", "Taro")

    assert suggest(library, series_id, ("term", "犬", "Hund"), ("name", "太郎", "Taro"), ("term", "猫", "Katze")) == 1
    assert suggest(library, series_id, ("term", "猫", "Katze")) == 0
    (pending,) = library.get_series(series_id)["suggestions"]
    assert (pending["kind"], pending["ja"], pending["de"], pending["context"], pending["job_id"]) == (
        "term", "猫", "Katze", "ctx", "job-1",
    )
    with pytest.raises(ValueError, match="kind"):
        suggest(library, series_id, ("verb", "走る", "laufen"))


def test_confirm_moves_a_suggestion_into_glossary_or_register(library):
    series_id = library.create_series("S")
    suggest(library, series_id, ("term", "猫", "Katze"), ("name", "花子", "Hanako"))
    term, name = (s["id"] for s in library.get_series(series_id)["suggestions"])

    library.confirm_suggestion(term)
    library.confirm_suggestion(name, de="Hanako-san")

    series = library.get_series(series_id)
    assert series["suggestions"] == []
    assert [(e["ja"], e["de"]) for e in series["glossary"]] == [("猫", "Katze")]
    assert [(e["name_ja"], e["name_de"]) for e in series["register"]] == [("花子", "Hanako-san")]
    with pytest.raises(KeyError):
        library.confirm_suggestion(term)


def test_reject_removes_a_suggestion_and_it_is_not_suggested_again(library):
    series_id = library.create_series("S")
    other_id = library.create_series("Other")
    suggest(library, series_id, ("term", "猫", "Katze"))
    (pending,) = library.get_series(series_id)["suggestions"]

    library.reject_suggestion(pending["id"])

    series = library.get_series(series_id)
    assert series["suggestions"] == [] and series["glossary"] == []
    assert suggest(library, series_id, ("term", "猫", "Katze")) == 0
    assert suggest(library, other_id, ("term", "猫", "Katze")) == 1  # a rejection only holds for its series


def test_terms_give_glossary_and_register_names_as_a_mapping(library):
    series_id = library.create_series("S")
    library.add_glossary_entry(series_id, "犬", "Hund")
    library.add_register_entry(series_id, "太郎", "Taro")
    assert library.terms(series_id) == {"犬": "Hund", "太郎": "Taro"}
