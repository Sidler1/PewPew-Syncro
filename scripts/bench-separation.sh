#!/usr/bin/env bash
# One command for the separation quality bench: setup, public clips, weights, run, report block.
#
#   scripts/bench-separation.sh [--clips NAME ...] [--episode FILE]     (run it in the repository root)
#
# Any argument but --episode is passed on to `pewpew-syncro-bench --separation` (for example --clips NAME ...); the
# clip fetch is then limited to those clips.
# With --episode FILE the script also runs `pewpew-syncro-bench --episode FILE --separate-voice` after the clip bench
# (same separation extra), appends its report block to the one block to paste and cuts two 20 s excerpts of the
# episode's background stem, centred on the first two part seams (from the worker's part and overlap defaults).
# Variables, all optional:
#   SEPARATION_EXTRA  rocm (default), cuda or cpu: the extra of the separation environment (separation-<extra>)
#   APP_EXTRA         extra of the app environment the bench itself runs in. Default: rocm for rocm, cuda for cuda,
#                     none for cpu. Set it to rocm-gfx110x on an RX 7000 card.
#   SKIP_FETCH=1      do not run pewpew-syncro-fetch-clips (the clips are already in benchmarks/media)
#   SEAM_PART_SECONDS length of the parts of the second, seam-comparison run (default 45; 0 turns the comparison off);
#                     SEAM_OVERLAP_SECONDS is their overlap (default 5)
# It sets no allocator or other environment tuning. Docs: docs/benchmarks/bench.md#separation-quality
set -euo pipefail

fail() {
  echo "Error: $*" >&2
  exit 2
}

[[ -f pyproject.toml && -f scripts/bench-separation.sh ]] || fail "run this script in the repository root: scripts/bench-separation.sh"

# --episode FILE is the script's own option; everything else goes to the clip bench.
episode=""
clip_args=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --episode)
      [[ $# -ge 2 && -n "$2" && "$2" != --* ]] || fail "--episode needs a video file: --episode FILE"
      episode="$2"
      shift 2
      ;;
    --episode=*)
      episode="${1#--episode=}"
      [[ -n "$episode" ]] || fail "--episode needs a video file: --episode FILE"
      shift
      ;;
    *)
      clip_args+=("$1")
      shift
      ;;
  esac
done
if [[ -n "$episode" && ! -f "$episode" ]]; then
  fail "--episode: file not found: $episode"
fi
steps=4
episode_shown="$episode" # as the block shows it: relative to the repository root, never an absolute path
if [[ -n "$episode" ]]; then
  steps=5
  episode_shown="${episode#"$PWD"/}"
  if [[ "$episode_shown" == /* ]]; then
    episode_shown=".../${episode##*/}"
  fi
fi

command -v uv >/dev/null 2>&1 || fail "uv is not installed (https://docs.astral.sh/uv/)"

separation_extra="${SEPARATION_EXTRA:-rocm}"
case "$separation_extra" in
  rocm | cuda) app_extra="${APP_EXTRA-$separation_extra}" ;;
  cpu) app_extra="${APP_EXTRA-}" ;;
  *) fail "SEPARATION_EXTRA must be rocm, cuda or cpu, not '$separation_extra'" ;;
esac
app_flags=()
if [[ -n "$app_extra" ]]; then
  app_flags=(--extra "$app_extra")
fi

seam_part_seconds="${SEAM_PART_SECONDS-45}"
seam_flags=()
if [[ -n "$seam_part_seconds" && "$seam_part_seconds" != "0" ]]; then
  seam_flags=(--seam-part-seconds "$seam_part_seconds" --seam-overlap-seconds "${SEAM_OVERLAP_SECONDS:-5}")
fi

# uv warns when a VIRTUAL_ENV of the shell differs from the project environment; the script names both itself.
unset VIRTUAL_ENV

stamp="$(date -u +%Y%m%dT%H%M%SZ)"
run_dir="benchmarks/results/separation/$stamp"
mkdir -p "$run_dir"
block="$run_dir/report-block.txt"

echo "== 1/$steps Separation environment (.venv-separation, extra separation-$separation_extra)" >&2
UV_PROJECT_ENVIRONMENT=.venv-separation uv sync --extra "separation-$separation_extra"

echo "== 2/$steps App environment (.venv${app_extra:+, extra $app_extra})" >&2
uv sync "${app_flags[@]}"

# With --clips NAME ... only those clips are fetched, else all (about 3.4 GB of sources on the first run).
only=()
collecting=0
for arg in ${clip_args[@]+"${clip_args[@]}"}; do
  if [[ "$arg" == "--clips" ]]; then
    collecting=1
  elif [[ "$arg" == --* ]]; then
    collecting=0
  elif [[ "$collecting" == 1 ]]; then
    only+=("$arg")
  fi
done
fetch_flags=()
if [[ "${#only[@]}" -gt 0 ]]; then
  fetch_flags=(--only "${only[@]}")
fi

if [[ "${SKIP_FETCH:-}" == "1" ]]; then
  echo "== 3/$steps Public clips: skipped (SKIP_FETCH=1)" >&2
else
  echo "== 3/$steps Public clips (benchmarks/media)" >&2
  uv run "${app_flags[@]}" pewpew-syncro-fetch-clips "${fetch_flags[@]}" >&2
fi

echo "== 4/$steps pewpew-syncro-bench --separation (the step fetches and verifies its weights first)" >&2
status=0
uv run "${app_flags[@]}" pewpew-syncro-bench --separation --separation-extra "$separation_extra" \
  "${seam_flags[@]}" --output "$run_dir/result.json" ${clip_args[@]+"${clip_args[@]}"} >"$block" || status=$?

