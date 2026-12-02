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


def test_failed_job_reports_error_and_has_no_downloads(web):
    base, jobs = web
    job_id = json.loads(upload(base, name="bad.mp4")[2])["id"]
    jobs.wait(job_id, TIMEOUT)
    job = json.loads(request(f"{base}/api/jobs/{job_id}")[2])
    assert (job["status"], job["error"]) == ("failed", "ffmpeg is missing")
    assert request(f"{base}/api/jobs/{job_id}/srt")[0] == 404


def test_unknown_job_is_404(web):
    base = web[0]
    assert request(f"{base}/api/jobs/{'0' * 32}")[0] == 404
    assert request(f"{base}/api/jobs/{'0' * 32}/srt")[0] == 404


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
