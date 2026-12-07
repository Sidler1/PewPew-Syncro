"""The seam disagreement of the separation worker: how much two parts differ in an overlap before it is crossfaded."""

import json
import logging

import numpy as np
import pytest
import soundfile as sf

from pewpew_syncro import separation, separation_worker
from pewpew_syncro.benchmarks import bench
from pewpew_syncro.separation_seams import seam_positions
from pewpew_syncro.separation_worker import DISAGREEMENT_FLOOR_DB, CrossfadeWriter

RATE = 8000
OVERLAP = 100


def reference_db(tail, head):
    """The spec in float64 from first principles: the crossfade the worker writes, and 10 * log10(E(tail - head) / E(mix))."""
    tail, head = np.asarray(tail, dtype=np.float64), np.asarray(head, dtype=np.float64)
    weight = ((np.arange(len(tail)) + 1) / (len(tail) + 1))[:, None]
    mixed = tail * (1 - weight) + head * weight
    return 10 * np.log10(np.sum((tail - head) ** 2) / np.sum(mixed**2)), np.max(np.abs(tail - head))


def write_parts(path, parts):
    writer = CrossfadeWriter(path, RATE, 2, OVERLAP)
    for number, part in enumerate(parts):
        writer.add(part, last=number == len(parts) - 1)
    writer.close()
    return writer


def two_parts(rng, head_of):
    """Two parts of 400 frames whose overlap is the end of the first and `head_of(tail)` at the start of the second."""
    first = rng.uniform(-0.5, 0.5, (400, 2)).astype(np.float32)
    second = rng.uniform(-0.5, 0.5, (400, 2)).astype(np.float32)
    second[:OVERLAP] = head_of(first[-OVERLAP:])
    return first, second


def test_equal_parts_give_the_floor_and_no_difference(tmp_path):
    first, second = two_parts(np.random.default_rng(1), lambda tail: tail)

    (seam,) = write_parts(tmp_path / "a.wav", [first, second]).seams

    assert DISAGREEMENT_FLOOR_DB == -120.0
    assert seam["disagreement_db"] == DISAGREEMENT_FLOOR_DB
    assert seam["max_abs_diff"] == 0.0


def test_silent_parts_give_the_floor_too(tmp_path):
    first, second = two_parts(np.random.default_rng(1), lambda tail: tail * 0)
    first[-OVERLAP:] = 0

    (seam,) = write_parts(tmp_path / "a.wav", [first, second]).seams

    assert seam["disagreement_db"] == DISAGREEMENT_FLOOR_DB


@pytest.mark.parametrize("scale", [0.5, 2.0, 0.0, -1.0])
def test_a_head_that_is_the_tail_scaled_gives_the_expected_decibels(tmp_path, scale):
    first, second = two_parts(np.random.default_rng(2), lambda tail: tail * np.float32(scale))
    tail = first[-OVERLAP:]

    (seam,) = write_parts(tmp_path / "a.wav", [first, second]).seams

    expected_db, expected_max = reference_db(tail, second[:OVERLAP])
    assert seam["disagreement_db"] == pytest.approx(expected_db, abs=1e-6)
    assert seam["max_abs_diff"] == pytest.approx(abs(1 - scale) * np.max(np.abs(tail)), rel=1e-6)
    assert seam["max_abs_diff"] == pytest.approx(expected_max, rel=1e-6)


def test_a_shifted_part_gives_the_value_computed_in_the_test(tmp_path):
    first, second = two_parts(np.random.default_rng(3), lambda tail: np.roll(tail, 1, axis=0))

    (seam,) = write_parts(tmp_path / "a.wav", [first, second]).seams

    expected_db, expected_max = reference_db(first[-OVERLAP:], second[:OVERLAP])
    assert seam["disagreement_db"] == pytest.approx(expected_db, abs=1e-6)
    assert seam["max_abs_diff"] == pytest.approx(expected_max, rel=1e-6)
    assert -120 < seam["disagreement_db"] < 10  # a real difference, a few dB below the signal


