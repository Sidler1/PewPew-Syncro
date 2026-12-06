"""pewpew-syncro-bench --separation with the step's worker, the extraction and the VAD faked."""

import json
import math
from dataclasses import replace

import numpy as np
import pytest
import soundfile
from test_bench import write_clip

from pewpew_syncro.benchmarks import bench, separation_metrics
from pewpew_syncro.separation import SeparationError
from pewpew_syncro.steps.base import SeparationStats

RATE = 1000
SECONDS = {"long": 30, "short": 12}  # audio length of the faked clips
LONG_JA = "1\n00:00:05,000 --> 00:00:08,000\nあ\n\n2\n00:00:10,000 --> 00:00:12,000\nい\n"
SHORT_JA = "1\n00:00:10,000 --> 00:00:12,000\nう\n"
STATS = {
    "long": SeparationStats(12.5, 1.0, 10.0, 1.5, None, None, 2.0),
    "short": SeparationStats(4.5, 0.5, 3.5, 0.5, None, None, 1.5),
}


def mix_of(name):
    return np.random.default_rng(len(name)).uniform(-1, 1, (SECONDS[name] * RATE, 2)).astype(np.float32)


def background_of(name, cues):
    """The mix with the voice quieted by 20 dB inside the cues and untouched outside them."""
    background = mix_of(name)
    for start, end in cues:
        background[start * RATE:end * RATE] *= 0.1
    return background


CUES = {"long": [(5, 8), (10, 12)], "short": [(10, 12)]}


def clip_name(path):
    return path.parent.name


@pytest.fixture
def separation(tmp_path, monkeypatch):
    """Two fetched clips, one without ja.srt, one not fetched; the worker step, ffmpeg and the VAD are faked."""
    clips, media = tmp_path / "clips", tmp_path / "media"
    write_clip(clips, media, "long", ja=LONG_JA, de=None)
    write_clip(clips, media, "short", ja=SHORT_JA, de=None)
    write_clip(clips, media, "no-ja", ja=None, de=None)
    write_clip(clips, media, "not-fetched", ja=SHORT_JA, de=None, fetched=False)
    seen = {"checked": [], "steps": [], "vad": []}

    class FakeSeparateVoice:
        def run(self, context):
            config = context.config
            name = clip_name(config.input_video)
            seen["steps"].append((name, config.separation_extra, config.output_dir))
            if name in seen.get("fail", ()):
                raise SeparationError(f"worker failed on {config.input_video}")
            soundfile.write(str(config.voice_path), mix_of(name) * 0.5, RATE, subtype="FLOAT")
            soundfile.write(str(config.background_path), background_of(name, CUES[name]), RATE, subtype="FLOAT")
            return replace(
                context, artifacts={"voice": config.voice_path, "background": config.background_path},
                separation_stats=STATS[name],
            )

    def extract(ffmpeg, source, wav, language, start=None, length=None):
        soundfile.write(str(wav), mix_of(clip_name(source)), RATE, subtype="FLOAT")
        return 1 / 24

    def vad(signal, rate):
        seen["vad"].append((len(signal) / rate, rate))
        return [(5.0, 7.5)] if len(signal) / rate == SECONDS["long"] else []

    monkeypatch.setattr(bench, "CLIPS_DIR", clips)
    monkeypatch.setattr(bench, "check_separation", lambda config: seen["checked"].append(config.separation_extra))
    monkeypatch.setattr(bench, "check_ffmpeg", lambda: "ffmpeg")
    monkeypatch.setattr(bench, "SeparateVoice", FakeSeparateVoice)
    monkeypatch.setattr(bench, "extract_track", extract)
    monkeypatch.setattr(separation_metrics, "silero_speech_spans", vad)
    monkeypatch.chdir(tmp_path)
    seen["media"] = media
    return seen


def run(separation, capsys, *args):
    code = bench.main(["--separation", "--media", str(separation["media"]), "--output", "res/sep.json", *args])
    out = capsys.readouterr().out
    return code, out


def report_of(tmp_path):
    return json.loads((tmp_path / "res" / "sep.json").read_text(encoding="utf-8"))


def table_row(out, name):
    return next(line.split() for line in out.splitlines() if line.startswith(name + " "))


