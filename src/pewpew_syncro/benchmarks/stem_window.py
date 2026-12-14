"""Per-stem check of the voice separation on one short window of each clip, on the CPU (no GPU, no pipeline step).

For each clip the window of `--window-seconds` that holds the most cue time is cut from the clip's Japanese track, the
separation worker (BandIt Plus unless `--separation-model` says otherwise) separates it with `--cpu --stems-dir`, and each of
the three stems (speech, music, effects) is scored inside the window's cues: RMS relative to the mix (dB) and the share of
the cue time in which the Silero judge finds speech. The mix gets the same Silero share as a reference.

    uv run python -m pewpew_syncro.benchmarks.stem_window --clips <name> [<name> ...] --out benchmarks/results/stem-window

The judge, its settings and the metrics are those of `separation_metrics` (the separation bench and `mix_speech`).

The separated stems are kept in a cache (`stem_cache`, default `benchmarks/results/stem-cache`, `--stem-cache DIR` or
`PEWPEW_STEM_CACHE` to move it), so a run that only changes the scoring does not separate again. A window whose stems came
from the cache has no separation time and no memory figure: it was not measured. Pass `--no-stem-cache` for every run that
measures runtime or memory (`scripts/separation-mini.sh` does).
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from pewpew_syncro.benchmarks import separation_metrics, stem_cache
from pewpew_syncro.benchmarks.bench import find_clips
from pewpew_syncro.benchmarks.fetch import CLIPS_DIR, DEFAULT_DEST
from pewpew_syncro.benchmarks.report_common import display_path, format_table
from pewpew_syncro.config import DEFAULT_SEPARATION_MODEL, SEPARATION_MODELS
from pewpew_syncro.separation import WORKER_MODULE, env_python, model_dir, model_files
from pewpew_syncro.separation_worker import (
    OVERLAP_SECONDS,
    PART_SECONDS,
    batch_size_value,
    extract_track,
)
from pewpew_syncro.tools import check_ffmpeg

Interval = tuple[float, float]
WINDOW_SECONDS = 30.0
STEMS = ("speech", "music", "effects")
WORKER_KEYS = ("wall_seconds", "extract_seconds", "model_seconds", "mix_seconds", "peak_rss_gib")
# Process memory after the model load and after the first part, kept in the result when the worker reports it.
MEMORY_KEYS = (
    "rss_after_load_peak_gib", "rss_after_load_gib", "rss_after_first_part_peak_gib", "rss_after_first_part_gib",
)
DEVICE = "cpu"  # the worker command below always passes --cpu
FROM_CACHE = "from cache, not measured"


def densest_window(cues: Sequence[Interval], duration: float, length: float = WINDOW_SECONDS) -> Interval:
    """The window (start, end) of `length` seconds inside [0, duration] that holds the most cue time.

    The cues are merged first, so overlapping cues count once. The best start is always a cue start or one `length`
    before a cue end (or an edge of the clip); among equal windows the earliest wins. A clip shorter than `length` gives
    the whole clip. The bounds are rounded to milliseconds.
    """
    merged = separation_metrics.merge_intervals(cues, duration)
    if duration <= length:
        return 0.0, round(duration, 3)
    last_start = duration - length
    candidates = {0.0, last_start}
    for start, end in merged:
        candidates.update((start, end - length))
    best_start, best_time = 0.0, -1.0
    for start in sorted(min(max(c, 0.0), last_start) for c in candidates):
        covered = sum(max(0.0, min(end, start + length) - max(begin, start)) for begin, end in merged)
        if covered > best_time + 1e-9:
            best_start, best_time = start, covered
    start = round(best_start, 3)
    return start, round(start + length, 3)


def cues_in_window(cues: Sequence[Interval], start: float, end: float) -> list[Interval]:
    """The cues clipped to [start, end] and moved so that the window starts at 0 (what the window's stems are timed in)."""
    clipped = separation_metrics.merge_intervals(cues, float("inf"))
    inside = [(max(a, start) - start, min(b, end) - start) for a, b in clipped if b > start and a < end]
    return separation_metrics.merge_intervals(inside, end - start)


def stem_row(stem: Any, mix: Any, rate: int, cues: Sequence[Interval]) -> dict[str, float | None]:
    """RMS of a stem inside the cues relative to the mix (dB) and the Silero speech share of the cue time in that stem."""
    return {
        "rms_in_cues_db": separation_metrics.rms_ratio_db(stem, mix, rate, cues),
        "silero_share": separation_metrics.voice_leakage(stem, rate, cues, vad=separation_metrics.silero_speech_spans),
    }


def window_row(stems: dict[str, Any], mix: Any, rate: int, cues: Sequence[Interval]) -> dict[str, Any]:
    """The rows of the three stems and the mix's own Silero share, of one window with its cues."""
    return {
        "cues": len(cues),
        "cue_seconds": round(separation_metrics.total_seconds(cues), 3),
        "mix_silero_share": separation_metrics.mix_speech_in_cues(mix, rate, cues),
        "stems": {name: stem_row(stems[name], mix, rate, cues) for name in STEMS},
    }


def worker_command(
    python: Path, source: Path, ffmpeg: str, folder: Path, outputs: Path, model: str = DEFAULT_SEPARATION_MODEL,
    batch_size: int | None = None,
) -> list[str]:
    """The worker's command line: CPU only, the speech stem to `outputs`, the raw music and effects stems to `outputs/stems`.

    `batch_size` adds `--inference-batch-size`; None adds nothing."""
    return [
        str(python), "-m", WORKER_MODULE, str(source), "--language", "ja", "--ffmpeg", ffmpeg, "--model-dir", str(folder),
        "--voice-out", str(outputs / "speech.wav"), "--background-out", str(outputs / "background.wav"), "--cpu",
        *([] if model == DEFAULT_SEPARATION_MODEL else ["--separation-model", model]),
        "--stems-dir", str(outputs / "stems"),
        *([] if batch_size is None else ["--inference-batch-size", str(batch_size)]),
    ]


def worker_stats(stdout: str) -> dict[str, Any]:
    """The JSON line the worker prints last; ValueError when there is none, TypeError when it is not an object."""
    lines = [line for line in stdout.splitlines() if line.strip()]
    try:
        stats = json.loads(lines[-1])
    except (IndexError, json.JSONDecodeError) as err:
        raise ValueError("the worker printed no stats line") from err
    if not isinstance(stats, dict):
        raise TypeError("the worker's last line is not a JSON object")
    return stats


def worker_figures(stats: dict[str, Any]) -> dict[str, Any]:
    """The runtime and memory figures of the worker's stats line kept in the result; the memory marks only when reported."""
    return {**{key: stats.get(key) for key in WORKER_KEYS}, **{key: stats[key] for key in MEMORY_KEYS if key in stats}}


def render(rows: dict[str, dict[str, Any]]) -> str:
    """Per clip and stem the RMS and share, with the mix's share and the window bounds; then the rows as one JSON line."""

    def cell(value: float | None, digits: int = 3) -> str:
        return "n/a" if value is None else f"{value:.{digits}f}"

    table = []
    for name, row in rows.items():
        for stem in STEMS:
            values = row["stems"][stem]
            table.append([
                name, f"{row['window_start_s']:.1f}-{row['window_end_s']:.1f}", str(row["cues"]), f"{row['cue_seconds']:.1f}", stem,
                cell(values["rms_in_cues_db"], 1), cell(values["silero_share"]), cell(row["mix_silero_share"]),
            ])
    text = format_table(["clip", "window s", "cues", "cue s", "stem", "RMS dB", "silero", "mix silero"], table)
    note = "RMS dB: stem RMS in the cues relative to the mix RMS there; silero: share of the cue time with speech by the Silero judge"
    where = [source_line(name, row) for name, row in rows.items() if "stems_from" in row]
    return "\n".join([text, "", note, *where, json.dumps(rows, ensure_ascii=False, separators=(",", ":"))]) + "\n"


def source_line(name: str, row: dict[str, Any]) -> str:
    """Whether the stems of a window came from the cache or were separated; a hit has no separation figures."""
    if row["stems_from"] == "cache":
        return f"stems of {name}: from the cache ({FROM_CACHE}: no separation time, no memory figure)"
    return f"stems of {name}: separated ({row['cache']})"


def run_clip(
    clip: Any, length: float, out: Path, python: Path, folder: Path, ffmpeg: str, model: str, batch_size: int | None = None,
    cache: stem_cache.StemCache | None = None, weights: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Cut the densest window of `clip`, separate it on the CPU and score the three stems; the files go to `out/<clip>`.

    With a `cache` (and the SHA-256 of the model's files in `weights`) the stems of an unchanged window come from the cache
    and the worker does not run; the row then has no worker figures. Without a cache the worker always runs."""
    import soundfile

    outputs = out / clip.name
    outputs.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="pewpew-stem-window-") as scratch:
        track = Path(scratch) / "track.wav"
        extract_track(ffmpeg, clip.video, track, "ja")
        info = soundfile.info(str(track))
        cues = separation_metrics.merge_intervals(((cue.start, cue.end) for cue in clip.ja), info.duration)
        start, end = densest_window(cues, info.duration, length)
        rate = info.samplerate
        mix, _ = soundfile.read(str(track), start=round(start * rate), stop=round(end * rate), dtype="float32", always_2d=True)
    window = outputs / "window.wav"
    soundfile.write(str(window), mix, rate, subtype="PCM_16")
    mix, _ = soundfile.read(str(window), dtype="float32", always_2d=True)  # what the worker reads, so mix and stems line up
    paths = {
        "speech": outputs / "speech.wav", "music": outputs / "stems" / "music.wav", "effects": outputs / "stems" / "effects.wav",
    }
    key = None if cache is None or weights is None else stem_cache.make_key(
        clip=clip.name, start=start, end=end, audio=stem_cache.audio_sha256(mix, rate), model=model, weights=weights,
        part_seconds=PART_SECONDS, overlap_seconds=OVERLAP_SECONDS, batch_size=batch_size, device=DEVICE, sample_rate=rate,
        channels=mix.shape[1],
    )
    hit = key is not None and cache.lookup(key, paths)
    state = "off" if key is None else "hit"
    stats = None
    if hit:
        (outputs / "worker.log").unlink(missing_ok=True)  # the log of an earlier run is not this run's
    else:
        result = subprocess.run(
            worker_command(python, window, ffmpeg, folder, outputs, model, batch_size), check=False, capture_output=True, text=True, errors="replace"
        )
        (outputs / "worker.log").write_text(result.stdout + result.stderr, encoding="utf-8")
        if result.returncode != 0:
            raise RuntimeError(f"the separation worker failed with exit code {result.returncode} ({display_path(outputs / 'worker.log')})")
        stats = worker_stats(result.stdout)
        if key is not None:
            try:
                cache.store(key, paths)
                state = "stored in the cache"
            except OSError as err:
                state = f"not stored in the cache: {err}"
    stems = {}
    for name, path in paths.items():
        stems[name], stem_rate = soundfile.read(str(path), dtype="float32", always_2d=True)
        if stem_rate != rate:
            raise RuntimeError(f"the {name} stem has {stem_rate} Hz, the window {rate} Hz")
    window_cues = cues_in_window(cues, start, end)
    return {
        "window_start_s": start, "window_end_s": end,
        **window_row(stems, mix, rate, window_cues),
        "stems_from": "cache" if hit else "separated", "cache": state,
        "worker": None if stats is None else worker_figures(stats),
        **({"timing": FROM_CACHE} if hit else {}),
        **({} if batch_size is None else {"inference_batch_size": batch_size}),
        "outputs": display_path(outputs),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Per-stem RMS and Silero share of the separation on the densest window of each clip (CPU only).")
    parser.add_argument("--media", type=Path, default=DEFAULT_DEST, help="folder of the fetched clips (default: %(default)s)")
    parser.add_argument("--clips", nargs="+", metavar="NAME", help="only these clips")
    parser.add_argument("--window-seconds", type=float, default=WINDOW_SECONDS, help="length of the window (default: %(default)s)")
    parser.add_argument("--out", type=Path, required=True, help="folder for the windows, stems and worker logs (git-ignored benchmarks/results/...)")
    parser.add_argument("--separation-model", choices=SEPARATION_MODELS, default=DEFAULT_SEPARATION_MODEL)
    parser.add_argument(
        "--inference-batch-size", type=batch_size_value, metavar="N",
        help="chunks the model runs at once (less memory, more time; default: the model's config)",
    )
    parser.add_argument(
        "--stem-cache", type=Path, metavar="DIR",
        help=f"folder of the stem cache (default: ${stem_cache.ENV_VAR} or {stem_cache.DEFAULT_ROOT})",
    )
    parser.add_argument(
        "--no-stem-cache", action="store_true",
        help="separate every window and neither read nor write the cache (use it for every run that measures runtime or memory)",
    )
    args = parser.parse_args(argv)
    if args.window_seconds <= 0:
        parser.error("--window-seconds must be positive")
    if args.no_stem_cache and args.stem_cache:
        parser.error("--stem-cache and --no-stem-cache exclude each other")
    clips, skipped = find_clips(CLIPS_DIR, args.media, args.clips, asr_only=True)  # only ja.srt is needed
    for name, why in skipped.items():
        print(f"Note: {name}: skipped, {why}", file=sys.stderr)
    ffmpeg = check_ffmpeg()
    folder = model_dir(args.separation_model)
    root = stem_cache.cache_root(args.no_stem_cache, args.stem_cache, os.environ)
    cache, weights = None, None
    if root is not None and clips:
        try:
            weights = stem_cache.file_digests(folder, model_files(args.separation_model))  # once per run
            cache = stem_cache.StemCache(root)
            print(f"Stem cache: {display_path(root)}", file=sys.stderr)
        except OSError as err:  # the worker names the missing weights itself
            print(f"Note: no stem cache, the weights could not be read: {err}", file=sys.stderr)
    rows: dict[str, dict[str, Any]] = {}
    for clip in clips:
        print(f"stem window: {clip.name}", file=sys.stderr, flush=True)
        rows[clip.name] = run_clip(
            clip, args.window_seconds, args.out, env_python(), folder, ffmpeg, args.separation_model, args.inference_batch_size, cache, weights
        )
        print(f"stem window: {clip.name}: {source_line(clip.name, rows[clip.name]).split(': ', 1)[1]}", file=sys.stderr, flush=True)
    if not rows:
        print("No clip was measured.", file=sys.stderr)
        return 1
    print(render(rows), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
