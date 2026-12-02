"""Checks for external tools; errors name the fix and the docs page."""

from __future__ import annotations

import json
import shutil
import subprocess
import urllib.error
import urllib.request

DOCS_PAGE = "docs/install-rocm.md (AMD), docs/install-cuda.md (NVIDIA) and docs/usage.md (Troubleshooting)"


class ToolError(RuntimeError):
    """A required external tool is missing or unusable."""


class GpuMemoryError(ToolError):
    """The GPU ran out of memory during a step."""


def fail_message(problem: str, fix: str) -> str:
    return f"{problem}\nFix: {fix}\nSee {DOCS_PAGE}."


def _fail(problem: str, fix: str, error: type[ToolError] = ToolError) -> ToolError:
    return error(fail_message(problem, fix))


def check_ffmpeg() -> str:
    """Return the path of a working ffmpeg binary."""
    import imageio_ffmpeg

    try:
        exe = imageio_ffmpeg.get_ffmpeg_exe()
    except RuntimeError as err:
        raise _fail(
            f"No ffmpeg binary found ({err}).",
            "run `uv sync --extra <extra>` (extra for your GPU, see the install guide) "
            "to install the bundled one, or set IMAGEIO_FFMPEG_EXE to a system ffmpeg.",
        ) from err
    try:
        subprocess.run([exe, "-version"], check=True, capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as err:
        raise _fail(
            f"ffmpeg at {exe} does not run ({err}).",
            "set IMAGEIO_FFMPEG_EXE to a working ffmpeg binary.",
        ) from err
    return exe


def _base_url(host: str) -> str:
    host = host.rstrip("/")
    return host if "://" in host else f"http://{host}"


def _get_json(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=5) as response:
        return json.load(response)


def _normalize_model(name: str) -> str:
    return name if ":" in name else f"{name}:latest"


def ollama_version(host: str) -> str:
    """Return the version the Ollama server reports; raise when it is unreachable."""
    version = _get_json(f"{_base_url(host)}/api/version").get("version")
    if not version:
        raise ValueError("no version in the Ollama reply")
    return str(version)


def _ps_models(base: str) -> list[dict]:
    """The `models` of /api/ps; empty on any error, because a diagnostic must never fail the job."""
    try:
        return [entry for entry in _get_json(f"{base}/api/ps").get("models", []) if isinstance(entry, dict)]
    except Exception:  # noqa: BLE001
        return []


def ollama_loaded_size(base: str, model: str) -> tuple[int, int] | None:
    """(size, size_vram) in bytes of the loaded `model` from /api/ps; None when unknown or on any error."""
    wanted = _normalize_model(model)
    try:
        for entry in _ps_models(base):
            if _normalize_model(entry.get("name") or entry.get("model") or "") == wanted:
                return int(entry["size"]), int(entry["size_vram"])
    except (KeyError, TypeError, ValueError):
        return None
    return None


def ollama_vram_models(base: str) -> list[tuple[str, int]]:
    """(name, size_vram in bytes) of every loaded model that holds VRAM; empty on any error."""
    models = []
    for entry in _ps_models(base):
        try:
            name, size_vram = entry.get("name") or entry["model"], int(entry["size_vram"])
        except (KeyError, TypeError, ValueError):
            continue
        if size_vram > 0:
            models.append((str(name), size_vram))
    return models


def check_ollama(host: str, model: str) -> str:
    """Check that the Ollama server is reachable and has the model; return its version."""
    base = _base_url(host)
    try:
        version = ollama_version(host)
    except (urllib.error.URLError, OSError, ValueError) as err:
        if shutil.which("ollama") is None:
            raise _fail(
                "Ollama is not installed.",
                "install Ollama, then start it with `ollama serve`.",
            ) from err
        raise _fail(
            f"Ollama is installed but not reachable at {base} ({err}).",
            "start it with `ollama serve` or `systemctl start ollama`, "
            "or set OLLAMA_HOST to the right address.",
        ) from err

    try:
        tags = _get_json(f"{base}/api/tags")
    except (urllib.error.URLError, OSError, ValueError) as err:
        raise _fail(f"Could not list Ollama models at {base} ({err}).", "restart Ollama.") from err
    available = {_normalize_model(m.get("name", "")) for m in tags.get("models", [])}
    if _normalize_model(model) not in available:
        raise _fail(
            f"Ollama model '{model}' is not available at {base}.",
            f"run `ollama pull {model}`.",
        )
    return version