def test_the_step_runs_on_the_clips_with_a_ja_srt_and_the_others_are_skipped_with_a_reason(separation, capsys, tmp_path):
    code, out = run(separation, capsys, "--separation-extra", "cpu")
    report = report_of(tmp_path)
    assert code == 0
    assert [step[0] for step in separation["steps"]] == ["long", "short"]
    assert separation["checked"] == ["cpu"] and {step[1] for step in separation["steps"]} == {"cpu"}
    assert list(report["clips"]) == ["long", "short"]
    assert "ja.srt" in report["skipped"]["no-ja"] and "fetched" in report["skipped"]["not-fetched"]
    assert "skipped no-ja:" in out and "skipped not-fetched:" in out
    assert report["settings"]["separation_extra"] == "cpu"


def test_the_json_holds_the_metrics_and_the_worker_stats_per_clip(separation, capsys, tmp_path):
    code, _ = run(separation, capsys)
    clips = report_of(tmp_path)["clips"]
    assert code == 0
    long, short = clips["long"], clips["short"]
    # speech in 5-7.5 s of 5 s of cues; none for the short clip
    assert long["voice_leakage"] == pytest.approx(0.5)
    assert short["voice_leakage"] == 0.0
    # the voice is 20 dB quieter inside the cues; outside them the background is the mix
    assert long["rms_ratio_db"] == pytest.approx(-20.0, abs=0.01)
    assert short["rms_ratio_db"] == pytest.approx(-20.0, abs=0.01)
    assert long["music_effects_loss_db"] == separation_metrics.DB_FLOOR
    assert (long["audio_seconds"], long["cues"], long["cue_seconds"]) == (30.0, 2, 5.0)
    assert (short["audio_seconds"], short["cues"], short["cue_seconds"]) == (12.0, 1, 2.0)
    assert (long["wall_seconds"], long["extract_seconds"], long["model_seconds"], long["mix_seconds"]) == (12.5, 1.0, 10.0, 1.5)
    assert long["peak_vram_reserved_gib"] is None and long["peak_vram_allocated_gib"] is None
    assert long["peak_rss_gib"] == 2.0 and short["peak_rss_gib"] == 1.5


def test_the_vad_gets_the_background_stem_at_the_track_rate(separation, capsys):
    run(separation, capsys)
    assert sorted(separation["vad"]) == [(12.0, RATE), (30.0, RATE)]


def test_the_total_row_has_the_means_of_the_metrics_the_sums_and_the_peak_maxima(separation, capsys, tmp_path):
    _, out = run(separation, capsys)
    total = report_of(tmp_path)["total"]
    assert total["clips"] == 2 and total["audio_seconds"] == 42.0 and total["cues"] == 3
    assert total["voice_leakage"] == pytest.approx(0.25)
    assert total["rms_ratio_db"] == pytest.approx(-20.0, abs=0.01)
    assert total["music_effects_loss_db"] == separation_metrics.DB_FLOOR
    assert total["wall_seconds"] == 17.0
    assert total["peak_rss_gib"] == 2.0 and total["peak_vram_reserved_gib"] is None
    assert math.isfinite(total["music_effects_loss_db"])
    assert table_row(out, "TOTAL")[0] == "TOTAL"


def test_the_block_has_the_standard_frame_a_row_per_clip_and_a_total_row(separation, capsys, tmp_path):
    code, out = run(separation, capsys)
    assert code == 0
    lines = out.strip().splitlines()
    assert lines[0] == bench.BLOCK_START and lines[-1] == bench.BLOCK_END
    assert "status: ok" in lines
    header = next(line for line in lines if line.startswith("clip "))
    for column in ("audio s", "cues", "leakage", "RMS in cues dB", "loss out of cues dB", "wall s", "peak VRAM GiB", "peak RSS GiB"):
        assert column in header
    assert table_row(out, "long") == ["long", "30.0", "2", "0.500", "-20.0", "-120.0", "12.5", "n/a", "2.00"]
    assert table_row(out, "short") == ["short", "12.0", "1", "0.000", "-20.0", "-120.0", "4.5", "n/a", "1.50"]
    assert table_row(out, "TOTAL") == ["TOTAL", "42.0", "3", "0.250", "-20.0", "-120.0", "17.0", "n/a", "2.00"]
    assert json.loads(lines[-2]) == report_of(tmp_path)


def test_excerpts_of_twenty_seconds_start_at_the_first_cue_for_the_mix_and_the_background(separation, capsys, tmp_path):
    run(separation, capsys)
    folder = tmp_path / "res" / "excerpts"
    mix, rate = soundfile.read(str(folder / "long.mix.wav"), dtype="float32", always_2d=True)
    background, background_rate = soundfile.read(str(folder / "long.background.wav"), dtype="float32", always_2d=True)
    assert rate == background_rate == RATE
    assert len(mix) == len(background) == 20 * RATE
    # the first cue starts at 5 s, so both excerpts are 5 s .. 25 s of the track
    assert np.array_equal(mix, mix_of("long")[5 * RATE:25 * RATE])
    assert np.array_equal(background, background_of("long", CUES["long"])[5 * RATE:25 * RATE])
    assert report_of(tmp_path)["clips"]["long"]["excerpt_start_s"] == 5.0


