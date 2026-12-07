"""Opt-in voice separation: the source-language audio track as a voice stem and a background stem (BandIt Plus).

msst needs torch below 2.12 while the app's extras use torch 2.15, so the two cannot share an environment. The model
runs in a worker process (separation_worker.py) of its own uv environment, `.venv-separation` in the repository
root, synced with one of the `separation-*` extras. This module needs only the standard library: it checks that
environment, fetches and verifies the model files, and starts the worker.
"""

from __future__ import annotations

import dataclasses
import hashlib
import importlib.metadata
import json
import logging
import os
import subprocess
import urllib.error
import urllib.request
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

from pewpew_syncro.config import Config
from pewpew_syncro.steps.base import PipelineContext, SeparationStats
from pewpew_syncro.steps.ffmpeg import stderr_tail
from pewpew_syncro.tools import ToolError, check_ffmpeg, fail_message

log = logging.getLogger(__name__)

RELEASE_URL = "https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/download/v.1.0.3"
CHECKPOINT = "model_bandit_plus_dnr_sdr_11.47.chpt"
CONFIG = "config_dnr_bandit_bsrnn_multi_mus64.yaml"
# SHA-256 of the files as downloaded on 2026-12-05; the release publishes none (docs/research/voice-separation-trial.md).
MODEL_SHA256 = {
    CHECKPOINT: "c48284779f7d1258a6527d3aaa18a532d45c1f506e2dcc25d5ab179a8c5e2573",
    CONFIG: "c62d316a8ac066b78120f648665b81d33b507d25e2d9096f048ccc1bd91b1a78",
}
ENV_NAME = ".venv-separation"
ENV_DIR = Path(__file__).resolve().parents[2] / ENV_NAME
WORKER_MODULE = "pewpew_syncro.separation_worker"
DOWNLOAD_TIMEOUT_S = 60
CHUNK_BYTES = 1 << 20


class SeparationError(ToolError):
    """The voice separation is not installed or failed."""


def model_dir() -> Path:
    """The folder of the model files, in the user's cache."""
    cache = os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
    return Path(cache) / "pewpew-syncro" / "bandit-plus"


def detect_extra() -> str:
    """The separation extra that fits the torch of this environment: rocm, cuda or cpu."""
    try:
        version = importlib.metadata.version("torch")
    except importlib.metadata.PackageNotFoundError:
        return "cpu"
    if "+rocm" in version:
        return "rocm"
    return "cpu" if "+cpu" in version else "cuda"  # the torch from PyPI is the CUDA build on Linux


def install_command(extra: str) -> str:
    return f"UV_PROJECT_ENVIRONMENT={ENV_NAME} uv sync --extra separation-{extra}"


def env_python() -> Path:
    return ENV_DIR / "bin" / "python"


def has_separation_env() -> bool:
    """True when the separation environment exists and has msst."""
    python = env_python()
    if not python.is_file():
        return False
    probe = "import importlib.util, sys; sys.exit(importlib.util.find_spec('msst') is None)"
    try:
        return subprocess.run([str(python), "-c", probe], capture_output=True, timeout=60).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        while chunk := file.read(CHUNK_BYTES):
            digest.update(chunk)
    return digest.hexdigest()


def _download(name: str, target: Path) -> None:
    """Download one model file and move it to `target` only when its SHA-256 matches; never leave a corrupt file."""
    part = target.with_name(target.name + ".part")
    digest = hashlib.sha256()
    try:
        url = f"{RELEASE_URL}/{name}"
        with urllib.request.urlopen(url, timeout=DOWNLOAD_TIMEOUT_S) as response, part.open("wb") as out:
            while chunk := response.read(CHUNK_BYTES):
                digest.update(chunk)
                out.write(chunk)
    except (urllib.error.URLError, OSError) as err:
        part.unlink(missing_ok=True)
        raise SeparationError(fail_message(
            f"Could not download the voice separation file {name} ({err}).",
            "check the network connection (github.com and release-assets.githubusercontent.com must be reachable) "
            "and run again.",
        )) from err
    if digest.hexdigest() != MODEL_SHA256[name]:
        part.unlink(missing_ok=True)
        raise SeparationError(fail_message(
            f"The downloaded voice separation file {name} is corrupt: SHA-256 {digest.hexdigest()}, "
            f"expected {MODEL_SHA256[name]}. The file was not kept.",
            "run again; if it repeats, the file at the source has changed.",
        ))
    os.replace(part, target)


