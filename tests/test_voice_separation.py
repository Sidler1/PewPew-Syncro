import json

from pewpew_syncro.benchmarks.voice_separation import CHECKPOINT, CONFIG, main, timing


def test_missing_input_is_named_together_with_the_fetch_command(tmp_path):
    for name in (CHECKPOINT, CONFIG):
        (tmp_path / name).touch()
    clip, out = tmp_path / "absent.mp4", tmp_path / "out"

    status = main([str(clip), str(out), "--model-dir", str(tmp_path), "--cpu"])

    error = json.loads((out / "trial.json").read_text(encoding="utf-8"))["error"]
    assert status == 1
    assert str(clip) in error
    assert "pewpew-syncro-fetch-clips" in error
    assert "\n" not in error


def test_timing_scales_to_an_audio_minute_and_a_24_minute_episode():
    result = timing(audio_seconds=45.0, wall_seconds=90.0)

    assert result["seconds_per_audio_minute"] == 120.0
    assert result["episode_24min_seconds"] == 2880.0
