"""The voice-stem check: RMS inside the cues, the warning below -20 dB, and the function it shares with the bench."""

from __future__ import annotations

import json
import logging
import subprocess
from dataclasses import replace

import numpy as np
import pytest
import soundfile as sf

from pewpew_syncro import separation, voice_check
from pewpew_syncro.benchmarks import separation_metrics
from pewpew_syncro.config import Config
from pewpew_syncro.pipeline import default_pipeline
from pewpew_syncro.separation import SeparateVoice
from pewpew_syncro.steps.base import PipelineContext, Segment, SeparationStats

RATE = 8000
SECONDS = 6
CUES = "1\n00:00:01,000 --> 00:00:02,000\nfirst\n\n2\n00:00:03,000 --> 00:00:05,000\nsecond\n"
WARNING = "voice separation removed little or no speech on this file"


def mix_signal(seed: int = 3) -> np.ndarray:
    return np.random.default_rng(seed).uniform(-0.5, 0.5, SECONDS * RATE)


def write(path, values, rate: int = RATE) -> None:
    sf.write(str(path), values, rate, subtype="FLOAT")


def config_of(tmp_path) -> Config:
    config = Config(input_video=tmp_path / "ep.mkv", output_dir=tmp_path / "out")
    config.output_dir.mkdir()
    return config


def context_with(tmp_path, voice_gain: float | None, cues: str | None = CUES) -> PipelineContext:
    """A context whose original track and voice stem (the track times `voice_gain`) are written next to the cues."""
    config = config_of(tmp_path)
    mix = mix_signal()
    write(config.audio_path, mix)
    if voice_gain is not None:
        write(config.voice_path, mix * voice_gain)
    if cues is not None:
        config.source_srt_path.write_text(cues, encoding="utf-8")
    return PipelineContext(config, audio_path=config.audio_path)


def gain_for(db: float) -> float:
    return 10 ** (db / 20)


def checked(tmp_path, voice_gain: float | None, cues: str | None = CUES) -> SeparationStats:
    stats = SeparationStats(wall_seconds=1.0)
    separation.check_voice_stem(context_with(tmp_path, voice_gain, cues), stats)
    return stats


def test_a_silent_voice_stem_warns_and_sets_the_flag(tmp_path, caplog):
    with caplog.at_level(logging.WARNING, logger="pewpew_syncro.separation"):
        stats = checked(tmp_path, 0.0)

    assert stats.voice_rms_in_cues_db == voice_check.DB_FLOOR
    assert stats.voice_warning == WARNING
    assert next(r.getMessage() for r in caplog.records if r.levelno == logging.WARNING).startswith(WARNING)


def test_a_normal_voice_stem_does_not_warn(tmp_path, caplog):
    with caplog.at_level(logging.DEBUG, logger="pewpew_syncro.separation"):
        stats = checked(tmp_path, gain_for(-0.9))

    assert stats.voice_rms_in_cues_db == pytest.approx(-0.9, abs=1e-6)
    assert stats.voice_warning is None
    assert WARNING not in caplog.text


def test_just_above_minus_20_db_does_not_warn_and_just_below_does(tmp_path):
    (tmp_path / "above").mkdir()
    (tmp_path / "below").mkdir()
    above = checked(tmp_path / "above", gain_for(-19.9))
    below = checked(tmp_path / "below", gain_for(-20.1))

    assert above.voice_rms_in_cues_db == pytest.approx(-19.9, abs=1e-6) and above.voice_warning is None
    assert below.voice_rms_in_cues_db == pytest.approx(-20.1, abs=1e-6) and below.voice_warning == WARNING


def test_a_value_exactly_at_the_threshold_does_not_warn():
    assert voice_check.MIN_VOICE_RMS_DB == -20.0
    assert not voice_check.is_near_silent(-20.0)  # only a value strictly below the threshold warns
    assert voice_check.is_near_silent(-20.0001)
    assert not voice_check.is_near_silent(None)


