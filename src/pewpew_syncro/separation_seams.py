"""Where the separation worker joins its parts; pure arithmetic, no imports beyond the standard library.

The worker (separation_worker.py) runs in the separation environment and the bench in the app's; both import this
module, so it must stay free of numpy, torch and every model import.
"""

from __future__ import annotations


def check_part_sizes(part_seconds: float, overlap_seconds: float) -> None:
    """Raise ValueError unless 0 < 2 * overlap < part: a crossfaded part must be longer than twice the overlap."""
    if not 0 < 2 * overlap_seconds < part_seconds:
        raise ValueError(
            f"a part must be longer than twice the overlap, and the overlap longer than 0 "
            f"(got a part of {part_seconds:g} s and an overlap of {overlap_seconds:g} s)"
        )


def seam_positions(duration_s: float, part_seconds: float, overlap_seconds: float) -> list[float]:
    """The times in seconds at which the worker joins two parts of a track of `duration_s`, in order.

    The worker separates parts of `part_seconds` that start every `part_seconds - overlap_seconds` and crossfades each
    overlap linearly; a seam is the middle of such a crossfade, where the weights of both parts are equal. A track
    that is not longer than one part is one part and has no seam.
    """
    check_part_sizes(part_seconds, overlap_seconds)
    hop = part_seconds - overlap_seconds
    seams: list[float] = []
    number = 1  # the part that starts at number * hop exists while the one before it ends before the track does
    while (number - 1) * hop + part_seconds < duration_s:
        seams.append(number * hop + overlap_seconds / 2)
        number += 1
    return seams
