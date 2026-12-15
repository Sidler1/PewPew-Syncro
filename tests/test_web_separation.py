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
from pewpew_syncro.voice_check import VOICE_WARNING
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


class WriteOutputs:
    """Stands in for the subtitle and mux steps: writes the .srt, the transcript and the .mkv."""

    name = "mux_subtitles"

    def run(self, context):
        config = context.config
        srt, mkv = config.srt_path, config.output_video.with_suffix(".mkv")
        srt.write_text("1\n00:00:00,000 --> 00:00:01,000\nHallo\n", encoding="utf-8")
        mkv.write_bytes(b"mkv-bytes")
        config.source_srt_path.write_text("1\n00:00:00,000 --> 00:00:01,000\nこんにちは\n", encoding="utf-8")
        return replace(context, srt_path=srt, output_video=mkv)


class Failing:
    """A step that raises SeparationError, under the name of the separation step or another one."""

    def __init__(self, name, message="Voice separation failed with exit code 1:\nout of memory"):
        self.name, self.message = name, message

    def run(self, context):
        raise SeparationError(self.message)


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


@pytest.mark.parametrize(
    ("value", "warning"),
    [(-60.0, VOICE_WARNING), (-1.7, None), (None, None)],
    ids=["below the threshold", "above it", "not measured"],
)
def test_the_job_json_carries_the_voice_value_and_the_warning_and_the_job_stays_done(
    make_queue, separation_ready, value, warning
):
    stats = replace(STATS, voice_rms_in_cues_db=value, voice_warning=warning)
    jobs = make_queue(lambda config: Pipeline([WriteOutputs(), WriteStems(stats)]))
    server, url = serve(jobs)
    try:
        submitted = jobs.submit("clip.mp4", "ja", "de", io.BytesIO(b"video"), separate_voice=True)
        jobs.wait(submitted.id, TIMEOUT)
        with urllib.request.urlopen(f"{url}/api/jobs", timeout=TIMEOUT) as response:
            (data,) = json.loads(response.read())
        downloads = []
        for kind in ("srt", "source-srt", "mkv"):
            with urllib.request.urlopen(f"{url}/api/jobs/{submitted.id}/{kind}", timeout=TIMEOUT) as response:
                downloads.append(response.status)
    finally:
        server.shutdown()
        server.server_close()

    assert data["status"] == "done" and data["error"] is None and data["separation_error"] is None
    assert data["separation"]["voice_rms_in_cues_db"] == value
    assert data["separation"]["voice_warning"] == warning
    assert data["voice_path"] and data["background_path"]
    assert downloads == [200, 200, 200]


def test_a_stored_job_without_the_voice_figures_loads_and_shows_no_warning(make_queue, separation_ready):
    jobs = make_queue(lambda config: Pipeline([WriteStems(STATS)]))
    done = jobs.wait(jobs.submit("clip.mp4", "ja", "de", separate_voice=True).id, TIMEOUT)
    jobs.close()
    state = jobs.base_dir / done.id / STATE_NAME
    old = json.loads(state.read_text(encoding="utf-8"))
    for key in ("voice_rms_in_cues_db", "voice_warning"):
        del old["separation"][key]  # saved before the voice-stem check existed
    state.write_text(json.dumps(old), encoding="utf-8")

    restored = make_queue(lambda config: Pipeline([Plain()])).get(done.id)

    assert restored.status == JobStatus.DONE
    assert restored.to_dict()["separation"].get("voice_warning") is None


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


def test_a_failed_separation_step_leaves_the_job_done_with_its_downloads_and_the_error(make_queue, separation_ready):
    jobs = make_queue(lambda config: Pipeline([WriteOutputs(), Failing("separate_voice")]))
    server, url = serve(jobs)
    try:
        submitted = jobs.submit("clip.mp4", "ja", "de", io.BytesIO(b"video"), separate_voice=True)
        done = jobs.wait(submitted.id, TIMEOUT)
        with urllib.request.urlopen(f"{url}/api/jobs/{submitted.id}", timeout=TIMEOUT) as response:
            data = json.loads(response.read())
        downloads = {}
        for kind in ("srt", "source-srt", "mkv"):
            with urllib.request.urlopen(f"{url}/api/jobs/{submitted.id}/{kind}", timeout=TIMEOUT) as response:
                downloads[kind] = (response.status, response.read())
    finally:
        server.shutdown()
        server.server_close()

    job_dir = jobs.base_dir / submitted.id
    assert done.status == JobStatus.DONE and done.error is None
    assert (done.srt_path, done.source_srt_path, done.mkv_path) == (
        job_dir / "clip.de.srt", job_dir / "clip.ja.srt", job_dir / "clip.de.mkv",
    )
    assert (done.voice_path, done.background_path, done.separation) == (None, None, None)
    assert data["status"] == "done"
    assert data["separation_error"] == "Voice separation failed with exit code 1:\nout of memory"
    assert [status for status, _ in downloads.values()] == [200, 200, 200]
    assert downloads["mkv"][1] == b"mkv-bytes"


