"""The separation worker's --part-seconds/--overlap-seconds, with a fake separator instead of the model."""

import json

import numpy as np
import pytest
import soundfile as sf

from pewpew_syncro import separation_worker
from pewpew_syncro.separation_seams import seam_positions

RATE = 8000


class FakeSeparator:
    """msst's separator: a context manager returning the input as speech and nothing as music and effects."""

    def __init__(self):
        self.inputs = []

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return None

    def separate(self, audio, sample_rate=None):
        self.inputs.append(audio.copy())
        return {"speech": audio, "music": audio * 0, "effects": audio * 0}


def run_worker(monkeypatch, tmp_path, seconds, extra_args=()):
    track = np.random.default_rng(3).uniform(-0.5, 0.5, (round(seconds * RATE), 2))
    separator = FakeSeparator()

    def fake_extract(ffmpeg, source, wav, language):
        sf.write(wav, track, RATE, subtype="PCM_16")
        return 1 / 25

    monkeypatch.setattr(separation_worker, "load_separator", lambda model_dir, cpu: separator)
    monkeypatch.setattr(separation_worker, "extract_track", fake_extract)
    out = tmp_path / "out"
    status = separation_worker.main([
        str(tmp_path / "clip.mp4"), "--language", "ja", "--ffmpeg", "ffmpeg", "--model-dir", str(tmp_path),
        "--voice-out", str(out / "voice.wav"), "--background-out", str(out / "background.wav"), "--cpu",
        *extra_args,
    ])
    separator.track = track
    return status, separator, out


def test_the_defaults_are_300_and_5_seconds():
    assert separation_worker.PART_SECONDS == 300.0
    assert separation_worker.OVERLAP_SECONDS == 5.0


def test_without_the_options_the_parts_are_the_default_ones(monkeypatch, tmp_path):
    monkeypatch.setattr(separation_worker, "PART_SECONDS", 2.0)  # the default is read when the arguments are parsed
    monkeypatch.setattr(separation_worker, "OVERLAP_SECONDS", 0.5)

    status, separator, _ = run_worker(monkeypatch, tmp_path, 5.3)

    assert status == 0
    assert [len(audio[0]) / RATE for audio in separator.inputs] == [2.0, 2.0, 2.0, 0.8]


def test_the_given_sizes_are_the_ones_the_track_is_parted_by(monkeypatch, tmp_path):
    status, separator, out = run_worker(
        monkeypatch, tmp_path, 5.3, ["--part-seconds", "3", "--overlap-seconds", "1"]
    )

    # parts of 3 s every 2 s: 0-3, 2-5, 4-5.3
    assert status == 0
    assert [len(audio[0]) / RATE for audio in separator.inputs] == pytest.approx([3.0, 3.0, 1.3])
    voice = sf.read(out / "voice.wav", dtype="float32", always_2d=True)[0]
    assert len(voice) == round(5.3 * RATE)  # the output is as long as the track
    np.testing.assert_allclose(voice, separator.track, atol=1e-4)  # 16-bit track; identical parts crossfade to themselves


def test_the_number_of_parts_is_one_more_than_the_seams_of_the_helper(monkeypatch, tmp_path):
    status, separator, _ = run_worker(monkeypatch, tmp_path, 7.0, ["--part-seconds", "2", "--overlap-seconds", "0.5"])

    assert status == 0
    assert len(separator.inputs) == len(seam_positions(7.0, 2.0, 0.5)) + 1


@pytest.mark.parametrize(
    ("part", "overlap"), [("10", "5"), ("10", "6"), ("10", "0"), ("10", "-1")]
)
def test_sizes_that_cannot_be_crossfaded_stop_the_worker_with_a_usage_error_before_any_work(
    monkeypatch, tmp_path, capsys, part, overlap
):
    with pytest.raises(SystemExit) as stopped:
        run_worker(monkeypatch, tmp_path, 5.0, ["--part-seconds", part, "--overlap-seconds", overlap])

    assert stopped.value.code == 2
    assert "longer than twice the overlap" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()


# --- process memory after the model load and after the first part ------------------------------------------------

MEMORY_KEYS = {
    "rss_after_load_peak_gib", "rss_after_load_gib", "rss_after_first_part_peak_gib", "rss_after_first_part_gib",
}


def fake_memory(monkeypatch, peaks, nows):
    """The worker's two memory readings, each returning the given values in turn."""
    peaks, nows = iter(peaks), iter(nows)
    monkeypatch.setattr(separation_worker, "peak_rss_gib", lambda: next(peaks))
    monkeypatch.setattr(separation_worker, "current_rss_gib", lambda: next(nows))


def test_the_stats_line_has_the_memory_after_the_load_and_after_the_first_part_only_once(monkeypatch, tmp_path, capsys):
    # three parts, but the marks are taken once each; the last peak reading is the final peak_rss_gib
    fake_memory(monkeypatch, [4.0, 7.5, 9.0], [3.5, 5.25])

    status, _, _ = run_worker(monkeypatch, tmp_path, 5.3, ["--part-seconds", "2", "--overlap-seconds", "0.5"])

    stats = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert status == 0
    assert stats["rss_after_load_peak_gib"] == 4.0 and stats["rss_after_load_gib"] == 3.5
    assert stats["rss_after_first_part_peak_gib"] == 7.5 and stats["rss_after_first_part_gib"] == 5.25
    assert stats["peak_rss_gib"] == 9.0


def test_the_current_memory_is_none_when_the_system_does_not_tell(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(separation_worker, "current_rss_gib", lambda: None)

    run_worker(monkeypatch, tmp_path, 3.0)

    stats = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert stats["rss_after_load_gib"] is None and stats["rss_after_first_part_gib"] is None
    assert stats["rss_after_load_peak_gib"] > 0


def test_the_memory_marks_only_add_keys_to_the_stats_line(monkeypatch, tmp_path, capsys):
    run_worker(monkeypatch, tmp_path, 3.0)

    stats = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert set(stats) == {
        "wall_seconds", "extract_seconds", "model_seconds", "mix_seconds", "peak_vram_reserved_gib",
        "peak_vram_allocated_gib", "peak_rss_gib", "seams", *MEMORY_KEYS,
    }


def test_nothing_is_marked_without_a_place_to_put_the_marks():
    separation_worker.mark_memory(None, "after_load")  # no error, nothing to check
    marks = {}
    separation_worker.mark_memory(marks, "after_load")
    assert set(marks) == {"rss_after_load_peak_gib", "rss_after_load_gib"}
