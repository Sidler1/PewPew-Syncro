"""The separation worker's --stems-dir: the raw music and effects stems, with a fake separator instead of the model."""

import json

import numpy as np
import pytest
import soundfile as sf

from pewpew_syncro import separation_worker

RATE = 8000


class DistinctStemsSeparator:
    """msst's separator: speech, music and effects are three different signals, so a mix-up of stems shows."""

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return None

    def separate(self, audio, sample_rate=None):
        return {"speech": audio * 0.5, "music": audio * 0.25, "effects": audio * -0.125}


def run_worker(monkeypatch, tmp_path, name, seconds=5.3, extra_args=()):
    track = np.random.default_rng(3).uniform(-0.5, 0.5, (round(seconds * RATE), 2))

    def fake_extract(ffmpeg, source, wav, language):
        sf.write(wav, track, RATE, subtype="PCM_16")
        return 1 / 25

    monkeypatch.setattr(separation_worker, "load_separator", lambda model_dir, cpu: DistinctStemsSeparator())
    monkeypatch.setattr(separation_worker, "extract_track", fake_extract)
    out = tmp_path / name
    status = separation_worker.main([
        str(tmp_path / "clip.mp4"), "--language", "ja", "--ffmpeg", "ffmpeg", "--model-dir", str(tmp_path),
        "--voice-out", str(out / "voice.wav"), "--background-out", str(out / "background.wav"), "--cpu",
        "--part-seconds", "3", "--overlap-seconds", "1", *extra_args,
    ])
    return status, out, track


def test_without_the_option_only_the_two_outputs_are_written_and_they_are_the_same_bytes_as_with_it(
    monkeypatch, tmp_path, capsys
):
    status, plain, _ = run_worker(monkeypatch, tmp_path, "plain")
    plain_stats = capsys.readouterr().out.strip().splitlines()[-1]
    status_with, withstems, _ = run_worker(
        monkeypatch, tmp_path, "with", extra_args=["--stems-dir", str(tmp_path / "stems")]
    )
    stats_with = capsys.readouterr().out.strip().splitlines()[-1]

    assert status == status_with == 0
    assert sorted(path.name for path in plain.iterdir()) == ["background.wav", "voice.wav"]  # no scratch left, no stems
    for name in ("voice.wav", "background.wav"):
        assert (plain / name).read_bytes() == (withstems / name).read_bytes()
    # the stats line has the same keys and the same seams (they are about the two outputs only)
    assert json.loads(plain_stats).keys() == json.loads(stats_with).keys()
    assert json.loads(plain_stats)["seams"] == json.loads(stats_with)["seams"]
    assert sorted(json.loads(plain_stats)["seams"]) == ["background", "voice"]


def test_without_the_option_no_stems_folder_is_made(monkeypatch, tmp_path):
    status, _, _ = run_worker(monkeypatch, tmp_path, "plain")

    assert status == 0
    assert sorted(path.name for path in tmp_path.iterdir() if path.is_dir()) == ["plain"]
    assert not any(path.name.startswith("music") or path.name.startswith("effects") for path in tmp_path.rglob("*.wav"))


def test_with_the_option_the_raw_music_and_effects_stems_are_written_whole_and_unmixed(monkeypatch, tmp_path):
    folder = tmp_path / "new" / "stems"  # made when it does not exist
    status, out, track = run_worker(monkeypatch, tmp_path, "with", extra_args=["--stems-dir", str(folder)])

    assert status == 0
    assert sorted(path.name for path in folder.iterdir()) == ["effects.wav", "music.wav"]
    music, music_rate = sf.read(folder / "music.wav", dtype="float32", always_2d=True)
    effects, _ = sf.read(folder / "effects.wav", dtype="float32", always_2d=True)
    background, _ = sf.read(out / "background.wav", dtype="float32", always_2d=True)
    assert music_rate == RATE and len(music) == len(effects) == round(5.3 * RATE)  # parts of 3 s, 1 s overlap, crossfaded
    np.testing.assert_allclose(music, track * 0.25, atol=1e-4)  # identical parts crossfade to themselves
    np.testing.assert_allclose(effects, track * -0.125, atol=1e-4)
    np.testing.assert_allclose(background, music + effects, atol=1e-6)  # the background is what the two add up to


def test_the_stems_are_written_part_by_part_not_kept_in_memory(monkeypatch, tmp_path):
    made = []
    original = separation_worker.CrossfadeWriter

    class Spy(original):
        def __init__(self, path, rate, channels, overlap):
            made.append(path.name)
            super().__init__(path, rate, channels, overlap)

    monkeypatch.setattr(separation_worker, "CrossfadeWriter", Spy)
    run_worker(monkeypatch, tmp_path, "with", extra_args=["--stems-dir", str(tmp_path / "stems")])

    assert sorted(made) == ["background.wav", "effects.wav", "music.wav", "voice.wav"]  # the same writer as the outputs


def test_a_failed_run_leaves_no_stems_behind(monkeypatch, tmp_path):
    def broken(*args, **kwargs):
        raise separation_worker.SeparationError("the stems would not line up")

    monkeypatch.setattr(separation_worker, "check_stem_lengths", broken)
    status, _, _ = run_worker(monkeypatch, tmp_path, "with", extra_args=["--stems-dir", str(tmp_path / "stems")])

    assert status == 1
    assert not (tmp_path / "stems").exists()


@pytest.mark.parametrize("model", ["bandit-plus", "bandit-v2-multi"])
def test_raw_stems_name_music_and_the_effects_stem_of_each_model(model):
    names = separation_worker.STEM_NAMES[model]
    stems = {name: np.full((2, 4), index, dtype=np.float32) for index, name in enumerate(names)}

    raw = separation_worker.raw_stems(stems, model)

    assert set(raw) == {"music", "effects"} and raw["music"].shape == (4, 2)  # (frames, channels)
    assert raw["music"][0, 0] == 1 and raw["effects"][0, 0] == 2


def test_raw_stems_of_a_model_that_returns_too_few_are_an_error_naming_what_it_returned():
    with pytest.raises(RuntimeError, match="returned"):
        separation_worker.raw_stems({"speech": np.zeros((2, 4))}, "bandit-plus")
