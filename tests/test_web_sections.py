import json
import threading

import pytest

from pewpew_syncro.pipeline import Pipeline
from pewpew_syncro.skip import SkipRange
from pewpew_syncro.web.jobs import JobQueue
from pewpew_syncro.web.server import JobServer
from test_web import FakeWrite, request

DETECTED = [SkipRange(0, 90, "opening", "chapter"), SkipRange(1300, 1390, "ending", "auto")]


@pytest.fixture
def web(tmp_path):
    """A server whose pipeline is a fake step and detectors that find DETECTED; `configs` records the job configs."""
    configs = []

    def factory(config):
        configs.append(config)
        return Pipeline([FakeWrite()], detectors=[lambda context: DETECTED])

    jobs = JobQueue(tmp_path / "jobs", factory)
    server = JobServer(("127.0.0.1", 0), jobs)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}", jobs, configs
    server.shutdown()
    server.server_close()
    jobs.close()


def post(base, query=""):
    status, _, body = request(f"{base}/api/jobs?filename=clip.mp4&source=ja&target=de{query}", b"video-bytes")
    return status, json.loads(body)


def finished(base, jobs, job_id):
    jobs.wait(job_id, timeout=10)
    return json.loads(request(f"{base}/api/jobs/{job_id}")[2])


def test_manual_ranges_override_the_detected_ones(web):
    base, jobs, configs = web
    status, job = post(base, "&opening=0:05-1:35")
    assert status == 201 and job["skip_opening"] == [5, 95] and job["skip_ending"] is None
    done = finished(base, jobs, job["id"])
    assert (configs[0].skip_opening, configs[0].skip_ending) == ((5, 95), None)
    assert done["skip_ranges"] == [
        {"start": 5, "end": 95, "kind": "opening", "source": "manual"},
        {"start": 1300, "end": 1390, "kind": "ending", "source": "auto"},
    ]


def test_job_and_list_show_the_detected_ranges_with_their_source(web):
    base, jobs, _ = web
    done = finished(base, jobs, post(base)[1]["id"])
    expected = [
        {"start": 0, "end": 90, "kind": "opening", "source": "chapter"},
        {"start": 1300, "end": 1390, "kind": "ending", "source": "auto"},
    ]
    assert done["skip_ranges"] == expected
    assert json.loads(request(base + "/api/jobs")[2])[0]["skip_ranges"] == expected


@pytest.mark.parametrize("query", ["&opening=50-10", "&ending=abc", "&opening=90"])
def test_a_bad_range_is_rejected(web, query):
    status, error = post(web[0], query)
    assert status == 400 and error["error"].startswith("Skipped " + query[1:].split("=")[0])
