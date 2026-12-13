"""Build a clip from pinned free sources: speech utterances, a music bed and effects, with the true stems.

The recipe is the `build` section of the clip's metadata.json. The mix, the true speech and the true background
are rendered together, so speech + background = mix holds sample by sample (16-bit integers).
"""

from __future__ import annotations

import hashlib
import io
import json
import subprocess
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from pewpew_syncro import tools
from pewpew_syncro.benchmarks import fetch
from pewpew_syncro.steps.subtitles import format_timestamp

REFERENCE_NAMES = {"speech": "reference-speech.wav", "background": "reference-background.wav"}
CHANNELS = 2
INT16_MAX = 32767
FULL_SCALE = 32768.0  # ffmpeg maps 16-bit samples to floats by this divisor
RATIO_TOLERANCE_DB = 0.05  # the measured speech-to-background ratio may differ this much from metadata.json
VIDEO = "color=c=black:s=640x360:r=5"


class BuildError(Exception):
    """A built clip could not be fetched, rendered or verified."""


@dataclass(frozen=True)
class Recipe:
    rate: int
    duration: float
    sources: dict[str, dict[str, Any]]
    utterances: list[dict[str, Any]]
    music: dict[str, Any]
    effects: list[dict[str, Any]]
    edge_fade: float
    ratio_db: float | None  # speech-to-background ratio recorded in metadata.json


def load_build(meta: dict[str, Any]) -> Recipe:
    """Parse the `build` section of a metadata.json dict; raise BuildError naming the bad field."""
    try:
        build = meta["build"]
        recipe = Recipe(
            rate=int(build["sample_rate"]), duration=float(build["duration_s"]), sources=build["sources"],
            utterances=build["utterances"], music=build["music"], effects=build["effects"],
            edge_fade=float(build["edge_fade_s"]), ratio_db=build["levels"].get("speech_to_background_db"),
        )
    except (KeyError, TypeError, ValueError) as err:
        raise BuildError(f"invalid or missing build field ({err!r})") from err
    used = {item["source"] for item in (*recipe.utterances, recipe.music, *recipe.effects)}
    if used - set(recipe.sources):
        raise BuildError(f"sources {sorted(used - set(recipe.sources))} are used but not defined")
    return recipe


def gain(db: float) -> float:
    return 10.0 ** (db / 20.0)


def _to_stereo(signal: np.ndarray) -> np.ndarray:
    return np.repeat(signal[:, None], CHANNELS, axis=1) if signal.ndim == 1 else signal


def _place(target: np.ndarray, part: np.ndarray, start: int) -> None:
    """Add `part` into `target` at sample `start`; what lies beyond the end is dropped."""
    end = min(start + len(part), len(target))
    if end > start:
        target[start:end] += part[: end - start]


