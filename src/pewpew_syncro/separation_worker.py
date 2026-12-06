"""Worker of the voice separation; runs in the separation environment (see separation.py), never in the app's one.

`python -m pewpew_syncro.separation_worker VIDEO --language ja --ffmpeg EXE --model-dir DIR --voice-out FILE
--background-out FILE [--cpu]` writes the speech stem and the music plus effects stem as WAV files.
"""

from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
from importlib.metadata import entry_points
from pathlib import Path

from pewpew_syncro.separation import CHECKPOINT, CONFIG
from pewpew_syncro.steps.ffmpeg import audio_streams, probe_listing, run_ffmpeg, select_audio_stream


def extract_track(
    ffmpeg: str, source: Path, wav: Path, language: str, start: float | None = None, length: float | None = None
) -> None:
    """Write the audio track of `language`, or an excerpt of it, as the 44.1 kHz stereo the model expects."""
    chosen = select_audio_stream(audio_streams(probe_listing(ffmpeg, source)), language)
    seek = [] if start is None else ["-ss", str(start)]
    limit = [] if length is None else ["-t", str(length)]
    mapping = [] if chosen is None else ["-map", f"0:{chosen.index}"]
    run_ffmpeg([
        ffmpeg, "-y", *seek, "-i", str(source), *limit, *mapping,
        "-vn", "-ac", "2", "-ar", "44100", "-c:a", "pcm_s16le", str(wav),
    ])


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


def separate(args: argparse.Namespace) -> None:
    """Write the voice and the background stem; the stems appear only when both are complete."""
    if not args.cpu:
        import torch

        if not torch.cuda.is_available():
            raise RuntimeError("torch sees no GPU; use the separation-cpu extra (or --separation-extra cpu)")
    args.voice_out.parent.mkdir(parents=True, exist_ok=True)
    args.background_out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.voice_out.parent) as work:
        in_dir, out_dir = Path(work, "in"), Path(work, "out")
        in_dir.mkdir()
        extract_track(args.ffmpeg, args.input, in_dir / "clip.wav", args.language)
        run_msst(args.model_dir, in_dir, out_dir, args.cpu)
        stems = out_dir / "clip"
        background = Path(work, "background.wav")
        run_ffmpeg([
            args.ffmpeg, "-y", "-i", str(stems / "music.wav"), "-i", str(stems / "effects.wav"),
            "-filter_complex", "amix=inputs=2:normalize=0", "-c:a", "pcm_f32le", str(background),
        ])
        shutil.move(background, args.background_out)
        shutil.move(stems / "speech.wav", args.voice_out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Separate the voice from music and effects (BandIt Plus).")
    parser.add_argument("input", type=Path, help="video or audio file")
    parser.add_argument("--language", required=True, help="language of the audio track to separate")
    parser.add_argument("--ffmpeg", required=True, help="ffmpeg executable")
    parser.add_argument("--model-dir", type=Path, required=True, help="folder with the checkpoint and the config")
    parser.add_argument("--voice-out", type=Path, required=True)
    parser.add_argument("--background-out", type=Path, required=True)
    parser.add_argument("--cpu", action="store_true", help="run on the CPU instead of the first GPU")
    separate(parser.parse_args(argv))
    return 0


if __name__ == "__main__":
    sys.exit(main())
