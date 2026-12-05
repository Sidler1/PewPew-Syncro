import subprocess
from pathlib import Path

import pytest

from pewpew_syncro.config import Config
from pewpew_syncro.steps import ffmpeg
from pewpew_syncro.steps.base import PipelineContext


def test_extract_audio_is_16khz_mono_wav():
    args = ffmpeg.extract_audio_args("ffmpeg", Path("in.mp4"), Path("out/in.wav"))
    assert args[:4] == ["ffmpeg", "-y", "-i", "in.mp4"]
    assert "-vn" in args
    assert args[args.index("-ar") + 1] == "16000"
    assert args[args.index("-ac") + 1] == "1"
    assert args[-1] == "out/in.wav"


def option_values(args, option):
    return [args[i + 1] for i, arg in enumerate(args) if arg == option]


ENGLISH_FIRST = """\
  Stream #0:0(und): Video: h264 (High), yuv420p, 1920x1080 (default)
  Stream #0:1(eng): Audio: ac3, 48000 Hz, 5.1(side), fltp, 640 kb/s (default)
  Stream #0:2[0x3](jpn): Audio: aac (LC) (mp4a / 0x6134706D), 48000 Hz, stereo, fltp, 128 kb/s
"""


def extract(monkeypatch, tmp_path, listing):
    """Run ExtractAudio against a fake ffmpeg that prints `listing`; return the extraction arguments."""
    calls = []

    def fake_run(args, **kwargs):
        calls.append(args)
        probe = "-hide_banner" in args
        return subprocess.CompletedProcess(args, 1 if probe else 0, "", listing if probe else "")

    monkeypatch.setattr(ffmpeg.subprocess, "run", fake_run)
    monkeypatch.setattr(ffmpeg, "check_ffmpeg", lambda: "ffmpeg")
    config = Config(input_video=tmp_path / "in.mkv", output_dir=tmp_path / "out")
    ffmpeg.ExtractAudio().run(PipelineContext(config))
    return calls[-1]


def test_extract_audio_prefers_the_source_language(monkeypatch, tmp_path, caplog):
    caplog.set_level("INFO")
    args = extract(monkeypatch, tmp_path, ENGLISH_FIRST)
    assert option_values(args, "-map") == ["0:2"]
    assert "0:2 (language jpn, stereo)" in caplog.text
    assert not [r for r in caplog.records if r.levelname == "WARNING"]


@pytest.mark.parametrize("second, expected", [(" (default)", "0:2"), ("", "0:1")])
def test_extract_audio_falls_back_to_the_default_then_the_first_track(monkeypatch, tmp_path, caplog, second, expected):
    listing = f"""\
  Stream #0:1(eng): Audio: aac, 48000 Hz, stereo, fltp
  Stream #0:2: Audio: aac, 48000 Hz, mono, fltp{second}
"""
    args = extract(monkeypatch, tmp_path, listing)
    assert option_values(args, "-map") == [expected]
    warnings = [r.getMessage() for r in caplog.records if r.levelname == "WARNING"]
    assert len(warnings) == 1 and "'ja'" in warnings[0] and expected in warnings[0]


def test_extract_audio_takes_a_single_untagged_track_without_warning(monkeypatch, tmp_path, caplog):
    args = extract(monkeypatch, tmp_path, "  Stream #0:1: Audio: aac, 44100 Hz, stereo, fltp\n")
    assert option_values(args, "-map") == ["0:1"]
    assert not caplog.records


def test_mux_copies_streams_and_tags_subtitle_language():
    args = ffmpeg.mux_subtitles_args("ffmpeg", Path("in.mp4"), Path("in.de.srt"), "de", Path("o.mkv"))
    assert args.count("-i") == 2
    assert args[args.index("-c") + 1] == "copy"
    assert args[args.index("-metadata:s:s:0") + 1] == "language=ger"
    assert args[-1] == "o.mkv"


def test_mux_keeps_source_subtitles_and_attachments_and_defaults_only_the_new_track():
    args = ffmpeg.mux_subtitles_args("ffmpeg", Path("in.mkv"), Path("in.de.srt"), "de", Path("o.mkv"))
    # The new track is mapped before the source subtitles, so it is the first one in the output.
    assert option_values(args, "-map") == ["0:v", "0:a?", "1:0", "0:s?", "0:t?"]
    assert option_values(args, "-c:s:0") == ["srt"]
    assert "-c:s" not in args  # would re-encode the source tracks
    assert option_values(args, "-disposition:s") == ["-default"]
    assert option_values(args, "-disposition:s:0") == ["default"]
    assert args.index("-disposition:s") < args.index("-disposition:s:0")  # the later option wins


LISTING = """\
Input #0, mov,mp4,m4a,3gp,3g2,mj2, from 'in.mp4':
  Stream #0:0[0x1](und): Video: h264 (High), yuv420p, 1920x1080 (default)
  Stream #0:1[0x2](und): Audio: aac (LC), 48000 Hz, stereo (default)
  Stream #0:2[0x3](und): Subtitle: ttml (stpp / 0x70707473)
  Stream #0:3(eng): Subtitle: ass (ssa) (default)
      Metadata:
        title           : Stream #0:9: Subtitle: mov_text
  Stream #0:4[0x5](jpn): Subtitle: mov_text (tx3g / 0x67337874), 0 kb/s
At least one output file must be specified
"""


def test_mux_converts_mov_text_and_leaves_out_what_matroska_cannot_hold(monkeypatch, tmp_path):
    calls = []

    def fake_run(args, **kwargs):
        calls.append(args)
        probe = args.count("-i") == 1
        return subprocess.CompletedProcess(args, 1 if probe else 0, "", LISTING if probe else "")

    monkeypatch.setattr(ffmpeg.subprocess, "run", fake_run)
    monkeypatch.setattr(ffmpeg, "check_ffmpeg", lambda: "ffmpeg")
    config = Config(input_video=tmp_path / "in.mp4", output_dir=tmp_path / "out")
    ffmpeg.MuxSubtitles().run(PipelineContext(config, srt_path=tmp_path / "in.de.srt"))
    mux = calls[-1]
    assert option_values(mux, "-map") == ["0:v", "0:a?", "1:0", "0:s?", "-0:s:0", "0:t?"]
    # Output subtitles: 0 new, 1 ass (copied), 2 mov_text.
    assert option_values(mux, "-c:s:2") == ["srt"]
    assert "-c:s:1" not in mux and "-c:s:3" not in mux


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
