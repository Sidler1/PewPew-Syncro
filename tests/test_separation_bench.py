"""pewpew-syncro-bench --separation with the step's worker, the extraction and the VAD faked."""

import json
import math
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
import soundfile
from test_bench import write_clip

from pewpew_syncro.benchmarks import bench, separation_bench, separation_metrics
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
    seen = {"checked": [], "steps": [], "vad": [], "worker_calls": [], "stems_dirs": []}

    class FakeSeparateVoice:
        def __init__(self, worker_args=()):
            args = list(worker_args)
            self.stems_dir = None
            if "--stems-dir" in args:  # the bench's own argument; worker_args keeps the others (the parted run's sizes)
                at = args.index("--stems-dir")
                self.stems_dir = Path(args[at + 1])
                del args[at:at + 2]
            self.worker_args = args

        def run(self, context):
            config = context.config
            name = clip_name(config.input_video)
            seen["steps"].append((name, config.separation_extra, config.output_dir))
            seen["worker_calls"].append((name, self.worker_args, config.output_dir))
            if name in seen.get("fail", ()):
                raise SeparationError(f"worker failed on {config.input_video}")
            config.output_dir.mkdir(parents=True, exist_ok=True)  # as the real step does
            background = background_of(name, CUES[name])
            if self.worker_args and "parted_edit" in seen:  # the parted run differs from the one-part run
                seen["parted_edit"](name, background)
            voice = mix_of(name) * 0.5
            if self.worker_args:
                voice = voice * seen.get("parted_voice_scale", 1.0)  # the parted run's voice stem can differ
            soundfile.write(str(config.voice_path), voice.astype(np.float32), RATE, subtype="FLOAT")
            soundfile.write(str(config.background_path), background, RATE, subtype="FLOAT")
            if self.stems_dir is not None and "no_raw_stems" not in seen:
                self.stems_dir.mkdir(parents=True, exist_ok=True)
                seen["stems_dirs"].append(self.stems_dir)
                # music and effects are each half of the background, so each is 6 dB below it
                soundfile.write(str(self.stems_dir / "music.wav"), background * 0.5, RATE, subtype="FLOAT")
                soundfile.write(str(self.stems_dir / "effects.wav"), background * 0.5, RATE, subtype="FLOAT")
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
    monkeypatch.setattr(separation_bench, "check_ffmpeg", lambda: "ffmpeg")
    monkeypatch.setattr(separation_bench, "SeparateVoice", FakeSeparateVoice)
    monkeypatch.setattr(separation_bench, "extract_track", extract)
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


def test_the_vad_gets_the_background_stem_and_the_mix_at_the_track_rate(separation, capsys):
    run(separation, capsys)
    # per clip one run on the background stem, one on the original mix (mix_speech_in_cues), one each on music and effects
    assert sorted(separation["vad"]) == [(12.0, RATE)] * 4 + [(30.0, RATE)] * 4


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
    for column in ("audio s", "cues", "leakage", "mix_speech", "RMS in cues dB", "loss out of cues dB", "leak_floor", "voice_dB", "wall s", "peak VRAM GiB", "peak RSS GiB"):
        assert column in header
    # the 12 columns before the split-loss columns are unchanged; the split cells follow them (see test_separation_bench_loss_split)
    assert table_row(out, "long")[:12] == ["long", "30.0", "2", "0.500", "0.500", "-20.0", "-120.0", "0.000", "-6.0", "12.5", "n/a", "2.00"]
    assert table_row(out, "short")[:12] == ["short", "12.0", "1", "0.000", "0.000", "-20.0", "-120.0", "0.000", "-6.0", "4.5", "n/a", "1.50"]
    assert table_row(out, "TOTAL")[:12] == ["TOTAL", "42.0", "3", "0.250", "0.250", "-20.0", "-120.0", "0.000", "-6.0", "17.0", "n/a", "2.00"]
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
    assert sorted(path.name for path in (tmp_path / "res").iterdir()) == ["excerpts", "sep.json", "stems"]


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
        def __init__(self, worker_args=()):
            pass

        def run(self, context):
            raise RuntimeError("boom")

    monkeypatch.setattr(separation_bench, "SeparateVoice", Broken)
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


# --- --seam-part-seconds: the same clips separated a second time in parts and compared ------------------------------

SEAM_FLAGS = ["--seam-part-seconds", "8", "--seam-overlap-seconds", "2"]  # parts every 6 s: seams at 7, 13, 19, 25 s


def seam_row(out, name):
    """The row of `name` in the seam comparison table (after its heading line)."""
    lines = out.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("seam comparison:"))
    return next(line.split() for line in lines[start:] if line.startswith(name + " "))


