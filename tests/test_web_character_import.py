import json

import pytest

from pewpew_syncro import cli
from pewpew_syncro.library import Library
from test_web import web  # noqa: F401, the web fixture
from test_web_series import call

TSV = "name_ja\tname_de\tvariants\tvoice_actor\n太郎\tTaro\tタロウ|Tarou\t山田 花子\n花\tHana\n".encode()


def test_upload_creates_pending_suggestions_with_variants_and_voice_actor(web):
    base, _ = web
    series = call(base, "POST", "/api/series", {"name": "Momo"})[1]["id"]

    assert call(base, "POST", f"/api/series/{series}/characters", TSV) == (200, {"added": 2})
    assert call(base, "POST", f"/api/series/{series}/characters", TSV) == (200, {"added": 0})

    data = call(base, "GET", f"/api/series/{series}")[1]
    assert data["register"] == []
    assert [(s["kind"], s["ja"], s["de"], s["variants"], s["notes"]) for s in data["suggestions"]] == [
        ("name", "太郎", "Taro", "タロウ, Tarou", "Voice actor: 山田 花子"),
        ("name", "花", "Hana", "", ""),
    ]

    suggestion = data["suggestions"][0]["id"]
    assert call(base, "POST", f"/api/suggestions/{suggestion}/confirm")[0] == 200
    register = call(base, "GET", f"/api/series/{series}")[1]["register"]
    assert [(e["name_ja"], e["variants"]) for e in register] == [("太郎", "タロウ, Tarou")]


def test_upload_of_a_json_list_follows_the_file_name(web):
    base, _ = web
    series = call(base, "POST", "/api/series", {"name": "Momo"})[1]["id"]
    body = json.dumps([{"name_ja": "太郎", "name_de": "Taro"}]).encode()
    assert call(base, "POST", f"/api/series/{series}/characters?filename=cast.json", body) == (200, {"added": 1})


def test_bad_upload_names_the_row_and_the_file(web):
    base, _ = web
    series = call(base, "POST", "/api/series", {"name": "Momo"})[1]["id"]
    status, error = call(base, "POST", f"/api/series/{series}/characters", b"name_ja\tname_de\n\tNobody\n")
    assert status == 400 and error["error"].startswith("characters.tsv:2: name_ja must not be empty")
    assert call(base, "POST", "/api/series/99/characters", TSV)[0] == 404
    assert call(base, "GET", f"/api/series/{series}")[1]["suggestions"] == []


def test_cli_import_adds_suggestions_to_the_named_series(tmp_path, capsys):
    library = Library(tmp_path / "library.sqlite3")
    series = library.create_series("Momo")
    file = tmp_path / "cast.tsv"
    file.write_bytes(TSV)
    args = ["--import-characters", str(file), "--series", "Momo", "--library", str(tmp_path / "library.sqlite3")]

    assert cli.main(args) == 0
    assert "Added 2 character suggestion" in capsys.readouterr().out
    assert [s["ja"] for s in library.get_series(series)["suggestions"]] == ["太郎", "花"]
    assert library.register(series) == []


def test_cli_import_reports_a_bad_file_and_a_missing_series(tmp_path, capsys):
    library_path = tmp_path / "library.sqlite3"
    Library(library_path).create_series("Momo")
    file = tmp_path / "cast.tsv"
    file.write_text("name_de\nTaro\n", encoding="utf-8")

    assert cli.main(["--import-characters", str(file), "--series", "Momo", "--library", str(library_path)]) == 1
    assert "name_ja" in capsys.readouterr().err
    assert cli.main(["--import-characters", str(file), "--series", "Nope", "--library", str(library_path)]) == 1
    assert "Unknown series" in capsys.readouterr().err
    with pytest.raises(SystemExit):
        cli.main(["--import-characters", str(file)])
