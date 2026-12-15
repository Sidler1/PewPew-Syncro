"""Quality metrics of the voice separation, judged against the ja.srt cues: voice left in the background stem and
music or effects lost from it. Stdlib, numpy and the Silero VAD helper of the ASR step only; CPU.

Signals are numpy arrays of shape (frames,) or (frames, channels) at one sample rate; the mix and the background
must have the same channel count and are compared over their common length. Every result is a plain float or None
(None: the metric is undefined, e.g. no cues), so it can go straight into JSON. Decibel values never reach -inf: they
are clamped to `DB_FLOOR`, which is what equal signals (no loss) and a silent numerator give.

The reference-based metrics (`si_sdr`, `speech_leak_db`) compare a stem with the true stem of the same clip. They work
on the mono downmix, over the common length, at one sample rate (the caller makes sure both have it) and are clamped
to [`DB_FLOOR`, `DB_CEIL`]; None when the reference is silent.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np

from pewpew_syncro import voice_check
from pewpew_syncro.benchmarks.metrics import parse_srt
from pewpew_syncro.voice_check import DB_FLOOR, Interval, merge_intervals
from pewpew_syncro.voice_check import db_ratio as _db

# Speech spans in seconds that a VAD finds in a signal: `vad(signal, sample_rate)`.
VadFunction = Callable[[Any, int], list[Interval]]

# Stand-in for +inf dB (a perfect estimate), for the same reason.
DB_CEIL = 120.0
_VAD_RATE = 16_000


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
    return voice_check.rms_ratio_db(
        voice_check.ArraySamples(background, sample_rate), voice_check.ArraySamples(mix, sample_rate), intervals
    )


def music_effects_loss_db(mix: Any, background: Any, sample_rate: int, intervals: Sequence[Interval]) -> float | None:
    """Energy of (mix - background) relative to the energy of the mix inside `intervals`, in dB.

    Meant for the time outside all cues, where the mix holds no speech and the background should equal it:
    `DB_FLOOR` means nothing was lost (equal signals), 0 dB means the whole mix was lost. None when the intervals
    hold no samples or the mix is silent there.
    """
    mix, background = _aligned(mix, background)
    return _loss_db(mix, background, sample_rate, merge_intervals(intervals, len(mix) / sample_rate))


def _loss_db(mix: Any, background: Any, sample_rate: int, inside: Sequence[Interval]) -> float | None:
    """The loss of `music_effects_loss_db` for aligned signals and merged intervals."""
    wanted, reference = _inside(mix, sample_rate, inside), _inside(background, sample_rate, inside)
    if not wanted.size:
        return None
    return _db(float(np.sum((wanted - reference) ** 2)), float(np.sum(wanted**2)))


# Shortest time (seconds) a side of the loss split needs for a dB value: a few chunks at a span edge are no measurement.
MIN_SPLIT_SECONDS = 1.0


class LossSplit(NamedTuple):
    """The loss outside the cues, split by the judge's speech on the mix; dB is None under `MIN_SPLIT_SECONDS`."""

    speech_free_loss_db: float | None
    speech_loss_db: float | None
    speech_free_seconds: float
    speech_seconds: float


def _intersection(first: Sequence[Interval], second: Sequence[Interval]) -> list[Interval]:
    """The parts covered by both lists, each sorted and without overlaps inside itself."""
    result: list[Interval] = []
    i, j = 0, 0
    while i < len(first) and j < len(second):
        start, end = max(first[i][0], second[j][0]), min(first[i][1], second[j][1])
        if end > start:
            result.append((start, end))
        if first[i][1] <= second[j][1]:
            i += 1
        else:
            j += 1
    return result


def music_effects_loss_split(
    mix: Any, background: Any, sample_rate: int, cues: Sequence[Interval], mix_speech_spans: Sequence[Interval]
) -> LossSplit:
    """`music_effects_loss_db` of the time outside the cues, split into speech-free and speech time of the mix.

    `mix_speech_spans` are the judge's speech spans on the mix in seconds (computed by the caller, never here); they
    may overlap and reach past the clip. Speech time is the out-of-cue time inside them, speech-free time the rest, so
    both lengths add up to the out-of-cue time. A side shorter than `MIN_SPLIT_SECONDS` has no dB value (None) but
    keeps its real seconds.
    """
    mix, background = _aligned(mix, background)
    duration = len(mix) / sample_rate
    outside = complement_intervals(cues, duration)
    speech_spans = merge_intervals(mix_speech_spans, duration)
    sides = (_intersection(outside, complement_intervals(speech_spans, duration)), _intersection(outside, speech_spans))
    seconds = [total_seconds(side) for side in sides]
    free_db, speech_db = (
        _loss_db(mix, background, sample_rate, side) if time >= MIN_SPLIT_SECONDS else None
        for side, time in zip(sides, seconds, strict=True)
    )
    return LossSplit(free_db, speech_db, seconds[0], seconds[1])


def _centred_mono(first: Any, second: Any) -> tuple[Any, Any]:
    """Both signals as zero-mean mono vectors over their common length."""
    first, second = _signal(first).mean(axis=1), _signal(second).mean(axis=1)
    frames = min(len(first), len(second))
    first, second = first[:frames], second[:frames]
    return first - first.mean() if frames else first, second - second.mean() if frames else second


def si_sdr(estimate: Any, reference: Any) -> float | None:
    """Scale-invariant SDR in dB: 10 log10(|t|^2 / |estimate - t|^2) with t = (<estimate, reference> / <reference, reference>) * reference.

    Both signals are zero-mean first. 0 dB and below: the estimate is mostly not the reference; a scaled copy of the
    reference gives `DB_CEIL`, an estimate orthogonal to it `DB_FLOOR`. None when the reference is silent.
    """
    estimate, reference = _centred_mono(estimate, reference)
    energy = float(np.dot(reference, reference))
    if energy <= 0.0:
        return None
    target = (float(np.dot(estimate, reference)) / energy) * reference
    return _clamped_db(float(np.dot(target, target)), float(np.sum((estimate - target) ** 2)))


def speech_leak_db(background: Any, speech: Any) -> float | None:
    """Speech left in a background estimate in dB: 10 log10(|p|^2 / |speech|^2), p = the projection of the background onto the true speech.

    Both signals are zero-mean first. About 0 dB: the background still holds the whole speech; very low (down to
    `DB_FLOOR`): none of it. None when the speech is silent.
    """
    background, speech = _centred_mono(background, speech)
    energy = float(np.dot(speech, speech))
    if energy <= 0.0:
        return None
    projection = (float(np.dot(background, speech)) / energy) * speech
    return _clamped_db(float(np.dot(projection, projection)), energy)


def _clamped_db(numerator: float, denominator: float) -> float:
    """10 log10 of an energy ratio within [`DB_FLOOR`, `DB_CEIL`]: a silent numerator gives the floor, a silent denominator the ceiling."""
    if numerator <= 0.0:
        return DB_FLOOR
    if denominator <= 0.0:
        return DB_CEIL
    return float(min(DB_CEIL, max(DB_FLOOR, 10.0 * np.log10(numerator / denominator))))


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