def test_without_the_flag_the_worker_runs_once_per_clip_and_nothing_seam_related_is_reported(separation, capsys, tmp_path):
    code, out = run(separation, capsys)

    report = report_of(tmp_path)
    assert code == 0
    assert [(name, args) for name, args, _ in separation["worker_calls"]] == [("long", []), ("short", [])]
    assert all("seam" not in row for row in report["clips"].values())
    assert not any(key.startswith("seam") for key in report["settings"])
    assert "seam" not in out.replace("separation", "")
    assert sorted(path.name for path in (tmp_path / "res" / "excerpts").iterdir()) == [
        "long.background.wav", "long.mix.wav", "short.background.wav", "short.mix.wav",
    ]


def test_with_the_flag_the_worker_runs_a_second_time_per_clip_with_the_given_sizes(separation, capsys):
    code, _ = run(separation, capsys, *SEAM_FLAGS)

    calls = separation["worker_calls"]
    assert code == 0
    assert [(name, args) for name, args, _ in calls] == [
        ("long", []), ("long", ["--part-seconds", "8", "--overlap-seconds", "2"]),
        ("short", []), ("short", ["--part-seconds", "8", "--overlap-seconds", "2"]),
    ]
    assert calls[0][2] != calls[1][2]  # the parted run writes to a folder of its own


def test_the_overlap_defaults_to_five_seconds(separation, capsys, tmp_path):
    run(separation, capsys, "--seam-part-seconds", "20")

    assert separation["worker_calls"][1][1] == ["--part-seconds", "20", "--overlap-seconds", "5"]
    assert report_of(tmp_path)["settings"]["seam_overlap_seconds"] == 5.0


def test_identical_outputs_give_zero_deltas_and_zero_seam_differences_and_the_json_holds_both_runs(
    separation, capsys, tmp_path
):
    run(separation, capsys, *SEAM_FLAGS)

    report = report_of(tmp_path)
    assert report["settings"]["seam_part_seconds"] == 8.0 and report["settings"]["seam_overlap_seconds"] == 2.0
    assert report["settings"]["seam_window_seconds"] == 2.5
    long, short = report["clips"]["long"], report["clips"]["short"]
    seam = long["seam"]
    assert seam["one_part"] == {
        "voice_leakage": 0.5, "rms_ratio_db": pytest.approx(-20.0, abs=0.01), "music_effects_loss_db": -120.0,
        "leakage_floor": 0.0, "voice_rms_in_cues_db": pytest.approx(-6.02, abs=0.01),
    }
    assert seam["parted"]["voice_leakage"] == 0.5 and seam["parted"]["wall_seconds"] == 12.5
    assert seam["delta"] == {
        "voice_leakage": 0.0, "rms_ratio_db": 0.0, "music_effects_loss_db": 0.0, "leakage_floor": 0.0,
        "voice_rms_in_cues_db": 0.0,
    }
    assert seam["seams_s"] == [7.0, 13.0, 19.0, 25.0]
    assert seam["max_background_difference"] == [0.0, 0.0, 0.0, 0.0]
    assert seam["max_background_difference_overall"] == 0.0
    assert short["seam"]["seams_s"] == [7.0] and short["seam"]["max_background_difference"] == [0.0]
    # the normal fields of the row are those of the one-part run, as without the flag
    assert long["voice_leakage"] == seam["one_part"]["voice_leakage"] and long["wall_seconds"] == 12.5


def test_a_difference_near_one_seam_is_found_there_only_and_changes_the_parted_metrics(separation, capsys, tmp_path):
    def edit(name, background):
        if name == "long":
            background[round(19.5 * RATE), :] += 0.25  # 0.5 s after the seam at 19 s

    separation["parted_edit"] = edit
    run(separation, capsys, *SEAM_FLAGS)

    seam = report_of(tmp_path)["clips"]["long"]["seam"]
    assert seam["max_background_difference"] == pytest.approx([0.0, 0.0, 0.25, 0.0], abs=1e-6)
    assert seam["max_background_difference_overall"] == pytest.approx(0.25, abs=1e-6)
    assert seam["delta"]["rms_ratio_db"] == 0.0  # 19.5 s is outside the cues
    assert seam["delta"]["music_effects_loss_db"] > 0  # the parted background no longer equals the mix there
    assert seam["delta"]["music_effects_loss_db"] == pytest.approx(
        seam["parted"]["music_effects_loss_db"] - seam["one_part"]["music_effects_loss_db"]
    )


def test_the_block_shows_both_runs_the_deltas_and_the_seams_only_with_the_flag(separation, capsys, tmp_path):
    def edit(name, background):
        if name == "long":
            background[round(19.5 * RATE), :] += 0.25

    separation["parted_edit"] = edit
    code, out = run(separation, capsys, *SEAM_FLAGS)

    assert code == 0
    assert "seam comparison: each clip separated again in parts of 8 s with 2 s overlap" in out
    header = next(line for line in out.splitlines() if line.startswith("clip ") and "leakage delta" in line)
    for column in ("leakage 1p", "leakage parted", "leakage delta", "RMS dB delta", "loss dB delta", "seams", "max seam diff"):
        assert column in header
    row = seam_row(out, "long")
    assert row[0] == "long" and row[1] == "0.500" and row[4] == "0.500" and row[7] == "+0.000"
    assert row[-2:] == ["4", "0.2500"]
    assert seam_row(out, "short")[-2:] == ["1", "0.0000"]
    assert "seams long (position: max background difference): 7 s: 0.0000, 13 s: 0.0000, 19 s: 0.2500, 25 s: 0.0000" in out
    assert json.loads(out.strip().splitlines()[-2]) == report_of(tmp_path)


