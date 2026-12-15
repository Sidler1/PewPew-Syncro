"""Job queue: one background worker runs pipelines strictly one at a time."""

from __future__ import annotations

import json
import logging
import os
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
from pewpew_syncro.config import (
    DEFAULT_PRESET,
    DEFAULT_SEPARATION_MODEL,
    PRESETS,
    SEPARATION_MODELS,
    Config,
)
from pewpew_syncro.library import Library
from pewpew_syncro.pipeline import Pipeline, default_pipeline
from pewpew_syncro.separation import SeparateVoiceFailed, check_separation, format_stats
from pewpew_syncro.steps.base import PipelineContext, SeparationStats

log = logging.getLogger(__name__)

PipelineFactory = Callable[[Config], Pipeline]

GLOSSARY_NAME = "glossary.txt"
LIBRARY_NAME = "library.sqlite3"
STATE_NAME = "job.json"
_STATE_TEMP = f"{STATE_NAME}.tmp"
_STAGING_DIR = "glossaries"
# A uuid4 hex: job ids (also the job directory names) and glossary upload tokens.
_HEX_ID = re.compile(r"[0-9a-f]{32}")
_PATH_FIELDS = ("srt_path", "source_srt_path", "mkv_path", "voice_path", "background_path")
# Chunks per forward pass of a web job's non-default separation model: the founder's GPU runs used 1
# (1.30 GiB VRAM); the model's own config would run 8 per pass, a peak never measured.
WEB_INFERENCE_BATCH_SIZE = 1


def web_pipeline(config: Config) -> Pipeline:
    """`default_pipeline`, with the batch size above for a separation model other than the default one."""
    lowered = config.separate_voice and config.separation_model != DEFAULT_SEPARATION_MODEL
    return default_pipeline(config, WEB_INFERENCE_BATCH_SIZE if lowered else None)


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


_FINISHED = (JobStatus.DONE, JobStatus.FAILED)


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
    # Opt-in voice separation: a "separate_voice" step runs last and writes the two stems.
    separate_voice: bool = False
    # The separation model of the job (one of SEPARATION_MODELS); a stored job without it used the default.
    separation_model: str = DEFAULT_SEPARATION_MODEL
    voice_path: Path | None = None
    background_path: Path | None = None
    # The separation step's figures, filled when the job is done and the step reported them: the
    # SeparationStats fields (seconds and GiB, None where not measured) plus "summary" (format_stats).
    separation: dict | None = None
    # Why the separation step failed on a job that is done all the same (the subtitles and the video are available).
    separation_error: str | None = None

    def to_dict(self) -> dict:
        """JSON-safe copy: the status is a plain string, paths are strings."""
        data = asdict(self)
        data["status"] = str(self.status)
        for key in _PATH_FIELDS:
            if data[key] is not None:
                data[key] = str(data[key])
        return data

    @classmethod
    def from_dict(cls, data: dict, job_dir: Path) -> Job:
        """Restore ``to_dict`` output saved in ``job_dir``; raises ValueError or TypeError if invalid."""
        job = cls(**data)
        if job.id != job_dir.name:
            raise ValueError("The id does not match the directory.")
        job.status = JobStatus(job.status)
        if job.separation_model not in SEPARATION_MODELS:  # like an unknown status: the job is skipped on load
            raise ValueError(f"Unknown separation_model '{job.separation_model}'.")
        job.created_at = float(job.created_at)
        # All outputs lie in the job directory, which may have been moved since.
        for key in _PATH_FIELDS:
            if (value := getattr(job, key)) is not None:
                setattr(job, key, job_dir / Path(value).name)
        for key in ("skip_opening", "skip_ending"):
            if (span := getattr(job, key)) is not None:
                setattr(job, key, tuple(span))
        return job


def _separation_figures(stats: SeparationStats | None) -> dict | None:
    """The stats of the separation step as job data: its fields plus the one-line summary; None without stats."""
    return None if stats is None else {**asdict(stats), "summary": format_stats(stats)}


