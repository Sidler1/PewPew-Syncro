import json
import types
import wave
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
import soundfile
from test_bench import fake_meter, offload_meter

from pewpew_syncro import pipeline as pipeline_module
from pewpew_syncro import tools
from pewpew_syncro.benchmarks import (
    bench,
    report_common,
    separation_bench,
    separation_metrics,
)
from pewpew_syncro.config import Config
from pewpew_syncro.steps import asr, ffmpeg, sections, translate
from pewpew_syncro.steps.base import (
    DecodeCounts,
    PipelineContext,
    Segment,
    TranslateStats,
)

STEPS = ["extract_audio", "transcribe", "write_source_srt", "translate", "write_srt", "mux_subtitles"]
REFERENCE_KEYS = {"cer", "chrf", "cer_comparable", "timing", "unmatched_cues", "vocalization"}


@pytest.fixture
def episode(tmp_path, monkeypatch):
    """A video file and the real pipeline with ffmpeg, the models, Ollama and the machine probes faked."""

    def run_ffmpeg(args):
        out = Path(args[-1])
        if out.suffix != ".wav":
            out.write_bytes(b"mkv")
            return
        with wave.open(str(out), "wb") as audio:  # 10 s
            audio.setnchannels(1)
            audio.setsampwidth(2)
            audio.setframerate(1000)
            audio.writeframes(b"\0\0" * 10_000)

    def translated(self, context):
        lines = [replace(segment, text="Hallo") for segment in context.segments]
        return replace(context, translated_segments=lines, translate_stats=TranslateStats(1, 0, 0, 1))

    for name in ("check_ffmpeg", "check_asr_model", "check_ollama", "free_ollama_vram"):
        monkeypatch.setattr(pipeline_module, name, lambda *args: "ffmpeg")
    monkeypatch.setattr(ffmpeg, "check_ffmpeg", lambda: "ffmpeg")
    monkeypatch.setattr(ffmpeg, "probe_listing", lambda *args: "")
    monkeypatch.setattr(ffmpeg, "run_ffmpeg", run_ffmpeg)
    monkeypatch.setattr(sections, "check_ffmpeg", lambda: "ffmpeg")
    monkeypatch.setattr(sections, "read_chapters", lambda *args: {"chapters": []})
    monkeypatch.setattr(asr, "_read_audio", lambda path: [0.0] * (asr.SAMPLE_RATE * 10))
    monkeypatch.setattr(asr, "_speech_spans", lambda audio, config: [(1.0, 4.0)])
    monkeypatch.setattr(asr, "select_device", lambda requested: "cpu")
    monkeypatch.setattr(asr, "_load_asr", lambda config, device: object())
    monkeypatch.setattr(asr, "_transcribe", lambda *args: [Segment(1.0, 4.0, "こんにちは")])
    monkeypatch.setattr(asr, "release_gpu_memory", lambda: None)
    monkeypatch.setattr(translate.Translate, "run", translated)
    monkeypatch.setattr(bench, "CLIPS_DIR", tmp_path / "no-clips")  # no clip, so no reference
    monkeypatch.setattr(bench, "vram_meter", fake_meter({"transcribe": 5 * bench.GIB, "translate": 6 * bench.GIB}))
    monkeypatch.setattr(bench, "collect_system_info", lambda host=None, ollama=True: {})
    monkeypatch.setattr(bench, "backend_info", lambda config: {})
    video = tmp_path / "ep01.mp4"
    video.write_bytes(b"video")
    return video


def run_episode(video, capsys, *args):
    code = bench.main(["--episode", str(video), "--output", str(video.parent / "out.json"), *args])
    return code, capsys.readouterr().out


def reports_in(block):
    return [json.loads(line) for line in block.splitlines() if line.startswith('{"timestamp"')]


def keys_of(value):
    if not isinstance(value, dict):
        return set()
    return set(value).union(*(keys_of(item) for item in value.values()))


def test_both_presets_run_the_whole_pipeline_without_references(episode, capsys):
    code, out = run_episode(episode, capsys)
    assert code == 0
    assert "status: ok" in out
    assert [report["settings"]["preset"] for report in reports_in(out)] == ["fast", "best"]
    for preset in ("fast", "best"):
        folder = episode.parent / f"out-{preset}"
        assert {"ep01.ja.srt", "ep01.de.srt", "ep01.de.mkv"} <= {path.name for path in folder.iterdir()}
        assert "こんにちは" in (folder / "ep01.ja.srt").read_text(encoding="utf-8")
        assert "Hallo" in (folder / "ep01.de.srt").read_text(encoding="utf-8")
        report = json.loads((episode.parent / f"out-{preset}.json").read_text(encoding="utf-8"))
        assert list(report["total"]["steps"]) == STEPS


