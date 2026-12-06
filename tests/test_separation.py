"""Opt-in voice separation: flag and config, early check, model files, step outputs. The model never runs."""

import hashlib
import io
import json
import logging
import shutil
import stat
import struct
import subprocess
import sys
import types
import wave
from dataclasses import replace
from pathlib import Path

import pytest

from pewpew_syncro import cli, pipeline, runtime_stats, separation, separation_worker
from pewpew_syncro.cli import build_parser, config_from_args
from pewpew_syncro.config import Config
from pewpew_syncro.pipeline import Pipeline, default_pipeline
from pewpew_syncro.separation import CHECKPOINT, CONFIG, SeparateVoice, SeparationError
from pewpew_syncro.steps.base import PipelineContext, SeparationStats
from pewpew_syncro.tools import ToolError

DEFAULT_STEPS = [
    "extract_audio", "transcribe", "write_source_srt", "translate", "write_srt", "mux_subtitles",
]
INSTALL_ROCM = "UV_PROJECT_ENVIRONMENT=.venv-separation uv sync --extra separation-rocm"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class FakeStep:
    def __init__(self, name, calls):
        self.name = name
        self.calls = calls

    def run(self, context):
        self.calls.append(self.name)
        return context


@pytest.fixture
def downloads(monkeypatch, tmp_path):
    """Serve fixed bytes instead of the GitHub release; the cache folder is a temporary one."""
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    files = {CHECKPOINT: b"checkpoint bytes", CONFIG: b"config bytes"}
    monkeypatch.setattr(separation, "MODEL_SHA256", {name: sha256(data) for name, data in files.items()})
    requested = []

    def urlopen(url, timeout):
        requested.append(url)
        return io.BytesIO(files[url.rsplit("/", 1)[1]])

    monkeypatch.setattr(separation.urllib.request, "urlopen", urlopen)
    return files, requested


def write_fake_python(env: Path, body: str) -> Path:
    """A stand-in for the python of the separation environment: a script that logs its arguments."""
    python = env / "bin" / "python"
    python.parent.mkdir(parents=True)
    python.write_text(f"#!/bin/sh\nprintf '%s\\n' \"$@\" >> \"$0.log\"\necho -- >> \"$0.log\"\n{body}", encoding="utf-8")
    python.chmod(python.stat().st_mode | stat.S_IEXEC)
    return python


WRITES_STEMS = """
case "$1" in -c) exit 0 ;; esac
while [ $# -gt 0 ]; do
  case "$1" in
    --voice-out) voice="$2"; shift ;;
    --background-out) background="$2"; shift ;;
  esac
  shift
done
printf voice > "$voice"
printf background > "$background"
"""


def calls_of(python: Path) -> list[list[str]]:
    """The argument lists the fake python was started with."""
    text = Path(f"{python}.log").read_text(encoding="utf-8")
    return [block.split("\n") for block in text.split("\n--\n") if block]


def make_config(tmp_path, **options) -> Config:
    return Config(input_video=tmp_path / "clip.mp4", output_dir=tmp_path / "out", **options)


# --- flag and config option -------------------------------------------------------------------------------------


def test_separation_is_off_by_default():
    config = config_from_args(build_parser().parse_args(["clip.mp4"]))

    assert config.separate_voice is False
    assert config.separation_extra is None
    assert Config(input_video=Path("clip.mp4")).separate_voice is False


def test_flag_turns_separation_on_and_picks_the_extra():
    config = config_from_args(build_parser().parse_args(["clip.mp4", "--separate-voice", "--separation-extra", "cuda"]))

    assert config.separate_voice is True
    assert config.separation_extra == "cuda"


def test_unknown_separation_extra_is_rejected():
    with pytest.raises(ValueError, match="separation_extra"):
        Config(input_video=Path("clip.mp4"), separation_extra="tpu")


def test_stems_are_named_after_the_video_and_the_source_language(tmp_path):
    config = make_config(tmp_path, source_lang="ja")

    assert config.voice_path == tmp_path / "out" / "clip.ja.voice.wav"
    assert config.background_path == tmp_path / "out" / "clip.ja.background.wav"


# --- the pipeline with the step off and on ----------------------------------------------------------------------


