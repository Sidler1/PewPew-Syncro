"""Steps that call ffmpeg: audio extraction and subtitle muxing."""

from __future__ import annotations

import subprocess
from dataclasses import replace
from pathlib import Path

from pewpew_syncro.steps.base import PipelineContext
from pewpew_syncro.tools import check_ffmpeg

SAMPLE_RATE = 16_000
STDERR_TAIL_LINES = 15

# ISO 639-1 -> ISO 639-2/B, the codes Matroska stores.
_ISO_639_2 = {
    "de": "ger", "en": "eng", "es": "spa", "fr": "fre", "it": "ita", "ja": "jpn",
    "ko": "kor", "nl": "dut", "pt": "por", "ru": "rus", "zh": "chi",
}


class FfmpegError(RuntimeError):
    """ffmpeg exited with an error."""


def iso_639_2(code: str) -> str:
    """Map a two-letter language code to its three-letter ISO 639-2 code."""
    if len(code) == 3:
        return code
    try:
        return _ISO_639_2[code]
    except KeyError:
        raise ValueError(f"No ISO 639-2 code known for language '{code}'.") from None


def extract_audio_args(ffmpeg: str, video: Path, wav: Path) -> list[str]:
    return [
        ffmpeg, "-y", "-i", str(video),
        "-vn", "-ac", "1", "-ar", str(SAMPLE_RATE), "-c:a", "pcm_s16le", str(wav),
    ]


def mux_subtitles_args(ffmpeg: str, video: Path, srt: Path, language: str, out: Path) -> list[str]:
    return [
        ffmpeg, "-y", "-i", str(video), "-i", str(srt),
        "-map", "0:v", "-map", "0:a?", "-map", "1:0",
        "-c", "copy", "-c:s", "srt",
        "-metadata:s:s:0", f"language={iso_639_2(language)}",
        str(out),
    ]


def stderr_tail(stderr: str, lines: int = STDERR_TAIL_LINES) -> str:
    return "\n".join(stderr.strip().splitlines()[-lines:])


def run_ffmpeg(args: list[str]) -> None:
    try:
        result = subprocess.run(args, capture_output=True, text=True, errors="replace")
    except OSError as err:
        raise FfmpegError(f"Could not start ffmpeg ({err}).") from err
    if result.returncode != 0:
        raise FfmpegError(
            f"ffmpeg failed with exit code {result.returncode}:\n{stderr_tail(result.stderr)}"
        )


class ExtractAudio:
    """Extract the audio track as 16 kHz mono WAV for the ASR."""

    name = "extract_audio"

    def run(self, context: PipelineContext) -> PipelineContext:
        config = context.config
        config.output_dir.mkdir(parents=True, exist_ok=True)
        run_ffmpeg(extract_audio_args(check_ffmpeg(), config.input_video, config.audio_path))
        return replace(context, audio_path=config.audio_path)


class MuxSubtitles:
    """Copy video and audio and add the .srt as a tagged subtitle track in an .mkv."""

    name = "mux_subtitles"

    def run(self, context: PipelineContext) -> PipelineContext:
        config = context.config
        if context.srt_path is None:
            raise ValueError("MuxSubtitles needs context.srt_path; run the subtitle step first.")
        out = config.output_video.with_suffix(".mkv")
        config.output_dir.mkdir(parents=True, exist_ok=True)
        run_ffmpeg(
            mux_subtitles_args(
                check_ffmpeg(), config.input_video, context.srt_path, config.target_lang, out
            )
        )
        return replace(context, output_video=out)
