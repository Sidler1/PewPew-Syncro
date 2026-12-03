import io
import json
import os
import threading
from dataclasses import replace

import pytest

from pewpew_syncro.pipeline import Pipeline
from pewpew_syncro.tools import ToolError
from pewpew_syncro.web.jobs import JobQueue, JobStatus

TIMEOUT = 10  # only a guard against a hung test, never used to synchronise


class Recorder:
    """Shared by fake steps: logs events and the highest number of concurrent runs."""

    def __init__(self):
        self.events = []
        self.running = 0
        self.max_running = 0
        self._lock = threading.Lock()

    def enter(self, label):
        with self._lock:
            self.running += 1
            self.max_running = max(self.max_running, self.running)
            self.events.append(f"start {label}")

    def leave(self, label):
        with self._lock:
            self.running -= 1
            self.events.append(f"end {label}")


class FakeStep:
    def __init__(self, name, action=None):
        self.name = name
        self.action = action

    def run(self, context):
        if self.action:
            self.action(context)
        return context


class Finish:
    name = "finish"

    def run(self, context):
        config = context.config
        return replace(context, srt_path=config.srt_path, output_video=config.output_video.with_suffix(".mkv"))


@pytest.fixture
def make_queue(tmp_path):
    queues = []

    def make(factory):
        jobs = JobQueue(tmp_path / "jobs", factory)
        queues.append(jobs)
        return jobs

    yield make
    for jobs in queues:
        jobs.close()


def test_jobs_run_in_order_one_at_a_time(make_queue):
    recorder = Recorder()

    def factory(config):
        label = config.input_video.name

        def work(context):
            recorder.enter(label)
            recorder.leave(label)

        return Pipeline([FakeStep("work", work)])

    jobs = make_queue(factory)
    submitted = [jobs.submit(f"{n}.mp4", "ja", "de") for n in "abc"]
    for job in submitted:
        assert jobs.wait(job.id, TIMEOUT).status == JobStatus.DONE

    assert recorder.events == ["start a.mp4", "end a.mp4", "start b.mp4", "end b.mp4",
                               "start c.mp4", "end c.mp4"]
    assert recorder.max_running == 1
    assert [job.id for job in jobs.list()] == [job.id for job in submitted]


def test_progress_and_outputs(make_queue):
    entered, release = threading.Event(), threading.Event()

    def block(context):
        entered.set()
        assert release.wait(TIMEOUT)

    jobs = make_queue(lambda config: Pipeline([FakeStep("first"), FakeStep("second", block), Finish()]))
    job = jobs.submit("clip.mp4", "ja", "de", io.BytesIO(b"video"))
    assert job.status == JobStatus.QUEUED
    assert entered.wait(TIMEOUT)

    running = jobs.get(job.id)
    assert (running.status, running.step, running.step_number, running.step_total) == (
        JobStatus.RUNNING, "second", 2, 3,
    )
    release.set()

    done = jobs.wait(job.id, TIMEOUT)
    assert done.status == JobStatus.DONE
    assert done.finished_at is not None
    job_dir = jobs.base_dir / job.id
    assert (job_dir / "clip.mp4").read_bytes() == b"video"
    assert done.srt_path == job_dir / "clip.de.srt"
    assert done.mkv_path == job_dir / "clip.de.mkv"
    assert done.source_srt_path is None  # no step wrote a transcript, so none is offered
    snapshot = json.loads(json.dumps(done.to_dict()))
    assert snapshot["status"] == "done"
    assert snapshot["srt_path"].endswith("clip.de.srt")


def test_failure_is_recorded_and_next_job_still_runs(make_queue):
    def factory(config):
        def fail(context):
            if config.input_video.name == "bad.mp4":
                raise ToolError("ffmpeg is missing")

        return Pipeline([FakeStep("check", fail), Finish()])

    jobs = make_queue(factory)
    bad = jobs.submit("bad.mp4", "ja", "de")
    good = jobs.submit("good.mp4", "ja", "de")

    failed = jobs.wait(bad.id, TIMEOUT)
    assert failed.status == JobStatus.FAILED
    assert failed.error == "ffmpeg is missing"
    assert failed.finished_at is not None
    assert jobs.wait(good.id, TIMEOUT).status == JobStatus.DONE


def test_unexpected_error_fails_the_job_and_keeps_the_worker_alive(make_queue):
    def factory(config):
        def crash(context):
            if config.input_video.name == "crash.mp4":
                raise KeyError("boom")

        return Pipeline([FakeStep("work", crash), Finish()])

    jobs = make_queue(factory)
    crashed = jobs.submit("crash.mp4", "ja", "de")
    after = jobs.submit("ok.mp4", "ja", "de")

    failed = jobs.wait(crashed.id, TIMEOUT)
    assert failed.status == JobStatus.FAILED
    assert "KeyError" in failed.error and "boom" in failed.error
    assert jobs.wait(after.id, TIMEOUT).status == JobStatus.DONE


def test_job_uses_its_languages_and_own_directory(make_queue):
    seen = []

    def factory(config):
        seen.append(config)
        return Pipeline([Finish()])

    jobs = make_queue(factory)
    job = jobs.submit("../../evil/clip.mp4", "en", "fr")
    jobs.wait(job.id, TIMEOUT)

    config = seen[0]
    assert (config.source_lang, config.target_lang) == ("en", "fr")
    assert config.output_dir == jobs.base_dir / job.id
    assert config.input_video == jobs.base_dir / job.id / "clip.mp4"