def test_the_seam_excerpt_is_twenty_seconds_of_the_parted_background_centred_on_the_first_seam(separation, capsys, tmp_path):
    def edit(name, background):
        background *= 0.5

    separation["parted_edit"] = edit
    run(separation, capsys, "--seam-part-seconds", "20", "--seam-overlap-seconds", "4", "--clips", "long")

    folder = tmp_path / "res" / "excerpts"
    seam = report_of(tmp_path)["clips"]["long"]["seam"]
    excerpt, rate = soundfile.read(str(folder / "long.background_seam1.wav"), dtype="float32", always_2d=True)
    parted = background_of("long", CUES["long"]) * 0.5
    assert seam["seams_s"] == [18.0] and seam["excerpt_start_s"] == 8.0  # 18 s - 10 s
    assert seam["excerpt"] == "excerpts/long.background_seam1.wav"
    assert rate == RATE and len(excerpt) == 20 * RATE
    assert np.array_equal(excerpt, parted[8 * RATE:28 * RATE])


def test_the_seam_excerpt_is_clipped_to_the_clip_and_a_clip_without_a_seam_has_none(separation, capsys, tmp_path):
    run(separation, capsys, *SEAM_FLAGS)  # the seam at 7 s: 10 s before it is before the clip start

    folder = tmp_path / "res" / "excerpts"
    long = report_of(tmp_path)["clips"]["long"]["seam"]
    assert long["excerpt_start_s"] == 0.0
    assert len(soundfile.read(str(folder / "long.background_seam1.wav"))[0]) == 20 * RATE
    short = report_of(tmp_path)["clips"]["short"]["seam"]
    assert short["excerpt_start_s"] == 0.0
    assert len(soundfile.read(str(folder / "short.background_seam1.wav"))[0]) == 12 * RATE  # the whole clip


def test_a_clip_that_fits_in_one_part_has_no_seam_no_excerpt_and_no_difference(separation, capsys, tmp_path):
    run(separation, capsys, "--seam-part-seconds", "20", "--seam-overlap-seconds", "4")

    short = report_of(tmp_path)["clips"]["short"]["seam"]
    assert short["seams_s"] == [] and short["max_background_difference"] == []
    assert short["max_background_difference_overall"] is None
    assert "excerpt" not in short and not (tmp_path / "res" / "excerpts" / "short.background_seam1.wav").exists()
    assert short["delta"] == {
        "voice_leakage": 0.0, "rms_ratio_db": 0.0, "music_effects_loss_db": 0.0, "leakage_floor": 0.0,
        "voice_rms_in_cues_db": 0.0,
    }


def test_the_seam_max_excerpt_is_cut_at_the_seam_with_the_largest_difference_when_it_is_not_the_first(
    separation, capsys, tmp_path
):
    def edit(name, background):
        if name == "long":
            background[round(19.5 * RATE), :] += 0.25  # the largest difference is at the third seam, 19 s

    separation["parted_edit"] = edit
    code, out = run(separation, capsys, *SEAM_FLAGS, "--clips", "long")

    folder = tmp_path / "res" / "excerpts"
    seam = report_of(tmp_path)["clips"]["long"]["seam"]
    excerpt, rate = soundfile.read(str(folder / "long.background_seam_max.wav"), dtype="float32", always_2d=True)
    parted = background_of("long", CUES["long"])
    parted[round(19.5 * RATE), :] += 0.25
    assert code == 0
    assert seam["max_excerpt_start_s"] == 9.0  # 19 s - 10 s, the clip has 30 s
    assert seam["max_excerpt"] == "excerpts/long.background_seam_max.wav"
    assert seam["max_seam_index"] == 3 and seam["max_seam_s"] == 19.0
    assert rate == RATE and len(excerpt) == 20 * RATE
    assert np.array_equal(excerpt, parted[9 * RATE:29 * RATE])
    assert seam["excerpt_start_s"] == 0.0 and (folder / "long.background_seam1.wav").is_file()  # seam1 unchanged
    assert "seam_max excerpt long: the largest difference is at seam 3 at 19 s, excerpts/long.background_seam_max.wav from 9 s" in out


