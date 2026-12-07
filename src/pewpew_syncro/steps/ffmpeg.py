"""Steps that call ffmpeg: audio extraction and subtitle muxing."""

from __future__ import annotations

import logging
import re
import subprocess
from collections.abc import Sequence
from dataclasses import dataclass, replace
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
# Groups: stream index, language tag if any, stream description.
_AUDIO_STREAM = re.compile(r"^ *Stream #0:(\d+)(?:\[\w+\])?(?:\(([^)]*)\))?: Audio: (.*)$", re.MULTILINE)
_CHANNELS = re.compile(r"\d+ Hz, (\d+ channels|[^ ,]+)")
_PTS_TIME = re.compile(r"pts_time:(-?\d+(?:\.\d+)?)")

# Title of the track that holds the background stem in the output .mkv.
BACKGROUND_TITLE = "Background (no voice)"

# ISO 639-1 -> ISO 639-2/B, the codes Matroska stores.
_ISO_639_2 = {
    "de": "ger", "en": "eng", "es": "spa", "fr": "fre", "it": "ita", "ja": "jpn",
    "ko": "kor", "nl": "dut", "pt": "por", "ru": "rus", "zh": "chi",
}
# ISO 639-2/T where it differs from /B; MP4 files carry these.
_ISO_639_2_T = {"de": "deu", "fr": "fra", "nl": "nld", "zh": "zho"}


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


@dataclass(frozen=True)
class AudioStream:
    index: int  # among all streams of the input
    language: str | None
    channels: str | None
    default: bool

    def __str__(self) -> str:
        channels = f", {self.channels}" if self.channels else ""
        return f"0:{self.index} (language {self.language or 'unknown'}{channels})"


def audio_streams(listing: str) -> list[AudioStream]:
    """The audio streams in `ffmpeg -i` output, in stream order."""
    streams = []
    for index, language, description in _AUDIO_STREAM.findall(listing):
        channels = _CHANNELS.search(description)
        streams.append(
            AudioStream(int(index), language or None, channels[1] if channels else None, "(default)" in description)
        )
    return sorted(streams, key=lambda stream: stream.index)


def select_audio_stream(streams: Sequence[AudioStream], source_lang: str) -> AudioStream | None:
    """The first stream tagged `source_lang`, else the default one, else the first; None without streams."""
    if not streams:
        return None
    tags = {source_lang, _ISO_639_2.get(source_lang), _ISO_639_2_T.get(source_lang)}
    tagged = [stream for stream in streams if stream.language and stream.language in tags]
    fallback = next((stream for stream in streams if stream.default), streams[0])
    chosen = tagged[0] if tagged else fallback
    if not tagged and len(streams) > 1:
        log.warning("No audio track is tagged with source language '%s'; using track %s.", source_lang, chosen)
    else:
        log.info("Using audio track %s.", chosen)
    return chosen


def first_timestamp(ffmpeg: str, source: Path, kind: str, index: int | None = None) -> float | None:
    """Seconds at which the first audio ("a") or video ("v") frame starts, as the container stores it.

    Read from the first frame (`-copyts` keeps the stored time instead of shifting it to 0). None when there is
    no such stream or ffmpeg cannot tell, which callers treat as 0.
    """
    mapping = f"0:{index}" if index is not None else f"0:{kind}:0"
    filtering = ["-af", "ashowinfo"] if kind == "a" else ["-vf", "showinfo"]
    command = [
        ffmpeg, "-hide_banner", "-copyts", "-i", str(source), "-map", mapping, f"-frames:{kind}", "1",
        *filtering, "-f", "null", "-",
    ]
    try:
        result = subprocess.run(command, check=False, capture_output=True, text=True, errors="replace")
    except OSError:
        return None
    found = _PTS_TIME.search(result.stderr)
    return float(found[1]) if found else None


def late_start(audio: float | None, video: float | None) -> float:
    """Seconds the audio starts after the video; 0 when it starts with it or earlier, or a start is unknown."""
    if audio is None or video is None:
        return 0.0
    return max(0.0, audio - video)


def late_start_padding(ffmpeg: str, source: Path, stream: int | None) -> list[str]:
    """The `-af` arguments that put the audio of input stream `stream` at the time the video puts it, so that a
    track that starts after the video begins with that much silence; no arguments when it starts with the video
    or earlier, or a start is unknown. The offset is in whole milliseconds."""
    offset = late_start(first_timestamp(ffmpeg, source, "a", stream), first_timestamp(ffmpeg, source, "v"))
    milliseconds = round(offset * 1000)
    return ["-af", f"adelay={milliseconds}:all=1"] if milliseconds > 0 else []