def test_the_threshold_decides_on_the_measured_value_in_the_step(monkeypatch, tmp_path, caplog):
    context = context_with(tmp_path, 1.0)
    monkeypatch.setattr(voice_check, "voice_rms_of_files", lambda *args, **kwargs: -20.0)
    stats = SeparationStats(wall_seconds=1.0)

    with caplog.at_level(logging.WARNING, logger="pewpew_syncro.separation"):
        separation.check_voice_stem(context, stats)

    assert stats.voice_rms_in_cues_db == -20.0 and stats.voice_warning is None
    assert WARNING not in caplog.text


@pytest.mark.parametrize("cues", [None, "", "no cue in here\n"])
def test_no_cues_gives_no_value_and_no_warning(tmp_path, caplog, cues):
    with caplog.at_level(logging.DEBUG, logger="pewpew_syncro.separation"):
        stats = checked(tmp_path, 0.0, cues)

    assert stats.voice_rms_in_cues_db is None and stats.voice_warning is None
    assert WARNING not in caplog.text


def test_a_voice_stem_that_cannot_be_read_gives_no_value_and_no_warning(tmp_path, caplog):
    context = context_with(tmp_path, 0.0)
    context.config.voice_path.write_text("not audio", encoding="utf-8")
    stats = SeparationStats(wall_seconds=1.0)

    with caplog.at_level(logging.DEBUG, logger="pewpew_syncro.separation"):
        separation.check_voice_stem(context, stats)

    assert stats.voice_rms_in_cues_db is None and stats.voice_warning is None
    assert WARNING not in caplog.text


def test_a_stem_of_a_different_length_gives_no_value_and_no_warning(tmp_path):
    context = context_with(tmp_path, 0.0)
    write(context.config.voice_path, np.zeros(2 * RATE))  # 2 s against 6 s
    stats = SeparationStats(wall_seconds=1.0)

    separation.check_voice_stem(context, stats)

    assert stats.voice_rms_in_cues_db is None and stats.voice_warning is None


def test_a_missing_original_track_gives_no_value_and_no_warning(tmp_path):
    context = context_with(tmp_path, 0.0)
    context.audio_path = None
    stats = SeparationStats(wall_seconds=1.0)

    separation.check_voice_stem(context, stats)

    assert stats.voice_rms_in_cues_db is None and stats.voice_warning is None


