"""Job queue: one background worker runs pipelines strictly one at a time."""

from __future__ import annotations

import logging
import queue
import re
import shutil
import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import asdict, dataclass, field, replace
from enum import StrEnum
from pathlib import Path
from typing import BinaryIO

from pewpew_syncro import glossary
from pewpew_syncro.cli import EXPECTED_ERRORS
from pewpew_syncro.config import DEFAULT_PRESET, PRESETS, Config
from pewpew_syncro.library import Library
from pewpew_syncro.pipeline import Pipeline, default_pipeline
from pewpew_syncro.steps.base import PipelineContext

log = logging.getLogger(__name__)

PipelineFactory = Callable[[Config], Pipeline]

GLOSSARY_NAME = "glossary.txt"
LIBRARY_NAME = "library.sqlite3"
_STAGING_DIR = "glossaries"
_TOKEN = re.compile(r"[0-9a-f]{32}")


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


@dataclass
class Job:
    id: str
    filename: str
    source_lang: str
    target_lang: str
    preset: str = DEFAULT_PRESET
    status: JobStatus = JobStatus.QUEUED
    step: str | None = None
    step_number: int = 0
    step_total: int = 0
    error: str | None = None
    created_at: float = 0.0
    finished_at: float | None = None
    srt_path: Path | None = None
    source_srt_path: Path | None = None
    mkv_path: Path | None = None
    series_id: int | None = None
    # Manual opening and ending (start, end) in seconds; they override detected ranges of the same kind.
    skip_opening: tuple[float, float] | None = None
    skip_ending: tuple[float, float] | None = None
    # Skipped opening and ending ranges with their source, filled when the job is done.
    skip_ranges: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        """JSON-safe copy: the status is a plain string, paths are strings."""
        data = asdict(self)
        data["status"] = str(self.status)
        for key in ("srt_path", "source_srt_path", "mkv_path"):
            if data[key] is not None:
                data[key] = str(data[key])
        return data


