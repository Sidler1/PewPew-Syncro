"""Separate one whole clip and keep its voice stem where `cue_events --stems` reads it.

    uv run python -m pewpew_syncro.benchmarks.clip_stem --clip NAME --separation-model MODEL --out DIR

Runs the pipeline's separation step on the one clip (no second separation code) and writes `<DIR>/<clip>.voice.wav`, the
layout of `cue_events`, and `<DIR>/<clip>.voice.json`. The sidecar records the model, the video's SHA-256 and the stem's
SHA-256, so a later run can tell a stem of this model and this audio from any other. The folder belongs under the
git-ignored `benchmarks/results/`; stem and clip audio never go into the repository.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

from pewpew_syncro.benchmarks.bench import _clip_video
from pewpew_syncro.benchmarks.check_lines import is_local_only, local_video
from pewpew_syncro.benchmarks.cue_events import STEM_SUFFIX
from pewpew_syncro.benchmarks.fetch import CLIPS_DIR, DEFAULT_DEST
from pewpew_syncro.benchmarks.separation_bench import batch_worker_args
from pewpew_syncro.config import DEFAULT_SEPARATION_MODEL, SEPARATION_MODELS, Config
from pewpew_syncro.separation import SeparateVoice
from pewpew_syncro.steps.base import PipelineContext
from pewpew_syncro.tools import ToolError

SIDECAR_SUFFIX = ".voice.json"
EXTRAS = ("rocm", "cuda", "cpu")


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        while chunk := file.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


def clip_video(folder: Path, media_dir: Path) -> Path:
    """The video of a clip as `cue_events` finds it: the checked local-only file, else the fetched cut or the own video."""
    if is_local_only(folder):
        video, problem = local_video(folder)
        if video is None:
            raise ToolError(problem or f"{folder.name}: no video")
        return video
    video = _clip_video(folder, media_dir)
    if not video.is_file():
        raise ToolError(f"{folder.name}: the clip video is missing; run `uv run pewpew-syncro-fetch-clips`")
    return video


def make_stem(
    folder: Path, media_dir: Path, out_dir: Path, model: str, extra: str | None, batch_size: int | None
) -> Path:
    """Separate the clip and write its voice stem and sidecar to `out_dir`; the stem is the file returned."""
    video = clip_video(folder, media_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = out_dir / f"{folder.name}{STEM_SUFFIX}"
    sidecar = out_dir / f"{folder.name}{SIDECAR_SUFFIX}"
    sidecar.unlink(missing_ok=True)  # until the sidecar is written again, the stem counts as unproven
    with tempfile.TemporaryDirectory(prefix="pewpew-clip-stem-") as scratch:
        config = Config(input_video=video, output_dir=Path(scratch), separation_model=model, separation_extra=extra)
        context = SeparateVoice(batch_worker_args(batch_size)).run(PipelineContext(config))
        part = stem.with_name(stem.name + ".part")
        shutil.copyfile(context.artifacts["voice"], part)
        os.replace(part, stem)
    record = {
        "clip": folder.name, "separation_model": model, "inference_batch_size": batch_size,
        "video_sha256": file_sha256(video), "stem_sha256": file_sha256(stem),
    }
    sidecar.write_text(json.dumps(record, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return stem


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Separate one whole clip and keep its voice stem for cue_events --stems.")
    parser.add_argument("--clip", required=True, metavar="NAME", help="the clip folder name under benchmarks/clips")
    parser.add_argument("--separation-model", choices=SEPARATION_MODELS, default=DEFAULT_SEPARATION_MODEL)
    parser.add_argument("--separation-extra", choices=EXTRAS, default=None, help="the extra of the separation environment")
    parser.add_argument("--inference-batch-size", type=int, metavar="N", default=None, help="the worker's batch size")
    parser.add_argument("--media", type=Path, default=DEFAULT_DEST, help="folder of the fetched clips (default: %(default)s)")
    parser.add_argument("--out", type=Path, required=True, metavar="DIR", help="folder for the stem and its sidecar")
    args = parser.parse_args(argv)
    folder = CLIPS_DIR / args.clip
    if not (folder / "metadata.json").is_file():
        print(f"Error: no clip {args.clip} in {CLIPS_DIR}.", file=sys.stderr)
        return 2
    try:
        stem = make_stem(folder, args.media, args.out, args.separation_model, args.separation_extra, args.inference_batch_size)
    except (ToolError, OSError) as err:
        print(f"Error: {err}", file=sys.stderr)
        return 1
    print(f"Voice stem of {args.clip} ({args.separation_model}): {stem}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