def check_names(config):
    return [getattr(check, "func", check).__name__ for check in default_pipeline(config).checks]


def test_off_keeps_the_steps_and_checks_of_the_pipeline():
    config = Config(input_video=Path("clip.mp4"))

    assert [step.name for step in default_pipeline(config).steps] == DEFAULT_STEPS
    assert check_names(config) == ["check_ffmpeg", "check_asr_model", "check_ollama", "free_ollama_vram"]


def test_on_adds_the_step_last_and_checks_the_extra_before_the_asr_model():
    config = Config(input_video=Path("clip.mp4"), separate_voice=True)

    assert [step.name for step in default_pipeline(config).steps] == [*DEFAULT_STEPS, "separate_voice"]
    names = check_names(config)
    assert names.index("check_separation") < names.index("check_asr_model")


def test_missing_extra_fails_before_any_work_and_names_the_install_command(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(separation, "ENV_DIR", tmp_path / "no-env")
    monkeypatch.setattr(pipeline, "check_ffmpeg", lambda: "ffmpeg")
    later = []
    for name in ("check_asr_model", "check_ollama", "free_ollama_vram"):
        monkeypatch.setattr(pipeline, name, lambda *args, name=name: later.append(name))
    video = tmp_path / "clip.mp4"
    video.touch()
    out = tmp_path / "out"

    status = cli.main([str(video), "--output-dir", str(out), "--separate-voice", "--separation-extra", "rocm"])

    err = capsys.readouterr().err
    assert status == 1
    assert INSTALL_ROCM in err
    assert "Traceback" not in err and "ImportError" not in err
    assert later == []  # no ASR, Ollama or other check came after it
    assert not out.exists()  # no step ran


def test_missing_extra_error_names_the_command_of_the_detected_extra(monkeypatch, tmp_path):
    monkeypatch.setattr(separation, "ENV_DIR", tmp_path / "no-env")
    monkeypatch.setattr(separation.importlib.metadata, "version", lambda name: "2.15.0+cu132")
    calls = []

    with pytest.raises(SeparationError, match="uv sync --extra separation-cuda") as error:
        Pipeline([FakeStep("a", calls)], checks=[lambda: separation.check_separation(make_config(tmp_path))]).run(
            PipelineContext(make_config(tmp_path))
        )

    assert isinstance(error.value, ToolError)
    assert calls == []


def test_environment_without_msst_counts_as_missing(monkeypatch, tmp_path):
    monkeypatch.setattr(separation, "ENV_DIR", tmp_path / "env")
    write_fake_python(tmp_path / "env", "exit 1\n")

    assert separation.has_separation_env() is False


@pytest.mark.parametrize(
    ("torch_version", "extra"),
    [("2.15.0+rocm7.14", "rocm"), ("2.11.0+rocm7.2", "rocm"), ("2.15.0+cu132", "cuda"), ("2.11.0", "cuda"), ("2.11.0+cpu", "cpu")],
)
def test_extra_follows_the_installed_torch(monkeypatch, torch_version, extra):
    monkeypatch.setattr(separation.importlib.metadata, "version", lambda name: torch_version)

    assert separation.detect_extra() == extra


def test_extra_is_cpu_without_torch(monkeypatch):
    def missing(name):
        raise separation.importlib.metadata.PackageNotFoundError(name)

    monkeypatch.setattr(separation.importlib.metadata, "version", missing)

    assert separation.detect_extra() == "cpu"


# --- model files ------------------------------------------------------------------------------------------------


def test_recorded_checksums_are_those_of_the_trial_document():
    assert separation.MODEL_SHA256 == {
        "model_bandit_plus_dnr_sdr_11.47.chpt": "c48284779f7d1258a6527d3aaa18a532d45c1f506e2dcc25d5ab179a8c5e2573",
        "config_dnr_bandit_bsrnn_multi_mus64.yaml": "c62d316a8ac066b78120f648665b81d33b507d25e2d9096f048ccc1bd91b1a78",
    }
    assert separation.RELEASE_URL.endswith("/releases/download/v.1.0.3")


def test_first_use_fetches_both_files_into_the_cache_and_later_use_does_not(downloads, tmp_path):
    files, requested = downloads

    folder = separation.ensure_models()
    separation.ensure_models()

    assert folder == tmp_path / "cache" / "pewpew-syncro" / "bandit-plus"
    assert {path.name: path.read_bytes() for path in folder.iterdir()} == files
    assert requested == [f"{separation.RELEASE_URL}/{CHECKPOINT}", f"{separation.RELEASE_URL}/{CONFIG}"]


@pytest.mark.usefixtures("downloads")
def test_checksum_mismatch_raises_a_project_error_and_keeps_no_file(monkeypatch, tmp_path):
    monkeypatch.setattr(separation, "MODEL_SHA256", {**separation.MODEL_SHA256, CHECKPOINT: sha256(b"something else")})

    with pytest.raises(SeparationError) as error:
        separation.ensure_models()

    message = str(error.value)
    assert isinstance(error.value, ToolError)
    assert CHECKPOINT in message and "SHA-256" in message and sha256(b"something else") in message
    assert "not kept" in message
    assert list((tmp_path / "cache" / "pewpew-syncro" / "bandit-plus").iterdir()) == []


def test_corrupt_file_from_an_earlier_run_is_replaced(downloads, tmp_path):
    files, requested = downloads
    folder = tmp_path / "cache" / "pewpew-syncro" / "bandit-plus"
    folder.mkdir(parents=True)
    (folder / CHECKPOINT).write_bytes(b"truncated")

    separation.ensure_models()

    assert (folder / CHECKPOINT).read_bytes() == files[CHECKPOINT]
    assert requested[0].endswith(CHECKPOINT)


def test_network_error_is_a_project_error_without_partial_file(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))

    def unreachable(url, timeout):
        raise separation.urllib.error.URLError("no route")

    monkeypatch.setattr(separation.urllib.request, "urlopen", unreachable)

    with pytest.raises(SeparationError, match="no route"):
        separation.ensure_models()

    assert list((tmp_path / "cache" / "pewpew-syncro" / "bandit-plus").iterdir()) == []


