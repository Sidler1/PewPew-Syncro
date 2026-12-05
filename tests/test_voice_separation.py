from pewpew_syncro.benchmarks.voice_separation import timing


def test_timing_scales_to_an_audio_minute_and_a_24_minute_episode():
    result = timing(audio_seconds=45.0, wall_seconds=90.0)

    assert result["seconds_per_audio_minute"] == 120.0
    assert result["episode_24min_seconds"] == 2880.0