def test_no_seam_max_excerpt_is_written_when_the_largest_difference_is_at_the_first_seam(separation, capsys, tmp_path):
    def edit(name, background):
        if name == "long":
            background[round(7.5 * RATE), :] += 0.25  # the first seam, 7 s

    separation["parted_edit"] = edit
    _, out = run(separation, capsys, *SEAM_FLAGS, "--clips", "long")

    seam = report_of(tmp_path)["clips"]["long"]["seam"]
    assert seam["max_excerpt_start_s"] is None and seam["max_seam_index"] == 1
    assert "max_excerpt" not in seam
    assert not (tmp_path / "res" / "excerpts" / "long.background_seam_max.wav").exists()
    assert (tmp_path / "res" / "excerpts" / "long.background_seam1.wav").is_file()
    assert "seam_max excerpt long: the largest difference is at the first seam, seam1 covers it" in out


def test_a_run_without_the_seam_flag_has_no_seam_max_fields_or_line(separation, capsys, tmp_path):
    _, out = run(separation, capsys)

    assert "seam" not in report_of(tmp_path)["clips"]["long"]
    assert "seam_max" not in out and not (tmp_path / "res" / "excerpts" / "long.background_seam_max.wav").exists()


@pytest.mark.parametrize(
    ("flags", "message"),
    [
        (["--seam-part-seconds", "10", "--seam-overlap-seconds", "5"], "longer than twice the overlap"),
        (["--seam-part-seconds", "10", "--seam-overlap-seconds", "0"], "longer than twice the overlap"),
        (["--seam-overlap-seconds", "2"], "needs --seam-part-seconds"),
    ],
)
def test_unusable_seam_sizes_are_refused_before_any_work(separation, capsys, flags, message):
    with pytest.raises(SystemExit) as stopped:
        bench.main(["--separation", *flags])

    assert stopped.value.code == 2 and message in capsys.readouterr().err
    assert separation["worker_calls"] == [] and separation["checked"] == []


def test_the_seam_flags_need_the_separation_mode(capsys):
    with pytest.raises(SystemExit) as stopped:
        bench.main(["--seam-part-seconds", "45"])

    assert stopped.value.code == 2 and "need --separation" in capsys.readouterr().err


def test_the_committed_script_passes_the_seam_flags_to_the_bench_by_default_and_is_valid_bash():
    import subprocess
    from pathlib import Path

    script = Path(__file__).parent.parent / "scripts" / "bench-separation.sh"
    text = script.read_text(encoding="utf-8")

    assert 'SEAM_PART_SECONDS-45' in text  # parts of 45 s by default
    assert '--seam-part-seconds "$seam_part_seconds"' in text and "--seam-overlap-seconds" in text
    assert '"${seam_flags[@]}" --output' in text  # given to `pewpew-syncro-bench --separation`
    assert subprocess.run(["bash", "-n", str(script)], check=False).returncode == 0


# --- --inference-batch-size: handed to the worker of every run, shown in the settings only when given -----------------


def test_the_batch_size_goes_to_the_worker_of_the_normal_and_the_parted_run_and_to_the_settings(separation, capsys, tmp_path):
    code, _ = run(separation, capsys, "--inference-batch-size", "2", *SEAM_FLAGS)

    batch = ["--inference-batch-size", "2"]
    parted = ["--part-seconds", "8", "--overlap-seconds", "2", *batch]
    assert code == 0
    assert [(name, args) for name, args, _ in separation["worker_calls"]] == [
        ("long", batch), ("long", parted), ("short", batch), ("short", parted),
    ]
    assert report_of(tmp_path)["settings"]["inference_batch_size"] == 2


def test_without_a_batch_size_the_workers_arguments_and_the_settings_are_as_before(separation, capsys, tmp_path):
    code, _ = run(separation, capsys)

    assert code == 0
    assert [args for _, args, _ in separation["worker_calls"]] == [[], []]
    assert "inference_batch_size" not in report_of(tmp_path)["settings"]


@pytest.mark.parametrize("value", ["0", "-3", "two"])
def test_an_unusable_batch_size_is_refused_before_any_work(separation, capsys, value):
    with pytest.raises(SystemExit) as stopped:
        bench.main(["--separation", "--inference-batch-size", value])

    assert stopped.value.code == 2 and "--inference-batch-size" in capsys.readouterr().err
    assert separation["worker_calls"] == [] and separation["checked"] == []


def test_the_batch_size_needs_the_separation_mode(capsys):
    with pytest.raises(SystemExit) as stopped:
        bench.main(["--inference-batch-size", "2"])

    assert stopped.value.code == 2 and "needs --separation" in capsys.readouterr().err


# --- leakage floor and voice RMS in the cues ---------------------------------------------------------------------------


def judge_with_false_alarms(signal, rate):
    """Speech in the cues (5-7.5 s) and outside them (20-22.5 s); a changed (parted, edited) long stem adds 26-28 s."""
    if len(signal) / rate != SECONDS["long"]:
        return []
    spans = [(5.0, 7.5), (20.0, 22.5)]
    if not np.array_equal(signal, background_of("long", CUES["long"])):
        spans.append((26.0, 28.0))
    return spans