def test_the_report_has_runtimes_and_memory_but_no_scores(episode, capsys):
    code, out = run_episode(episode, capsys, "--preset", "fast")
    assert code == 0
    assert "CER" not in out and "chrF" not in out
    (report,) = reports_in(out)
    assert not REFERENCE_KEYS & keys_of(report)
    assert (report["mode"], report["episode"]) == ("episode", "ep01.mp4")
    total = report["total"]
    assert report["clips"] == {"ep01": total}
    assert total["audio_seconds"] == 10.0
    assert total["seconds"] >= 0 and "total" in total["realtime"]
    assert all("seconds" in step and "vram_gib" in step for step in total["steps"].values())
    assert [total["steps"][name]["vram_gib"] for name in ("transcribe", "translate")] == [5.0, 6.0]
    assert report["offload"] is False and total["steps"]["translate"]["offload"] is False
    rows = [line.split() for line in out.splitlines()]
    summary = next(i for i, line in enumerate(rows) if line[:2] == ["Preset", "audio_s"])
    assert "rt_total" in rows[summary]
    assert (rows[summary + 1][:2], rows[summary + 1][-3:]) == (["fast", "10.0"], ["5.00", "6.00", "no"])
    assert [row[1] for row in rows if row[:1] == ["ep01"] and row[1:2] and row[1] in (*STEPS, "total")] == [*STEPS, "total"]


def test_the_report_has_the_asr_counts(episode, capsys, monkeypatch):
    loaded = types.SimpleNamespace(decode_counts=DecodeCounts(2, 3, 1))
    monkeypatch.setattr(asr, "_load_asr", lambda config, device: loaded)
    code, out = run_episode(episode, capsys, "--preset", "fast")
    assert code == 0
    (report,) = reports_in(out)
    assert report["total"]["asr_counts"] == {
        "vad_windows": 1, "vad_window_seconds": 3.0, "windows_decoded": 2, "generate_attempts": 3, "fallback_windows": 1,
    }
    assert ["ep01", "1", "3.0", "2", "3", "1"] in [line.split() for line in out.splitlines()]


@pytest.mark.parametrize(("extra", "code"), [([], 0), (["--fail-over-limit"], 1)])
@pytest.mark.parametrize("meter", [fake_meter({"transcribe": 9 * bench.GIB}), offload_meter(10, 6)], ids=["limit", "offload"])
def test_fail_over_limit_fails_the_episode_run(episode, capsys, monkeypatch, meter, extra, code):
    monkeypatch.setattr(bench, "vram_meter", meter)
    exit_code, out = run_episode(episode, capsys, "--preset", "fast", *extra)
    assert exit_code == code
    (report,) = reports_in(out)
    assert report["over_limit"] or report["offload"]
    assert "Warning:" in out


def test_a_failing_step_is_reported_as_a_failed_episode(episode, capsys, monkeypatch):
    def broken(self, context):
        raise translate.TranslationError("model gone")

    monkeypatch.setattr(translate.Translate, "run", broken)
    code, out = run_episode(episode, capsys, "--preset", "fast")
    assert code == 1
    assert "status: completed with failed clips" in out
    assert "failed fast/ep01: model gone" in out
    assert reports_in(out)[0]["total"] is None


@pytest.mark.parametrize(
    "other",
    [
        ["--asr-only"], ["--translate-only"], ["--glossary"], ["--clips", "a"],
        ["--vad-only", "--glossary"], ["--vad-only", "--clips", "a"], ["--vad-only", "--asr-only"], ["--vad-only", "--translate-only"],
    ],
)
def test_episode_excludes_the_clip_options(episode, capsys, other):
    with pytest.raises(SystemExit) as stopped:
        run_episode(episode, capsys, *other)
    assert stopped.value.code == 2
    assert "--episode" in capsys.readouterr().err


def test_episode_still_refuses_no_vad_with_vad_only(episode, capsys):
    with pytest.raises(SystemExit) as stopped:
        run_episode(episode, capsys, "--vad-only", "--no-vad")
    assert stopped.value.code == 2
    assert "--no-vad cannot be used with --vad-only" in capsys.readouterr().err


def test_episode_vad_only_needs_an_existing_file(tmp_path, capsys):
    with pytest.raises(SystemExit) as stopped:
        bench.main(["--episode", str(tmp_path / "none.mkv"), "--vad-only"])
    assert stopped.value.code == 2
    assert "file not found" in capsys.readouterr().err


@pytest.fixture
def vad_episode(episode, monkeypatch):
    """The episode fixture where only the extraction and the VAD may run, with three spans at 1-2, 3-4 and 8-9 s."""

    def forbidden(name):
        def fail(*args, **kwargs):
            raise AssertionError(f"{name} must not run in a VAD sweep")

        return fail

    monkeypatch.setattr(asr, "_speech_spans", lambda audio, config: [(1.0, 2.0), (3.0, 4.0), (8.0, 9.0)])
    monkeypatch.setattr(asr, "_load_asr", forbidden("loading Whisper"))
    monkeypatch.setattr(asr, "_transcribe", forbidden("transcribe"))
    monkeypatch.setattr(translate.Translate, "run", forbidden("translate"))
    monkeypatch.setattr(bench, "benchmark_episode", forbidden("the episode pipeline"))
    monkeypatch.setattr(tools, "ollama_version", forbidden("Ollama"))
    monkeypatch.setattr(report_common, "REPO_ROOT", episode.parent)
    return episode