# --- the step ---------------------------------------------------------------------------------------------------


@pytest.fixture
def installed(monkeypatch, tmp_path, downloads):
    """A separation environment whose python writes the two stems it is asked for."""
    monkeypatch.setattr(separation, "ENV_DIR", tmp_path / "env")
    monkeypatch.setattr(separation, "check_ffmpeg", lambda: "/usr/bin/ffmpeg")
    return write_fake_python(tmp_path / "env", WRITES_STEMS)


def test_check_passes_with_the_environment_installed_and_fetches_the_models(installed, downloads, tmp_path):
    separation.check_separation(make_config(tmp_path))

    assert len(list((tmp_path / "cache" / "pewpew-syncro" / "bandit-plus").iterdir())) == 2


def test_step_writes_both_stems_next_to_the_subtitles(installed, tmp_path):
    config = make_config(tmp_path)
    context = PipelineContext(config, srt_path=config.srt_path)

    result = SeparateVoice().run(context)

    assert (tmp_path / "out" / "clip.ja.voice.wav").read_text() == "voice"
    assert (tmp_path / "out" / "clip.ja.background.wav").read_text() == "background"
    assert result.artifacts == {
        "voice": tmp_path / "out" / "clip.ja.voice.wav", "background": tmp_path / "out" / "clip.ja.background.wav"
    }
    assert result.srt_path == config.srt_path  # the rest of the context is untouched
    assert config.srt_path.parent == config.voice_path.parent


def test_step_hands_the_original_video_to_the_worker_in_the_separation_environment(installed, tmp_path):
    config = make_config(tmp_path, separation_extra="rocm")

    SeparateVoice().run(PipelineContext(config))

    worker_call = calls_of(installed)[0]
    assert worker_call[:2] == ["-m", "pewpew_syncro.separation_worker"]
    assert worker_call[2] == str(tmp_path / "clip.mp4")
    assert worker_call[worker_call.index("--language") + 1] == "ja"
    assert worker_call[worker_call.index("--ffmpeg") + 1] == "/usr/bin/ffmpeg"
    assert "--cpu" not in worker_call


