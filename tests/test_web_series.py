import json

from pewpew_syncro.library import Library
from test_web import request, upload, web  # noqa: F401, the web fixture


def call(base, method, path, body=None):
    data = body if isinstance(body, bytes) else None if body is None else json.dumps(body).encode()
    status, _, raw = request(base + path, data, method)
    return status, json.loads(raw)


def test_create_series_and_edit_its_glossary_and_register(web):
    base, _ = web
    status, created = call(base, "POST", "/api/series", {"name": "Momo"})
    assert status == 201
    series = created["id"]
    assert call(base, "GET", "/api/series") == (200, [{"id": series, "name": "Momo"}])

    status, entry = call(base, "POST", f"/api/series/{series}/glossary", {"ja": "鬼", "de": "Oni"})
    assert status == 201
    assert call(base, "PUT", f"/api/glossary/{entry['id']}", {"de": "Dämon"})[0] == 200
    status, name = call(base, "POST", f"/api/series/{series}/register", {"name_ja": "桃太郎", "name_de": "Momotaro", "notes": "Sie"})
    assert status == 201

    _, data = call(base, "GET", f"/api/series/{series}")
    assert [(e["ja"], e["de"]) for e in data["glossary"]] == [("鬼", "Dämon")]
    assert [(e["name_de"], e["notes"]) for e in data["register"]] == [("Momotaro", "Sie")]

    assert call(base, "DELETE", f"/api/glossary/{entry['id']}")[0] == 200
    assert call(base, "DELETE", f"/api/register/{name['id']}")[0] == 200
    _, data = call(base, "GET", f"/api/series/{series}")
    assert data["glossary"] == [] and data["register"] == []


def test_bad_library_requests_name_the_problem(web):
    base, _ = web
    series = call(base, "POST", "/api/series", {"name": "Momo"})[1]["id"]
    assert call(base, "POST", "/api/series", {"name": " "})[0] == 400
    assert call(base, "POST", "/api/series", b"not json")[0] == 400
    status, error = call(base, "POST", f"/api/series/{series}/glossary", {"ja": "鬼"})
    assert status == 400 and "ja and de" in error["error"]
    assert call(base, "GET", "/api/series/99")[0] == 404
    assert call(base, "DELETE", "/api/glossary/99")[0] == 404
    call(base, "POST", f"/api/series/{series}/glossary", {"ja": "鬼", "de": "Oni"})
    status, error = call(base, "POST", f"/api/series/{series}/glossary", {"ja": "鬼", "de": "Dämon"})
    assert status == 400 and "already" in error["error"]


def test_import_a_glossary_file_into_a_series(web):
    base, _ = web
    series = call(base, "POST", "/api/series", {"name": "Momo"})[1]["id"]
    body = "鬼 = Oni\n犬 = Hund\n".encode()
    assert call(base, "POST", f"/api/series/{series}/import", body) == (200, {"added": 2})
    assert call(base, "POST", f"/api/series/{series}/import", body) == (200, {"added": 0})
    status, error = call(base, "POST", f"/api/series/{series}/import", b"no separator\n")
    assert status == 400 and "expected 'term = translation'" in error["error"]


def test_job_with_a_series_id_carries_it_and_unknown_ids_are_rejected(web):
    base, jobs = web
    series = call(base, "POST", "/api/series", {"name": "Momo"})[1]["id"]
    status, _, body = request(
        f"{base}/api/jobs?filename=clip.mp4&source=ja&target=de&series={series}", b"video-bytes"
    )
    job = json.loads(body)
    assert status == 201 and job["series_id"] == series
    assert jobs.wait(job["id"], timeout=10).status == "done"
    assert upload(base)[0] == 201
    for bad in ("99", "x"):
        status, _, body = request(f"{base}/api/jobs?filename=c.mp4&source=ja&target=de&series={bad}", b"video-bytes")
        assert status == 400 and "series" in json.loads(body)["error"].lower()


def test_confirm_and_reject_suggestions(web):
    base, jobs = web
    series = call(base, "POST", "/api/series", {"name": "Momo"})[1]["id"]
    library = Library(jobs.base_dir / "library.sqlite3")
    library.add_suggestions(series, [
        {"kind": "name", "ja": "桃太郎", "de": "Momotaro"},
        {"kind": "term", "ja": "鬼", "de": "Oni"},
        {"kind": "term", "ja": "刀", "de": "Schwert"},
    ])
    status, pending = call(base, "GET", f"/api/series/{series}/suggestions")
    assert status == 200 and [p["ja"] for p in pending] == ["桃太郎", "鬼", "刀"]
    first, second, third = (p["id"] for p in pending)

    assert call(base, "POST", f"/api/suggestions/{first}/confirm")[0] == 200
    assert call(base, "POST", f"/api/suggestions/{second}/confirm", {"de": "Dämon"})[0] == 200
    assert call(base, "POST", f"/api/suggestions/{third}/reject")[0] == 200
    assert call(base, "POST", f"/api/suggestions/{third}/reject")[0] == 404

    _, data = call(base, "GET", f"/api/series/{series}")
    assert data["suggestions"] == []
    assert [e["name_de"] for e in data["register"]] == ["Momotaro"]
    assert [(e["ja"], e["de"]) for e in data["glossary"]] == [("鬼", "Dämon")]
    assert library.add_suggestions(series, [{"kind": "term", "ja": "刀", "de": "Schwert"}]) == 0
