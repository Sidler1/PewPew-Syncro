from pathlib import Path

import numpy as np
import pytest

from pewpew_syncro import fingerprint
from pewpew_syncro.config import Config
from pewpew_syncro.library import Library
from pewpew_syncro.skip import SkipRange
from pewpew_syncro.steps import sections
from pewpew_syncro.steps.base import PipelineContext

RATE = fingerprint.SAMPLE_RATE
REGION = fingerprint.REGION_SECONDS
DURATION = 1440.0


def music(seed: int, seconds: float) -> np.ndarray:
    """Random chords of three notes with overtones, a new chord every 0.25 s, plus a little noise."""
    rng = np.random.default_rng(seed)
    block = RATE // 4
    t = np.arange(block) / RATE
    blocks = []
    for _ in range(int(np.ceil(seconds * 4))):
        notes = rng.uniform(200, 1500, size=3)
        blocks.append(sum(np.sin(2 * np.pi * f * k * t) / k for f in notes for k in (1, 2, 3)) * 0.05)
    return (np.concatenate(blocks)[: int(seconds * RATE)] + rng.normal(0, 0.005, int(seconds * RATE))).astype(np.float32)


def region(seed: int, shared: np.ndarray | None = None, at: float = 0.0) -> np.ndarray:
    """A region of unique music with `shared` placed `at` seconds into it."""
    if shared is None:
        return music(seed, REGION)
    after = REGION - at - len(shared) / RATE
    return np.concatenate([music(seed, at), shared, music(seed + 1, after)])


@pytest.fixture(scope="module")
def opening():
    return music(100, 90)


@pytest.fixture(scope="module")
def ending():
    return music(200, 70)


@pytest.fixture
def series(tmp_path):
    library = Library(tmp_path / "library.db")
    return library, library.create_series("Show")


def test_shared_segment_is_found_at_its_offset(series, opening, ending):
    library, series_id = series
    first = fingerprint.detect(region(1, opening, 20.0), region(2, ending, 100.0), DURATION, library, series_id, "e01.mkv")
    assert first == []  # nothing to compare with yet
    found = fingerprint.detect(region(3, opening, 47.3), region(4, ending, 150.6), DURATION, library, series_id, "e02.mkv")
    assert [(r.kind, r.source) for r in found] == [("opening", "auto"), ("ending", "auto")]
    (op_start, op_end), (ed_start, ed_end) = [(r.start, r.end) for r in found]
    assert op_start == pytest.approx(47.3, abs=0.5) and op_end == pytest.approx(137.3, abs=0.5)
    tail = DURATION - REGION
    assert ed_start == pytest.approx(tail + 150.6, abs=0.5) and ed_end == pytest.approx(tail + 220.6, abs=0.5)


def test_unrelated_audio_gives_nothing(series):
    library, series_id = series
    fingerprint.detect(region(1), region(2), DURATION, library, series_id, "e01.mkv")
    assert fingerprint.detect(region(3), region(4), DURATION, library, series_id, "e02.mkv") == []


def test_silence_is_not_a_match(series):
    library, series_id = series
    silence = np.zeros(REGION * RATE, dtype=np.float32)
    fingerprint.detect(silence, silence, DURATION, library, series_id, "e01.mkv")
    assert fingerprint.detect(silence, silence, DURATION, library, series_id, "e02.mkv") == []


def test_fingerprints_are_stored_per_series(series, opening):
    library, series_id = series
    other_series = library.create_series("Other")
    head, tail = region(1, opening, 20.0), region(2)
    fingerprint.detect(head, tail, DURATION, library, series_id, "e01.mkv")
    fingerprint.detect(head, tail, DURATION, library, series_id, "e01.mkv")  # a rerun replaces, never matches itself
    assert len(library.fingerprints(series_id, "head", "other.mkv", 10)) == 1
    assert len(library.fingerprints(series_id, "tail", "other.mkv", 10)) == 1
    assert library.fingerprints(series_id, "head", "e01.mkv", 10) == []
    assert library.fingerprints(other_series, "head", "other.mkv", 10) == []
    # The same music in another series finds nothing there.
    assert fingerprint.detect(region(3, opening, 47.3), tail, DURATION, library, other_series, "e02.mkv") == []


def test_detector_needs_a_series_and_audio(tmp_path):
    config = Config(input_video=tmp_path / "e01.mkv")
    assert sections.detect_recurring(PipelineContext(config, audio_path=tmp_path / "e01.wav")) == []
    with_series = Config(input_video=tmp_path / "e01.mkv", series_id=1, library_path=tmp_path / "library.db")
    assert sections.detect_recurring(PipelineContext(with_series)) == []


def test_detector_gives_no_ranges_when_the_audio_is_unreadable(series, tmp_path):
    library, series_id = series
    config = Config(input_video=tmp_path / "e01.mkv", series_id=series_id, library_path=library.path)
    assert sections.detect_recurring(PipelineContext(config, audio_path=Path(tmp_path / "missing.wav"))) == []