def test_cpu_extra_runs_the_worker_on_the_cpu(installed, tmp_path):
    SeparateVoice().run(PipelineContext(make_config(tmp_path, separation_extra="cpu")))

    assert "--cpu" in calls_of(installed)[0]


def test_failing_worker_is_a_project_error_and_leaves_no_old_stems(monkeypatch, tmp_path, downloads):
    monkeypatch.setattr(separation, "ENV_DIR", tmp_path / "env")
    monkeypatch.setattr(separation, "check_ffmpeg", lambda: "ffmpeg")
    write_fake_python(tmp_path / "env", 'echo "msst out of memory" >&2\nexit 3\n')
    config = make_config(tmp_path, separation_extra="rocm")
    config.output_dir.mkdir()
    config.voice_path.write_text("stale")

    with pytest.raises(SeparationError, match="(?s)exit code 3.*msst out of memory"):
        SeparateVoice().run(PipelineContext(config))

    assert not config.voice_path.exists()


def test_step_off_runs_no_separation_and_the_cli_prints_no_stems(monkeypatch, tmp_path, capsys):
    started = []
    monkeypatch.setattr(separation.subprocess, "run", lambda *args, **kwargs: started.append(args))
    monkeypatch.setattr(separation, "ensure_models", lambda: started.append("models"))

    class Finish:
        name = "finish"

        def run(self, context):
            return replace(context, srt_path=Path("a.srt"), output_video=Path("a.mkv"))

    video = tmp_path / "clip.mp4"
    video.touch()
    monkeypatch.setattr(cli, "default_pipeline", lambda config: Pipeline([Finish()]))

    assert cli.main([str(video)]) == 0

    out = capsys.readouterr().out
    assert started == []
    assert "stem" not in out
    assert out == "[1/1] finish\nSubtitles: a.srt\nVideo: a.mkv\n"


def test_cli_prints_the_stems_when_the_step_made_them(monkeypatch, tmp_path, capsys):
    class Finish:
        name = "finish"

        def run(self, context):
            return replace(
                context, srt_path=Path("a.srt"), output_video=Path("a.mkv"),
                artifacts={"voice": Path("a.ja.voice.wav"), "background": Path("a.ja.background.wav")},
            )

    video = tmp_path / "clip.mp4"
    video.touch()
    monkeypatch.setattr(cli, "default_pipeline", lambda config: Pipeline([Finish()]))

    assert cli.main([str(video), "--separate-voice"]) == 0

    out = capsys.readouterr().out
    assert "Voice stem: a.ja.voice.wav" in out
    assert "Background stem: a.ja.background.wav" in out


# --- the worker -------------------------------------------------------------------------------------------------


def write_wav(path: Path, seconds: float, label: bytes = b"", rate: int = 8000, float32: bool = False) -> None:
    """A silent stereo WAV of `seconds`, 16-bit PCM or 32-bit float; `label` (even length) is a trailing chunk."""
    bits, tag = (32, 3) if float32 else (16, 1)
    block = 2 * bits // 8
    data = bytes(round(seconds * rate) * block)
    fmt = struct.pack("<HHIIHH", tag, 2, rate, rate * block, block, bits)
    chunks = b"fmt " + struct.pack("<I", len(fmt)) + fmt + b"data" + struct.pack("<I", len(data)) + data
    if label:
        chunks += b"note" + struct.pack("<I", len(label)) + label
    path.write_bytes(b"RIFF" + struct.pack("<I", 4 + len(chunks)) + b"WAVE" + chunks)


WORKER_TRACK_SECONDS = 10.0