class JobQueue:
    """Runs submitted jobs in order on one background thread (one model on the GPU at a time).

    Each job gets its own directory ``base_dir/<id>/`` holding the input and all outputs.
    """

    def __init__(
        self,
        base_dir: Path = Path("web-jobs"),
        pipeline_factory: PipelineFactory = default_pipeline,
        base_config: Config | None = None,
    ):
        self.base_dir = base_dir
        self._pipeline_factory = pipeline_factory
        self._base_config = base_config or Config(input_video=Path())
        self._jobs: dict[str, Job] = {}
        self._pending: queue.Queue[str | None] = queue.Queue()
        self._changed = threading.Condition()
        self._stopping = threading.Event()
        # Not a daemon: a thread killed at interpreter exit can abort inside torch/HIP.
        self._worker = threading.Thread(target=self._work, name="job-worker")
        self._worker.start()

    def stage_glossary(self, data: BinaryIO) -> str:
        """Store an uploaded glossary and return a token for ``submit``."""
        token = uuid.uuid4().hex
        path = self._staged_glossary(token)
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with path.open("wb") as out:
                shutil.copyfileobj(data, out)
        except BaseException:
            path.unlink(missing_ok=True)
            raise
        return token

    def _staged_glossary(self, token: str) -> Path:
        return self.base_dir / _STAGING_DIR / f"{token}.txt"

    def submit(
        self,
        filename: str,
        source_lang: str,
        target_lang: str,
        data: BinaryIO | None = None,
        glossary_token: str | None = None,
        preset: str = DEFAULT_PRESET,
        series_id: int | None = None,
        skip_opening: tuple[float, float] | None = None,
        skip_ending: tuple[float, float] | None = None,
    ) -> Job:
        """Queue a job. ``data`` is copied to the job's input file before the job is queued.

        ``glossary_token`` (from ``stage_glossary``) becomes ``glossary.txt`` in the job directory.
        ``preset`` selects the model settings of the job. ``series_id`` is a series of the library
        (``base_dir/library.sqlite3``) whose glossary and character register the translation uses.
        ``skip_opening`` and ``skip_ending`` are manual ranges that replace detected ones.
        """
        if preset not in PRESETS:
            raise ValueError(f"Unknown preset '{preset}'; choose one of: {', '.join(PRESETS)}.")
        if series_id is not None and all(
            series["id"] != series_id for series in Library(self.base_dir / LIBRARY_NAME).list_series()
        ):
            raise ValueError(f"Unknown series {series_id}.")
        name = Path(filename).name
        if not name:
            raise ValueError("The input filename is empty.")
        staged = None
        if glossary_token is not None:
            staged = self._staged_glossary(glossary_token)
            if not _TOKEN.fullmatch(glossary_token) or not staged.is_file():
                raise ValueError("Unknown glossary upload; upload the glossary again.")
        job = Job(
            id=uuid.uuid4().hex,
            filename=name,
            source_lang=source_lang,
            target_lang=target_lang,
            preset=preset,
            series_id=series_id,
            skip_opening=skip_opening,
            skip_ending=skip_ending,
            created_at=time.time(),
        )
        job_dir = self._job_dir(job.id)
        job_dir.mkdir(parents=True)
        try:
            if data is not None:
                with (job_dir / name).open("wb") as out:
                    shutil.copyfileobj(data, out)
            if staged is not None:
                staged.replace(job_dir / GLOSSARY_NAME)
        except BaseException:
            shutil.rmtree(job_dir, ignore_errors=True)
            raise
        with self._changed:
            self._jobs[job.id] = job
            snapshot = replace(job)
        self._pending.put(job.id)
        return snapshot

    def get(self, job_id: str) -> Job | None:
        with self._changed:
            job = self._jobs.get(job_id)
            return replace(job) if job else None

    def list(self) -> list[Job]:
        """All jobs, oldest first."""
        with self._changed:
            return [replace(job) for job in self._jobs.values()]

    def wait(self, job_id: str, timeout: float | None = None) -> Job | None:
        """Block until the job is done or failed (or the timeout passes); return its snapshot."""
        with self._changed:
            self._changed.wait_for(
                lambda: (job := self._jobs.get(job_id)) is None
                or job.status in (JobStatus.DONE, JobStatus.FAILED),
                timeout,
            )
        return self.get(job_id)

    @property
    def alive(self) -> bool:
        """Whether the worker thread is still running."""
        return self._worker.is_alive()

    def close(self, timeout: float | None = None) -> None:
        """Stop the worker: queued jobs fail as interrupted, a running job finishes first.

        Joins for at most ``timeout`` seconds; check ``alive`` afterwards.
        """
        self._stopping.set()
        self._pending.put(None)
        self._worker.join(timeout)

    def _job_dir(self, job_id: str) -> Path:
        return self.base_dir / job_id

    def _update(self, job_id: str, **fields: object) -> None:
        with self._changed:
            for key, value in fields.items():
                setattr(self._jobs[job_id], key, value)
            self._changed.notify_all()

    def _work(self) -> None:
        while (job_id := self._pending.get()) is not None:
            if self._stopping.is_set():
                self._fail(job_id, "interrupted")
                continue
            try:
                self._run(job_id)
            except Exception:  # the worker must outlive any single job
                log.exception("Job %s crashed outside the pipeline", job_id)
                self._fail(job_id, "Internal error.")

    def _fail(self, job_id: str, message: str) -> None:
        self._update(job_id, status=JobStatus.FAILED, error=message, finished_at=time.time())

    def _run(self, job_id: str) -> None:
        job = self.get(job_id)
        job_dir = self._job_dir(job_id)
        config = replace(
            self._base_config,
            input_video=job_dir / job.filename,
            source_lang=job.source_lang,
            target_lang=job.target_lang,
            output_dir=job_dir,
            # The model settings of the base config were resolved for its own preset; take the job's.
            preset=job.preset,
            asr_model=None,
            asr_num_beams=None,
            asr_batch_size=None,
            translation_model=None,
        )
        if job.series_id is not None:
            config = replace(config, series_id=job.series_id, library_path=self.base_dir / LIBRARY_NAME)
        if job.skip_opening is not None:
            config = replace(config, skip_opening=job.skip_opening)
        if job.skip_ending is not None:
            config = replace(config, skip_ending=job.skip_ending)
        if (job_dir / GLOSSARY_NAME).is_file():
            config = replace(config, glossary_path=job_dir / GLOSSARY_NAME)
        self._update(job_id, status=JobStatus.RUNNING)

        def progress(number: int, total: int, name: str) -> None:
            self._update(job_id, step=name, step_number=number, step_total=total)

        try:
            if config.glossary_path:
                glossary.load(config.glossary_path)  # fail on a bad file before the slow steps
            context = self._pipeline_factory(config).run(PipelineContext(config), progress)
        except EXPECTED_ERRORS as err:
            self._fail(job_id, str(err))
        except Exception as err:
            log.exception("Job %s failed unexpectedly", job_id)
            self._fail(job_id, f"Unexpected error: {type(err).__name__}: {err}")
        else:
            self._update(
                job_id,
                status=JobStatus.DONE,
                step=None,
                srt_path=context.srt_path,
                source_srt_path=config.source_srt_path if config.source_srt_path.is_file() else None,
                mkv_path=context.output_video,
                skip_ranges=[found.to_dict() for found in context.skip_ranges],
                finished_at=time.time(),
            )