def test_the_json_and_the_table_hold_the_leakage_floor_and_the_voice_rms_in_the_cues_per_clip_and_in_the_total(
    separation, capsys, tmp_path, monkeypatch
):
    monkeypatch.setattr(separation_metrics, "silero_speech_spans", judge_with_false_alarms)
    code, out = run(separation, capsys)

    report = report_of(tmp_path)
    long, short = report["clips"]["long"], report["clips"]["short"]
    assert code == 0
    # 2.5 s of VAD speech in the 25 s outside the cues; none for the short clip
    assert long["leakage_floor"] == pytest.approx(0.1) and short["leakage_floor"] == 0.0
    assert long["voice_leakage"] == pytest.approx(0.5)  # the leakage itself is unchanged
    # the faked voice stem is half the mix: 20 log10(0.5) dB
    assert long["voice_rms_in_cues_db"] == pytest.approx(-6.02, abs=0.01)
    assert short["voice_rms_in_cues_db"] == pytest.approx(-6.02, abs=0.01)
    assert report["total"]["leakage_floor"] == pytest.approx(0.05)
    assert report["total"]["voice_rms_in_cues_db"] == pytest.approx(-6.02, abs=0.01)
    header = next(line for line in out.splitlines() if line.startswith("clip ") and "leak_floor" in line)
    assert "voice_dB" in header
    assert table_row(out, "long")[7:9] == ["0.100", "-6.0"]
    assert table_row(out, "TOTAL")[7:9] == ["0.050", "-6.0"]
    assert "leak_floor:" in out and "voice_dB:" in out


def test_the_voice_stem_is_read_from_the_step_artifact_and_the_vad_runs_once_per_signal(separation, capsys, tmp_path):
    run(separation, capsys)

    # one VAD run on the background per clip although leakage and its floor both use it, one on the mix, and one on
    # each of the two raw stems
    assert sorted(separation["vad"]) == [(12.0, RATE)] * 4 + [(30.0, RATE)] * 4
    # the step's own voice stem (half the mix), not the mix and not the background
    assert report_of(tmp_path)["clips"]["long"]["voice_rms_in_cues_db"] == pytest.approx(-6.02, abs=0.01)


def test_a_parted_run_has_its_own_floor_and_voice_value_and_deltas_in_the_json_and_the_seam_table(
    separation, capsys, tmp_path, monkeypatch
):
    def edit(name, background):
        if name == "long":
            background[round(19.5 * RATE), :] += 0.25

    separation["parted_edit"] = edit
    separation["parted_voice_scale"] = 0.5  # the parted voice stem is another 6 dB quieter
    monkeypatch.setattr(separation_metrics, "silero_speech_spans", judge_with_false_alarms)
    code, out = run(separation, capsys, *SEAM_FLAGS)

    seam = report_of(tmp_path)["clips"]["long"]["seam"]
    assert code == 0
    assert seam["one_part"]["leakage_floor"] == pytest.approx(0.1)
    assert seam["parted"]["leakage_floor"] == pytest.approx(0.18)  # 4.5 s of 25 s
    assert seam["delta"]["leakage_floor"] == pytest.approx(0.08)
    assert seam["one_part"]["voice_rms_in_cues_db"] == pytest.approx(-6.02, abs=0.01)
    assert seam["parted"]["voice_rms_in_cues_db"] == pytest.approx(-12.04, abs=0.01)
    assert seam["delta"]["voice_rms_in_cues_db"] == pytest.approx(-6.02, abs=0.01)
    assert seam["parted"]["wall_seconds"] == 12.5  # the existing fields stay
    # the normal fields of the row are those of the one-part run
    assert report_of(tmp_path)["clips"]["long"]["leakage_floor"] == seam["one_part"]["leakage_floor"]
    header = next(line for line in out.splitlines() if line.startswith("clip ") and "leakage delta" in line)
    for column in ("leak_floor 1p", "leak_floor parted", "leak_floor delta", "voice_dB 1p", "voice_dB parted", "voice_dB delta"):
        assert column in header
    row = seam_row(out, "long")
    assert row[1] == "0.500" and row[4] == "0.500" and row[7] == "+0.000"  # the first nine columns are unchanged
    assert row[10:16] == ["0.100", "-6.0", "0.180", "-12.0", "+0.080", "-6.0"]
    assert row[-2:] == ["4", "0.2500"]


def test_an_undefined_floor_is_null_in_the_json_and_n_a_in_the_table(separation, capsys, tmp_path, monkeypatch):
    # cues that cover the whole 12 s clip leave no time outside them for the floor
    monkeypatch.setitem(CUES, "short", [(0, 12)])
    (bench.CLIPS_DIR / "short" / "ja.srt").write_text("1\n00:00:00,000 --> 00:00:12,000\nう\n", encoding="utf-8")
    code, out = run(separation, capsys, "--clips", "short")

    short = report_of(tmp_path)["clips"]["short"]
    assert code == 0
    assert short["leakage_floor"] is None and short["voice_leakage"] == 0.0
    assert short["voice_rms_in_cues_db"] == pytest.approx(-6.02, abs=0.01)
    assert table_row(out, "short")[7:9] == ["n/a", "-6.0"]