# The optional episode run: the whole pipeline with the voice separation on one video, its block appended to $block.
episode_status=0
episode_error=""
excerpts=()
excerpt_notes=()
excerpt_failed=0
if [[ -n "$episode" ]]; then
  echo "== 5/$steps pewpew-syncro-bench --episode $episode --separate-voice (presets fast and best, this takes a while)" >&2
  episode_block="$run_dir/episode-report-block.txt"
  uv run "${app_flags[@]}" pewpew-syncro-bench --episode "$episode" --separate-voice \
    --separation-extra "$separation_extra" --output "$run_dir/episode.json" >"$episode_block" || episode_status=$?
  {
    echo
    echo "Episode run: pewpew-syncro-bench --episode $episode_shown --separate-voice --separation-extra $separation_extra"
    cat "$episode_block"
    if [[ "$episode_status" -ne 0 ]]; then
      echo "The episode run exited with $episode_status: a step failed or the run crashed; see the block above."
    fi
  } >>"$block"
  if [[ "$episode_status" -ne 0 ]]; then
    episode_error="the episode run exited with $episode_status (a step failed or the run crashed); the clip results are complete"
  fi

  # The first two part seams of the episode's background stem, from the worker's own part and overlap defaults.
  stem=""
  for preset in best fast; do
    for candidate in "$run_dir"/episode-"$preset"/*.background.wav; do
      if [[ -z "$stem" && -f "$candidate" ]]; then
        stem="$candidate"
      fi
    done
  done
  duration=""
  plan=""
  if [[ -z "$stem" ]]; then
    excerpt_failed=1; excerpt_notes+=("No background stem of the episode was written, so no seam excerpts were cut.")
  elif ! duration="$(ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 "$episode" 2>/dev/null)" ||
    [[ ! "$duration" =~ ^[0-9]+(\.[0-9]+)?$ ]]; then
    excerpt_failed=1; excerpt_notes+=("ffprobe could not read the duration of $episode_shown, so no seam excerpts were cut.")
  elif ! plan="$(uv run "${app_flags[@]}" python - "$duration" 2>/dev/null <<'PY'
import sys

from pewpew_syncro.separation_seams import seam_positions
from pewpew_syncro.separation_worker import OVERLAP_SECONDS, PART_SECONDS

duration, length = float(sys.argv[1]), 20.0
seams = seam_positions(duration, PART_SECONDS, OVERLAP_SECONDS)
print(f"info\t{len(seams)}\t{PART_SECONDS:g}\t{OVERLAP_SECONDS:g}")
for number, seam in enumerate(seams[:2], 1):
    print(f"cut\t{number}\t{seam:.3f}\t{max(0.0, min(seam - length / 2, duration - length)):.3f}")
PY
  )"; then
    excerpt_failed=1; excerpt_notes+=("The seam positions could not be computed, so no seam excerpts were cut.")
  else
    mkdir -p "$run_dir/excerpts"
    name="$(basename "$episode")"
    name="${name%.*}"
    while IFS=$'\t' read -r kind first second third; do
      if [[ "$kind" == "info" ]]; then
        if [[ "$first" -eq 0 ]]; then
          excerpt_notes+=("The episode ($duration s) fits in one part of $second s and has no part seam: no seam excerpt was cut.")
        elif [[ "$first" -eq 1 ]]; then
          excerpt_notes+=("The episode ($duration s) has only 1 part seam (parts of $second s, overlap $third s): one seam excerpt was cut.")
        fi
      elif [[ "$kind" == "cut" ]]; then
        target="$run_dir/excerpts/$name.background_seam$first.wav"
        if ffmpeg -nostdin -v error -y -ss "$third" -t 20 -i "$stem" -c:a pcm_f32le "$target"; then
          excerpts+=("$target (seam $first at $second s, excerpt from $third s)")
        else
          excerpt_failed=1; excerpt_notes+=("ffmpeg could not cut the seam $first excerpt from $stem.")
        fi
      fi
    done <<<"$plan"
  fi
  if [[ "$excerpt_failed" -eq 1 && "$episode_status" -eq 0 ]]; then
    episode_error="the seam excerpts of the episode could not be cut (see the notes above)"
    episode_status=1
  fi
fi

cat <<EOF

================================================================================
Paste everything between the two lines below (the whole report block) into the chat.
The block is also saved as $block
================================================================================
EOF
cat "$block"
cat <<EOF
================================================================================
Listening excerpts (20 s per clip, mix and background, same offset):
  $run_dir/excerpts/<clip>.mix.wav
  $run_dir/excerpts/<clip>.background.wav
${seam_flags[0]:+Seam excerpt (20 s of the parted background centred on the first seam):
  $run_dir/excerpts/<clip>.background_seam1.wav
}Result JSON: $run_dir/result.json
EOF
if [[ -n "$episode" ]]; then
  echo "Episode run (presets fast and best; its report block is the last part of the block above):"
  echo "  Result JSON: $run_dir/episode-fast.json and $run_dir/episode-best.json"
  if [[ "${#excerpts[@]}" -gt 0 ]]; then
    echo "Seam excerpts of the episode (20 s of its background stem, centred on a part seam):"
    printf '  %s\n' "${excerpts[@]}"
  fi
  if [[ "${#excerpt_notes[@]}" -gt 0 ]]; then
    printf 'Note: %s\n' "${excerpt_notes[@]}"
  fi
fi
if [[ "$status" -ne 0 ]]; then
  echo "The bench exited with $status: a clip failed, no clip ran or the run crashed; see the block above." >&2
fi
if [[ -n "$episode_error" ]]; then
  echo "Error: $episode_error" >&2
fi
if [[ "$status" -eq 0 ]]; then
  status="$episode_status"
fi
exit "$status"