def test_the_disagreement_is_never_below_the_floor(tmp_path):
    first, second = two_parts(np.random.default_rng(4), lambda tail: tail + np.float32(1e-12))  # a difference far below 120 dB

    (seam,) = write_parts(tmp_path / "a.wav", [first, second]).seams

    assert seam["disagreement_db"] == DISAGREEMENT_FLOOR_DB


def old_crossfade(path, parts, overlap):
    """The crossfade as it was before the comparison: the reference for the bytes the writer must still produce."""
    ramp = ((np.arange(overlap, dtype=np.float32) + 1) / (overlap + 1))[:, None]
    tail = None
    with sf.SoundFile(path, "w", samplerate=RATE, channels=2, format="WAV", subtype="FLOAT") as file:
        for number, part in enumerate(parts):
            if tail is not None:
                file.write(tail * (1 - ramp) + part[:overlap] * ramp)
                part = part[overlap:]
            if number < len(parts) - 1:
                tail = part[-overlap:]
                part = part[:-overlap]
            file.write(part)


def test_the_written_output_is_bit_identical_to_the_crossfade_without_the_comparison(tmp_path):
    rng = np.random.default_rng(5)
    parts = [rng.uniform(-1, 1, (n, 2)).astype(np.float32) for n in (350, 400, 250)]

    write_parts(tmp_path / "new.wav", parts)
    old_crossfade(tmp_path / "old.wav", parts, OVERLAP)

    assert (tmp_path / "new.wav").read_bytes() == (tmp_path / "old.wav").read_bytes()


def test_the_seams_are_in_order_with_their_position_in_the_output(tmp_path):
    rng = np.random.default_rng(6)
    parts = [rng.uniform(-1, 1, (n, 2)).astype(np.float32) for n in (350, 400, 250)]

    writer = write_parts(tmp_path / "a.wav", parts)

    # The first part is held back by 100 frames, so its seam is its 250 frames and half the overlap in; the next one lies
    # 200 frames (400 - 2 * 100) after the end of the first overlap.
    assert [seam["seam_s"] for seam in writer.seams] == [(250 + 50) / RATE, (250 + 100 + 200 + 50) / RATE]


def test_one_part_has_no_seam(tmp_path):
    part = np.random.default_rng(7).uniform(-1, 1, (350, 2)).astype(np.float32)

    assert write_parts(tmp_path / "a.wav", [part]).seams == []


# --- through the worker ----------------------------------------------------------------------------------------------


class NoisySeparator:
    """Returns the input as speech, with a different offset in every call so that the parts disagree; nothing else."""

    def __init__(self):
        self.calls = 0

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return None

    def separate(self, audio, sample_rate=None):
        self.calls += 1
        return {"speech": audio + 0.01 * self.calls, "music": audio * 0, "effects": audio * 0}


def run_worker(monkeypatch, tmp_path, capsys, seconds, part, overlap):
    track = np.random.default_rng(3).uniform(-0.5, 0.5, (round(seconds * RATE), 2))

    def fake_extract(ffmpeg, source, wav, language):
        sf.write(wav, track, RATE, subtype="PCM_16")
        return 1 / 25

    monkeypatch.setattr(separation_worker, "load_separator", lambda model_dir, cpu: NoisySeparator())
    monkeypatch.setattr(separation_worker, "extract_track", fake_extract)
    out = tmp_path / "out"
    status = separation_worker.main([
        str(tmp_path / "clip.mp4"), "--language", "ja", "--ffmpeg", "ffmpeg", "--model-dir", str(tmp_path),
        "--voice-out", str(out / "voice.wav"), "--background-out", str(out / "background.wav"), "--cpu",
        "--part-seconds", str(part), "--overlap-seconds", str(overlap),
    ])
    assert status == 0
    return capsys.readouterr().out