def test_episode_vad_only_sweeps_the_vad_with_one_row_per_gap_and_no_references(vad_episode, capsys):
    code, out = run_episode(vad_episode, capsys, "--vad-only", "--vad-merge-gap-s", "0", "1.5", "5")
    assert code == 0
    report = json.loads((vad_episode.parent / "out.json").read_text(encoding="utf-8"))
    assert (report["mode"], report["episode"], list(report["clips"])) == ("vad_only", "ep01.mp4", ["ep01"])
    rows = report["clips"]["ep01"]
    assert [(r["vad_merge_gap_s"], r["spans"], r["span_seconds"], r["audio_seconds"]) for r in rows] == [
        (0.0, 3, 3.0, 10.0), (1.5, 2, 4.0, 10.0), (5.0, 1, 8.0, 10.0),
    ]
    assert all(r["cues"] is None and r["cues_without_span"] is None and r["annotation"] is None for r in rows)
    assert report["skipped"] == {} and report["failed"] == {}
    assert out.startswith(bench.BLOCK_START) and out.strip().endswith(bench.BLOCK_END)
    assert "mode: VAD only (CPU, no ASR, no translation)" in out and "episode: ep01.mp4" in out
    table = [line.split() for line in out.splitlines() if line.startswith("ep01 ")]
    assert [row[4:] for row in table] == [["0", "n/a", "n/a", "3", "3.0", "10.0"], ["1.5", "n/a", "n/a", "2", "4.0", "10.0"], ["5", "n/a", "n/a", "1", "8.0", "10.0"]]
    assert json.loads(out.strip().splitlines()[-2]) == report


def test_episode_vad_only_shows_no_absolute_path(vad_episode, capsys):
    code, out = run_episode(vad_episode, capsys, "--vad-only")
    assert code == 0
    assert str(vad_episode.parent) not in out
    assert str(vad_episode.parent) not in (vad_episode.parent / "out.json").read_text(encoding="utf-8")
    assert "Results: out.json" in out


def test_episode_vad_only_reports_a_failing_extraction_and_exits_1(vad_episode, capsys, monkeypatch):
    def unreadable(path):
        raise OSError(f"cannot read {vad_episode}")

    monkeypatch.setattr(asr, "_read_audio", unreadable)
    code, out = run_episode(vad_episode, capsys, "--vad-only")
    assert code == 1
    assert "failed ep01: cannot read ep01.mp4" in out
    assert str(vad_episode.parent) not in out


# --- skip ranges --------------------------------------------------------------------------------------------------

# An opening chapter at 0-2.5 s and an ending chapter at 8.5-10 s of the 10 s episode.
CHAPTERS = {
    "chapters": [
        {"start_time": "0", "end_time": "2.5", "tags": {"title": "OP"}},
        {"start_time": "2.5", "end_time": "8.5", "tags": {"title": "Part A"}},
        {"start_time": "8.5", "end_time": "10", "tags": {"title": "Ending"}},
    ]
}
SKIP = {
    "ranges": [
        {"kind": "opening", "source": "chapter", "start": 0.0, "end": 2.5},
        {"kind": "ending", "source": "chapter", "start": 8.5, "end": 10.0},
    ],
    "removed_seconds": 4.0,
}
SKIP_LINE = "skip ranges ep01: opening chapter 0.0-2.5 s, ending chapter 8.5-10.0 s; removed 4.0 s"


def test_episode_vad_only_applies_the_chapter_detector_of_the_pipeline_and_records_the_ranges(vad_episode, capsys, monkeypatch):
    monkeypatch.setattr(sections, "read_chapters", lambda *args: CHAPTERS)
    code, out = run_episode(vad_episode, capsys, "--vad-only", "--vad-merge-gap-s", "0")
    assert code == 0
    report = json.loads((vad_episode.parent / "out.json").read_text(encoding="utf-8"))
    (row,) = report["clips"]["ep01"]
    # 1-2 s lies inside the opening, 8-9 s is cut to 8-8.5 s by the ending; 3-4 s stays.
    assert (row["spans"], row["span_seconds"]) == (2, 1.5)
    assert report["skip"] == {"ep01": SKIP}
    assert SKIP_LINE in out.splitlines()
    assert json.loads(out.strip().splitlines()[-2]) == report
    assert str(vad_episode.parent) not in out


