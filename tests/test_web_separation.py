"""The web job's opt-in voice separation: the flag, the early environment check, the stems and the figures."""

import io
import json
import threading
import urllib.error
import urllib.request
from dataclasses import replace
from pathlib import Path

import pytest

from pewpew_syncro import separation
from pewpew_syncro.config import Config
from pewpew_syncro.pipeline import Pipeline
from pewpew_syncro.separation import SeparationError
from pewpew_syncro.steps.base import SeparationStats
from pewpew_syncro.web import jobs as jobs_module
from pewpew_syncro.web.jobs import STATE_NAME, JobQueue, JobStatus
from pewpew_syncro.web.server import JobServer

TIMEOUT = 10  # only a guard against a hung test, never used to synchronise
INSTALL = "UV_PROJECT_ENVIRONMENT=.venv-separation uv sync --extra separation-cpu"
STATS = SeparationStats(
    wall_seconds=42.5, extract_seconds=1.5, model_seconds=38.0, mix_seconds=3.0,
    peak_vram_reserved_gib=5.25, peak_vram_allocated_gib=4.5, peak_rss_gib=2.75,
)


class Plain:
    name = "plain"

    def run(self, context):
        return context


class WriteStems:
    """Stands in for the separation step: writes both stems and reports figures."""

    name = "separate_voice"

    def __init__(self, stats):
        self.stats = stats

    def run(self, context):
        config = context.config
        for stem in (config.voice_path, config.background_path):
            stem.write_bytes(b"wav")
        artifacts = {**context.artifacts, "voice": config.voice_path, "background": config.background_path}
        return replace(context, artifacts=artifacts, separation_stats=self.stats)


@pytest.fixture
def make_queue(tmp_path):
    queues = []

    def make(factory, base_config=None):
        jobs = JobQueue(tmp_path / "jobs", factory, base_config)
        queues.append(jobs)
        return jobs

    yield make
    for jobs in queues:
        jobs.close()


@pytest.fixture
def separation_ready(monkeypatch):
    """The separation environment counts as installed; the check does not touch the disk or the network."""
    monkeypatch.setattr(jobs_module, "check_separation", lambda config: None)


@pytest.fixture
def separation_missing(monkeypatch):
    """The real check, with no separation environment: it must fail before any model download."""
    monkeypatch.setattr(separation, "has_separation_env", lambda: False)

    def no_download():
        raise AssertionError("the models must not be fetched without an environment")

    monkeypatch.setattr(separation, "ensure_models", no_download)


def serve(jobs):
    server = JobServer(("127.0.0.1", 0), jobs)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


def post_job(base, query=""):
    request = urllib.request.Request(f"{base}/api/jobs?filename=a.mp4&source=ja&target=de{query}", b"video")
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read())


@pytest.mark.parametrize("flag", [True, False])
def test_separate_voice_survives_a_new_queue_on_the_same_directory(make_queue, separation_ready, flag):
    jobs = make_queue(lambda config: Pipeline([Plain()]))
    done = jobs.wait(jobs.submit("clip.mp4", "ja", "de", io.BytesIO(b"video"), separate_voice=flag).id, TIMEOUT)
    jobs.close()
    assert done.separate_voice is flag

    restored = make_queue(lambda config: Pipeline([Plain()])).get(done.id)

    assert restored.separate_voice is flag
    assert json.loads((jobs.base_dir / done.id / STATE_NAME).read_text(encoding="utf-8"))["separate_voice"] is flag


def test_a_stored_job_without_the_field_loads_with_separation_off(make_queue):
    jobs = make_queue(lambda config: Pipeline([Plain()]))
    done = jobs.wait(jobs.submit("clip.mp4", "ja", "de", io.BytesIO(b"video")).id, TIMEOUT)
    jobs.close()
    state = jobs.base_dir / done.id / STATE_NAME
    old = json.loads(state.read_text(encoding="utf-8"))
    for key in ("separate_voice", "voice_path", "background_path", "separation"):
        del old[key]  # a job saved before the separation option existed
    state.write_text(json.dumps(old), encoding="utf-8")

    restored = make_queue(lambda config: Pipeline([Plain()])).get(done.id)

    assert restored.separate_voice is False
    assert (restored.voice_path, restored.background_path, restored.separation) == (None, None, None)


def test_the_flag_reaches_the_config_of_the_pipeline(make_queue, separation_ready):
    seen = []

    def factory(config):
        seen.append((config.input_video.name, config.separate_voice))
        return Pipeline([Plain()])

    jobs = make_queue(factory)
    for name, flag in (("on.mp4", True), ("off.mp4", False)):
        jobs.wait(jobs.submit(name, "ja", "de", separate_voice=flag).id, TIMEOUT)

    assert seen == [("on.mp4", True), ("off.mp4", False)]