def test_an_error_inside_the_check_is_swallowed(monkeypatch, tmp_path):
    def broken(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(voice_check, "voice_rms_of_files", broken)
    stats = SeparationStats(wall_seconds=1.0)

    separation.check_voice_stem(context_with(tmp_path, 1.0), stats)

    assert stats.voice_rms_in_cues_db is None and stats.voice_warning is None


def test_without_readable_stats_the_warning_is_still_logged(tmp_path, caplog):
    with caplog.at_level(logging.WARNING, logger="pewpew_syncro.separation"):
        separation.check_voice_stem(context_with(tmp_path, 0.0), None)

    assert WARNING in caplog.text


def run_step(monkeypatch, tmp_path, voice_gain: float, cues: str | None = CUES):
    """SeparateVoice.run with a fake worker that writes the voice stem (the original track times `voice_gain`)."""
    context = context_with(tmp_path, None, cues)
    config = context.config
    monkeypatch.setattr(separation, "ensure_models", lambda: tmp_path)
    monkeypatch.setattr(separation, "check_ffmpeg", lambda: "ffmpeg")

    def worker(command, **kwargs):
        write(config.voice_path, mix_signal() * voice_gain)
        write(config.background_path, mix_signal() * (1 - voice_gain))
        return subprocess.CompletedProcess(command, 0, stdout=json.dumps({"wall_seconds": 2.5}) + "\n", stderr="")

    monkeypatch.setattr(separation.subprocess, "run", worker)
    return context, SeparateVoice().run(context)


def test_a_near_silent_stem_leaves_the_job_result_unchanged_and_fills_the_stats(monkeypatch, tmp_path, caplog):
    with caplog.at_level(logging.WARNING, logger="pewpew_syncro.separation"):
        context, result = run_step(monkeypatch, tmp_path, 0.001)

    config = context.config
    assert result.artifacts == {"voice": config.voice_path, "background": config.background_path}
    assert result.audio_path == context.audio_path and result.srt_path == context.srt_path
    assert config.voice_path.is_file() and config.background_path.is_file()
    assert result.separation_stats.wall_seconds == 2.5
    assert result.separation_stats.voice_rms_in_cues_db == pytest.approx(-60.0, abs=1e-6)
    assert result.separation_stats.voice_warning == WARNING
    assert WARNING in caplog.text


def test_a_working_stem_gives_the_value_and_no_warning_in_the_step(monkeypatch, tmp_path, caplog):
    with caplog.at_level(logging.WARNING, logger="pewpew_syncro.separation"):
        _, result = run_step(monkeypatch, tmp_path, gain_for(-1.7))

    assert result.separation_stats.voice_rms_in_cues_db == pytest.approx(-1.7, abs=1e-6)
    assert result.separation_stats.voice_warning is None
    assert WARNING not in caplog.text


def test_the_step_without_cues_has_no_value(monkeypatch, tmp_path):
    _, result = run_step(monkeypatch, tmp_path, 0.001, cues=None)

    assert result.separation_stats.voice_rms_in_cues_db is None and result.separation_stats.voice_warning is None


class FakeStep:
    """Stands in for a heavy step: `change` returns the fields of the context to replace."""

    def __init__(self, name, change):
        self.name = name
        self.change = change

    def run(self, context):
        return replace(context, **self.change(context))


def test_the_real_step_list_writes_this_runs_cues_before_the_check_reads_them(monkeypatch, tmp_path, caplog):
    config = Config(input_video=tmp_path / "ep.mkv", output_dir=tmp_path / "out", separate_voice=True)
    config.output_dir.mkdir()
    # A source SRT left by an earlier run: its cue (4-5 s) lies where this run's voice stem is silent.
    config.source_srt_path.write_text("1\n00:00:04,000 --> 00:00:05,000\nstale\n", encoding="utf-8")
    mix = mix_signal()
    voice = np.zeros_like(mix)
    voice[RATE // 2:3 * RATE] = mix[RATE // 2:3 * RATE]  # the voice of this run: 0.5-3 s, around its one line (1-2 s)

    def extract(context):
        write(config.audio_path, mix)
        return {"audio_path": config.audio_path}

    fakes = {
        "extract_audio": FakeStep("extract_audio", extract),
        "transcribe": FakeStep("transcribe", lambda context: {"segments": [Segment(1.0, 2.0, "this run")]}),
        "translate": FakeStep("translate", lambda context: {"translated_segments": [Segment(1.0, 2.0, "dieser Lauf")]}),
        "mux_subtitles": FakeStep("mux_subtitles", lambda context: {}),
        "add_background_track": FakeStep("add_background_track", lambda context: {}),
    }
    pipeline = default_pipeline(config)
    pipeline.checks, pipeline.detectors = [], []
    names = [step.name for step in pipeline.steps]
    assert names.index("write_source_srt") < names.index("separate_voice")  # the cues are written first
    pipeline.steps = [fakes.get(step.name, step) for step in pipeline.steps]

    monkeypatch.setattr(separation, "ensure_models", lambda: tmp_path)
    monkeypatch.setattr(separation, "check_ffmpeg", lambda: "ffmpeg")

    def worker(command, **kwargs):
        write(config.voice_path, voice)
        write(config.background_path, mix - voice)
        return subprocess.CompletedProcess(command, 0, stdout=json.dumps({"wall_seconds": 2.5}) + "\n", stderr="")

    monkeypatch.setattr(separation.subprocess, "run", worker)

    with caplog.at_level(logging.WARNING, logger="pewpew_syncro.separation"):
        result = pipeline.run(PipelineContext(config))

    assert "this run" in config.source_srt_path.read_text(encoding="utf-8")
    assert result.separation_stats.voice_rms_in_cues_db == pytest.approx(0.0, abs=1e-6)  # this run's cue, not the stale one
    assert result.separation_stats.voice_warning is None
    assert WARNING not in caplog.text


# --- the function shared with the bench ----------------------------------------------------------------------------


def test_the_bench_metric_gives_the_hand_computed_value():
    # Inside the cues (1-2 s and 3-5 s) the mix is 1.0 and the voice 0.25: 20 log10(0.25) = -12.0412 dB; outside, both
    # are loud and different, so a value that leaked the outside in would differ.
    mix, voice = np.full(SECONDS * RATE, 0.9), np.full(SECONDS * RATE, 0.9)
    for start, end in ((1, 2), (3, 5)):
        mix[start * RATE:end * RATE], voice[start * RATE:end * RATE] = 1.0, 0.25

    value = separation_metrics.voice_rms_in_cues_db(voice, mix, RATE, [(1.0, 2.0), (3.0, 5.0)])

    assert value == pytest.approx(-12.0412, abs=1e-4)
    assert voice_check.rms_ratio_db(
        voice_check.ArraySamples(voice, RATE), voice_check.ArraySamples(mix, RATE), [(1.0, 2.0), (3.0, 5.0)]
    ) == value


def test_the_bench_uses_the_shared_function(monkeypatch):
    seen = []
    monkeypatch.setattr(voice_check, "rms_ratio_db", lambda *args, **kwargs: seen.append(args) or -3.0)

    assert separation_metrics.voice_rms_in_cues_db(mix_signal(), mix_signal(), RATE, [(1.0, 2.0)]) == -3.0
    assert len(seen) == 1


def test_a_file_gives_the_same_value_as_the_arrays(tmp_path):
    mix = mix_signal()
    write(tmp_path / "mix.wav", mix)
    write(tmp_path / "voice.wav", mix * 0.3)
    cues = [(1.0, 2.0), (3.0, 5.0)]

    assert voice_check.voice_rms_of_files(tmp_path / "voice.wav", tmp_path / "mix.wav", cues) == pytest.approx(
        separation_metrics.voice_rms_in_cues_db(mix * 0.3, mix, RATE, cues), abs=1e-6  # float32 files
    )


def test_files_of_different_rates_and_channels_are_compared_as_mono_downmixes(tmp_path):
    write(tmp_path / "mix.wav", np.full(SECONDS * 4000, 0.4), rate=4000)  # mono
    write(tmp_path / "voice.wav", np.full((SECONDS * 8000, 2), 0.2), rate=8000)  # stereo, twice the rate

    value = voice_check.voice_rms_of_files(tmp_path / "voice.wav", tmp_path / "mix.wav", [(1.0, 3.0)])

    assert value == pytest.approx(20 * np.log10(0.5), abs=1e-6)


class CountingSamples(voice_check.ArraySamples):
    """Records every block read."""

    def __init__(self, values, rate):
        super().__init__(values, rate)
        self.reads: list[tuple[int, int]] = []

    def read(self, start, stop):
        self.reads.append((start, stop))
        return super().read(start, stop)


def test_blocks_of_any_size_give_the_same_value_and_no_read_exceeds_a_block():
    mix, voice = mix_signal(), mix_signal(seed=9) * 0.1
    cues = [(0.5, 2.5), (3.0, 5.5)]
    whole = voice_check.rms_ratio_db(voice_check.ArraySamples(voice, RATE), voice_check.ArraySamples(mix, RATE), cues)
    counted = CountingSamples(mix, RATE)

    blocked = voice_check.rms_ratio_db(voice_check.ArraySamples(voice, RATE), counted, cues, block_frames=1000)

    assert blocked == pytest.approx(whole, abs=1e-9)
    assert max(stop - start for start, stop in counted.reads) <= 1000
    assert sum(stop - start for start, stop in counted.reads) == round(4.5 * RATE)  # only the cues, not the whole file


def test_a_file_is_read_in_blocks_too(tmp_path):
    mix = mix_signal()
    write(tmp_path / "mix.wav", mix)
    write(tmp_path / "voice.wav", mix * 0.1)

    small = voice_check.voice_rms_of_files(tmp_path / "voice.wav", tmp_path / "mix.wav", [(0.0, 6.0)], block_frames=13)
    large = voice_check.voice_rms_of_files(tmp_path / "voice.wav", tmp_path / "mix.wav", [(0.0, 6.0)])

    assert small == pytest.approx(-20.0, abs=1e-6) and small == pytest.approx(large, abs=1e-9)