def test_episode_vad_only_without_chapters_records_no_ranges(vad_episode, capsys):
    code, out = run_episode(vad_episode, capsys, "--vad-only", "--vad-merge-gap-s", "0")
    report = json.loads((vad_episode.parent / "out.json").read_text(encoding="utf-8"))
    assert code == 0
    assert report["skip"] == {"ep01": {"ranges": [], "removed_seconds": 0.0}}
    assert "skip ranges ep01: none; removed 0.0 s" in out.splitlines()


def test_the_episode_run_records_the_skip_ranges_in_the_block_and_the_json(episode, capsys, monkeypatch):
    monkeypatch.setattr(sections, "read_chapters", lambda *args: CHAPTERS)
    code, out = run_episode(episode, capsys, "--preset", "fast")
    assert code == 0
    (report,) = reports_in(out)
    assert report["total"]["skip"] == SKIP and report["clips"]["ep01"]["skip"] == SKIP
    saved = json.loads((episode.parent / "out.json").read_text(encoding="utf-8"))
    assert saved["total"]["skip"] == SKIP
    assert SKIP_LINE in out.splitlines()


def test_the_episode_run_without_chapters_records_no_ranges(episode, capsys):
    code, out = run_episode(episode, capsys, "--preset", "fast")
    (report,) = reports_in(out)
    assert code == 0
    assert report["total"]["skip"] == {"ranges": [], "removed_seconds": 0.0}
    assert "skip ranges ep01: none; removed 0.0 s" in out.splitlines()


def test_a_missing_episode_file_is_a_usage_error(tmp_path, capsys):
    with pytest.raises(SystemExit) as stopped:
        bench.main(["--episode", str(tmp_path / "none.mkv")])
    assert stopped.value.code == 2
    assert "file not found" in capsys.readouterr().err


# --- voice separation stats ---------------------------------------------------------------------------------------

SEPARATION_STATS = {
    "wall_seconds": 394.62, "extract_seconds": 2.5, "model_seconds": 385.0, "mix_seconds": 7.1,
    "peak_vram_reserved_gib": 0.97, "peak_vram_allocated_gib": 0.71, "peak_rss_gib": 10.26,
}


@pytest.fixture
def separating(episode, tmp_path, monkeypatch):
    """The episode fixture with the separation worker faked by a script that writes the stems and prints `stdout`."""
    from test_separation import WRITES_STEMS, write_fake_python

    from pewpew_syncro import separation

    def install(stdout: str):
        write_fake_python(tmp_path / "env", WRITES_STEMS + f"printf '%s\\n' '{stdout}'\n")

    monkeypatch.setattr(pipeline_module, "check_separation", lambda config: None)
    monkeypatch.setattr(separation, "ENV_DIR", tmp_path / "env")
    monkeypatch.setattr(separation, "ensure_models", lambda: tmp_path / "models")
    monkeypatch.setattr(separation, "check_ffmpeg", lambda: "ffmpeg")
    return episode, install


def test_the_report_and_json_have_the_separation_stats_with_separate_voice(separating, capsys):
    episode, install = separating
    install(json.dumps(SEPARATION_STATS))

    code, out = run_episode(episode, capsys, "--preset", "fast", "--separate-voice", "--separation-extra", "cpu")

    assert code == 0
    (report,) = reports_in(out)
    assert report["settings"]["separate_voice"] is True
    assert report["total"]["separation"] == SEPARATION_STATS
    assert report["clips"]["ep01"]["separation"] == SEPARATION_STATS
    assert list(report["total"]["steps"]) == [*STEPS, "separate_voice", "add_background_track"]
    saved = json.loads((episode.parent / "out.json").read_text(encoding="utf-8"))
    assert saved["total"]["separation"] == SEPARATION_STATS
    rows = [line.split() for line in out.splitlines()]
    header = next(i for i, row in enumerate(rows) if row[:4] == ["clip", "total", "s", "extract"])
    assert rows[header + 1] == ["ep01", "394.6", "2.5", "385.0", "7.1", "0.97", "0.71", "10.26"]


def worker_call(tmp_path):
    """The one argument list the fake separation worker was started with."""
    from test_separation import calls_of

    (call,) = calls_of(tmp_path / "env" / "bin" / "python")
    return call


def test_an_inference_batch_size_reaches_the_worker_and_the_settings_of_the_episode_run(separating, tmp_path, capsys):
    episode, install = separating
    install(json.dumps(SEPARATION_STATS))

    code, out = run_episode(episode, capsys, "--preset", "fast", "--separate-voice", "--separation-extra", "cpu", "--inference-batch-size", "1")

    assert code == 0
    call = worker_call(tmp_path)
    assert call[-4:-2] == ["--inference-batch-size", "1"] and call[-2] == "--stems-dir"
    assert call.count("--inference-batch-size") == 1
    (report,) = reports_in(out)
    assert report["settings"]["inference_batch_size"] == 1
    saved = json.loads((episode.parent / "out.json").read_text(encoding="utf-8"))
    assert saved["settings"]["inference_batch_size"] == 1


