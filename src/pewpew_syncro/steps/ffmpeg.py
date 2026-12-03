"""Steps that call ffmpeg: audio extraction and subtitle muxing."""

from __future__ import annotations

import logging
import re
import subprocess
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

from pewpew_syncro.steps.base import PipelineContext
from pewpew_syncro.tools import check_ffmpeg

log = logging.getLogger(__name__)

SAMPLE_RATE = 16_000
STDERR_TAIL_LINES = 15
# Subtitle codecs Matroska takes by stream copy; mov_text is converted to srt, any other is left out.
_MKV_SUBTITLES = {
    "arib_caption", "ass", "dvb_subtitle", "dvd_subtitle", "hdmv_pgs_subtitle",
    "hdmv_text_subtitle", "ssa", "subrip", "text", "webvtt",
}
_SUBTITLE_STREAM = re.compile(r"^ *Stream #0:(\d+).*?: Subtitle: (\w+)", re.MULTILINE)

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


def subtitle_codecs(listing: str) -> list[str]:
    """The codecs of the subtitle streams in `ffmpeg -i` output, in stream order."""
    found = {int(index): codec for index, codec in _SUBTITLE_STREAM.findall(listing)}
    return [found[index] for index in sorted(found)]


def mux_subtitles_args(
    ffmpeg: str, video: Path, srt: Path, language: str, out: Path, source_subtitles: Sequence[str] = ()
) -> list[str]:
    """Arguments that add `srt` as the first and default subtitle track; `source_subtitles` are the input's codecs."""
    left_out: list[str] = []
    converted: list[str] = []
    position = 0  # output subtitle index; 0 is the new track
    for index, codec in enumerate(source_subtitles):
        if codec != "mov_text" and codec not in _MKV_SUBTITLES:
            log.warning("Leaving out subtitle track %d: Matroska cannot hold codec '%s'.", index, codec)
            left_out += ["-map", f"-0:s:{index}"]
            continue
        position += 1
        if codec == "mov_text":
            converted += [f"-c:s:{position}", "srt"]
    return [
        ffmpeg, "-y", "-i", str(video), "-i", str(srt),
        "-map", "0:v", "-map", "0:a?", "-map", "1:0", "-map", "0:s?", *left_out, "-map", "0:t?",
        "-c", "copy", "-c:s:0", "srt", *converted,
        "-disposition:s", "-default", "-disposition:s:0", "default",  # other flags such as forced stay
        "-metadata:s:s:0", f"language={iso_639_2(language)}",
        str(out),
    ]


def stderr_tail(stderr: str, lines: int = STDERR_TAIL_LINES) -> str:
    return "\n".join(stderr.strip().splitlines()[-lines:])


def _start_ffmpeg(args: list[str]) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(args, capture_output=True, text=True, errors="replace")
    except OSError as err:
        raise FfmpegError(f"Could not start ffmpeg ({err}).") from err


def probe_subtitle_codecs(ffmpeg: str, video: Path) -> list[str]:
    # Without an output file ffmpeg only lists the streams and exits with 1; the mux reports unreadable input.
    return subtitle_codecs(_start_ffmpeg([ffmpeg, "-hide_banner", "-i", str(video)]).stderr)


def run_ffmpeg(args: list[str]) -> None:
    result = _start_ffmpeg(args)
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
    """Copy the input's streams into an .mkv and add the .srt as the default subtitle track."""

    name = "mux_subtitles"

    def run(self, context: PipelineContext) -> PipelineContext:
        config = context.config
        if context.srt_path is None:
            raise ValueError("MuxSubtitles needs context.srt_path; run the subtitle step first.")
        out = config.output_video.with_suffix(".mkv")
        config.output_dir.mkdir(parents=True, exist_ok=True)
        ffmpeg = check_ffmpeg()
        run_ffmpeg(
            mux_subtitles_args(
                ffmpeg, config.input_video, context.srt_path, config.target_lang, out,
                probe_subtitle_codecs(ffmpeg, config.input_video),
            )
        )
        return replace(context, output_video=out)
