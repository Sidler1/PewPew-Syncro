"""Quality metrics of the voice separation, judged against the ja.srt cues: voice left in the background stem and
music or effects lost from it. Stdlib, numpy and the Silero VAD helper of the ASR step only; CPU.

Signals are numpy arrays of shape (frames,) or (frames, channels) at one sample rate; the mix and the background
must have the same channel count and are compared over their common length. Every result is a plain float or None
(None: the metric is undefined, e.g. no cues), so it can go straight into JSON. Decibel values never reach -inf: they
are clamped to `DB_FLOOR`, which is what equal signals (no loss) and a silent numerator give.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from typing import Any

import numpy as np

from pewpew_syncro.benchmarks.metrics import parse_srt

Interval = tuple[float, float]
# Speech spans in seconds that a VAD finds in a signal: `vad(signal, sample_rate)`.
VadFunction = Callable[[Any, int], list[Interval]]

# Stand-in for -inf dB, so that results stay JSON-safe.
DB_FLOOR = -120.0
_VAD_RATE = 16_000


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


def complement_intervals(intervals: Sequence[Interval], duration: float) -> list[Interval]:
    """The parts of [0, duration] outside all `intervals` (which may be unsorted or overlap)."""
    outside: list[Interval] = []
    position = 0.0
    for start, end in merge_intervals(intervals, duration):
        if start > position:
            outside.append((position, start))
        position = end
    if duration > position:
        outside.append((position, duration))
    return outside


def cue_intervals(srt_text: str, duration: float) -> list[Interval]:
    """Cue time spans of an SRT text (parsed with the benchmark's parser), merged and clipped to the track length."""
    return merge_intervals(((cue.start, cue.end) for cue in parse_srt(srt_text)), duration)


def total_seconds(intervals: Iterable[Interval]) -> float:
    return sum(end - start for start, end in intervals)


def _overlap_seconds(first: Sequence[Interval], second: Sequence[Interval]) -> float:
    """Seconds covered by both lists, each sorted and without overlaps inside itself."""
    total, i, j = 0.0, 0, 0
    while i < len(first) and j < len(second):
        total += max(0.0, min(first[i][1], second[j][1]) - max(first[i][0], second[j][0]))
        if first[i][1] <= second[j][1]:
            i += 1
        else:
            j += 1
    return total


def _signal(values: Any) -> Any:
    signal = np.asarray(values, dtype=np.float64)
    if signal.ndim == 1:
        signal = signal[:, None]
    if signal.ndim != 2:
        raise ValueError("a signal must have shape (frames,) or (frames, channels)")
    return signal


def _aligned(first: Any, second: Any) -> tuple[Any, Any]:
    first, second = _signal(first), _signal(second)
    if first.shape[1] != second.shape[1]:
        raise ValueError(f"the signals have {first.shape[1]} and {second.shape[1]} channels")
    frames = min(len(first), len(second))
    return first[:frames], second[:frames]


def _inside(signal: Any, sample_rate: int, intervals: Sequence[Interval]) -> Any:
    """The samples of `signal` within `intervals`, joined; (0, channels) when there are none."""
    parts = [signal[round(start * sample_rate):round(end * sample_rate)] for start, end in intervals]
    return np.concatenate(parts) if parts else signal[:0]


def _db(numerator: float, denominator: float) -> float | None:
    """10 log10 of an energy ratio, clamped to `DB_FLOOR`; None when the denominator is zero."""
    if denominator <= 0.0:
        return None
    if numerator <= 0.0:
        return DB_FLOOR
    return max(DB_FLOOR, float(10.0 * np.log10(numerator / denominator)))


def silero_speech_spans(signal: Any, sample_rate: int) -> list[Interval]:
    """Speech spans of `signal` from the ASR step's Silero VAD with the default settings.

    The signal is mixed down to mono and resampled to 16 kHz (box filter, then linear interpolation) first.
    """
    from pewpew_syncro.config import Config
    from pewpew_syncro.steps import asr

    mono = _signal(signal).mean(axis=1)
    if sample_rate != _VAD_RATE:
        width = max(1, sample_rate // _VAD_RATE)
        smooth = np.convolve(mono, np.ones(width) / width, mode="same") if width > 1 else mono
        positions = np.arange(int(len(mono) * _VAD_RATE / sample_rate)) * (sample_rate / _VAD_RATE)
        mono = np.interp(positions, np.arange(len(mono)), smooth)
    return asr._speech_spans(mono.astype(np.float32), Config(input_video=Path()))


def voice_leakage(
    background: Any, sample_rate: int, cues: Sequence[Interval], vad: VadFunction = silero_speech_spans
) -> float | None:
    """Share of the cue time in which the VAD finds speech in the background stem: 0 = none left, 1 = all cue time.

    `cues` are cue intervals (see `cue_intervals`). None when the cues cover no time.
    """
    duration = len(_signal(background)) / sample_rate
    inside = merge_intervals(cues, duration)
    cue_time = total_seconds(inside)
    if cue_time <= 0.0:
        return None
    speech = merge_intervals(vad(background, sample_rate), duration)
    return min(1.0, _overlap_seconds(speech, inside) / cue_time)


def mix_speech_in_cues(
    mix: Any, sample_rate: int, cues: Sequence[Interval], vad: VadFunction | None = None
) -> float | None:
    """Share of the cue time in which the VAD finds speech in the original mix: the ceiling for `voice_leakage`.

    It is `voice_leakage` applied to the mix, so the judge, its settings and the resampling are exactly the same: a
    background stem whose leakage is near this value kept (nearly) all the speech the judge hears in the mix. It does
    not depend on the separation model. None when the cues cover no time. `vad` defaults to `silero_speech_spans`.
    """
    return voice_leakage(mix, sample_rate, cues, vad=silero_speech_spans if vad is None else vad)


def leakage_floor(
    background: Any, sample_rate: int, cues: Sequence[Interval], vad: VadFunction = silero_speech_spans
) -> float | None:
    """Share of the time outside the cues in which the VAD finds speech in the background stem: the judge's false alarms.

    The reference for `voice_leakage`: the same judge and settings on the complement of the cues within the clip,
    where the stem holds no dialogue (0 = no false alarm, 1 = speech everywhere). With no cues the whole clip is
    outside. None when the cues cover the whole clip, so no time is left outside.
    """
    duration = len(_signal(background)) / sample_rate
    outside = complement_intervals(cues, duration)
    outside_time = total_seconds(outside)
    if outside_time <= 0.0:
        return None
    speech = merge_intervals(vad(background, sample_rate), duration)
    return min(1.0, _overlap_seconds(speech, outside) / outside_time)


def voice_rms_in_cues_db(voice: Any, mix: Any, sample_rate: int, cues: Sequence[Interval]) -> float | None:
    """RMS of the voice stem relative to the RMS of the mix inside the cues, in dB (20 log10 of the amplitude ratio).

    0 dB: the voice stem is as loud as the mix (it holds everything); -6 dB: half the amplitude. A silent voice stem
    gives `DB_FLOOR` (a very low, finite value). None when the cues hold no samples or the mix is silent there.
    """
    return rms_ratio_db(voice, mix, sample_rate, cues)


def rms_ratio_db(background: Any, mix: Any, sample_rate: int, intervals: Sequence[Interval]) -> float | None:
    """RMS of the background relative to the RMS of the mix inside `intervals`, in dB.

    0 dB: the background is as loud as the mix; very negative: the voice was removed (the speech is gone from
    the background). None when the intervals hold no samples or the mix is silent there; `DB_FLOOR` for a silent
    background.
    """
    background, mix = _aligned(background, mix)
    inside = merge_intervals(intervals, len(mix) / sample_rate)
    wanted, reference = _inside(background, sample_rate, inside), _inside(mix, sample_rate, inside)
    if not wanted.size:
        return None
    return _db(float(np.mean(wanted**2)), float(np.mean(reference**2)))


def music_effects_loss_db(mix: Any, background: Any, sample_rate: int, intervals: Sequence[Interval]) -> float | None:
    """Energy of (mix - background) relative to the energy of the mix inside `intervals`, in dB.

    Meant for the time outside all cues, where the mix holds no speech and the background should equal it:
    `DB_FLOOR` means nothing was lost (equal signals), 0 dB means the whole mix was lost. None when the intervals
    hold no samples or the mix is silent there.
    """
    mix, background = _aligned(mix, background)
    inside = merge_intervals(intervals, len(mix) / sample_rate)
    wanted, reference = _inside(mix, sample_rate, inside), _inside(background, sample_rate, inside)
    if not wanted.size:
        return None
    return _db(float(np.sum((wanted - reference) ** 2)), float(np.sum(wanted**2)))


def max_seam_difference(
    first: Any, second: Any, sample_rate: int, seams_s: Iterable[float], window_s: float = 2.5
) -> list[float]:
    """Per seam, the largest absolute sample difference between two signals within `window_s` seconds either side.

    Meant for the background stem of a one-part run and of a parted run, with the seam times of
    `separation_seams.seam_positions`. Stereo: the largest over all channels. The signals are compared over their
    common length and each window is clipped to it; a seam whose window holds no samples gives 0.0 (nothing differs
    there). No seams give an empty list.
    """
    if window_s < 0:
        raise ValueError("the window must not be negative")
    first, second = _aligned(first, second)
    difference = np.abs(first - second)
    results: list[float] = []
    for seam in seams_s:
        start = max(0, round((seam - window_s) * sample_rate))
        end = min(len(difference), round((seam + window_s) * sample_rate) + 1)  # the sample at the window's end counts
        results.append(float(difference[start:end].max()) if end > start else 0.0)
    return results


def overall_seam_difference(differences: Sequence[float]) -> float | None:
    """The largest of the per-seam differences; None when there is no seam."""
    return max(differences) if differences else None


def metric_deltas(
    parted: dict[str, float | None], one_part: dict[str, float | None], keys: Iterable[str]
) -> dict[str, float | None]:
    """Per metric `key`, the value of the parted run minus the one-part run; None when either value is None."""
    return {
        key: None if parted[key] is None or one_part[key] is None else parted[key] - one_part[key] for key in keys
    }