def test_the_model_and_the_batch_size_of_the_episode_run_both_reach_the_worker_and_the_json(separating, tmp_path, capsys, monkeypatch):
    from pewpew_syncro import separation

    episode, install = separating
    install(json.dumps(SEPARATION_STATS))
    monkeypatch.setattr(separation, "require_models", lambda model: tmp_path / "models")

    code, out = run_episode(
        episode, capsys, "--preset", "best", "--separate-voice", "--separation-extra", "cpu",
        "--separation-model", "bandit-v2-multi", "--inference-batch-size", "1",
    )

    assert code == 0
    call = worker_call(tmp_path)
    assert call[call.index("--separation-model") + 1] == "bandit-v2-multi"
    assert call[call.index("--inference-batch-size") + 1] == "1"
    (report,) = reports_in(out)
    assert (report["settings"]["separation_model"], report["settings"]["inference_batch_size"]) == ("bandit-v2-multi", 1)


def test_without_an_inference_batch_size_the_worker_command_and_the_settings_are_as_before(separating, tmp_path, capsys):
    episode, install = separating
    install(json.dumps(SEPARATION_STATS))

    code, out = run_episode(episode, capsys, "--preset", "fast", "--separate-voice", "--separation-extra", "cpu")

    assert code == 0
    call = worker_call(tmp_path)
    assert "--inference-batch-size" not in call and call[-2] == "--stems-dir"  # the stems folder stays the last pair
    (report,) = reports_in(out)
    assert "inference_batch_size" not in report["settings"] and report["settings"]["separation_model"] == "bandit-plus"
    saved = json.loads((episode.parent / "out.json").read_text(encoding="utf-8"))
    assert "inference_batch_size" not in saved["settings"]


def test_the_batch_size_of_an_episode_run_needs_the_voice_separation(episode, capsys):
    with pytest.raises(SystemExit) as stopped:
        bench.main(["--episode", str(episode), "--inference-batch-size", "2"])

    assert stopped.value.code == 2
    assert "--inference-batch-size needs --separation, or --episode with --separate-voice" in capsys.readouterr().err


@pytest.mark.parametrize("value", ["0", "-3", "two"])
def test_an_unusable_batch_size_is_refused_for_the_episode_run_too(episode, capsys, value):
    with pytest.raises(SystemExit) as stopped:
        bench.main(["--episode", str(episode), "--separate-voice", "--inference-batch-size", value])

    assert stopped.value.code == 2 and "--inference-batch-size" in capsys.readouterr().err


def test_the_seams_of_the_worker_are_in_the_json_and_in_a_background_row_of_the_report(separating, capsys):
    episode, install = separating
    seams = {"voice": [], "background": [{"seam_s": 297.5, "disagreement_db": -31.2, "max_abs_diff": 0.0412}]}
    install(json.dumps({**SEPARATION_STATS, "seams": seams}))

    code, out = run_episode(episode, capsys, "--preset", "fast", "--separate-voice", "--separation-extra", "cpu")

    assert code == 0
    (report,) = reports_in(out)
    assert report["clips"]["ep01"]["separation"] == {**SEPARATION_STATS, "seams": seams}
    saved = json.loads((episode.parent / "out.json").read_text(encoding="utf-8"))
    assert saved["total"]["separation"]["seams"] == seams
    assert any(line.startswith("seams ep01 (background): -31.2@297.5s dB; max -31.2 dB at 297.5 s") for line in out.splitlines())


def test_the_report_has_no_separation_without_separate_voice(episode, capsys):
    code, out = run_episode(episode, capsys, "--preset", "fast")

    assert code == 0
    (report,) = reports_in(out)
    assert "separation" not in keys_of(report) and "voice separation" not in out


@pytest.mark.parametrize("stdout", ["", "no json here"], ids=["missing", "garbled"])
def test_missing_or_garbled_separation_stats_show_n_a_and_do_not_fail_the_episode(separating, capsys, stdout):
    episode, install = separating
    install(stdout)

    code, out = run_episode(episode, capsys, "--preset", "fast", "--separate-voice", "--separation-extra", "cpu")

    assert code == 0
    (report,) = reports_in(out)
    assert "separation" in report["total"] and report["total"]["separation"] is None
    assert "status: ok" in out
    rows = [line.split() for line in out.splitlines()]
    header = next(i for i, row in enumerate(rows) if row[:4] == ["clip", "total", "s", "extract"])
    assert rows[header + 1] == ["ep01", *["n/a"] * 7]


@pytest.mark.parametrize("flag", [["--separate-voice"], ["--separation-extra", "cpu"]])
def test_the_separation_options_need_an_episode(capsys, flag):
    with pytest.raises(SystemExit) as stopped:
        bench.main(flag)
    assert stopped.value.code == 2
    assert "need --episode" in capsys.readouterr().err