def run_worker(monkeypatch, tmp_path, stem_seconds: dict[str, float], cpu: bool = True):
    """The worker with msst and ffmpeg faked: extraction writes a 10 s track, msst its three stems of the given
    lengths (speech, music and effects), ffmpeg's mix of music and effects writes `stem_seconds["mix"]`."""
    extracted = []
    wants_cpu = cpu

    def fake_run_msst(model_dir, in_dir, out_dir, cpu):
        assert (in_dir / "clip.wav").is_file() and cpu is wants_cpu
        stems = out_dir / "clip"
        stems.mkdir(parents=True)
        for name in ("speech", "music", "effects"):
            write_wav(stems / f"{name}.wav", WORKER_TRACK_SECONDS, label=name.encode().ljust(8))

    def fake_extract(ffmpeg, source, wav, language, start=None, length=None):
        extracted.append((source, language))
        write_wav(wav, WORKER_TRACK_SECONDS)
        return 1 / 25

    def fake_ffmpeg(args):
        write_wav(Path(args[-1]), stem_seconds["mix"], label=b"mixed   ", float32=True)

    monkeypatch.setattr(separation_worker, "run_msst", fake_run_msst)
    monkeypatch.setattr(separation_worker, "extract_track", fake_extract)
    monkeypatch.setattr(separation_worker, "run_ffmpeg", fake_ffmpeg)
    out = tmp_path / "out"
    status = separation_worker.main([
        str(tmp_path / "clip.mp4"), "--language", "ja", "--ffmpeg", "ffmpeg", "--model-dir", str(tmp_path),
        "--voice-out", str(out / "clip.ja.voice.wav"), "--background-out", str(out / "clip.ja.background.wav"),
        *(["--cpu"] if cpu else []),
    ])
    return status, extracted, out


def test_worker_writes_voice_and_the_mix_of_music_and_effects_and_leaves_nothing_else(monkeypatch, tmp_path):
    """msst and ffmpeg are faked: msst writes its three stems, ffmpeg writes its last argument."""
    status, extracted, out = run_worker(monkeypatch, tmp_path, {"mix": WORKER_TRACK_SECONDS})

    assert status == 0
    assert extracted == [(tmp_path / "clip.mp4", "ja")]
    assert (out / "clip.ja.voice.wav").read_bytes().endswith(b"speech  ")
    assert (out / "clip.ja.background.wav").read_bytes().endswith(b"mixed   ")
    assert sorted(path.name for path in out.iterdir()) == ["clip.ja.background.wav", "clip.ja.voice.wav"]


def test_worker_fails_naming_the_stem_and_both_lengths_and_writes_no_stem_when_a_stem_is_too_short(
    monkeypatch, tmp_path, capsys
):
    status, _, out = run_worker(monkeypatch, tmp_path, {"mix": 9.0})

    err = capsys.readouterr().err
    assert status == 1
    assert "background stem" in err and "9.000 s" in err and "10.000 s" in err
    assert "Traceback" not in err
    assert not list(out.iterdir())  # neither stem is left behind


# --- alignment with the video and the stem lengths ---------------------------------------------------------------


def test_stem_within_one_frame_of_the_track_is_accepted(tmp_path):
    write_wav(tmp_path / "track.wav", 10.0)
    write_wav(tmp_path / "voice.wav", 10.03)
    write_wav(tmp_path / "background.wav", 9.97, float32=True)

    separation_worker.check_stem_lengths(
        tmp_path / "track.wav", {"voice": tmp_path / "voice.wav", "background": tmp_path / "background.wav"}, 1 / 25
    )


@pytest.mark.parametrize("seconds", [9.9, 10.1])
def test_stem_off_by_more_than_one_frame_raises_a_project_error_with_both_lengths(tmp_path, seconds):
    write_wav(tmp_path / "track.wav", 10.0)
    write_wav(tmp_path / "voice.wav", 10.0)
    write_wav(tmp_path / "background.wav", seconds, float32=True)

    with pytest.raises(SeparationError) as error:
        separation_worker.check_stem_lengths(
            tmp_path / "track.wav", {"voice": tmp_path / "voice.wav", "background": tmp_path / "background.wav"}, 1 / 25
        )

    message = str(error.value)
    assert isinstance(error.value, ToolError)
    assert "background stem" in message and f"{seconds:.3f} s" in message and "10.000 s" in message
    assert "voice stem" not in message


def test_unreadable_stem_is_a_project_error(tmp_path):
    (tmp_path / "bad.wav").write_bytes(b"not a wav")

    with pytest.raises(SeparationError, match="bad.wav"):
        separation_worker.wav_seconds(tmp_path / "bad.wav")