def test_the_worker_reports_the_seams_of_both_stems_as_the_last_json_line(monkeypatch, tmp_path, capsys):
    out = run_worker(monkeypatch, tmp_path, capsys, 7.0, 2, 0.5)

    stats = json.loads(out.strip().splitlines()[-1])
    assert set(stats["seams"]) == {"voice", "background"}
    voice = stats["seams"]["voice"]
    assert [seam["seam_s"] for seam in voice] == pytest.approx(seam_positions(7.0, 2.0, 0.5), abs=1e-3)
    assert all(set(seam) == {"seam_s", "disagreement_db", "max_abs_diff"} for seam in voice)
    # A neighbouring call adds 0.01 to the speech: the parts differ by exactly that everywhere in the overlap.
    assert [seam["max_abs_diff"] for seam in voice] == pytest.approx([0.01] * len(voice), abs=1e-5)
    assert all(DISAGREEMENT_FLOOR_DB < seam["disagreement_db"] < 0 for seam in voice)
    # The background is silent in both parts: the floor.
    assert [seam["disagreement_db"] for seam in stats["seams"]["background"]] == [DISAGREEMENT_FLOOR_DB] * len(voice)


def test_a_track_in_one_part_reports_empty_seam_lists(monkeypatch, tmp_path, capsys):
    out = run_worker(monkeypatch, tmp_path, capsys, 1.0, 2, 0.5)

    assert json.loads(out.strip().splitlines()[-1])["seams"] == {"voice": [], "background": []}


def test_the_seams_reach_the_step_through_read_stats():
    seams = {"voice": [], "background": [{"seam_s": 297.5, "disagreement_db": -31.2, "max_abs_diff": 0.04}]}

    stats = separation.read_stats(json.dumps({"wall_seconds": 12, "seams": seams}) + "\n")

    assert stats.seams == seams


@pytest.mark.parametrize(
    "seams",
    [[1, 2], {"voice": 3}, {"voice": [{"seam_s": 1.0}]}, {"voice": [{"seam_s": "a", "disagreement_db": 0, "max_abs_diff": 0}]}],
)
def test_unreadable_seams_are_dropped_with_a_warning_and_the_other_figures_kept(caplog, seams):
    stats = separation.read_stats(json.dumps({"wall_seconds": 12, "mix_seconds": 3, "seams": seams}) + "\n")

    assert stats == separation.SeparationStats(wall_seconds=12, mix_seconds=3)
    assert [r.levelno for r in caplog.records if "seam figures" in r.getMessage()] == [logging.WARNING]


# --- the episode report ----------------------------------------------------------------------------------------------

SEAMS = {
    "voice": [],
    "background": [
        {"seam_s": 297.5, "disagreement_db": -31.24, "max_abs_diff": 0.0412},
        {"seam_s": 592.5, "disagreement_db": -27.96, "max_abs_diff": 0.0735},
    ],
}


def test_the_seams_row_of_the_background_shows_each_seam_and_the_worst(tmp_path):
    sections = {"ep01": {"separation": {"wall_seconds": 5.0, "seams": SEAMS}}}

    text = bench._separation_table(sections)

    assert (
        "seams ep01 (background): -31.2@297.5s, -28.0@592.5s dB; max -28.0 dB at 592.5 s, max abs diff 0.0735 "
        "(seam disagreement of the parts before the crossfade, -120 = floor: identical parts)"
    ) in text.splitlines()


def test_a_single_part_episode_says_there_is_no_seam_and_old_stats_have_no_row():
    one = {"ep01": {"separation": {"wall_seconds": 5.0, "seams": {"voice": [], "background": []}}}}
    old = {"ep01": {"separation": {"wall_seconds": 5.0}}}

    assert "seams ep01 (background): none, the track fits in one part" in bench._separation_table(one).splitlines()
    assert "seams" not in bench._separation_table(old)
    assert "seams" not in bench._separation_table({"ep01": {"separation": None}})
