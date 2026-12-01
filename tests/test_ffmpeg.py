from pathlib import Path

import pytest

from pewpew_syncro.steps import ffmpeg


def test_extract_audio_is_16khz_mono_wav():
    args = ffmpeg.extract_audio_args("ffmpeg", Path("in.mp4"), Path("out/in.wav"))
    assert args[:4] == ["ffmpeg", "-y", "-i", "in.mp4"]
    assert "-vn" in args
    assert args[args.index("-ar") + 1] == "16000"
    assert args[args.index("-ac") + 1] == "1"
    assert args[-1] == "out/in.wav"


def test_mux_copies_streams_and_tags_subtitle_language():
    args = ffmpeg.mux_subtitles_args("ffmpeg", Path("in.mp4"), Path("in.de.srt"), "de", Path("o.mkv"))
    assert args.count("-i") == 2
    assert args[args.index("-c") + 1] == "copy"
    assert args[args.index("-metadata:s:s:0") + 1] == "language=ger"
    assert args[-1] == "o.mkv"


def test_iso_639_2_codes():
    assert ffmpeg.iso_639_2("de") == "ger"
    assert ffmpeg.iso_639_2("ja") == "jpn"
    assert ffmpeg.iso_639_2("deu") == "deu"
    with pytest.raises(ValueError, match="xx"):
        ffmpeg.iso_639_2("xx")


def test_failure_message_shows_stderr_tail(monkeypatch):
    class Result:
        returncode = 1
        stderr = "\n".join(f"line {i}" for i in range(100))

    monkeypatch.setattr(ffmpeg.subprocess, "run", lambda *a, **k: Result())
    with pytest.raises(ffmpeg.FfmpegError) as err:
        ffmpeg.run_ffmpeg(["ffmpeg"])
    message = str(err.value)
    assert "line 99" in message
    assert "line 0\n" not in message