def test_frame_length_comes_from_the_video_stream_and_defaults_to_one_24th():
    listing = "  Stream #0:0: Video: h264, yuv420p, 1920x1080, 25 fps, 25 tbr, 1k tbn\n  Stream #0:1: Audio: aac, 44100 Hz"

    assert separation_worker.frame_seconds(listing) == pytest.approx(0.04)
    assert separation_worker.frame_seconds("  Stream #0:0: Audio: aac, 44100 Hz, stereo") == pytest.approx(1 / 24)
    assert separation_worker.frame_seconds("") == pytest.approx(1 / 24)


@pytest.mark.parametrize(("audio", "video", "offset"), [(0.5, 0.0, 0.5), (0.0, 0.0, 0.0), (0.0, 0.04, 0.0), (-0.02, 0.0, 0.0)])
def test_only_audio_that_starts_after_the_video_is_late(audio, video, offset):
    assert separation_worker.late_start(audio, video) == pytest.approx(offset)


def test_an_unknown_start_counts_as_zero():
    assert separation_worker.late_start(None, 0.0) == 0.0
    assert separation_worker.late_start(0.5, None) == 0.0


FFMPEG = shutil.which("ffmpeg")
needs_ffmpeg = pytest.mark.skipif(FFMPEG is None, reason="ffmpeg is not on PATH")


def make_video(path: Path, audio_delay: float) -> None:
    """A 2 s video at 25 fps with a 2 s sine tone whose audio starts `audio_delay` s after the video."""
    subprocess.run(
        [
            FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=duration=2:rate=25:size=64x48",
            "-itsoffset", str(audio_delay), "-f", "lavfi", "-i", "sine=duration=2:frequency=440:sample_rate=44100",
            "-map", "0:v", "-map", "1:a", "-c:v", "mpeg4", "-c:a", "pcm_s16le", str(path),
        ],
        check=True, capture_output=True,
    )


def samples(path: Path) -> tuple[int, list[int]]:
    """The sample rate and the left channel of a 16-bit stereo WAV."""
    with wave.open(str(path), "rb") as audio:
        raw = audio.readframes(audio.getnframes())
        assert audio.getnchannels() == 2 and audio.getsampwidth() == 2
        return audio.getframerate(), list(struct.unpack(f"<{len(raw) // 2}h", raw))[::2]


def peak(values: list[int]) -> int:
    return max(abs(value) for value in values)


@needs_ffmpeg
def test_audio_that_starts_half_a_second_late_is_padded_with_silence_at_the_start(tmp_path):
    video = tmp_path / "late.mkv"
    make_video(video, audio_delay=0.5)

    frame = separation_worker.extract_track(FFMPEG, video, tmp_path / "track.wav", "ja")

    rate, left = samples(tmp_path / "track.wav")
    assert rate == 44100
    assert frame == pytest.approx(0.04)
    assert len(left) / rate == pytest.approx(2.5, abs=0.05)  # 0.5 s of padding plus the 2 s tone
    assert peak(left[: int(0.45 * rate)]) == 0  # silence over the offset
    assert peak(left[int(0.55 * rate): int(0.65 * rate)]) > 1000  # the tone is where the video puts it


@needs_ffmpeg
def test_audio_that_starts_with_the_video_is_extracted_without_padding(monkeypatch, tmp_path):
    video = tmp_path / "zero.mkv"
    make_video(video, audio_delay=0)
    commands = []
    real_run = separation_worker.run_ffmpeg
    monkeypatch.setattr(separation_worker, "run_ffmpeg", lambda args: (commands.append(args), real_run(args))[1])

    separation_worker.extract_track(FFMPEG, video, tmp_path / "track.wav", "ja")

    rate, left = samples(tmp_path / "track.wav")
    assert len(left) / rate == pytest.approx(2.0, abs=0.05)
    assert peak(left[: int(0.1 * rate)]) > 1000  # the tone starts at once
    assert commands == [[
        FFMPEG, "-y", "-i", str(video), "-map", "0:1",
        "-vn", "-ac", "2", "-ar", "44100", "-c:a", "pcm_s16le", str(tmp_path / "track.wav"),
    ]]


@needs_ffmpeg
def test_first_timestamps_are_read_from_the_container(tmp_path):
    video = tmp_path / "late.mkv"
    make_video(video, audio_delay=0.5)

    assert separation_worker.first_timestamp(FFMPEG, video, "v") == pytest.approx(0.0)
    assert separation_worker.first_timestamp(FFMPEG, video, "a", 1) == pytest.approx(0.5)
    assert separation_worker.first_timestamp(FFMPEG, tmp_path / "missing.mkv", "a") is None


