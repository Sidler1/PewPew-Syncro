"""Find the opening and ending of an episode as music that recurs in other episodes of the series.

The first and last minutes of the audio get a compact fingerprint (one 32-bit code per frame, from the
signs of band-energy changes). The fingerprints are kept per series in the library; a stretch that
matches one of another episode's, long enough for an opening or ending, is a recurring one.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from pewpew_syncro.library import Library
from pewpew_syncro.skip import SkipRange
from pewpew_syncro.steps.ffmpeg import SAMPLE_RATE

REGION_SECONDS = 240
# The opening is searched in the head, the ending in the tail of the episode.
REGIONS = {"head": "opening", "tail": "ending"}
MIN_SECONDS = 55
MAX_SECONDS = 120
# Other episodes compared per region, the most recently fingerprinted ones.
MAX_EPISODES = 4

FRAME = 8192
HOP = 1024
BANDS = 33
_BAND_EDGES = (np.geomspace(200, 6000, BANDS + 1) * FRAME / SAMPLE_RATE).astype(int)
_CHUNK = 512
# Frames quieter than this (RMS of audio in -1..1) carry no code; silence must not match silence.
_MIN_RMS = 1e-3
_VALID = np.uint64(1) << np.uint64(32)
_CODE_MASK = _VALID - np.uint64(1)

# Frames match with at most this many differing code bits (unrelated frames differ in about 16 of 32).
MAX_BIT_DIFF = 10
# A stretch may have gaps of this many frames, but at least this share of its frames must match.
MAX_GAP = 8
MIN_DENSITY = 0.6


@dataclass(frozen=True)
class Match:
    start: float
    end: float
    frames: int


def fingerprint(samples: np.ndarray) -> np.ndarray:
    """One uint64 per frame: the code in the low 32 bits, bit 32 set when the frame is not silent."""
    samples = np.asarray(samples, dtype=np.float32)
    count = (len(samples) - FRAME) // HOP + 1
    if count < 3:
        return np.zeros(0, dtype=np.uint64)
    windows = np.lib.stride_tricks.sliding_window_view(samples, FRAME)
    taper = np.hanning(FRAME).astype(np.float32)
    energy = np.empty((count, BANDS))
    rms = np.empty(count)
    for first in range(0, count, _CHUNK):
        frames = windows[first * HOP : (min(first + _CHUNK, count) - 1) * HOP + 1 : HOP]
        rms[first : first + len(frames)] = np.sqrt(np.mean(frames**2, axis=1))
        power = np.abs(np.fft.rfft(frames * taper, axis=1)[:, : _BAND_EDGES[-1]]) ** 2
        energy[first : first + len(frames)] = np.add.reduceat(power, _BAND_EDGES[:-1], axis=1)
    slope = np.log(energy + 1e-10)
    slope = slope[:, :-1] - slope[:, 1:]
    bits = (slope[1:] - slope[:-1]) > 0
    codes = (bits.astype(np.uint64) << np.arange(BANDS - 1, dtype=np.uint64)).sum(axis=1, dtype=np.uint64)
    loud = (rms[1:] > _MIN_RMS) & (rms[:-1] > _MIN_RMS)
    return codes | (loud.astype(np.uint64) << np.uint64(32))


def find_common(current: np.ndarray, other: np.ndarray) -> Match | None:
    """The longest stretch of `current` that also occurs in `other`, in seconds of `current`.

    None when there is none of a length between MIN_SECONDS and MAX_SECONDS.
    """
    min_frames = int(MIN_SECONDS * SAMPLE_RATE / HOP)
    best: tuple[int, int, int] | None = None  # matched frames, first frame, last frame
    for shift in range(-len(other) + min_frames, len(current) - min_frames + 1):
        first = max(shift, 0)
        length = min(len(current) - first, len(other) - first + shift)
        a, b = current[first : first + length], other[first - shift : first - shift + length]
        hits = (np.bitwise_count((a ^ b) & _CODE_MASK) <= MAX_BIT_DIFF) & ((a & b & _VALID) != 0)
        if hits.sum() < min_frames * MIN_DENSITY:
            continue
        found = _longest_stretch(np.flatnonzero(hits))
        if found is not None and (best is None or found[0] > best[0]):
            best = (found[0], first + found[1], first + found[2])
    if best is None:
        return None
    frames, first, last = best
    # A code spans a frame and the next; its time is the middle of the frame, not its start.
    start, end = (first * HOP + FRAME / 2) / SAMPLE_RATE, ((last + 1) * HOP + FRAME / 2) / SAMPLE_RATE
    if not MIN_SECONDS <= end - start <= MAX_SECONDS:
        return None
    return Match(start, end, frames)


def _longest_stretch(hits: np.ndarray) -> tuple[int, int, int] | None:
    """Matched frames, first and last frame of the longest dense stretch of the hit indices."""
    cuts = np.flatnonzero(np.diff(hits) > MAX_GAP + 1) + 1
    firsts = hits[np.concatenate(([0], cuts))]
    lasts = hits[np.concatenate((cuts - 1, [len(hits) - 1]))]
    counts = np.diff(np.concatenate(([0], cuts, [len(hits)])))
    spans = lasts - firsts + 1
    dense = counts >= MIN_DENSITY * spans
    if not dense.any():
        return None
    pick = np.argmax(np.where(dense, spans, 0))
    return int(counts[pick]), int(firsts[pick]), int(lasts[pick])


def read_regions(audio: Path) -> tuple[np.ndarray, np.ndarray, float] | None:
    """The head and tail samples of a WAV and its duration; None when it is too short for both."""
    import soundfile

    info = soundfile.info(str(audio))
    region = REGION_SECONDS * info.samplerate
    if info.frames < 2 * region:
        return None
    head, _ = soundfile.read(str(audio), frames=region, dtype="float32", always_2d=True)
    tail, _ = soundfile.read(str(audio), start=info.frames - region, dtype="float32", always_2d=True)
    return head.mean(axis=1), tail.mean(axis=1), info.frames / info.samplerate


def detect(
    head: np.ndarray, tail: np.ndarray, duration: float, library: Library, series_id: int, episode: str
) -> list[SkipRange]:
    """Store the fingerprints of the episode and return the ranges found against the series' others.

    The first episode of a series finds nothing; later ones are compared with up to MAX_EPISODES others.
    """
    found = []
    for region, samples, offset in (("head", head, 0.0), ("tail", tail, duration - REGION_SECONDS)):
        prints = fingerprint(samples)
        library.save_fingerprint(series_id, episode, region, prints.astype("<u8").tobytes())
        others = library.fingerprints(series_id, region, episode, MAX_EPISODES)
        matches = [find_common(prints, np.frombuffer(blob, dtype="<u8")) for blob in others]
        matches = [match for match in matches if match is not None]
        if matches:
            best = max(matches, key=lambda match: match.frames)
            found.append(SkipRange(offset + best.start, min(offset + best.end, duration), REGIONS[region], "auto"))
    return found


def detect_file(audio: Path, library: Library, series_id: int, episode: str) -> list[SkipRange]:
    """`detect` for the extracted audio of an episode; nothing for audio shorter than two regions."""
    regions = read_regions(audio)
    return [] if regions is None else detect(*regions, library, series_id, episode)