def test_close_joins_worker_and_does_not_start_queued_jobs(make_queue):
    entered, release = threading.Event(), threading.Event()
    started = []

    def factory(config):
        def work(context):
            started.append(config.input_video.name)
            entered.set()
            assert release.wait(TIMEOUT)

        return Pipeline([FakeStep("work", work), Finish()])

    jobs = make_queue(factory)
    running = jobs.submit("first.mp4", "ja", "de")
    queued = jobs.submit("second.mp4", "ja", "de")
    assert entered.wait(TIMEOUT)

    jobs.close(timeout=0)  # a running job cannot be interrupted, so the worker is still alive
    assert jobs.alive
    release.set()
    jobs.close()

    assert not jobs.alive
    assert started == ["first.mp4"]
    assert jobs.get(running.id).status == JobStatus.DONE
    interrupted = jobs.get(queued.id)
    assert (interrupted.status, interrupted.error) == (JobStatus.FAILED, "interrupted")


def test_uploaded_glossary_is_passed_to_the_config(make_queue):
    seen = []

    def factory(config):
        seen.append((config.glossary_path, config.glossary_path.read_text(encoding="utf-8")))
        return Pipeline([Finish()])

    jobs = make_queue(factory)
    token = jobs.stage_glossary(io.BytesIO("鬼 = Oni\n".encode()))
    job = jobs.submit("clip.mp4", "ja", "de", io.BytesIO(b"video"), token)

    assert jobs.wait(job.id, TIMEOUT).status == JobStatus.DONE
    assert seen == [(jobs.base_dir / job.id / "glossary.txt", "鬼 = Oni\n")]
    with pytest.raises(ValueError, match="Unknown glossary"):
        jobs.submit("again.mp4", "ja", "de", None, token)


def test_job_without_glossary_has_no_glossary_path(make_queue):
    seen = []
    jobs = make_queue(lambda config: seen.append(config.glossary_path) or Pipeline([Finish()]))
    jobs.wait(jobs.submit("clip.mp4", "ja", "de").id, TIMEOUT)
    assert seen == [None]


def test_malformed_glossary_fails_the_job_before_any_step(make_queue):
    built = []
    jobs = make_queue(lambda config: built.append(config) or Pipeline([Finish()]))
    token = jobs.stage_glossary(io.BytesIO(b"fine = ok\nno separator\n"))
    failed = jobs.wait(jobs.submit("clip.mp4", "ja", "de", None, token).id, TIMEOUT)

    assert failed.status == JobStatus.FAILED
    assert "glossary.txt:2: expected" in failed.error
    assert built == []


def test_job_uses_the_chosen_preset_and_rejects_unknown_ones(make_queue):
    seen = []

    def factory(config):
        seen.append((config.preset, config.asr_model))
        return Pipeline([FakeStep("work")])

    jobs = make_queue(factory)
    default, fast = jobs.submit("a.mp4", "ja", "de"), jobs.submit("b.mp4", "ja", "de", preset="fast")
    assert (default.preset, fast.preset) == ("best", "fast")
    for job in (default, fast):
        jobs.wait(job.id, TIMEOUT)
    assert seen == [("best", "openai/whisper-large-v3"), ("fast", "openai/whisper-large-v3-turbo")]
    with pytest.raises(ValueError, match="Unknown preset 'turbo'"):
        jobs.submit("c.mp4", "ja", "de", preset="turbo")
    assert len(jobs.list()) == 2


def test_jobs_survive_a_new_queue_on_the_same_directory(make_queue):
    jobs = make_queue(lambda config: Pipeline([Finish()]))
    submitted = jobs.submit("clip.mp4", "ja", "de", io.BytesIO(b"video"), skip_opening=(5, 85))
    done = jobs.wait(submitted.id, TIMEOUT)
    jobs.close()
    cut_off, corrupt = jobs.base_dir / ("0" * 32), jobs.base_dir / ("f" * 32)
    cut_off.mkdir()
    (cut_off / "lost.mp4").write_bytes(b"video")
    os.utime(cut_off / "lost.mp4", (1, 1))  # older than the finished job
    corrupt.mkdir()
    (corrupt / "job.json").write_text("{", encoding="utf-8")

    reloaded = make_queue(lambda config: Pipeline([Finish()]))

    assert [job.id for job in reloaded.list()] == [cut_off.name, done.id]
    restored = reloaded.get(done.id)
    assert restored == done
    assert restored.status is JobStatus.DONE
    assert restored.srt_path == jobs.base_dir / done.id / "clip.de.srt"
    assert restored.mkv_path == jobs.base_dir / done.id / "clip.de.mkv"
    lost = reloaded.get(cut_off.name)
    assert (lost.filename, lost.status, lost.error) == ("lost.mp4", JobStatus.FAILED, "interrupted")
    saved = json.loads((cut_off / "job.json").read_text(encoding="utf-8"))
    assert (saved["status"], saved["error"]) == ("failed", "interrupted")


def test_delete_never_follows_a_job_directory_out_of_the_jobs_directory(make_queue, tmp_path):
    jobs = make_queue(lambda config: Pipeline([Finish()]))
    job = jobs.submit("clip.mp4", "ja", "de", io.BytesIO(b"video"))
    jobs.wait(job.id, TIMEOUT)
    jobs.close()
    outside = (jobs.base_dir / job.id).rename(tmp_path / job.id)
    (jobs.base_dir / job.id).symlink_to(outside, target_is_directory=True)

    reloaded = make_queue(lambda config: Pipeline([Finish()]))
    with pytest.raises(OSError, match="not a directory inside"):
        reloaded.delete(job.id)

    assert (outside / "clip.mp4").read_bytes() == b"video"
    assert reloaded.get(job.id) is not None