# --- runtime and memory stats ------------------------------------------------------------------------------------

GIB = 1024**3
STATS = {
    "wall_seconds": 394.62, "extract_seconds": 2.5, "model_seconds": 385.0, "mix_seconds": 7.1,
    "peak_vram_reserved_gib": 0.97, "peak_vram_allocated_gib": 0.71, "peak_rss_gib": 10.26,
}


def fake_clock(*times):
    """Stand-in for the `time` module of the worker: monotonic() returns the given times in turn."""
    ticks = iter(times)
    return types.SimpleNamespace(monotonic=lambda: next(ticks))


def last_line(text: str) -> str:
    return text.strip().splitlines()[-1]


def test_worker_prints_the_runtime_with_its_phases_as_the_last_stdout_line(monkeypatch, tmp_path, capsys):
    # started, extraction begins, model begins, mix begins, mix done, finished
    monkeypatch.setattr(separation_worker, "time", fake_clock(100.0, 101.0, 103.0, 110.0, 112.0, 115.0))

    status, _, _ = run_worker(monkeypatch, tmp_path, {"mix": WORKER_TRACK_SECONDS})

    stats = json.loads(last_line(capsys.readouterr().out))
    assert status == 0
    assert (stats["wall_seconds"], stats["extract_seconds"], stats["model_seconds"], stats["mix_seconds"]) == (
        15.0, 2.0, 7.0, 2.0,
    )