def _interrupted_job(job_dir: Path) -> Job | None:
    """The failed job of a directory without saved state; None when it holds no upload."""
    files = [path for path in job_dir.iterdir() if path.is_file() and path.name not in (GLOSSARY_NAME, _STATE_TEMP)]
    if not files:
        return None
    upload = min(files, key=lambda path: path.stat().st_mtime_ns)  # outputs are written after it
    return Job(
        id=job_dir.name,
        filename=upload.name,
        # Languages and preset were not recorded.
        source_lang="",
        target_lang="",
        preset="",
        status=JobStatus.FAILED,
        error="interrupted",
        created_at=upload.stat().st_mtime,
        finished_at=time.time(),
    )


class JobQueue:
    """Runs submitted jobs in order on one background thread (one model on the GPU at a time).

    Each job gets its own directory ``base_dir/<id>/`` holding the input and all outputs.
    Finished jobs are saved there and loaded again by the next queue on ``base_dir``.
    """

    def __init__(
        self,
        base_dir: Path = Path("web-jobs"),
        pipeline_factory: PipelineFactory = web_pipeline,
        base_config: Config | None = None,
    ):
        self.base_dir = base_dir
        self._pipeline_factory = pipeline_factory
        self._base_config = base_config or Config(input_video=Path())
        self._jobs: dict[str, Job] = {}
        self._pending: queue.Queue[str | None] = queue.Queue()
        self._changed = threading.Condition()
        self._stopping = threading.Event()
        self._load()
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
        separate_voice: bool = False,
        separation_model: str = DEFAULT_SEPARATION_MODEL,
    ) -> Job:
        """Queue a job. ``data`` is copied to the job's input file before the job is queued.

        ``glossary_token`` (from ``stage_glossary``) becomes ``glossary.txt`` in the job directory.
        ``preset`` selects the model settings of the job. ``series_id`` is a series of the library
        (``base_dir/library.sqlite3``) whose glossary and character register the translation uses.
        ``skip_opening`` and ``skip_ending`` are manual ranges that replace detected ones.
        ``separate_voice`` adds the voice separation step; its environment is checked here, so a missing
        one raises SeparationError (with the install command) before the job exists. ``separation_model``
        (one of SEPARATION_MODELS) is the model of that step; it is stored with the job either way, and
        its weights are checked here when ``separate_voice`` is on.
        """
        if preset not in PRESETS:
            raise ValueError(f"Unknown preset '{preset}'; choose one of: {', '.join(PRESETS)}.")
        if separation_model not in SEPARATION_MODELS:
            raise ValueError(
                f"Unknown separation_model '{separation_model}'; choose one of: {', '.join(SEPARATION_MODELS)}."
            )
        if series_id is not None and all(
            series["id"] != series_id for series in Library(self.base_dir / LIBRARY_NAME).list_series()
        ):
            raise ValueError(f"Unknown series {series_id}.")
        name = Path(filename).name
        if not name:
            raise ValueError("The input filename is empty.")
        if name in (STATE_NAME, _STATE_TEMP):
            raise ValueError(f"The filename '{name}' is reserved; rename the file.")
        staged = None
        if glossary_token is not None:
            staged = self._staged_glossary(glossary_token)
            if not _HEX_ID.fullmatch(glossary_token) or not staged.is_file():
                raise ValueError("Unknown glossary upload; upload the glossary again.")
        if separate_voice:
            check_separation(replace(self._base_config, separate_voice=True, separation_model=separation_model))
        job = Job(
            id=uuid.uuid4().hex,
            filename=name,
            source_lang=source_lang,
            target_lang=target_lang,
            preset=preset,
            series_id=series_id,
            skip_opening=skip_opening,
            skip_ending=skip_ending,
            separate_voice=separate_voice,
            separation_model=separation_model,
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
                or job.status in _FINISHED,
                timeout,
            )
        return self.get(job_id)

    def delete(self, job_id: str) -> None:
        """Remove a finished job and its directory.

        Raises KeyError for an unknown job, ValueError while it is queued or running and OSError
        when the directory cannot be removed; the job is then still listed.
        """
        with self._changed:
            job = self._jobs.get(job_id)
            if job is None:
                raise KeyError(job_id)
            if job.status not in _FINISHED:
                raise ValueError(f"The job is {job.status}; delete it once it has finished.")
            job_dir = self._removable_dir(job_id)
            if job_dir.exists():
                shutil.rmtree(job_dir)
            del self._jobs[job_id]
            self._changed.notify_all()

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

    def _removable_dir(self, job_id: str) -> Path:
        """The resolved job directory; OSError unless it really is the child ``job_id`` of ``base_dir``."""
        expected = self.base_dir.resolve() / job_id
        if not _HEX_ID.fullmatch(job_id) or self._job_dir(job_id).resolve() != expected:
            raise OSError(f"'{self._job_dir(job_id)}' is not a directory inside the jobs directory.")
        return expected

    def _load(self) -> None:
        """Restore the jobs of ``base_dir``, oldest first."""
        loaded = []
        for job_dir in self.base_dir.glob("*"):
            if not (_HEX_ID.fullmatch(job_dir.name) and job_dir.is_dir()):
                continue
            try:
                state = job_dir / STATE_NAME
                if state.exists():
                    job = Job.from_dict(json.loads(state.read_text(encoding="utf-8")), job_dir)
                elif job := _interrupted_job(job_dir):
                    self._save(job)
            except (OSError, ValueError, TypeError) as err:
                log.warning("Skipping job %s, it cannot be read: %s", job_dir.name, err)
                continue
            if job:
                loaded.append(job)
        self._jobs.update((job.id, job) for job in sorted(loaded, key=lambda job: job.created_at))

    def _save(self, job: Job) -> None:
        """Replace the job's state file atomically. A failure is only logged, so the worker survives it."""
        job_dir = self._job_dir(job.id)
        try:
            (job_dir / _STATE_TEMP).write_text(json.dumps(job.to_dict()), encoding="utf-8")
            os.replace(job_dir / _STATE_TEMP, job_dir / STATE_NAME)
        except OSError as err:
            log.warning("Could not save job %s: %s", job.id, err)

    def _update(self, job_id: str, **fields: object) -> None:
        with self._changed:
            job = self._jobs[job_id]
            for key, value in fields.items():
                setattr(job, key, value)
            if job.status in _FINISHED:
                self._save(job)  # before any waiter sees the job as finished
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
            separate_voice=job.separate_voice,
            separation_model=job.separation_model,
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
        except SeparateVoiceFailed as err:
            # The subtitles and the video were written before the step; they stay available.
            written = err.context
            if all(path is not None and path.is_file() for path in (written.srt_path, written.output_video)):
                self._finish(job_id, config, written, separation_error=str(err))
            else:
                self._fail(job_id, str(err))
        except EXPECTED_ERRORS as err:
            self._fail(job_id, str(err))
        except Exception as err:
            log.exception("Job %s failed unexpectedly", job_id)
            self._fail(job_id, f"Unexpected error: {type(err).__name__}: {err}")
        else:
            self._finish(job_id, config, context)

    def _finish(
        self, job_id: str, config: Config, context: PipelineContext, separation_error: str | None = None
    ) -> None:
        """Mark the job done with the outputs of `context`; `separation_error` is why the voice stems are missing."""
        self._update(
            job_id,
            status=JobStatus.DONE,
            step=None,
            srt_path=context.srt_path,
            source_srt_path=config.source_srt_path if config.source_srt_path.is_file() else None,
            mkv_path=context.output_video,
            skip_ranges=[found.to_dict() for found in context.skip_ranges],
            voice_path=context.artifacts.get("voice"),
            background_path=context.artifacts.get("background"),
            separation=_separation_figures(context.separation_stats),
            separation_error=separation_error,
            finished_at=time.time(),
        )
