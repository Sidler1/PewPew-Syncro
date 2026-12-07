import http.client
import json
import re
import threading
import urllib.error
import urllib.request
from dataclasses import replace
from pathlib import Path

import pytest

from pewpew_syncro.pipeline import Pipeline
from pewpew_syncro.tools import ToolError
from pewpew_syncro.web.jobs import JobQueue
from pewpew_syncro.web import server
from pewpew_syncro.web.server import JobServer, sanitize_filename

TIMEOUT = 10  # only a guard against a hung test, never used to synchronise


class FakeWrite:
    """Writes tiny result files; fails for inputs named bad.*."""

    name = "write"

    def run(self, context):
        config = context.config
        if config.input_video.stem == "bad":
            raise ToolError("ffmpeg is missing")
        assert config.input_video.read_bytes() == b"video-bytes"
        srt, mkv = config.srt_path, config.output_video.with_suffix(".mkv")
        srt.write_text("1\n00:00:00,000 --> 00:00:01,000\nHallo\n", encoding="utf-8")
        mkv.write_bytes(b"mkv-bytes")
        config.source_srt_path.write_text("1\n00:00:00,000 --> 00:00:01,000\nこんにちは\n", encoding="utf-8")
        return replace(context, srt_path=srt, output_video=mkv)


@pytest.fixture
def web(tmp_path):
    jobs = JobQueue(tmp_path / "jobs", lambda config: Pipeline([FakeWrite()]))
    server = JobServer(("127.0.0.1", 0), jobs)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}", jobs
    server.shutdown()
    server.server_close()
    jobs.close()


def request(url, data=None, method=None):
    req = urllib.request.Request(url, data=data, method=method)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as response:
            return response.status, response.headers, response.read()
    except urllib.error.HTTPError as err:
        return err.code, err.headers, err.read()


def upload(base, name="clip.mp4", source="ja", target="de", body=b"video-bytes"):
    return request(f"{base}/api/jobs?filename={name}&source={source}&target={target}", body)


def test_index_page_is_served(web):
    status, headers, body = request(web[0] + "/")
    assert status == 200
    assert headers["Content-Type"].startswith("text/html")
    assert b"PewPew-Syncro" in body


def test_served_page_has_the_control_room_landmarks_tokens_and_every_form_field(web):
    page = request(web[0] + "/")[2].decode()
    for markup in ('<div class="app">', '<div class="drop"', '<div class="lang">', '<div class="stats"', "<aside>", "<main>"):
        assert markup in page, markup
    # The job card is built by the page script.
    for render_code in (
        'element("article", "job")', 'element("div", "lane")', "`node ${state}`",
        'element("div", "log"', 'element("div", "dl")', 'element("div", "errbox"',
    ):
        assert render_code in page, render_code
    lane = re.search(r"const LANE = \[([^\]]*)\]", page).group(1)
    assert len(re.findall(r'"[^"]+"', lane)) == 5
    assert re.search(r'<div class="drop"[^>]*role="button"[^>]*tabindex="0"[^>]*aria-label="[^"]+"', page)
    assert "--teal: #2fd4c4" in page and "--rail: #10151b" in page
    assert "var(--teal)" in page and "var(--rail)" in page
    for field_id in (
        "file", "source", "target", "preset", "job-series", "job-glossary", "opening-start", "opening-end",
        "ending-start", "ending-end", "separate-voice", "submit",
    ):
        assert f'id="{field_id}"' in page, field_id
    assert re.search(r'<input type="file" id="file"', page)


def test_failed_state_is_red_and_differs_from_queued(web):
    page = request(web[0] + "/")[2].decode()
    tokens = json.loads((Path(__file__).parents[1] / "docs/design/tokens.json").read_text(encoding="utf-8"))

    def colour(selector):
        value = re.search(rf"{re.escape(selector)}\s*\{{[^}}]*?(?<![-\w])color:\s*([^;}}]+)", page).group(1).strip()
        var = re.fullmatch(r"var\((--[\w-]+)\)", value)
        return re.search(rf"{var.group(1)}:\s*([^;]+);", page).group(1) if var else value

    assert colour(".failed") == tokens["color"]["red"]["$value"]["hex"]
    assert colour(".failed") != colour(".queued")


def test_config_has_default_languages(web):
    config = json.loads(request(web[0] + "/api/config")[2])
    assert (config["source"], config["target"]) == ("ja", "de")
    assert "de" in config["languages"]
    assert config["preset"] == "best" and set(config["presets"]) == {"best", "fast"}