# --- separation quality against the own ASR cues ------------------------------------------------------------------

QUALITY_RATE = 1000
QUALITY_SECONDS = 30
QUALITY_LABEL = "cues: own ASR transcript, not a reference"
QUALITY_METRICS = ("voice_leakage", "mix_speech_in_cues", "leakage_floor", "rms_ratio_db", "voice_rms_in_cues_db", "music_effects_loss_db")
SPLIT_LOSS_COLUMNS = ("loss_speech_free_db", "loss_speech_free_seconds", "loss_speech_db", "loss_speech_seconds")


def quality_mix(seconds=QUALITY_SECONDS):
    return np.random.default_rng(3).uniform(-1, 1, (seconds * QUALITY_RATE, 2)).astype(np.float32)


def write_quality_stems(config, cues, seconds=QUALITY_SECONDS):
    """The stems of a faked separation: the voice at half the mix, the background quieted by 20 dB inside `cues`."""
    mix = quality_mix(seconds)
    background = mix.copy()
    for start, end in cues:
        background[start * QUALITY_RATE:end * QUALITY_RATE] *= 0.1
    config.output_dir.mkdir(parents=True, exist_ok=True)
    soundfile.write(str(config.voice_path), mix * 0.5, QUALITY_RATE, subtype="FLOAT")
    soundfile.write(str(config.background_path), background, QUALITY_RATE, subtype="FLOAT")


@pytest.fixture
def quality(tmp_path, monkeypatch):
    """The mix re-extraction and the VAD judge faked; returns the context builder of a separated episode."""

    def extract(ffmpeg, source, wav, language, start=None, length=None):
        soundfile.write(str(wav), quality_mix(), QUALITY_RATE, subtype="FLOAT")
        return 1 / 24

    monkeypatch.setattr(separation_bench, "check_ffmpeg", lambda: "ffmpeg")
    monkeypatch.setattr(separation_bench, "extract_track", extract)
    monkeypatch.setattr(separation_metrics, "silero_speech_spans", lambda signal, rate: [(5.0, 7.0)])
    config = Config(input_video=tmp_path / "ep01.mp4", output_dir=tmp_path / "stems", separate_voice=True)

    def context(segments):
        return PipelineContext(config, segments=segments)

    return config, context


def test_the_quality_of_the_stems_is_judged_against_the_merged_own_asr_segments(quality):
    config, context = quality
    write_quality_stems(config, [(5, 9), (10, 12)])
    segments = [Segment(5.0, 8.0, "あ"), Segment(7.0, 9.0, "い"), Segment(10.0, 12.0, "う")]

    result = separation_bench.episode_quality(config.input_video, config, context(segments))

    assert result["not_computed"] is None
    assert (result["cues"], result["cue_seconds"], result["audio_seconds"]) == (2, 6.0, 30.0)
    assert result["voice_leakage"] == pytest.approx(2 / 6)  # speech in 5-7 s of 6 s of cues
    assert result["mix_speech_in_cues"] == pytest.approx(2 / 6)  # the same judge on the mix (the fake finds 5-7 s in both)
    assert result["leakage_floor"] == 0.0  # no speech outside the cues
    assert result["rms_ratio_db"] == pytest.approx(-20.0, abs=0.01)  # background at 0.1 inside the cues
    assert result["voice_rms_in_cues_db"] == pytest.approx(-6.02, abs=0.01)  # voice at 0.5 of the mix
    assert result["music_effects_loss_db"] == separation_metrics.DB_FLOOR  # background equals the mix outside the cues


def test_the_mix_speech_is_the_leakage_judge_run_on_the_mix_and_differs_from_the_leakage_of_the_stem(quality, monkeypatch):
    config, context = quality
    write_quality_stems(config, [(5, 9)])
    mix = quality_mix()
    # the judge hears speech in 5-9 s of the mix (all of the cue) but only in 5-6 s of the quieted background
    monkeypatch.setattr(
        separation_metrics, "silero_speech_spans",
        lambda signal, rate: [(5.0, 9.0)] if np.array_equal(signal, mix) else [(5.0, 6.0)],
    )

    result = separation_bench.episode_quality(config.input_video, config, context([Segment(5.0, 9.0, "あ")]))

    assert result["mix_speech_in_cues"] == pytest.approx(1.0)
    assert result["voice_leakage"] == pytest.approx(0.25)


def test_a_line_the_vad_dropped_counts_as_outside_the_cues_and_raises_the_floor(quality, monkeypatch):
    config, context = quality
    write_quality_stems(config, [(5, 9)])
    monkeypatch.setattr(separation_metrics, "silero_speech_spans", lambda signal, rate: [(10.0, 12.0)])

    result = separation_bench.episode_quality(config.input_video, config, context([Segment(5.0, 9.0, "あ")]))

    assert result["leakage_floor"] == pytest.approx(2 / 26)  # 2 s of speech in the 26 s outside the one cue
    assert result["voice_leakage"] == 0.0


