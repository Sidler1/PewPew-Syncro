"""BandIt Plus voice separation trial, not part of the pipeline.

Setup and results: docs/research/voice-separation-trial.md.
"""

from __future__ import annotations

import argparse
import json
import resource
import shutil
import sys
import tempfile
import time
import traceback
import wave
from importlib.metadata import entry_points
from pathlib import Path

from pewpew_syncro.benchmarks.fetch import BENCHMARKS_DIR
from pewpew_syncro.steps.ffmpeg import audio_streams, probe_listing, run_ffmpeg, select_audio_stream
from pewpew_syncro.tools import check_ffmpeg

MODEL_DIR = BENCHMARKS_DIR / "media" / "bandit-plus"
CHECKPOINT = "model_bandit_plus_dnr_sdr_11.47.chpt"
CONFIG = "config_dnr_bandit_bsrnn_multi_mus64.yaml"
EPISODE_SECONDS = 24 * 60
VRAM_LIMIT_GIB = 8
GIB = 1024**3


def timing(audio_seconds: float, wall_seconds: float) -> dict[str, float]:
    """Cost per audio minute, and the same rate applied to a 24-minute episode."""
    rate = wall_seconds / audio_seconds
    return {
        "audio_seconds": round(audio_seconds, 2),
        "wall_seconds": round(wall_seconds, 2),
        "seconds_per_audio_minute": round(rate * 60, 2),
        "episode_24min_seconds": round(rate * EPISODE_SECONDS, 1),
    }


def extract_excerpt(ffmpeg: str, source: Path, wav: Path, start: float | None, length: float | None) -> None:
    """Write the Japanese audio track, or an excerpt of it, as the 44.1 kHz stereo the model expects."""
    chosen = select_audio_stream(audio_streams(probe_listing(ffmpeg, source)), "ja")
    seek = [] if start is None else ["-ss", str(start)]
    limit = [] if length is None else ["-t", str(length)]
    mapping = [] if chosen is None else ["-map", f"0:{chosen.index}"]
    run_ffmpeg([
        ffmpeg, "-y", *seek, "-i", str(source), *limit, *mapping,
        "-vn", "-ac", "2", "-ar", "44100", "-c:a", "pcm_s16le", str(wav),
    ])


def wav_seconds(path: Path) -> float:
    with wave.open(str(path), "rb") as audio:
        return audio.getnframes() / audio.getframerate()


def run_msst(model_dir: Path, in_dir: Path, out_dir: Path, cpu: bool) -> None:
    """Run `msst inference` in this process, so that torch's memory peaks and the RSS cover it."""
    (script,) = entry_points(group="console_scripts", name="msst")
    main_function = script.load()
    argv = sys.argv
    sys.argv = [
        "msst", "inference", "--model_type", "bandit",
        "--config_path", str(model_dir / CONFIG),
        "--start_check_point", str(model_dir / CHECKPOINT),
        "--input_folder", str(in_dir), "--store_dir", str(out_dir),
        *(["--force_cpu"] if cpu else ["--device_ids", "0"]),
    ]
    try:
        main_function()
    except SystemExit as err:
        if err.code not in (None, 0):
            raise RuntimeError(f"msst inference exited with {err.code}") from err
    finally:
        sys.argv = argv


def separate(args: argparse.Namespace, report: dict) -> None:
    """Write voice.wav and rest.wav to the output folder and fill in the measurements."""
    if not args.input.is_file():
        raise FileNotFoundError(
            f"input {args.input} not found; fetch public clips with pewpew-syncro-fetch-clips, "
            "copy local-only clips in by hand (docs/benchmarks/clips.md)"
        )
    missing = [name for name in (CHECKPOINT, CONFIG) if not (args.model_dir / name).is_file()]
    if missing:
        raise FileNotFoundError(f"{', '.join(missing)} not found in {args.model_dir}")
    try:
        import torch
    except ImportError as err:
        raise RuntimeError("torch is missing; run with --extra separation-rocm or separation-cpu") from err
    if args.cpu:
        report["device"] = "cpu"
    elif torch.cuda.is_available():
        report["device"] = f"cuda:0 ({torch.cuda.get_device_name(0)})"
    else:
        raise RuntimeError("torch sees no GPU; pass --cpu to run on the CPU")

    ffmpeg = check_ffmpeg()
    with tempfile.TemporaryDirectory(dir=args.output_dir) as work:
        in_dir, out_dir = Path(work, "in"), Path(work, "out")
        in_dir.mkdir()
        mixture = in_dir / "clip.wav"
        extract_excerpt(ffmpeg, args.input, mixture, args.start, args.length)
        audio_seconds = wav_seconds(mixture)
        if not audio_seconds:
            raise ValueError("the excerpt holds no audio; check --start and --length")
        report["audio_seconds"] = round(audio_seconds, 2)
        began = time.monotonic()
        try:
            run_msst(args.model_dir, in_dir, out_dir, args.cpu)
            report.update(timing(audio_seconds, time.monotonic() - began))
        finally:  # the peaks matter most when the run fails, for example out of memory
            if not args.cpu:
                reserved = torch.cuda.max_memory_reserved() / GIB
                report["peak_vram_reserved_gib"] = round(reserved, 2)
                report["peak_vram_allocated_gib"] = round(torch.cuda.max_memory_allocated() / GIB, 2)
                report["vram_within_limit"] = reserved <= VRAM_LIMIT_GIB
        stems = out_dir / "clip"
        run_ffmpeg([
            ffmpeg, "-y", "-i", str(stems / "music.wav"), "-i", str(stems / "effects.wav"),
            "-filter_complex", "amix=inputs=2:normalize=0", "-c:a", "pcm_f32le", str(args.output_dir / "rest.wav"),
        ])
        shutil.move(stems / "speech.wav", args.output_dir / "voice.wav")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Separate speech from music and effects with BandIt Plus (trial).")
    parser.add_argument("input", type=Path, help="video or audio file")
    parser.add_argument("output_dir", type=Path, help="folder for voice.wav, rest.wav and trial.json")
    parser.add_argument("--start", type=float, help="start of the excerpt in seconds")
    parser.add_argument("--length", type=float, help="length of the excerpt in seconds")
    parser.add_argument("--model-dir", type=Path, default=MODEL_DIR, help="weights and config (default: %(default)s)")
    parser.add_argument("--cpu", action="store_true", help="run on the CPU instead of the first GPU")
    args = parser.parse_args(argv)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name in ("voice.wav", "rest.wav"):  # a failed run must not leave an earlier run's audio behind
        (args.output_dir / name).unlink(missing_ok=True)
    report = {
        "input": str(args.input), "start": args.start, "length": args.length, "device": None,
        "audio_seconds": None, "wall_seconds": None, "seconds_per_audio_minute": None, "episode_24min_seconds": None,
        "peak_vram_reserved_gib": None, "peak_vram_allocated_gib": None,
        "vram_limit_gib": VRAM_LIMIT_GIB, "vram_within_limit": None, "peak_rss_gib": None, "error": None,
    }
    try:
        separate(args, report)
    except Exception as err:  # noqa: BLE001  any failure belongs in the report
        traceback.print_exc()
        report["error"] = f"{type(err).__name__}: {err}"
    report["peak_rss_gib"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024 / GIB, 2)  # KiB on Linux
    text = json.dumps(report, indent=2)
    (args.output_dir / "trial.json").write_text(text + "\n", encoding="utf-8")
    print(text)
    return 1 if report["error"] else 0


if __name__ == "__main__":
    sys.exit(main())