def test_a_run_without_the_seam_flag_keeps_its_structure_and_only_gains_the_new_keys(separation, capsys, tmp_path):
    run(separation, capsys)

    row = report_of(tmp_path)["clips"]["long"]
    assert [
        key for key in row
        if key not in ("leakage_floor", "voice_rms_in_cues_db", *separation_bench.REFERENCE_METRICS, *separation_bench.LOSS_SPLIT_KEYS)
    ] == [
        "audio_seconds", "cues", "cue_seconds", "mix_speech_in_cues", "voice_leakage", "rms_ratio_db", "music_effects_loss_db",
        "stems", *separation_bench.SEPARATION_STAT_KEYS, "excerpt_start_s", "excerpts",
    ]
    assert "seam" not in row


# --- mix_speech_in_cues: the leakage judge on the original mix ----------------------------------------------------------


def judge_that_hears_the_mix_differently(signal, rate):
    """Speech 5-8 s in the original mix (all of the first cue), but only 5-6 s in the quieted background stem."""
    if len(signal) / rate != SECONDS["long"]:
        return []
    return [(5.0, 8.0)] if np.array_equal(signal, mix_of("long")) else [(5.0, 6.0)]


def test_mix_speech_in_cues_is_the_leakage_judge_run_on_the_mix_beside_voice_leakage_in_json_and_table(
    separation, capsys, tmp_path, monkeypatch
):
    monkeypatch.setattr(separation_metrics, "silero_speech_spans", judge_that_hears_the_mix_differently)
    code, out = run(separation, capsys)

    report = report_of(tmp_path)
    long, short = report["clips"]["long"], report["clips"]["short"]
    assert code == 0
    # 3 s of mix speech in the 5 s of cues; 1 s in the background stem
    assert long["mix_speech_in_cues"] == pytest.approx(0.6)
    assert long["voice_leakage"] == pytest.approx(0.2)
    assert short["mix_speech_in_cues"] == 0.0 and report["total"]["mix_speech_in_cues"] == pytest.approx(0.3)
    assert table_row(out, "long")[3:5] == ["0.200", "0.600"] and table_row(out, "TOTAL")[3:5] == ["0.100", "0.300"]
    assert "mix_speech:" in out


def test_mix_speech_in_cues_equals_the_voice_leakage_definition_applied_to_the_mix():
    mix = np.random.default_rng(5).uniform(-1, 1, (20 * RATE, 2)).astype(np.float32)
    cues = [(2.0, 6.0), (10.0, 12.0)]

    def judge(signal, rate):
        return [(4.0, 11.0)]

    # 2 s of 4 s of the first cue and 1 s of 2 s of the second: 3 s of 6 s
    assert separation_metrics.mix_speech_in_cues(mix, RATE, cues, vad=judge) == pytest.approx(0.5)
    assert separation_metrics.mix_speech_in_cues(mix, RATE, cues, vad=judge) == separation_metrics.voice_leakage(
        mix, RATE, cues, vad=judge
    )


def test_mix_speech_in_cues_is_none_without_cues_and_the_judge_gets_the_mix_itself():
    mix = np.zeros((5 * RATE, 1), dtype=np.float32)
    seen = []

    def judge(signal, rate):
        seen.append((signal, rate))
        return []

    assert separation_metrics.mix_speech_in_cues(mix, RATE, [], vad=judge) is None
    assert separation_metrics.mix_speech_in_cues(mix, RATE, [(1.0, 2.0)], vad=judge) == 0.0
    assert seen and seen[-1][0] is mix and seen[-1][1] == RATE


def test_the_mix_is_judged_once_per_clip_also_with_a_seam_comparison(separation, capsys, monkeypatch):
    mix, judged = mix_of("long"), []

    def judge(signal, rate):
        judged.append(np.array_equal(signal, mix))
        return []

    monkeypatch.setattr(separation_metrics, "silero_speech_spans", judge)
    run(separation, capsys, *SEAM_FLAGS, "--clips", "long")

    assert judged.count(True) == 1  # the mix once, although the seam comparison scores two more stems
    # the row's background, its music and its effects stem, and the one-part and parted background of the seam block
    assert judged.count(False) == 5


def test_a_total_without_mix_speech_in_an_older_clip_row_is_n_a():
    row = {
        "audio_seconds": 10.0, "cues": 1, "voice_leakage": 0.1, "rms_ratio_db": -3.0, "music_effects_loss_db": -120.0,
        "leakage_floor": 0.0, "voice_rms_in_cues_db": -6.0, "wall_seconds": 1.0, "peak_vram_reserved_gib": None,
        "peak_vram_allocated_gib": None, "peak_rss_gib": 1.0,
    }
    assert separation_bench.separation_total({"old": row})["mix_speech_in_cues"] is None