def _fade(part: np.ndarray, fade_in: int, fade_out: int) -> np.ndarray:
    """Linear fades; a fade is at most half the part."""
    part = part.copy()
    fade_in, fade_out = min(fade_in, len(part) // 2), min(fade_out, len(part) // 2)
    if fade_in:
        part[:fade_in] *= np.linspace(0.0, 1.0, fade_in, endpoint=False)[:, None]
    if fade_out:
        part[len(part) - fade_out :] *= np.linspace(1.0, 0.0, fade_out, endpoint=False)[:, None]
    return part


def _cut(signal: np.ndarray, start: float, end: float | None, rate: int) -> np.ndarray:
    first = round(start * rate)
    last = len(signal) if end is None else round(end * rate)
    if first < 0 or last > len(signal) or last <= first:
        raise BuildError(f"range {start}..{end} s lies outside the source ({len(signal) / rate:.2f} s)")
    return signal[first:last]


def render(recipe: Recipe, audio: dict[str, np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
    """The speech stem and the background stem (music plus effects) as float arrays of shape (samples, 2).

    `audio` maps each source name to its samples at `recipe.rate`, mono or stereo. Every stem has exactly
    `recipe.duration` seconds, sample 0 being the clip start.
    """
    rate, total = recipe.rate, round(recipe.duration * recipe.rate)
    edge = round(recipe.edge_fade * rate)
    speech, background = np.zeros((total, CHANNELS)), np.zeros((total, CHANNELS))
    for item in recipe.utterances:
        part = _to_stereo(_cut(audio[item["source"]], item["start"], item["end"], rate)).astype(np.float64)
        _place(speech, _fade(part, edge, edge) * gain(item["gain_db"]), round(item["at"] * rate))
    music = recipe.music
    part = _to_stereo(_cut(audio[music["source"]], music["start"], music["start"] + recipe.duration, rate))
    fades = (round(music["fade_in_s"] * rate), round(music["fade_out_s"] * rate))
    _place(background, _fade(part.astype(np.float64), *fades) * gain(music["gain_db"]), 0)
    for item in recipe.effects:
        part = _to_stereo(_cut(audio[item["source"]], item.get("start", 0.0), item.get("end"), rate))
        part = _fade(part.astype(np.float64), edge, round(item["fade_out_s"] * rate))
        _place(background, part * gain(item["gain_db"]), round(item["at"] * rate))
    return speech, background


def quantize(speech: np.ndarray, background: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """16-bit (mix, speech, background) with speech + background == mix exactly.

    The mix and the speech are rounded; the background is their difference. It differs from the rounded
    background stem by at most one step, far below any level of interest.
    """
    mix = np.rint(speech + background)
    if np.abs(mix).max() > INT16_MAX:
        raise BuildError(f"the mix peaks at {np.abs(mix).max():.0f}, above 16 bits: lower a gain")
    speech_q = np.rint(speech)
    return mix.astype(np.int16), speech_q.astype(np.int16), (mix - speech_q).astype(np.int16)


def ratio_db(speech: np.ndarray, background: np.ndarray) -> float:
    """Energy of the speech stem over that of the background stem, in dB, over the whole clip."""
    speech, background = speech.astype(np.float64), background.astype(np.float64)
    return float(10.0 * np.log10(np.sum(speech**2) / np.sum(background**2)))


def wav_bytes(samples: np.ndarray, rate: int) -> bytes:
    """A 16-bit PCM WAV file; the same samples always give the same bytes."""
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as handle:
        handle.setnchannels(samples.shape[1])
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(samples.astype("<i2").tobytes())
    return buffer.getvalue()


def cues(recipe: Recipe) -> list[tuple[float, float, str]]:
    """(start, end, text) of each utterance as placed in the clip."""
    return [(i["at"], i["at"] + i["end"] - i["start"], i["text"]) for i in sorted(recipe.utterances, key=lambda i: i["at"])]


def render_cues(recipe: Recipe) -> str:
    blocks = [
        f"{number}\n{format_timestamp(start)} --> {format_timestamp(end)}\n{text}\n"
        for number, (start, end, text) in enumerate(cues(recipe), 1)
    ]
    return "\n".join(blocks)


def decode(ffmpeg: str, path: Path, rate: int) -> np.ndarray:
    """Decode a file to float samples of shape (samples, channels) at `rate`, with fixed resampler settings.

    The settings only matter for a source at another rate; the pinned sources are 44.1 kHz.
    """
    probe = subprocess.run([ffmpeg, "-hide_banner", "-i", str(path)], check=False, capture_output=True, text=True).stderr
    channels = 1 if ", mono," in probe else CHANNELS
    result = subprocess.run(
        [ffmpeg, "-v", "error", "-i", str(path), "-vn", "-ac", str(channels), "-af",
         f"aresample={rate}:filter_size=64:phase_shift=10:linear_interp=0", "-f", "f32le", "-"],
        check=False, capture_output=True,
    )
    if result.returncode:
        raise BuildError(f"ffmpeg could not decode {path.name}: {result.stderr.decode(errors='replace').strip()[-300:]}")
    samples = np.frombuffer(result.stdout, dtype="<f4").astype(np.float64) * FULL_SCALE
    return samples.reshape(-1, channels) if channels > 1 else samples


def _source_file(name: str, info: dict[str, Any], meta_path: Path, cache: Path) -> Path:
    """The verified source in the cache, downloaded when missing."""
    clip = fetch.Clip(
        name=name, path=meta_path, url=info["download_url"], size=info["size_bytes"], sha1=info["sha1"],
        sha256=info["sha256"], start="00:00:00", end="00:00:01", cache_name=info["cache_name"],
    )
    return fetch.fetch_source(clip, cache)[0]


def mux(ffmpeg: str, wav: Path, duration: float, target: Path) -> None:
    """A Matroska file of a black picture and the mix as FLAC, which is lossless: the audio stays sample exact."""
    command = [
        ffmpeg, "-y", "-v", "error", "-f", "lavfi", "-i", f"{VIDEO}:d={duration}", "-i", str(wav), "-map", "0:v", "-map", "1:a",
        "-map_metadata", "-1", "-c:v", "libx264", "-preset", "veryfast", "-crf", "30", "-pix_fmt", "yuv420p",
        "-c:a", "flac", "-shortest", "-f", "matroska", str(target),
    ]
    result = subprocess.run(command, check=False, capture_output=True, text=True)
    if result.returncode:
        raise BuildError(f"ffmpeg failed: {result.stderr.strip()[-500:]}")


def build_files(recipe: Recipe, audio: dict[str, np.ndarray]) -> tuple[dict[str, np.ndarray], float]:
    """Render and quantize; return the 16-bit arrays (`mix`, `speech`, `background`) and the measured ratio in dB."""
    speech, background = render(recipe, audio)
    mix, speech_q, background_q = quantize(speech, background)
    return {"mix": mix, "speech": speech_q, "background": background_q}, ratio_db(speech, background)


def is_current(stamp: Path, wanted: str, outputs: list[Path]) -> bool:
    return all(path.exists() for path in outputs) and stamp.exists() and stamp.read_text() == wanted


def build_clip(meta_path: Path, dest: Path, cache: Path) -> str:
    """Fetch the sources, render the clip to `dest/<name>/clip.mkv` and the true stems next to the metadata.

    Nothing is read from the network when the outputs of this recipe exist. Return a short status.
    """
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    recipe = load_build(meta)
    out_dir, clip_dir = dest / meta["name"], meta_path.parent
    target, stamp = out_dir / "clip.mkv", out_dir / "clip.range"
    references = [clip_dir / name for name in REFERENCE_NAMES.values()]
    wanted = hashlib.sha256(json.dumps(meta["build"], sort_keys=True).encode()).hexdigest()
    if is_current(stamp, wanted, [target, *references]):
        return "skipped, build exists"

    ffmpeg = tools.check_ffmpeg()
    audio = {
        name: decode(ffmpeg, _source_file(name, info, meta_path, cache), recipe.rate) for name, info in recipe.sources.items()
    }
    stems, measured = build_files(recipe, audio)
    if recipe.ratio_db is not None and abs(measured - recipe.ratio_db) > RATIO_TOLERANCE_DB:
        raise BuildError(f"speech-to-background ratio is {measured:.2f} dB, metadata.json says {recipe.ratio_db} dB")

    out_dir.mkdir(parents=True, exist_ok=True)
    mix_wav, part = out_dir / "mix.wav", out_dir / "clip.mkv.part"
    mix_wav.write_bytes(wav_bytes(stems["mix"], recipe.rate))
    try:
        mux(ffmpeg, mix_wav, recipe.duration, part)
        stored = decode(ffmpeg, part, recipe.rate)
        if not np.array_equal(np.rint(stored).astype(np.int16), stems["mix"]):
            raise BuildError("the audio of the muxed clip differs from the rendered mix")
        part.replace(target)
    finally:
        mix_wav.unlink(missing_ok=True)
        part.unlink(missing_ok=True)
    for kind, path in zip(REFERENCE_NAMES, references):
        path.write_bytes(wav_bytes(stems[kind], recipe.rate))
    stamp.write_text(wanted)

    expected = meta["build"].get("output_sha256", {})
    actual = {"mix": hashlib.sha256(wav_bytes(stems["mix"], recipe.rate)).hexdigest()} | {
        kind: hashlib.sha256(path.read_bytes()).hexdigest() for kind, path in zip(REFERENCE_NAMES, references)
    }
    note = "" if actual == expected else "; output checksums differ from metadata.json (another ffmpeg decoder?)"
    return f"built, speech-to-background {measured:.2f} dB{note}"