def test_a_missing_environment_fails_job_creation_with_the_install_command_and_starts_nothing(
    make_queue, separation_missing
):
    built = []
    base = Config(input_video=Path(), separation_extra="cpu")
    jobs = make_queue(lambda config: built.append(config) or Pipeline([Plain()]), base)

    with pytest.raises(SeparationError, match="Voice separation is not installed") as raised:
        jobs.submit("clip.mp4", "ja", "de", io.BytesIO(b"video"), separate_voice=True)

    assert f"`{INSTALL}`" in str(raised.value)
    assert jobs.list() == []
    assert list(jobs.base_dir.glob("*")) == []  # no job directory, no upload kept
    assert built == []


def test_the_api_answers_the_missing_environment_at_once_with_the_install_command(make_queue, separation_missing):
    built = []
    base = Config(input_video=Path(), separation_extra="cpu")
    jobs = make_queue(lambda config: built.append(config) or Pipeline([Plain()]), base)
    server, url = serve(jobs)
    try:
        status, body = post_job(url, "&separate_voice=true")
    finally:
        server.shutdown()
        server.server_close()

    assert status == 409
    assert f"`{INSTALL}`" in body["error"]
    assert jobs.list() == [] and built == []


def test_the_api_takes_separate_voice_as_a_boolean_and_defaults_to_off(make_queue, separation_ready):
    jobs = make_queue(lambda config: Pipeline([Plain()]))
    server, url = serve(jobs)
    try:
        default = post_job(url)
        on = post_job(url, "&separate_voice=true")
        off = post_job(url, "&separate_voice=false")
        invalid = post_job(url, "&separate_voice=maybe")
    finally:
        server.shutdown()
        server.server_close()

    assert [(status, body["separate_voice"]) for status, body in (default, on, off)] == [
        (201, False), (201, True), (201, False),
    ]
    assert invalid[0] == 400 and "separate_voice" in invalid[1]["error"]
    assert len(jobs.list()) == 3


def test_a_separation_job_reports_its_stems_and_figures(make_queue, separation_ready):
    jobs = make_queue(lambda config: Pipeline([Plain(), WriteStems(STATS)]))
    submitted = jobs.submit("clip.mp4", "ja", "de", io.BytesIO(b"video"), separate_voice=True)

    done = jobs.wait(submitted.id, TIMEOUT)
    data = json.loads(json.dumps(done.to_dict()))

    job_dir = jobs.base_dir / submitted.id
    assert done.status == JobStatus.DONE
    assert data["voice_path"] == str(job_dir / "clip.ja.voice.wav")
    assert data["background_path"] == str(job_dir / "clip.ja.background.wav")
    assert data["separation"]["wall_seconds"] == 42.5
    assert data["separation"]["peak_vram_reserved_gib"] == 5.25
    assert data["separation"]["peak_vram_allocated_gib"] == 4.5
    assert data["separation"]["peak_rss_gib"] == 2.75
    assert data["separation"]["summary"] == (
        "42.5 s (extract 1.5 s, model 38.0 s, mix 3.0 s), peak VRAM 5.25 GiB reserved / 4.50 GiB allocated, "
        "peak RAM 2.75 GiB"
    )


def test_the_stems_stay_known_when_the_step_reported_no_figures(make_queue, separation_ready):
    jobs = make_queue(lambda config: Pipeline([WriteStems(None)]))

    done = jobs.wait(jobs.submit("clip.mp4", "ja", "de", separate_voice=True).id, TIMEOUT)

    assert done.voice_path is not None and done.background_path is not None
    assert done.separation is None


def test_a_job_without_separation_has_no_stems_or_figures(make_queue):
    jobs = make_queue(lambda config: Pipeline([Plain()]))

    done = jobs.wait(jobs.submit("clip.mp4", "ja", "de").id, TIMEOUT)

    data = done.to_dict()
    assert (data["separate_voice"], data["voice_path"], data["background_path"], data["separation"]) == (
        False, None, None, None,
    )


def test_the_stems_of_a_finished_job_follow_a_moved_job_directory(make_queue, separation_ready):
    jobs = make_queue(lambda config: Pipeline([WriteStems(STATS)]))
    done = jobs.wait(jobs.submit("clip.mp4", "ja", "de", separate_voice=True).id, TIMEOUT)
    jobs.close()

    restored = make_queue(lambda config: Pipeline([Plain()])).get(done.id)

    assert restored.voice_path == jobs.base_dir / done.id / "clip.ja.voice.wav"
    assert restored.background_path == jobs.base_dir / done.id / "clip.ja.background.wav"
    assert restored.separation == done.separation