def test_a_job_without_a_separation_failure_has_no_separation_error(make_queue):
    jobs = make_queue(lambda config: Pipeline([WriteOutputs()]))

    done = jobs.wait(jobs.submit("clip.mp4", "ja", "de").id, TIMEOUT)

    assert done.status == JobStatus.DONE and done.to_dict()["separation_error"] is None


def test_a_failed_separation_step_fails_the_job_when_the_video_was_not_written(make_queue, separation_ready):
    jobs = make_queue(lambda config: Pipeline([Failing("separate_voice")]))

    failed = jobs.wait(jobs.submit("clip.mp4", "ja", "de", separate_voice=True).id, TIMEOUT)

    assert failed.status == JobStatus.FAILED and "out of memory" in failed.error
    assert (failed.srt_path, failed.mkv_path, failed.source_srt_path, failed.separation_error) == (None,) * 4


def test_a_separation_error_before_the_mux_still_fails_the_job(make_queue, separation_ready):
    jobs = make_queue(lambda config: Pipeline([Failing("transcribe", "no model"), WriteOutputs()]))

    failed = jobs.wait(jobs.submit("clip.mp4", "ja", "de", separate_voice=True).id, TIMEOUT)

    assert (failed.status, failed.error) == (JobStatus.FAILED, "no model")
    assert (failed.srt_path, failed.mkv_path, failed.separation_error) == (None, None, None)


def test_the_check_before_any_step_still_fails_the_job(make_queue, separation_ready):
    def missing():
        raise SeparationError("Voice separation is not installed.")

    jobs = make_queue(lambda config: Pipeline([WriteOutputs()], checks=[missing]))

    failed = jobs.wait(jobs.submit("clip.mp4", "ja", "de", separate_voice=True).id, TIMEOUT)

    assert (failed.status, failed.error) == (JobStatus.FAILED, "Voice separation is not installed.")
    assert (failed.srt_path, failed.mkv_path, failed.separation_error) == (None, None, None)


# --- the separation model of a job ------------------------------------------------------------------------------------

FETCH_V2 = "uv run pewpew-syncro-fetch-models --separation-model bandit-v2-multi --only-separation"


@pytest.fixture
def v2_weights_missing(monkeypatch, tmp_path):
    """The real check: the environment is there, the Bandit v2 weights are not (an empty cache)."""
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.setattr(separation, "has_separation_env", lambda: True)


def test_a_chosen_model_is_stored_in_the_json_and_checked_and_passed_to_the_pipeline(make_queue, monkeypatch):
    checked, seen = [], []
    monkeypatch.setattr(jobs_module, "check_separation", lambda config: checked.append(config.separation_model))

    def factory(config):
        seen.append(config.separation_model)
        return Pipeline([Plain()])

    jobs = make_queue(factory)

    done = jobs.wait(
        jobs.submit("clip.mp4", "ja", "de", separate_voice=True, separation_model="bandit-v2-multi").id, TIMEOUT
    )

    assert done.separation_model == "bandit-v2-multi"
    assert done.to_dict()["separation_model"] == "bandit-v2-multi"
    stored = json.loads((jobs.base_dir / done.id / STATE_NAME).read_text(encoding="utf-8"))
    assert stored["separation_model"] == "bandit-v2-multi"
    assert checked == ["bandit-v2-multi"] and seen == ["bandit-v2-multi"]


def test_a_job_without_the_model_uses_bandit_plus(make_queue, separation_ready):
    seen = []

    def factory(config):
        seen.append(config.separation_model)
        return Pipeline([Plain()])

    jobs = make_queue(factory)

    done = jobs.wait(jobs.submit("clip.mp4", "ja", "de", separate_voice=True).id, TIMEOUT)

    assert done.to_dict()["separation_model"] == "bandit-plus" and seen == ["bandit-plus"]


def test_the_chosen_model_survives_a_new_queue_on_the_same_directory(make_queue, separation_ready):
    jobs = make_queue(lambda config: Pipeline([Plain()]))
    done = jobs.wait(jobs.submit("clip.mp4", "ja", "de", separation_model="bandit-v2-multi").id, TIMEOUT)
    jobs.close()

    assert make_queue(lambda config: Pipeline([Plain()])).get(done.id).separation_model == "bandit-v2-multi"


def test_a_stored_job_without_the_model_loads_as_bandit_plus(make_queue):
    jobs = make_queue(lambda config: Pipeline([Plain()]))
    done = jobs.wait(jobs.submit("clip.mp4", "ja", "de").id, TIMEOUT)
    jobs.close()
    state = jobs.base_dir / done.id / STATE_NAME
    old = json.loads(state.read_text(encoding="utf-8"))
    del old["separation_model"]  # saved before the model could be chosen
    state.write_text(json.dumps(old), encoding="utf-8")

    restored = make_queue(lambda config: Pipeline([Plain()])).get(done.id)

    assert restored.separation_model == "bandit-plus"
    assert restored.to_dict()["separation_model"] == "bandit-plus"