def test_upload_runs_job_and_srt_is_downloadable(web):
    base, jobs = web
    status, _, body = upload(base)
    assert status == 201
    created = json.loads(body)
    assert created["filename"] == "clip.mp4"
    assert (created["source_lang"], created["target_lang"]) == ("ja", "de")

    jobs.wait(created["id"], TIMEOUT)
    job = json.loads(request(f"{base}/api/jobs/{created['id']}")[2])
    assert job["status"] == "done"
    assert [j["id"] for j in json.loads(request(f"{base}/api/jobs")[2])] == [created["id"]]

    status, headers, srt = request(f"{base}/api/jobs/{created['id']}/srt")
    assert status == 200
    assert "Hallo" in srt.decode()
    assert "attachment" in headers["Content-Disposition"]
    assert "clip.de.srt" in headers["Content-Disposition"]
    assert request(f"{base}/api/jobs/{created['id']}/mkv")[2] == b"mkv-bytes"
    assert job["source_srt_path"].endswith("clip.ja.srt")
    status, headers, transcript = request(f"{base}/api/jobs/{created['id']}/source-srt")
    assert status == 200
    assert "こんにちは" in transcript.decode()
    assert "clip.ja.srt" in headers["Content-Disposition"]


def test_failed_job_reports_error_and_has_no_downloads(web):
    base, jobs = web
    job_id = json.loads(upload(base, name="bad.mp4")[2])["id"]
    jobs.wait(job_id, TIMEOUT)
    job = json.loads(request(f"{base}/api/jobs/{job_id}")[2])
    assert (job["status"], job["error"]) == ("failed", "ffmpeg is missing")
    assert request(f"{base}/api/jobs/{job_id}/srt")[0] == 404
    assert request(f"{base}/api/jobs/{job_id}/source-srt")[0] == 404


def test_unknown_job_is_404(web):
    base = web[0]
    assert request(f"{base}/api/jobs/{'0' * 32}")[0] == 404
    assert request(f"{base}/api/jobs/{'0' * 32}/srt")[0] == 404


def test_only_a_finished_job_can_be_deleted_with_its_directory(web, monkeypatch):
    base, jobs = web
    entered, release = threading.Event(), threading.Event()
    run = FakeWrite.run

    def blocked(step, context):
        entered.set()
        assert release.wait(TIMEOUT)
        return run(step, context)

    monkeypatch.setattr(FakeWrite, "run", blocked)
    running = json.loads(upload(base)[2])["id"]
    queued = json.loads(upload(base)[2])["id"]
    assert entered.wait(TIMEOUT)
    for job_id in (running, queued):
        assert request(f"{base}/api/jobs/{job_id}", method="DELETE")[0] == 409
        assert (jobs.base_dir / job_id).is_dir()
    release.set()
    jobs.wait(queued, TIMEOUT)

    assert request(f"{base}/api/jobs/{running}", method="DELETE")[0] == 200
    assert not (jobs.base_dir / running).exists()
    assert [job["id"] for job in json.loads(request(f"{base}/api/jobs")[2])] == [queued]
    assert (jobs.base_dir / queued).is_dir()
    assert request(f"{base}/api/jobs/{running}", method="DELETE")[0] == 404


def test_bad_language_or_missing_body_is_rejected(web):
    base, jobs = web
    status, _, body = upload(base, target="xx")
    assert status == 400
    assert "language" in json.loads(body)["error"]
    assert upload(base, source="")[0] == 400
    assert request(f"{base}/api/jobs?filename=a.mp4&source=ja&target=de", b"")[0] == 411
    assert jobs.list() == []


def test_chosen_preset_is_stored_on_the_job_and_unknown_ones_are_rejected(web):
    base, jobs = web
    default = json.loads(upload(base)[2])
    assert default["preset"] == "best"
    status, _, body = request(f"{base}/api/jobs?filename=a.mp4&source=ja&target=de&preset=fast", b"video-bytes")
    assert status == 201
    created = json.loads(body)
    assert created["preset"] == "fast"
    jobs.wait(created["id"], TIMEOUT)
    assert json.loads(request(f"{base}/api/jobs/{created['id']}")[2])["preset"] == "fast"

    status, _, body = request(f"{base}/api/jobs?filename=a.mp4&source=ja&target=de&preset=turbo", b"video-bytes")
    assert status == 400
    assert "preset" in json.loads(body)["error"]
    assert len(jobs.list()) == 2