def ensure_models() -> Path:
    """Fetch the checkpoint and the config on first use, check their SHA-256, and return their folder."""
    folder = model_dir()
    folder.mkdir(parents=True, exist_ok=True)
    for name, expected in MODEL_SHA256.items():
        target = folder / name
        if target.is_file():
            if _sha256(target) == expected:
                continue
            target.unlink()  # a corrupt file from an earlier run
        _download(name, target)
    return folder


def check_separation(config: Config) -> None:
    """Fail before any work when the separation extra is missing; then fetch the model files."""
    if not has_separation_env():
        extra = config.separation_extra or detect_extra()
        raise SeparationError(fail_message(
            f"Voice separation is not installed: {ENV_DIR} has no msst.",
            f"in the repository root run `{install_command(extra)}`; msst needs torch below 2.12, "
            "so the separation has its own environment next to the app's one.",
        ))
    ensure_models()


def read_stats(stdout: str) -> SeparationStats | None:
    """The stats the worker printed as the last line of its stdout; None, with a warning, when they are unusable."""
    lines = [line for line in (stdout or "").splitlines() if line.strip()]
    try:
        values = json.loads(lines[-1])
        if not isinstance(values, dict):
            raise TypeError("not a JSON object")
        known = {field.name for field in dataclasses.fields(SeparationStats)}
        stats = SeparationStats(**{key: values[key] for key in known if key in values})
        if any(
            isinstance(value, bool) or not isinstance(value, (int, float, type(None)))
            for value in dataclasses.astuple(stats)
        ) or stats.wall_seconds is None:
            raise ValueError("a value is not a number")
    except IndexError:
        log.warning("Voice separation reported no runtime or memory figures; the stems are written.")
        return None
    except (ValueError, TypeError) as err:  # JSONDecodeError is a ValueError; a missing wall_seconds is a TypeError
        log.warning("Voice separation reported unreadable runtime or memory figures (%s); the stems are written.", err)
        return None
    return stats


def format_stats(stats: SeparationStats) -> str:
    """One line: the runtime with its phases, then the peak VRAM and RAM."""

    def seconds(value: float | None) -> str:
        return "n/a" if value is None else f"{value:.1f} s"

    def gib(value: float | None) -> str:
        return "n/a" if value is None else f"{value:.2f} GiB"

    vram = (
        "n/a (CPU)" if stats.peak_vram_reserved_gib is None
        else f"{gib(stats.peak_vram_reserved_gib)} reserved / {gib(stats.peak_vram_allocated_gib)} allocated"
    )
    return (
        f"{seconds(stats.wall_seconds)} (extract {seconds(stats.extract_seconds)}, model {seconds(stats.model_seconds)}, "
        f"mix {seconds(stats.mix_seconds)}), peak VRAM {vram}, peak RAM {gib(stats.peak_rss_gib)}"
    )


class SeparateVoice:
    """Write the voice and the background of the source-language audio track next to the subtitles.

    ASR and VAD keep using the original mix; this step only adds the two stems.
    """

    name = "separate_voice"

    def __init__(self, worker_args: Sequence[str] = ()) -> None:
        """`worker_args` are appended to the worker's command; only the bench sets them (the pipeline never does)."""
        self.worker_args = list(worker_args)

    def run(self, context: PipelineContext) -> PipelineContext:
        config = context.config
        extra = config.separation_extra or detect_extra()
        folder = ensure_models()
        ffmpeg = check_ffmpeg()
        config.output_dir.mkdir(parents=True, exist_ok=True)
        for stem in (config.voice_path, config.background_path):
            stem.unlink(missing_ok=True)  # a failed run must not leave an earlier run's audio behind
        command = [
            str(env_python()), "-m", WORKER_MODULE, str(config.input_video),
            "--language", config.source_lang, "--ffmpeg", ffmpeg, "--model-dir", str(folder),
            "--voice-out", str(config.voice_path), "--background-out", str(config.background_path),
            *(["--cpu"] if extra == "cpu" else []),
            *self.worker_args,
        ]
        try:
            result = subprocess.run(command, capture_output=True, text=True, errors="replace")
        except OSError as err:
            raise SeparationError(f"Could not start the voice separation ({err}).") from err
        if result.returncode != 0:
            tail = stderr_tail(result.stderr or result.stdout)
            raise SeparationError(f"Voice separation failed with exit code {result.returncode}:\n{tail}")
        for stem in (config.voice_path, config.background_path):
            if not stem.is_file():
                raise SeparationError(f"Voice separation finished without writing {stem}.")
        artifacts = {**context.artifacts, "voice": config.voice_path, "background": config.background_path}
        stats = read_stats(result.stdout)
        if stats is not None:
            log.info("Voice separation: %s", format_stats(stats))
        return replace(context, artifacts=artifacts, separation_stats=stats)