# --- per-stem metrics: background, music and effects against the mix ------------------------------------------------------

def stem_table_row(out, clip, stem):
    """The row of `stem` of `clip` in the per-stem table (after its heading line)."""
    lines = out.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("per stem"))
    return next(
        line.split() for line in lines[start:] if line.split()[:2] == [clip, stem]
    )


def test_the_worker_is_told_to_write_the_raw_stems_to_a_folder_next_to_the_result_file(separation, capsys, tmp_path):
    run(separation, capsys)

    assert sorted(separation["stems_dirs"]) == [Path("res/stems/long"), Path("res/stems/short")]  # relative to the cwd
    for clip in ("long", "short"):
        assert sorted(path.name for path in (tmp_path / "res" / "stems" / clip).iterdir()) == ["effects.wav", "music.wav"]


def test_the_parted_run_of_a_seam_comparison_does_not_write_stems(separation, capsys, tmp_path):
    run(separation, capsys, *SEAM_FLAGS)

    assert len(separation["worker_calls"]) == 4 and len(separation["stems_dirs"]) == 2


def test_each_stem_has_rms_in_cues_against_the_mix_and_leakage_in_the_json(separation, capsys, tmp_path):
    code, _ = run(separation, capsys)

    clips = report_of(tmp_path)["clips"]
    assert code == 0
    # music and effects are each half of the background: 6 dB below its -20 dB in the cues
    for stem, rms in (("background", -20.0), ("music", -26.02), ("effects", -26.02)):
        assert clips["long"]["stems"][stem]["rms_in_cues_db"] == pytest.approx(rms, abs=0.01)
        assert clips["short"]["stems"][stem]["rms_in_cues_db"] == pytest.approx(rms, abs=0.01)
    # the fake judge hears speech in 5-7.5 s of the long clip's 5 s of cues in every stem, and none in the short clip
    for stem in ("background", "music", "effects"):
        assert clips["long"]["stems"][stem]["leakage"] == pytest.approx(0.5)
        assert clips["short"]["stems"][stem]["leakage"] == 0.0
    # the background entry repeats the row's own metrics
    assert clips["long"]["stems"]["background"] == {
        "rms_in_cues_db": clips["long"]["rms_ratio_db"], "leakage": clips["long"]["voice_leakage"],
    }


def test_the_total_has_the_mean_of_each_stem_over_the_clips(separation, capsys, tmp_path):
    run(separation, capsys)

    stems = report_of(tmp_path)["total"]["stems"]
    assert stems["music"]["rms_in_cues_db"] == pytest.approx(-26.02, abs=0.01)
    assert stems["effects"]["leakage"] == pytest.approx(0.25)  # (0.5 + 0.0) / 2


def test_the_block_shows_the_per_stem_values_with_the_total(separation, capsys):
    _, out = run(separation, capsys)

    assert stem_table_row(out, "long", "background")[2:] == ["-20.0", "0.500"]
    assert stem_table_row(out, "long", "music")[2:] == ["-26.0", "0.500"]
    assert stem_table_row(out, "short", "effects")[2:] == ["-26.0", "0.000"]
    assert stem_table_row(out, "TOTAL", "music")[2:] == ["-26.0", "0.250"]
    assert "absent = the stem was not written" in out


def test_stems_the_worker_did_not_write_are_absent_not_a_crash(separation, capsys, tmp_path):
    separation["no_raw_stems"] = True  # an older worker, or a model without separate stems
    code, out = run(separation, capsys)

    report = report_of(tmp_path)
    assert code == 0 and "status: ok" in out
    absent = {"rms_in_cues_db": "absent", "leakage": "absent"}
    for clip in ("long", "short"):
        stems = report["clips"][clip]["stems"]
        assert stems["music"] == absent and stems["effects"] == absent
        assert stems["background"]["leakage"] is not None  # the background stem is always there
    assert report["total"]["stems"]["music"] == absent
    assert stem_table_row(out, "long", "music")[2:] == ["absent", "absent"]
    assert stem_table_row(out, "TOTAL", "effects")[2:] == ["absent", "absent"]
    assert separation["vad"].count((30.0, RATE)) == 2  # only background and mix are judged, nothing for missing stems


def test_a_stem_of_another_rate_or_that_cannot_be_read_is_absent(tmp_path):
    folder = tmp_path / "stems"
    folder.mkdir()
    soundfile.write(str(folder / "music.wav"), np.zeros((RATE, 2), dtype=np.float32), RATE * 2, subtype="FLOAT")
    (folder / "effects.wav").write_bytes(b"not a wav")

    assert separation_bench.read_raw_stems(folder, RATE) == {}
    assert separation_bench.read_raw_stems(tmp_path / "nowhere", RATE) == {}