def test_worker_reports_no_vram_on_the_cpu_and_the_peak_rss_of_its_process(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(runtime_stats.resource, "getrusage", lambda who: types.SimpleNamespace(ru_maxrss=3 * 1024**2))

    run_worker(monkeypatch, tmp_path, {"mix": WORKER_TRACK_SECONDS})

    stats = json.loads(last_line(capsys.readouterr().out))
    assert stats["peak_vram_reserved_gib"] is None and stats["peak_vram_allocated_gib"] is None
    assert stats["peak_rss_gib"] == 3.0  # ru_maxrss is in KiB: 3 GiB


def test_worker_reports_the_cuda_peaks_in_gib_on_the_gpu(monkeypatch, tmp_path, capsys):
    cuda = types.SimpleNamespace(
        is_available=lambda: True, max_memory_reserved=lambda: int(0.97 * GIB), max_memory_allocated=lambda: int(0.71 * GIB)
    )
    monkeypatch.setitem(sys.modules, "torch", types.SimpleNamespace(cuda=cuda))

    status, _, _ = run_worker(monkeypatch, tmp_path, {"mix": WORKER_TRACK_SECONDS}, cpu=False)

    stats = json.loads(last_line(capsys.readouterr().out))
    assert status == 0
    assert (stats["peak_vram_reserved_gib"], stats["peak_vram_allocated_gib"]) == (0.97, 0.71)


def test_worker_prints_no_stats_when_it_fails(monkeypatch, tmp_path, capsys):
    status, _, _ = run_worker(monkeypatch, tmp_path, {"mix": 9.0})

    assert status == 1 and capsys.readouterr().out == ""


def test_shared_helpers_give_none_without_a_usable_gpu():
    no_gpu = types.SimpleNamespace(cuda=types.SimpleNamespace(is_available=lambda: False))

    assert runtime_stats.cuda_peaks_gib(no_gpu) == (None, None)
    assert runtime_stats.cuda_peaks_gib(types.SimpleNamespace()) == (None, None)
    assert runtime_stats.cuda_peaks_gib(None) == (None, None)
    assert runtime_stats.peak_rss_gib() > 0


def stats_python(tmp_path, stdout: str):
    """A separation environment whose worker writes the stems and then prints `stdout`."""
    return write_fake_python(tmp_path / "env", WRITES_STEMS + f"printf '%s\\n' '{stdout}'\n")


@pytest.fixture
def separation_env(monkeypatch, tmp_path, downloads):
    monkeypatch.setattr(separation, "ENV_DIR", tmp_path / "env")
    monkeypatch.setattr(separation, "check_ffmpeg", lambda: "/usr/bin/ffmpeg")


def test_step_reads_the_stats_logs_them_on_one_line_and_stores_them_in_the_context(separation_env, tmp_path, caplog):
    stats_python(tmp_path, "msst: 100%|chunks\n" + json.dumps(STATS))  # noise before the last line is ignored
    caplog.set_level(logging.INFO, logger="pewpew_syncro.separation")

    result = SeparateVoice().run(PipelineContext(make_config(tmp_path)))

    assert result.separation_stats == SeparationStats(**STATS)
    (line,) = [record.getMessage() for record in caplog.records if "Voice separation:" in record.getMessage()]
    assert line == (
        "Voice separation: 394.6 s (extract 2.5 s, model 385.0 s, mix 7.1 s), "
        "peak VRAM 0.97 GiB reserved / 0.71 GiB allocated, peak RAM 10.26 GiB"
    )
    assert "voice" in result.artifacts  # the stems are untouched


def test_stats_of_a_cpu_run_show_no_vram(separation_env, tmp_path, caplog):
    cpu = {**STATS, "peak_vram_reserved_gib": None, "peak_vram_allocated_gib": None}
    stats_python(tmp_path, json.dumps(cpu))
    caplog.set_level(logging.INFO, logger="pewpew_syncro.separation")

    result = SeparateVoice().run(PipelineContext(make_config(tmp_path, separation_extra="cpu")))

    assert result.separation_stats == SeparationStats(**cpu)
    assert "peak VRAM n/a (CPU), peak RAM 10.26 GiB" in caplog.text


def test_step_without_stats_only_warns_and_still_writes_the_stems(separation_env, tmp_path, caplog):
    write_fake_python(tmp_path / "env", WRITES_STEMS)  # prints nothing
    config = make_config(tmp_path)

    result = SeparateVoice().run(PipelineContext(config))

    assert result.separation_stats is None
    assert result.artifacts["voice"] == config.voice_path and config.voice_path.read_text() == "voice"
    assert [r.levelno for r in caplog.records if "no runtime or memory figures" in r.getMessage()] == [logging.WARNING]


@pytest.mark.parametrize(
    "garbled", ["Traceback in the middle", "[1, 2]", '{"wall_seconds": "fast"}', '{"extract_seconds": 1.5}', '{"wall_seconds": null}'],
)
def test_step_with_garbled_stats_only_warns_and_still_writes_the_stems(separation_env, tmp_path, caplog, garbled):
    stats_python(tmp_path, garbled)
    config = make_config(tmp_path)

    result = SeparateVoice().run(PipelineContext(config))

    assert result.separation_stats is None
    assert result.artifacts["background"] == config.background_path and config.background_path.read_text() == "background"
    assert [r.levelno for r in caplog.records if "unreadable runtime or memory figures" in r.getMessage()] == [logging.WARNING]


def test_stats_with_unknown_keys_and_missing_phases_are_still_read():
    stats = separation.read_stats(json.dumps({"wall_seconds": 12, "new_field": 1}) + "\n")

    assert stats == SeparationStats(wall_seconds=12)


def test_cli_shows_the_stats_after_the_stems(monkeypatch, tmp_path, capsys):
    class Finish:
        name = "finish"

        def run(self, context):
            return replace(
                context, srt_path=Path("a.srt"), output_video=Path("a.mkv"),
                artifacts={"voice": Path("a.ja.voice.wav"), "background": Path("a.ja.background.wav")},
                separation_stats=SeparationStats(**STATS),
            )

    video = tmp_path / "clip.mp4"
    video.touch()
    monkeypatch.setattr(cli, "default_pipeline", lambda config: Pipeline([Finish()]))

    assert cli.main([str(video), "--separate-voice"]) == 0

    lines = capsys.readouterr().out.splitlines()
    assert lines[-1] == (
        "Voice separation: 394.6 s (extract 2.5 s, model 385.0 s, mix 7.1 s), "
        "peak VRAM 0.97 GiB reserved / 0.71 GiB allocated, peak RAM 10.26 GiB"
    )
    assert lines[-2] == "Background stem: a.ja.background.wav"