def test_sanitize_filename_drops_path_and_odd_characters():
    assert sanitize_filename("../../etc/pass wd.mp4") == "pass wd.mp4"
    assert sanitize_filename("C:\\videos\\clip<1>.mkv") == "clip_1_.mkv"
    assert sanitize_filename("..") == ""


def test_uploaded_glossary_is_stored_next_to_the_video(web):
    base, jobs = web
    status, _, body = request(f"{base}/api/glossary", "鬼 = Oni\n".encode())
    assert status == 201
    token = json.loads(body)["token"]

    status, _, body = request(
        f"{base}/api/jobs?filename=clip.mp4&source=ja&target=de&glossary={token}", b"video-bytes"
    )
    assert status == 201
    job_id = json.loads(body)["id"]
    jobs.wait(job_id, TIMEOUT)
    assert (jobs.base_dir / job_id / "glossary.txt").read_text(encoding="utf-8") == "鬼 = Oni\n"


def test_bad_glossary_requests_are_rejected(web, monkeypatch):
    monkeypatch.setattr(server, "MAX_GLOSSARY_BYTES", 8)
    base, jobs = web
    assert request(f"{base}/api/glossary", b"")[0] == 411
    assert request(f"{base}/api/glossary", b"x" * 9)[0] == 413
    status, _, body = request(
        f"{base}/api/jobs?filename=clip.mp4&source=ja&target=de&glossary={'0' * 32}", b"video-bytes"
    )
    assert status == 400
    assert "glossary" in json.loads(body)["error"]
    assert jobs.list() == []


def raw_request(base, method="GET", path="/api/config", send_host=True, **headers):
    """Send a request with only the given headers; Host is the default one unless given or `send_host` is False."""
    conn = http.client.HTTPConnection(base.removeprefix("http://"), timeout=TIMEOUT)
    conn.putrequest(method, path, skip_host=not send_host or "Host" in headers)
    for name, value in headers.items():
        conn.putheader(name, value)
    conn.putheader("Content-Length", "0")
    conn.endheaders()
    response = conn.getresponse()
    status, body = response.status, response.read()
    conn.close()
    return status, body


def test_foreign_host_is_refused_on_every_method(web):
    base = web[0]
    for method in ("GET", "POST", "PUT", "DELETE"):
        assert raw_request(base, method, Host="evil.example:" + base.rsplit(":", 1)[1])[0] == 403
    assert raw_request(base, "GET", Host="127.0.0.1:1")[0] == 403


def test_missing_host_is_refused(web):
    assert raw_request(web[0], send_host=False)[0] == 403


def test_loopback_host_names_are_accepted_case_insensitively(web):
    port = web[0].rsplit(":", 1)[1]
    for host in (f"localhost:{port}", f"LOCALHOST:{port}", f"127.0.0.1:{port}"):
        assert raw_request(web[0], Host=host)[0] == 200


def test_cross_site_origin_is_refused_on_writes(web):
    base = web[0]
    port = base.rsplit(":", 1)[1]
    for origin in ("http://evil.example", f"http://evil.example:{port}", "null", f"https://127.0.0.1:{port}"):
        for method, path in (("POST", "/api/series"), ("PUT", "/api/series/1"), ("DELETE", "/api/glossary/1")):
            assert raw_request(base, method, path, Origin=origin)[0] == 403
    assert json.loads(request(base + "/api/series")[2]) == []


def test_same_origin_and_origin_less_writes_pass(web):
    base = web[0]
    body = json.dumps({"name": "Show"}).encode()
    status, _, _ = request(base + "/api/series", body)
    assert status == 201  # no Origin header, like curl
    req = urllib.request.Request(base + "/api/series", body, headers={"Origin": base}, method="POST")
    with urllib.request.urlopen(req, timeout=TIMEOUT) as response:
        assert response.status == 201
    req = urllib.request.Request(base + "/api/config", headers={"Origin": "http://evil.example"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as response:
        assert response.status == 200  # reading is not an Origin matter


def test_wildcard_bind_accepts_ip_addresses_but_not_foreign_names(tmp_path):
    jobs = JobQueue(tmp_path / "jobs", lambda config: Pipeline([FakeWrite()]))
    with JobServer(("0.0.0.0", 0), jobs) as srv:
        port = srv.server_address[1]
        assert srv.accepts(f"192.168.1.20:{port}") and srv.accepts(f"localhost:{port}")
        assert not srv.accepts(f"evil.example:{port}") and not srv.accepts("192.168.1.20:1")
    jobs.close()
