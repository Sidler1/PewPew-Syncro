"""The background stem remuxed into the output .mkv as an extra audio track."""

import json
import logging
import shutil
import subprocess
from dataclasses import replace
from pathlib import Path

import pytest

from pewpew_syncro.config import Config
from pewpew_syncro.pipeline import default_pipeline
from pewpew_syncro.steps import ffmpeg
from pewpew_syncro.steps.base import PipelineContext

FFMPEG = shutil.which("ffmpeg")
FFPROBE = shutil.which("ffprobe")
needs_ffmpeg = pytest.mark.skipif(FFMPEG is None or FFPROBE is None, reason="ffmpeg or ffprobe is not on PATH")


def run(*args: str) -> None:
    subprocess.run([*args], check=True, capture_output=True)


def streams(path: Path) -> list[dict]:
    result = subprocess.run(
        [FFPROBE, "-v", "error", "-show_streams", "-of", "json", str(path)],
        check=True, capture_output=True, text=True,
    )
    return json.loads(result.stdout)["streams"]


def audio(path: Path) -> list[dict]:
    return [stream for stream in streams(path) if stream["codec_type"] == "audio"]


@pytest.fixture
def clip(tmp_path):
    """An .mkv with video, one default Japanese audio track and a default German subtitle; plus a background WAV."""
    srt = tmp_path / "clip.srt"
    srt.write_text("1\n00:00:00,000 --> 00:00:01,000\nHallo\n", encoding="utf-8")
    video = tmp_path / "clip.de.mkv"
    run(
        FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=duration=2:rate=25:size=64x48",
        "-f", "lavfi", "-i", "sine=duration=2:frequency=440:sample_rate=44100", "-i", str(srt),
        "-map", "0", "-map", "1", "-map", "2", "-c:v", "mpeg4", "-c:a", "aac", "-c:s", "srt",
        "-metadata:s:a:0", "language=jpn", "-disposition:a:0", "default", "-disposition:s:0", "default", str(video),
    )
    wav = tmp_path / "clip.ja.background.wav"
    run(FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "sine=duration=2:frequency=220:sample_rate=44100", str(wav))
    config = Config(input_video=tmp_path / "clip.mkv", source_lang="ja", target_lang="de", output_dir=tmp_path)
    return PipelineContext(config, output_video=video, artifacts={"background": wav})


@needs_ffmpeg
def test_the_background_becomes_one_extra_flac_track_that_is_not_default(clip):
    before = streams(clip.output_video)

    ffmpeg.AddBackgroundTrack().run(clip)

    after = streams(clip.output_video)
    assert len(after) == len(before) + 1
    assert len(audio(clip.output_video)) == 2
    original, background = audio(clip.output_video)
    assert original["codec_name"] == "aac" and original["disposition"]["default"] == 1
    assert background["codec_name"] == "flac"
    assert background["bits_per_raw_sample"] == "24"
    assert background["tags"]["title"] == "Background (no voice)"
    assert background["tags"]["language"] == "jpn"
    assert background["disposition"]["default"] == 0
    # The other streams are copied with their flags.
    assert [(s["codec_name"], s["disposition"]["default"]) for s in after if s["codec_type"] != "audio"] == [
        (s["codec_name"], s["disposition"]["default"]) for s in before if s["codec_type"] != "audio"
    ]
    assert not list(clip.output_video.parent.glob("*.tmp"))
    assert clip.artifacts["background"].is_file()  # the WAV stem stays


@needs_ffmpeg
def test_a_missing_wav_keeps_the_mkv_and_warns(clip, caplog):
    original = clip.output_video.read_bytes()
    clip.artifacts["background"].unlink()

    with caplog.at_level(logging.WARNING):
        result = ffmpeg.AddBackgroundTrack().run(clip)

    assert result is clip
    assert clip.output_video.read_bytes() == original
    assert "Could not add the background track" in caplog.text
    assert not list(clip.output_video.parent.glob("*.tmp"))


def test_a_failing_ffmpeg_keeps_the_mkv_removes_the_temp_file_and_warns(tmp_path, monkeypatch, caplog):
    video = tmp_path / "clip.de.mkv"
    video.write_bytes(b"original")
    wav = tmp_path / "clip.ja.background.wav"
    wav.write_bytes(b"wav")
    context = PipelineContext(
        Config(input_video=tmp_path / "clip.mkv", output_dir=tmp_path), output_video=video, artifacts={"background": wav}
    )
    monkeypatch.setattr(ffmpeg, "check_ffmpeg", lambda: "ffmpeg")
    monkeypatch.setattr(ffmpeg, "probe_listing", lambda *_: "")

    def fail(args):
        Path(args[-1]).write_bytes(b"half written")  # the output ffmpeg left behind
        raise ffmpeg.FfmpegError("ffmpeg failed with exit code 1")

    monkeypatch.setattr(ffmpeg, "run_ffmpeg", fail)

    with caplog.at_level(logging.WARNING):
        ffmpeg.AddBackgroundTrack().run(context)

    assert video.read_bytes() == b"original"
    assert sorted(path.name for path in tmp_path.iterdir()) == sorted([wav.name, video.name])
    assert "Could not add the background track" in caplog.text and "exit code 1" in caplog.text


@pytest.mark.parametrize("artifacts", [{}, {"voice": Path("voice.wav")}])
def test_without_a_background_stem_nothing_runs(tmp_path, monkeypatch, artifacts):
    def forbidden(*_):
        raise AssertionError("ffmpeg must not run")

    monkeypatch.setattr(ffmpeg, "check_ffmpeg", forbidden)
    monkeypatch.setattr(ffmpeg, "run_ffmpeg", forbidden)
    video = tmp_path / "clip.de.mkv"
    video.write_bytes(b"original")
    context = PipelineContext(Config(input_video=Path("clip.mkv")), output_video=video, artifacts=artifacts)

    assert ffmpeg.AddBackgroundTrack().run(context) is context
    assert video.read_bytes() == b"original"


def test_the_pipeline_has_the_step_only_with_separation():
    config = Config(input_video=Path("clip.mkv"))

    off = [step.name for step in default_pipeline(config).steps]
    on = [step.name for step in default_pipeline(replace(config, separate_voice=True)).steps]

    assert "add_background_track" not in off
    assert on[-2:] == ["separate_voice", "add_background_track"]