def test_the_result_names_the_cues_and_the_vad_note(quality):
    config, context = quality
    write_quality_stems(config, [(5, 9)])

    result = separation_bench.episode_quality(config.input_video, config, context([Segment(5.0, 9.0, "あ")]))

    assert result["cues_label"] == QUALITY_LABEL
    assert "VAD dropped" in result["vad_note"] and "leakage_floor" in result["vad_note"]


def test_no_asr_segments_give_not_computed_without_a_crash(quality):
    config, context = quality
    write_quality_stems(config, [])

    result = separation_bench.episode_quality(config.input_video, config, context([]))

    assert "no segments" in result["not_computed"]
    assert all(result[key] is None for key in QUALITY_METRICS)
    assert result["cues_label"] == QUALITY_LABEL


@pytest.mark.parametrize("kind", ["voice", "background"])
def test_a_missing_stem_gives_not_computed_naming_it(quality, kind):
    config, context = quality
    write_quality_stems(config, [(5, 9)])
    getattr(config, f"{kind}_path").unlink()

    result = separation_bench.episode_quality(config.input_video, config, context([Segment(5.0, 9.0, "あ")]))

    assert result["not_computed"] == f"the {kind} stem is missing"
    assert all(result[key] is None for key in QUALITY_METRICS)


def test_an_unreadable_stem_or_a_failing_extraction_gives_not_computed(quality, monkeypatch):
    config, context = quality
    write_quality_stems(config, [(5, 9)])
    segments = [Segment(5.0, 9.0, "あ")]
    config.voice_path.write_bytes(b"not a wav")
    assert "failed" in separation_bench.episode_quality(config.input_video, config, context(segments))["not_computed"]

    def broken(*args, **kwargs):
        raise RuntimeError(f"ffmpeg failed on {config.input_video}")

    monkeypatch.setattr(separation_bench, "extract_track", broken)
    result = separation_bench.episode_quality(config.input_video, config, context(segments))
    assert "extracted again" in result["not_computed"] and str(config.input_video) not in result["not_computed"]


@pytest.fixture
def separated(episode, tmp_path, monkeypatch, quality):
    """The episode fixture with a separation step that writes real stems; its ASR segment is 1-4 s of 10 s."""
    from pewpew_syncro import separation

    def run(self, context):
        config = context.config
        write_quality_stems(config, [(1, 4)], seconds=10)
        return replace(context, artifacts={"voice": config.voice_path, "background": config.background_path})

    def extract(ffmpeg, source, wav, language, start=None, length=None):
        soundfile.write(str(wav), quality_mix(10), QUALITY_RATE, subtype="FLOAT")
        return 1 / 24

    monkeypatch.setattr(pipeline_module, "check_separation", lambda config: None)
    monkeypatch.setattr(separation.SeparateVoice, "run", run)
    monkeypatch.setattr(separation_bench, "extract_track", extract)
    monkeypatch.setattr(separation_metrics, "silero_speech_spans", lambda signal, rate: [(1.0, 2.0)])
    return episode


def test_the_block_and_the_json_of_a_separated_episode_have_the_five_metrics_with_the_label(separated, capsys):
    code, out = run_episode(separated, capsys, "--preset", "fast", "--separate-voice", "--separation-extra", "cpu")

    assert code == 0
    (report,) = reports_in(out)
    for section in (report["total"], report["clips"]["ep01"]):
        found = section["separation_quality"]
        assert found["not_computed"] is None and found["cues_label"] == QUALITY_LABEL
        assert (found["cues"], found["cue_seconds"]) == (1, 3.0)
        assert found["voice_leakage"] == pytest.approx(1 / 3)
        assert found["mix_speech_in_cues"] == pytest.approx(1 / 3)  # the fake judge finds 1-2 s in every signal
        assert found["leakage_floor"] == 0.0
        assert found["rms_ratio_db"] == pytest.approx(-20.0, abs=0.01)
        assert found["voice_rms_in_cues_db"] == pytest.approx(-6.02, abs=0.01)
        assert found["music_effects_loss_db"] == separation_metrics.DB_FLOOR
    saved = json.loads((separated.parent / "out.json").read_text(encoding="utf-8"))
    assert saved["total"]["separation_quality"] == report["total"]["separation_quality"]
    assert f"separation quality ({QUALITY_LABEL}" in out
    assert "lines the VAD dropped count as outside the cues" in out
    rows = [line.split() for line in out.splitlines()]
    header = next(i for i, row in enumerate(rows) if row[:3] == ["clip", "cues", "cue"])
    # the split-loss columns follow the five metrics: 7 s outside the cue, all speech-free (the fake finds speech at 1-2 s, in the cue)
    assert rows[header][4:] == [*QUALITY_METRICS, *SPLIT_LOSS_COLUMNS]
    assert rows[header + 1] == ["ep01", "1", "3.0", "0.333", "0.333", "0.000", "-20.0", "-6.0", "-120.0", "-120.0", "7.0", "n/a", "0.0"]