def test_a_stem_with_another_channel_count_than_the_mix_is_absent(monkeypatch):
    monkeypatch.setattr(separation_metrics, "silero_speech_spans", lambda signal, rate: [])
    mix = np.ones((10 * RATE, 2), dtype=np.float32)
    background = {"rms_ratio_db": -3.0, "voice_leakage": 0.1}
    raw = {"music": np.ones((10 * RATE, 1), dtype=np.float32), "effects": mix * 0.5}

    stems = separation_bench.per_stem_metrics(background, raw, mix, RATE, [(1.0, 5.0)])

    assert stems["music"] == {"rms_in_cues_db": "absent", "leakage": "absent"}
    assert stems["effects"]["rms_in_cues_db"] == pytest.approx(-6.02, abs=0.01)
    assert stems["background"] == {"rms_in_cues_db": -3.0, "leakage": 0.1}


def test_a_result_row_of_an_older_run_without_stems_still_renders_and_totals():
    row = {
        "audio_seconds": 10.0, "cues": 1, "voice_leakage": 0.1, "rms_ratio_db": -3.0, "music_effects_loss_db": -120.0,
        "leakage_floor": 0.0, "voice_rms_in_cues_db": -6.0, "wall_seconds": 1.0, "peak_vram_reserved_gib": None,
        "peak_vram_allocated_gib": None, "peak_rss_gib": 1.0,
    }
    total = separation_bench.separation_total({"old": row})
    assert total["stems"]["music"] == {"rms_in_cues_db": "absent", "leakage": "absent"}
    assert separation_bench.stem_rows("old", row.get("stems")) == []  # nothing to show for the row itself


def add_references(tmp_path, name, rate=RATE):
    """True stems for a faked clip: the speech is the voice stem plus noise 20 dB below it, the background is the stem scaled."""
    folder = tmp_path / "clips" / name
    voice = mix_of(name) * 0.5
    noise = 0.05 * np.random.default_rng(99).uniform(-1, 1, voice.shape)  # a tenth of the voice's amplitude
    soundfile.write(str(folder / "reference-speech.wav"), (voice + noise).astype(np.float32), rate, subtype="FLOAT")
    soundfile.write(str(folder / "reference-background.wav"), 3 * background_of(name, CUES[name]), rate, subtype="FLOAT")
    (folder / "metadata.json").write_text(json.dumps(
        {"references": {"speech": "reference-speech.wav", "background": "reference-background.wav"}}
    ))


def test_a_clip_with_references_reports_the_three_values_in_the_json_and_the_table(separation, capsys, tmp_path):
    add_references(tmp_path, "short")

    code, out = run(separation, capsys)

    clips = report_of(tmp_path)["clips"]
    assert code == 0
    assert clips["short"]["si_sdr_voice_db"] == pytest.approx(20.0, abs=0.5)  # the reference is the voice plus 20 dB SNR noise
    assert clips["short"]["si_sdr_background_db"] == separation_metrics.DB_CEIL  # a scaled copy of the background
    # the background is 0.1 x the mix inside the cues (2 of 12 s) and the mix outside them; the speech is 0.5 x the mix
    assert clips["short"]["speech_in_background_db"] == pytest.approx(20 * math.log10((0.1 * 2 / 12 + 10 / 12) / 0.5), abs=0.3)
    assert [clips["long"][key] for key in separation_bench.REFERENCE_METRICS] == [None] * 3
    header = next(line for line in out.splitlines() if line.startswith("clip "))
    assert header.split("  ")[-3:] == ["SI-SDR voice dB", "SI-SDR bg dB", "speech in bg dB"]
    assert table_row(out, "long")[-3:] == ["n/a"] * 3
    assert table_row(out, "short")[-3:-1] == ["20.0", "120.0"]
    assert float(table_row(out, "short")[-1]) == pytest.approx(clips["short"]["speech_in_background_db"], abs=0.05)
    total = report_of(tmp_path)["total"]
    assert total["si_sdr_background_db"] == separation_metrics.DB_CEIL and total["si_sdr_voice_db"] == pytest.approx(20.0, abs=0.5)


def test_clips_without_references_have_null_values_and_the_table_is_unchanged(separation, capsys, tmp_path):
    _, out = run(separation, capsys)

    clips = report_of(tmp_path)["clips"]
    assert [clips["long"][key] for key in separation_bench.REFERENCE_METRICS] == [None] * 3
    assert report_of(tmp_path)["total"]["speech_in_background_db"] is None
    assert "SI-SDR" not in out
    assert table_row(out, "long")[:12] == ["long", "30.0", "2", "0.500", "0.500", "-20.0", "-120.0", "0.000", "-6.0", "12.5", "n/a", "2.00"]


def test_a_reference_at_another_sample_rate_fails_the_clip_with_a_message(separation, capsys, tmp_path):
    add_references(tmp_path, "short", rate=2 * RATE)

    run(separation, capsys)

    report = report_of(tmp_path)
    assert list(report["clips"]) == ["long"]
    assert "reference-speech.wav has 2000 Hz" in report["failed"]["short"]
