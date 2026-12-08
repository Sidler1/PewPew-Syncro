"""`mix_speech_in_cues` of the benchmark clips on the CPU, without running a separation.

The share of the cue time in which the Silero judge of `voice_leakage` (same settings, same resampling) finds speech in the
original mix of a clip. It does not depend on the separation model, so one run per clip serves every model:

    uv run python -m pewpew_syncro.benchmarks.mix_speech --clips <name> [<name> ...]

The mix is the track the separation step separates (`extract_track`, the clip's Japanese track). The cues are the clip's
ja.srt, merged and clipped like those of `--separation` (docs/benchmarks/bench.md).
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

from pewpew_syncro.benchmarks import separation_metrics
from pewpew_syncro.benchmarks.bench import find_clips
from pewpew_syncro.benchmarks.fetch import CLIPS_DIR, DEFAULT_DEST
from pewpew_syncro.benchmarks.report_common import ClipInput, format_table
from pewpew_syncro.benchmarks.separation_bench import mix_speech_metric
from pewpew_syncro.separation_worker import extract_track
from pewpew_syncro.tools import check_ffmpeg


def clip_mix_speech(clip: ClipInput, mix: Any, rate: int) -> dict[str, Any]:
    """The `mix_speech_in_cues` row of a clip from its mix samples: audio seconds, cues, cue seconds and the metric."""
    duration = len(mix) / rate
    cues = separation_metrics.merge_intervals(((cue.start, cue.end) for cue in clip.ja), duration)
    return {
        "audio_seconds": round(duration, 3),
        "cues": len(cues),
        "cue_seconds": round(separation_metrics.total_seconds(cues), 3),
        "mix_speech_in_cues": mix_speech_metric(mix, rate, cues),
    }


def render(rows: dict[str, dict[str, Any]]) -> str:
    """A table of the clips, then the result as one JSON line."""

    def cell(value: float | None) -> str:
        return "n/a" if value is None else f"{value:.3f}"

    table = format_table(
        ["clip", "audio s", "cues", "cue s", "mix_speech"],
        [[name, f"{row['audio_seconds']:.1f}", str(row["cues"]), f"{row['cue_seconds']:.1f}", cell(row["mix_speech_in_cues"])]
         for name, row in rows.items()],
    )
    note = (
        "mix_speech: share of the cue time with VAD speech in the original mix, the same judge and settings as the "
        "leakage of the separation bench (n/a = no cue time)"
    )
    return "\n".join([table, "", note, json.dumps(rows, ensure_ascii=False, separators=(",", ":"))]) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Share of the cue time with speech in the original mix of the clips (CPU only).")
    parser.add_argument("--media", type=Path, default=DEFAULT_DEST, help="folder of the fetched clips (default: %(default)s)")
    parser.add_argument("--clips", nargs="+", metavar="NAME", help="only these clips")
    args = parser.parse_args(argv)
    import soundfile

    clips, skipped = find_clips(CLIPS_DIR, args.media, args.clips, asr_only=True)  # only ja.srt is needed
    for name, why in skipped.items():
        print(f"Note: {name}: skipped, {why}", file=sys.stderr)
    rows: dict[str, dict[str, Any]] = {}
    ffmpeg = check_ffmpeg()
    with tempfile.TemporaryDirectory(prefix="pewpew-mix-speech-") as scratch:
        for clip in clips:
            print(f"mix speech: {clip.name}", file=sys.stderr, flush=True)
            mix_path = Path(scratch) / f"{clip.name}.wav"
            extract_track(ffmpeg, clip.video, mix_path, "ja")
            mix, rate = soundfile.read(str(mix_path), dtype="float32", always_2d=True)
            rows[clip.name] = clip_mix_speech(clip, mix, rate)
    if not rows:
        print("No clip was measured.", file=sys.stderr)
        return 1
    print(render(rows), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