def extract_audio_args(
    ffmpeg: str, video: Path, wav: Path, stream: int | None = None, padding: Sequence[str] = ()
) -> list[str]:
    """Arguments that write the audio of input stream `stream` to `wav`; None leaves the choice to ffmpeg.

    `padding` is the `-af` of `late_start_padding`."""
    mapping = [] if stream is None else ["-map", f"0:{stream}"]
    return [
        ffmpeg, "-y", "-i", str(video), *mapping,
        "-vn", *padding, "-ac", "1", "-ar", str(SAMPLE_RATE), "-c:a", "pcm_s16le", str(wav),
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


def add_background_args(ffmpeg: str, video: Path, wav: Path, language: str, out: Path, audio_count: int) -> list[str]:
    """Arguments that copy all streams of `video` and add `wav` as one more audio track, FLAC 24-bit, not default.

    `audio_count` is the number of audio streams of `video`; the new one gets that output index.
    """
    new = f"a:{audio_count}"
    return [
        ffmpeg, "-y", "-i", str(video), "-i", str(wav),
        "-map", "0", "-map", "1:a:0", "-c", "copy",
        f"-c:{new}", "flac", f"-sample_fmt:{new}", "s32", f"-bits_per_raw_sample:{new}", "24",
        f"-metadata:s:{new}", f"title={BACKGROUND_TITLE}",
        f"-metadata:s:{new}", f"language={iso_639_2(language)}",
        f"-disposition:{new}", "0",
        "-f", "matroska", str(out),
    ]


def stderr_tail(stderr: str, lines: int = STDERR_TAIL_LINES) -> str:
    return "\n".join(stderr.strip().splitlines()[-lines:])


def _start_ffmpeg(args: list[str]) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(args, capture_output=True, text=True, errors="replace")
    except OSError as err:
        raise FfmpegError(f"Could not start ffmpeg ({err}).") from err


def probe_listing(ffmpeg: str, video: Path) -> str:
    # Without an output file ffmpeg only lists the streams and exits with 1; the next call reports unreadable input.
    return _start_ffmpeg([ffmpeg, "-hide_banner", "-i", str(video)]).stderr


def run_ffmpeg(args: list[str]) -> None:
    result = _start_ffmpeg(args)
    if result.returncode != 0:
        raise FfmpegError(
            f"ffmpeg failed with exit code {result.returncode}:\n{stderr_tail(result.stderr)}"
        )


class ExtractAudio:
    """Extract one audio track, preferably in the source language, as 16 kHz mono WAV for the ASR."""

    name = "extract_audio"

    def run(self, context: PipelineContext) -> PipelineContext:
        config = context.config
        config.output_dir.mkdir(parents=True, exist_ok=True)
        ffmpeg = check_ffmpeg()
        streams = audio_streams(probe_listing(ffmpeg, config.input_video))
        chosen = select_audio_stream(streams, config.source_lang)
        stream = chosen.index if chosen else None
        padding = late_start_padding(ffmpeg, config.input_video, stream)
        run_ffmpeg(extract_audio_args(ffmpeg, config.input_video, config.audio_path, stream, padding))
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
                subtitle_codecs(probe_listing(ffmpeg, config.input_video)),
            )
        )
        return replace(context, output_video=out)


class AddBackgroundTrack:
    """Add the background stem to the output .mkv as an extra audio track (FLAC 24-bit, not default).

    Runs after the separation. Without a background stem it does nothing. A failed remux only logs a warning:
    the .mkv stays as it was and the stems stay on disk.
    """

    name = "add_background_track"

    def run(self, context: PipelineContext) -> PipelineContext:
        wav = context.artifacts.get("background")
        video = context.output_video
        if wav is None or video is None:
            return context
        temp = video.with_name(f"{video.name}.background.tmp")
        try:
            if not wav.is_file():
                raise FfmpegError(f"The background stem {wav} does not exist.")
            ffmpeg = check_ffmpeg()
            count = len(audio_streams(probe_listing(ffmpeg, video)))
            run_ffmpeg(add_background_args(ffmpeg, video, wav, context.config.source_lang, temp, count))
            temp.replace(video)
        except (FfmpegError, OSError) as err:
            temp.unlink(missing_ok=True)
            log.warning(
                "Could not add the background track to %s; the file keeps its tracks and the stems stay on disk: %s",
                video, err,
            )
        return context
