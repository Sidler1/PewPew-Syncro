"""Loudness of the voice stem inside the subtitle cues, shared by the pipeline and the separation bench.

The RMS of the voice stem relative to the RMS of the original track inside the cues, in dB. A voice stem that holds
the speech is close to 0 dB; a failed separation leaves it near silent. Signals are read in blocks, so a file is never
loaded whole; CPU only, no model.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import numpy as np

Interval = tuple[float, float]

# Stand-in for -inf dB, so that results stay JSON-safe.
DB_FLOOR = -120.0
# Frames per block read from a file: 2 channels of float64 take about 16 MiB.
BLOCK_FRAMES = 1 << 20
# A voice stem below this is flagged. Failed separations measured -103.1 dB and -48.0 dB, working ones -1.7 dB and
# -0.9 dB (docs/benchmarks/separation-parts-eval.md, section 6).
MIN_VOICE_RMS_DB = -20.0
VOICE_WARNING = "voice separation removed little or no speech on this file"
# The stems and the original track of one file may differ by this much in length (seconds) before the check gives up.
MAX_LENGTH_DIFFERENCE_S = 1.0


def merge_intervals(intervals: Iterable[Interval], duration: float) -> list[Interval]:
    """Sorted, overlapping or touching intervals joined, clipped to [0, duration]; empty ones dropped."""
    clipped = sorted(
        (max(0.0, start), min(duration, end)) for start, end in intervals if min(duration, end) > max(0.0, start)
    )
    merged: list[Interval] = []
    for start, end in clipped:
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def db_ratio(numerator: float, denominator: float) -> float | None:
    """10 log10 of an energy ratio, clamped to `DB_FLOOR`; None when the denominator is zero."""
    if denominator <= 0.0:
        return None
    if numerator <= 0.0:
        return DB_FLOOR
    return max(DB_FLOOR, float(10.0 * np.log10(numerator / denominator)))


class ArraySamples:
    """A signal in memory, shape (frames,) or (frames, channels), read in blocks like a file."""

    def __init__(self, values: Any, rate: int) -> None:
        signal = np.asarray(values, dtype=np.float64)
        if signal.ndim == 1:
            signal = signal[:, None]
        if signal.ndim != 2:
            raise ValueError("a signal must have shape (frames,) or (frames, channels)")
        self._signal = signal
        self.rate = rate
        self.frames, self.channels = signal.shape

    def read(self, start: int, stop: int) -> Any:
        return self._signal[start:stop]


class FileSamples:
    """An open audio file read in blocks."""

    def __init__(self, handle: Any) -> None:
        self._handle = handle
        self.rate, self.frames, self.channels = handle.samplerate, handle.frames, handle.channels

    def read(self, start: int, stop: int) -> Any:
        self._handle.seek(start)
        return self._handle.read(stop - start, dtype="float64", always_2d=True)


@contextmanager
def open_samples(path: Path) -> Iterator[FileSamples]:
    import soundfile

    with soundfile.SoundFile(path) as handle:
        yield FileSamples(handle)


def _energy(samples: Any, intervals: Sequence[Interval], mono: bool, block_frames: int) -> tuple[float, int]:
    """Sum of squares and number of values of `samples` inside `intervals` (seconds), read `block_frames` at a time."""
    total, count = 0.0, 0
    for start, end in intervals:
        first, last = round(start * samples.rate), min(round(end * samples.rate), samples.frames)
        for begin in range(first, last, block_frames):
            block = samples.read(begin, min(begin + block_frames, last))
            if mono:
                block = block.mean(axis=1, keepdims=True)
            total += float(np.sum(block**2))
            count += block.size
    return total, count


def rms_ratio_db(
    voice: Any, mix: Any, intervals: Sequence[Interval], downmix: bool = False, block_frames: int = BLOCK_FRAMES
) -> float | None:
    """RMS of `voice` relative to the RMS of `mix` inside `intervals` (seconds), in dB (20 log10 of the amplitude ratio).

    `voice` and `mix` are `ArraySamples` or `FileSamples`; they are compared over their common duration and may have
    different sample rates. Their channel counts must match unless `downmix` is set, which compares the mono downmixes.
    0 dB: the voice is as loud as the mix; a silent voice gives `DB_FLOOR`. None when the intervals hold no samples or
    the mix is silent there.
    """
    if voice.channels != mix.channels and not downmix:
        raise ValueError(f"the signals have {voice.channels} and {mix.channels} channels")
    inside = merge_intervals(intervals, min(voice.frames / voice.rate, mix.frames / mix.rate))
    mono = downmix and (voice.channels != 1 or mix.channels != 1)
    wanted, wanted_count = _energy(voice, inside, mono, block_frames)
    reference, reference_count = _energy(mix, inside, mono, block_frames)
    if not wanted_count or not reference_count:
        return None
    return db_ratio(wanted / wanted_count, reference / reference_count)


def voice_rms_of_files(
    voice_path: Path, mix_path: Path, cues: Sequence[Interval], block_frames: int = BLOCK_FRAMES
) -> float | None:
    """`rms_ratio_db` of two audio files (any rate or channel count) inside `cues`, as mono downmixes.

    Raises ValueError when the two files differ in length by more than `MAX_LENGTH_DIFFERENCE_S`.
    """
    with open_samples(voice_path) as voice, open_samples(mix_path) as mix:
        difference = abs(voice.frames / voice.rate - mix.frames / mix.rate)
        if difference > MAX_LENGTH_DIFFERENCE_S:
            raise ValueError(f"the voice stem and the original track differ in length by {difference:.1f} s")
        return rms_ratio_db(voice, mix, cues, downmix=True, block_frames=block_frames)


def is_near_silent(value: float | None) -> bool:
    """True when the voice RMS is below `MIN_VOICE_RMS_DB`; a value exactly at it, or None, is not."""
    return value is not None and value < MIN_VOICE_RMS_DB