def test_an_excerpt_is_moved_back_to_fit_and_is_the_whole_clip_when_that_is_shorter(separation, capsys, tmp_path):
    run(separation, capsys)
    folder = tmp_path / "res" / "excerpts"
    mix, _ = soundfile.read(str(folder / "short.mix.wav"), dtype="float32", always_2d=True)
    background, _ = soundfile.read(str(folder / "short.background.wav"), dtype="float32", always_2d=True)
    # the cue starts at 10 s, 2 s before the end of a 12 s clip, so the excerpt starts at 0
    assert len(mix) == len(background) == 12 * RATE
    assert np.array_equal(mix, mix_of("short"))
    assert report_of(tmp_path)["clips"]["short"]["excerpt_start_s"] == 0.0


def test_paths_in_the_block_and_the_json_are_relative(separation, capsys, tmp_path):
    _, out = run(separation, capsys)
    text = (tmp_path / "res" / "sep.json").read_text(encoding="utf-8")
    assert str(tmp_path) not in out and str(tmp_path) not in text
    assert report_of(tmp_path)["clips"]["long"]["excerpts"] == {
        "mix": "excerpts/long.mix.wav", "background": "excerpts/long.background.wav",
    }
    assert "Results: res/sep.json" in out


def test_the_worker_output_goes_to_a_scratch_folder_not_next_to_the_report(separation, capsys, tmp_path):
    run(separation, capsys)
    assert {step[2] for step in separation["steps"]}.isdisjoint({tmp_path / "res"})
    assert sorted(path.name for path in (tmp_path / "res").iterdir()) == ["excerpts", "sep.json"]


def test_a_clip_whose_worker_fails_is_reported_and_the_others_still_count(separation, capsys, tmp_path):
    separation["fail"] = {"long"}
    code, out = run(separation, capsys)
    report = report_of(tmp_path)
    assert code == 1
    assert list(report["clips"]) == ["short"] and "worker failed" in report["failed"]["long"]
    assert "status: completed with failed clips" in out and "failed long:" in out
    assert report["total"]["clips"] == 1


def test_a_missing_separation_environment_fails_every_clip_without_running_the_step(separation, capsys, monkeypatch, tmp_path):
    def missing(config):
        raise SeparationError("Voice separation is not installed.")

    monkeypatch.setattr(bench, "check_separation", missing)
    code, out = run(separation, capsys)
    report = report_of(tmp_path)
    assert code == 1 and separation["steps"] == []
    assert set(report["failed"]) == {"long", "short"} and report["clips"] == {} and report["total"] is None
    assert out.strip().startswith(bench.BLOCK_START) and out.strip().endswith(bench.BLOCK_END)


def test_an_unexpected_error_ends_the_run_with_a_crash_block(separation, capsys, monkeypatch, tmp_path):
    class Broken:
        def run(self, context):
            raise RuntimeError("boom")

    monkeypatch.setattr(bench, "SeparateVoice", Broken)
    code, out = run(separation, capsys)
    assert code == 1
    assert "status: CRASHED" in out and "boom" in out
    assert report_of(tmp_path)["crash"]["clip"] == "long"


def test_no_clip_to_separate_is_a_failed_run_with_a_note(separation, capsys, tmp_path):
    code, out = run(separation, capsys, "--clips", "no-ja")
    assert code == 1 and "No clip to benchmark." in out
    assert report_of(tmp_path)["clips"] == {}


@pytest.mark.parametrize(
    "flags",
    [
        ["--translate-only"], ["--asr-only"], ["--vad-only"], ["--glossary"], ["--separate-voice"],
        ["--preset", "fast"], ["--episode", "episode.mkv"],
    ],
)
def test_combinations_the_mode_cannot_run_with_are_refused(separation, capsys, flags):
    with pytest.raises(SystemExit) as stopped:
        bench.main(["--separation", *flags])
    assert stopped.value.code == 2
    err = capsys.readouterr().err
    assert flags[0] in err and ("--separation" in err or "not allowed" in err)
    assert separation["steps"] == [] and separation["checked"] == []


def test_the_separation_extra_is_accepted_with_the_mode_and_still_needs_an_episode_without_it(capsys):
    with pytest.raises(SystemExit):
        bench.main(["--separation-extra", "cpu"])
    assert "need --episode" in capsys.readouterr().err