def test_a_stored_job_with_an_unknown_model_is_skipped_like_one_with_an_unknown_status(make_queue, caplog):
    jobs = make_queue(lambda config: Pipeline([Plain()]))
    done = jobs.wait(jobs.submit("clip.mp4", "ja", "de").id, TIMEOUT)
    jobs.close()
    state = jobs.base_dir / done.id / STATE_NAME
    old = json.loads(state.read_text(encoding="utf-8"))
    old["separation_model"] = "demucs"
    state.write_text(json.dumps(old), encoding="utf-8")

    restored = make_queue(lambda config: Pipeline([Plain()]))

    assert restored.get(done.id) is None
    assert "Unknown separation_model 'demucs'" in caplog.text


@pytest.mark.parametrize("separate", ["", "&separate_voice=true"], ids=["separation off", "separation on"])
def test_the_api_refuses_an_unknown_model_with_the_allowed_values_and_creates_no_job(
    make_queue, separation_ready, separate
):
    built = []
    jobs = make_queue(lambda config: built.append(config) or Pipeline([Plain()]))
    server, url = serve(jobs)
    try:
        status, body = post_job(url, f"{separate}&separation_model=demucs")
    finally:
        server.shutdown()
        server.server_close()

    assert status == 400
    assert "separation_model" in body["error"] and "bandit-plus, bandit-v2-multi" in body["error"]
    assert jobs.list() == [] and built == [] and not any(path.is_dir() for path in jobs.base_dir.glob("*"))


def test_the_queue_refuses_an_unknown_model_and_creates_no_job(make_queue, separation_ready):
    jobs = make_queue(lambda config: Pipeline([Plain()]))

    with pytest.raises(ValueError, match="bandit-plus, bandit-v2-multi"):
        jobs.submit("clip.mp4", "ja", "de", io.BytesIO(b"video"), separation_model="demucs")

    assert jobs.list() == [] and list(jobs.base_dir.glob("*")) == []


def test_the_api_takes_the_model_and_defaults_to_bandit_plus(make_queue, separation_ready):
    jobs = make_queue(lambda config: Pipeline([Plain()]))
    server, url = serve(jobs)
    try:
        default = post_job(url)
        plus = post_job(url, "&separate_voice=true&separation_model=bandit-plus")
        v2 = post_job(url, "&separate_voice=true&separation_model=bandit-v2-multi")
    finally:
        server.shutdown()
        server.server_close()

    assert [(status, body["separation_model"]) for status, body in (default, plus, v2)] == [
        (201, "bandit-plus"), (201, "bandit-plus"), (201, "bandit-v2-multi"),
    ]


def test_missing_v2_weights_fail_job_creation_with_the_fetch_command_and_start_nothing(
    make_queue, v2_weights_missing
):
    built = []
    jobs = make_queue(lambda config: built.append(config) or Pipeline([Plain()]), Config(input_video=Path()))
    server, url = serve(jobs)
    try:
        status, body = post_job(url, "&separate_voice=true&separation_model=bandit-v2-multi")
    finally:
        server.shutdown()
        server.server_close()
    with pytest.raises(SeparationError) as raised:
        jobs.submit("clip.mp4", "ja", "de", io.BytesIO(b"video"), separate_voice=True, separation_model="bandit-v2-multi")

    assert status == 409 and f"`{FETCH_V2}`" in body["error"]
    assert f"`{FETCH_V2}`" in str(raised.value)
    assert jobs.list() == [] and built == [] and not any(path.is_dir() for path in jobs.base_dir.glob("*"))


def test_missing_v2_weights_do_not_matter_with_separation_off(make_queue, v2_weights_missing):
    jobs = make_queue(lambda config: Pipeline([Plain()]))

    done = jobs.wait(jobs.submit("clip.mp4", "ja", "de", separation_model="bandit-v2-multi").id, TIMEOUT)

    assert done.status == JobStatus.DONE and done.separation_model == "bandit-v2-multi"


def test_the_default_factory_builds_the_pipeline_with_batch_size_one_for_bandit_v2_only(
    tmp_path, monkeypatch, separation_ready
):
    built = []
    monkeypatch.setattr(
        jobs_module, "default_pipeline",
        lambda config, batch_size=None: built.append((config.separation_model, batch_size)) or Pipeline([Plain()]),
    )
    jobs = JobQueue(tmp_path / "jobs")
    try:
        for model, separate in (("bandit-v2-multi", True), ("bandit-plus", True), ("bandit-v2-multi", False)):
            jobs.wait(jobs.submit("clip.mp4", "ja", "de", separate_voice=separate, separation_model=model).id, TIMEOUT)
    finally:
        jobs.close()

    assert built == [("bandit-v2-multi", 1), ("bandit-plus", None), ("bandit-v2-multi", None)]