def test_an_episode_whose_stems_cannot_be_judged_is_reported_as_not_computed_and_still_succeeds(separated, capsys, monkeypatch):
    from pewpew_syncro import separation

    def run(self, context):  # no stem on disk
        return context

    monkeypatch.setattr(separation.SeparateVoice, "run", run)
    code, out = run_episode(separated, capsys, "--preset", "fast", "--separate-voice", "--separation-extra", "cpu")

    assert code == 0 and "status: ok" in out
    (report,) = reports_in(out)
    assert report["total"]["separation_quality"]["not_computed"] == "the voice stem is missing"
    assert "separation quality ep01: not computed: the voice stem is missing" in out
    assert f"separation quality ({QUALITY_LABEL}" in out


def test_there_is_no_separation_quality_without_separate_voice(episode, capsys):
    code, out = run_episode(episode, capsys, "--preset", "fast")

    assert code == 0
    (report,) = reports_in(out)
    assert "separation_quality" not in keys_of(report) and "separation quality" not in out


def test_the_episode_worker_writes_the_raw_stems_next_to_the_results_and_each_stem_is_reported(separated, capsys, monkeypatch):
    from pewpew_syncro import separation

    seen = []

    def run(self, context):
        config = context.config
        write_quality_stems(config, [(1, 4)], seconds=10)
        folder = Path(self.worker_args[self.worker_args.index("--stems-dir") + 1])
        seen.append(folder)
        half = quality_mix(10) * 0.5
        soundfile.write(str(folder / "music.wav"), half, QUALITY_RATE, subtype="FLOAT")
        soundfile.write(str(folder / "effects.wav"), half, QUALITY_RATE, subtype="FLOAT")
        return replace(context, artifacts={"voice": config.voice_path, "background": config.background_path})

    monkeypatch.setattr(separation.SeparateVoice, "run", run)
    code, out = run_episode(separated, capsys, "--preset", "fast", "--separate-voice", "--separation-extra", "cpu")

    assert code == 0
    assert [folder.name for folder in seen] == ["stems"] and folder_is_in_results(seen[0], separated)
    (report,) = reports_in(out)
    stems = report["clips"]["ep01"]["separation_quality"]["stems"]
    # the fake judge finds 1-2 s of the 3 s of cues in every stem; the raw stems are half the mix
    assert stems["background"]["rms_in_cues_db"] == pytest.approx(-20.0, abs=0.01)
    for kind in ("music", "effects"):
        assert stems[kind]["rms_in_cues_db"] == pytest.approx(-6.02, abs=0.01)
        assert stems[kind]["leakage"] == pytest.approx(1 / 3)
    assert report["total"]["separation_quality"]["stems"] == stems
    rows = {tuple(line.split()[:2]): line.split()[2:] for line in out.splitlines() if line.startswith("ep01 ")}
    assert rows[("ep01", "music")] == ["-6.0", "0.333"] and rows[("ep01", "background")] == ["-20.0", "0.333"]
    assert "absent = the stem was not written" in out


def folder_is_in_results(folder, episode):
    """The stems folder lies in the per-preset results folder next to the result file (out-fast)."""
    return folder.parent == episode.parent / "out-fast"


def test_an_episode_without_raw_stems_reports_them_as_absent_and_still_succeeds(separated, capsys):
    code, out = run_episode(separated, capsys, "--preset", "fast", "--separate-voice", "--separation-extra", "cpu")

    assert code == 0 and "status: ok" in out
    (report,) = reports_in(out)
    stems = report["total"]["separation_quality"]["stems"]
    assert stems["music"] == {"rms_in_cues_db": "absent", "leakage": "absent"} == stems["effects"]
    assert stems["background"]["leakage"] == pytest.approx(1 / 3)
    rows = {tuple(line.split()[:2]): line.split()[2:] for line in out.splitlines() if line.startswith("ep01 ")}
    assert rows[("ep01", "effects")] == ["absent", "absent"]


def test_an_episode_that_could_not_be_judged_has_no_stem_table(separated, capsys, monkeypatch):
    from pewpew_syncro import separation

    monkeypatch.setattr(separation.SeparateVoice, "run", lambda self, context: context)  # no stem on disk
    code, out = run_episode(separated, capsys, "--preset", "fast", "--separate-voice", "--separation-extra", "cpu")

    assert code == 0
    (report,) = reports_in(out)
    assert report["total"]["separation_quality"]["stems"] is None
    assert "per stem" not in out


def test_without_separate_voice_no_stems_folder_or_argument_is_made(episode, capsys):
    code, _ = run_episode(episode, capsys, "--preset", "fast")

    assert code == 0 and not (episode.parent / "out-fast" / "stems").exists()
