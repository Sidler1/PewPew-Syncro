"""Peak memory readings of the voice separation worker (SeparationStats)."""

from __future__ import annotations

import resource
from typing import Any

GIB = 1024**3


def peak_rss_gib() -> float:
    """Peak resident memory of this process in GiB."""
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024 / GIB  # KiB on Linux


def current_rss_gib() -> float | None:
    """Resident memory of this process now in GiB (from /proc/self/statm); None when /proc is not readable."""
    try:
        with open("/proc/self/statm", encoding="ascii") as statm:
            pages = int(statm.read().split()[1])
    except (OSError, ValueError, IndexError):
        return None
    return pages * resource.getpagesize() / GIB


def cuda_peaks_gib(torch: Any) -> tuple[float | None, float | None]:
    """Peak (reserved, allocated) GPU memory of torch in GiB; (None, None) without torch or a usable CUDA/ROCm GPU."""
    cuda = getattr(torch, "cuda", None)
    if cuda is None or not cuda.is_available():
        return None, None
    return cuda.max_memory_reserved() / GIB, cuda.max_memory_allocated() / GIB
