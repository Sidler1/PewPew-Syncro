"""Hardware, software and environment facts for the bench report; a probe that fails yields "unknown"."""

from __future__ import annotations

import os
import platform
import re
import subprocess
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from pewpew_syncro import tools
from pewpew_syncro.config import DEFAULT_OLLAMA_HOST

UNKNOWN = "unknown"
ENV_VARS = (
    "HSA_OVERRIDE_GFX_VERSION",
    "HIP_VISIBLE_DEVICES",
    "ROCR_VISIBLE_DEVICES",
    "CUDA_VISIBLE_DEVICES",
    "PYTORCH_ALLOC_CONF",
    "PYTORCH_HIP_ALLOC_CONF",
    "PYTORCH_CUDA_ALLOC_CONF",
)
ROCM_VERSION_FILE = Path("/opt/rocm/.info/version")
_GIB = 1024**3
_MAX_MODIFIED = 10


def _run(cmd: list[str], cwd: Path | None = None) -> str:
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=5, check=True, cwd=cwd)
    return result.stdout.strip()


def _torch():
    import torch

    return torch


def _modified_paths(porcelain: str) -> str:
    """The paths in `git status --porcelain` output, capped; a rename counts as its new path."""
    # Split on whitespace, not on columns: `_run` strips the leading blank of the first status code.
    paths = [line.split(maxsplit=1)[1].split(" -> ")[-1] for line in porcelain.splitlines()]
    if len(paths) > _MAX_MODIFIED:
        paths[_MAX_MODIFIED:] = [f"+{len(paths) - _MAX_MODIFIED} more"]
    return ", ".join(paths)


def _git_state() -> tuple[str, str]:
    """Return (short commit, modified tracked files); the latter is empty for a clean tree."""
    here = Path(__file__).resolve().parent
    sha = _run(["git", "rev-parse", "--short", "HEAD"], here)
    modified = _modified_paths(_run(["git", "status", "--porcelain", "--untracked-files=no"], here))
    return (f"{sha}-dirty" if modified else sha), modified


def _gpu() -> tuple[str, str]:
    """Return (name, total VRAM) from torch, else from nvidia-smi."""
    try:
        torch = _torch()
        if torch.cuda.is_available():
            props = torch.cuda.get_device_properties(0)
            return props.name, f"{props.total_memory / _GIB:.1f} GiB"
    except Exception:
        pass
    name, mib = _run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"]).splitlines()[0].split(", ")
    return name, f"{int(mib) / 1024:.1f} GiB"


def _torch_version(attr: str | None) -> str:
    torch = _torch()
    value = torch.__version__ if attr is None else getattr(torch.version, attr)
    return str(value) if value else "none"


def _rocm_version() -> str:
    """The system ROCm install (/opt/rocm); not the HIP version torch was built with (`torch_hip`)."""
    try:
        return ROCM_VERSION_FILE.read_text().strip() or UNKNOWN
    except OSError:
        return UNKNOWN


def _env() -> str:
    names = [n for n in ENV_VARS if n in os.environ] + sorted(n for n in os.environ if n.startswith("OLLAMA_"))
    return ", ".join(f"{n}={os.environ[n]}" for n in names) or "none"


def _cpuinfo() -> str:
    return Path("/proc/cpuinfo").read_text()


def _cpu_model() -> str:
    match = re.search(r"^model name\s*:\s*(.+)$", _cpuinfo(), re.M)
    return match.group(1).strip() if match else platform.processor() or UNKNOWN


def _cpu_cores() -> str:
    logical = os.cpu_count()
    try:
        cores = set(re.findall(r"^physical id\s*:\s*(\d+)\n.*?^core id\s*:\s*(\d+)", _cpuinfo(), re.M | re.S))
    except OSError:
        cores = set()
    if cores:
        return f"{len(cores)} physical / {logical} logical"
    return f"{logical} logical"


def _ram_total() -> str:
    try:
        match = re.search(r"^MemTotal:\s+(\d+) kB", Path("/proc/meminfo").read_text(), re.M)
        total = int(match.group(1)) * 1024
    except (OSError, AttributeError):
        total = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    return f"{total / _GIB:.1f} GiB"


def _probe(fn: Callable[[], str]) -> str:
    try:
        return fn() or UNKNOWN
    except Exception:
        return UNKNOWN


def collect_system_info(ollama_host: str | None = None, ollama: bool = True) -> dict[str, str]:
    """Collect the facts a bench report needs; never raises, undetectable values are "unknown".

    The key "modified" is present only for a dirty commit.
    With `ollama` False the server is not asked for its version.
    """
    host = ollama_host or os.environ.get("OLLAMA_HOST") or DEFAULT_OLLAMA_HOST
    try:
        gpu = _gpu()
    except Exception:
        gpu = (UNKNOWN, UNKNOWN)
    try:
        commit, modified = _git_state()
    except Exception:
        commit, modified = UNKNOWN, ""
    return {
        "commit": commit,
        **({"modified": modified} if modified else {}),
        "date": _probe(lambda: datetime.now().astimezone().isoformat(timespec="seconds")),
        "gpu": gpu[0],
        "vram_total": gpu[1],
        "torch": _probe(lambda: _torch_version(None)),
        "torch_hip": _probe(lambda: _torch_version("hip")),
        "torch_cuda": _probe(lambda: _torch_version("cuda")),
        "rocm": _probe(_rocm_version),
        "env": _probe(_env),
        "cpu_model": _probe(_cpu_model),
        "cpu_cores": _probe(_cpu_cores),
        "ram_total": _probe(_ram_total),
        "os": _probe(lambda: f"{platform.system()} {platform.release()}"),
        "ollama": _probe(lambda: tools.ollama_version(host)) if ollama else UNKNOWN,
    }
