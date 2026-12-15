#!/usr/bin/env bash
# One command for the separation quality bench: setup, public clips, weights, run, report block.
#
#   scripts/bench-separation.sh [--clips NAME ...] [--episode FILE]     (run it in the repository root)
#   scripts/bench-separation.sh --episode-only --episode FILE [--separation-model MODEL] [--inference-batch-size N]
#
# Any argument but --episode is passed on to `pewpew-syncro-bench --separation` (for example --clips NAME ...); the
# clip fetch is then limited to those clips. `--separation-model bandit-v2-multi` is passed on like that (the weights have
# to be fetched first: `pewpew-syncro-fetch-models --separation-model bandit-v2-multi --only-separation`) and, with
# --episode, also to the episode run, so both runs use the same model. Without it nothing changes (BandIt Plus).
# `--inference-batch-size N` is passed on the same way, to the clip bench and, with --episode, to the episode run (lower
# memory, longer runtime). Without it neither run gets the option and the model's own value stays.
# With --episode FILE the script also runs `pewpew-syncro-bench --episode FILE --separate-voice --preset best` after the clip
# bench (same separation extra; one run, preset best only: the separation does not depend on the preset), appends its report block to the one block to paste and cuts two 20 s excerpts of the
# episode's background stem, centred on the first two part seams (from the worker's part and overlap defaults).
# With --episode-only (it needs --episode FILE and no other argument but --separation-model and --inference-batch-size,
# which go to the episode run) the script runs the environment setup and only the
# episode step (the episode run and its seam excerpts): no clip fetch, no clip bench, no seam comparison. The block to paste
# is the episode part, headed by a line that says the clip bench was skipped.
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

# The same function is in scripts/founder-measure.sh; a test keeps the two copies identical.
# crash_cause FILE... : the cause of the first crashed bench report in the files, as one line, or nothing. That is the
# "CRASH in ..." text of the report plus the last exception line of its trace: a line that starts with an optionally dotted
# name ending in Error or Exception, followed by a colon or nothing. Only lines of that one report count (from the start
# marker to the end marker); a report without such a line gives the CRASH text alone. Plain bash, no tool of the PATH.
crash_cause() {
  local file line text="" exc="" in=0 crashed=0 re='^([A-Za-z_][A-Za-z0-9_.]*)?(Error|Exception)(:|$)'
  for file in "$@"; do
    [[ -f "$file" && -r "$file" ]] || continue
    in=0
    while IFS= read -r line || [[ -n "$line" ]]; do
      line="${line%$'\r'}"
      if [[ "$line" == "===== PEWPEW BENCH REPORT =====" ]]; then
        in=1 crashed=0 text="" exc=""
      elif [[ "$in" == 1 && "$line" == "===== END REPORT =====" ]]; then
        [[ "$crashed" == 1 ]] && break
        in=0
      elif [[ "$in" == 1 ]]; then
        if [[ "$line" == "status: CRASHED" ]]; then
          crashed=1
        elif [[ "$line" == "CRASH in "* && -z "$text" ]]; then
          text="$line" exc="" # an exception line before the CRASH line is not part of its trace
        elif [[ "$line" =~ $re ]]; then
          exc="$line"
        fi
      fi
    done <"$file"
    [[ "$in" == 1 && "$crashed" == 1 ]] && break # a crashed report that ends without its end marker still counts
    in=0 crashed=0 text="" exc=""
  done
  [[ "$crashed" == 1 ]] || return 0
  text="${text%"; results above are partial."}"
  [[ "${#text}" -le 120 ]] || text="${text:0:117}..." # the exception name must stay visible after the final length cut
  printf '%s%s%s\n' "$text" "${text:+${exc:+: }}" "$exc"
  return 0
}

[[ -f pyproject.toml && -f scripts/bench-separation.sh ]] || fail "run this script in the repository root: scripts/bench-separation.sh"

# --episode FILE and --episode-only are the script's own options; everything else goes to the clip bench.
episode=""
episode_only=0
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
    --episode-only)
      episode_only=1
      shift
      ;;
    *)
      clip_args+=("$1")
      shift
      ;;
  esac
done
# The model and the inference batch size of the clip bench are those of the episode run too (default: none given, the
# bench's own defaults). other_args are the arguments that are for the clip bench alone.
model_flags=()
batch_flags=()
other_args=()
for ((i = 0; i < ${#clip_args[@]}; i++)); do
  case "${clip_args[i]}" in
    --separation-model)
      [[ $((i + 1)) -lt ${#clip_args[@]} ]] || fail "--separation-model needs a model: --separation-model MODEL"
      model_flags=(--separation-model "${clip_args[i + 1]}")
      i=$((i + 1))
      ;;
    --separation-model=*) model_flags=(--separation-model "${clip_args[i]#--separation-model=}") ;;
    --inference-batch-size)
      [[ $((i + 1)) -lt ${#clip_args[@]} ]] || fail "--inference-batch-size needs a number: --inference-batch-size N"
      batch_flags=(--inference-batch-size "${clip_args[i + 1]}")
      i=$((i + 1))
      ;;
    --inference-batch-size=*) batch_flags=(--inference-batch-size "${clip_args[i]#--inference-batch-size=}") ;;
    *) other_args+=("${clip_args[i]}") ;;
  esac
done
model_shown=""
if [[ "${#model_flags[@]}" -gt 0 ]]; then
  model_shown=" ${model_flags[*]}"
fi
if [[ "${#batch_flags[@]}" -gt 0 ]]; then
  model_shown="$model_shown ${batch_flags[*]}" # the "Episode run:" line names both
fi
if [[ "$episode_only" == 1 ]]; then
  [[ -n "$episode" ]] || fail "--episode-only needs the episode file: --episode-only --episode FILE"
  [[ "${#other_args[@]}" -eq 0 ]] || fail "--episode-only runs no clip bench, so it takes no other argument than --separation-model and --inference-batch-size (got: ${other_args[*]})"
fi
if [[ -n "$episode" && ! -f "$episode" ]]; then
  fail "--episode: file not found: $episode"
fi
steps=4
episode_shown="$episode" # as the block shows it: relative to the repository root, never an absolute path
if [[ -n "$episode" ]]; then
  steps=5
  [[ "$episode_only" == 1 ]] && steps=3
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
# Two runs started in the same second get different folders, so their stems and excerpts never overwrite each other.
run_number=1
while [[ -e "$run_dir" ]]; do
  run_number=$((run_number + 1))
  run_dir="benchmarks/results/separation/$stamp-$run_number"
done
mkdir -p "$run_dir"
block="$run_dir/report-block.txt"

echo "== 1/$steps Separation environment (.venv-separation, extra separation-$separation_extra)" >&2
UV_PROJECT_ENVIRONMENT=.venv-separation uv sync --extra "separation-$separation_extra"

echo "== 2/$steps App environment (.venv${app_extra:+, extra $app_extra})" >&2
uv sync "${app_flags[@]}"

status=0
if [[ "$episode_only" == 1 ]]; then
  # No clip fetch and no clip bench: the block starts with the line that says so.
  echo "Clip bench skipped (--episode-only): this block holds the episode run only; the clip bench and its seam comparison did not run." >"$block"
  seam_flags=()
else
  # With --clips NAME ... only those clips are fetched, else all (copied from clips-dist/ in under a second; no film is downloaded).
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
  # Local-only clips (human-reference clips named with --clips) are not fetched: they are set up by hand and the fetch rejects them.
  fetchable=()
  for clip in ${only[@]+"${only[@]}"}; do
    meta="$(<"benchmarks/clips/$clip/metadata.json")" 2>/dev/null || meta=""
    [[ "$meta" =~ \"local_only\"[[:space:]]*:[[:space:]]*true ]] || fetchable+=("$clip")
  done
  fetch_flags=()
  if [[ "${#fetchable[@]}" -gt 0 ]]; then
    fetch_flags=(--only "${fetchable[@]}")
  fi

  if [[ "${SKIP_FETCH:-}" == "1" ]]; then
    echo "== 3/$steps Public clips: skipped (SKIP_FETCH=1)" >&2
  elif [[ "${#only[@]}" -gt 0 && "${#fetchable[@]}" -eq 0 ]]; then
    echo "== 3/$steps Public clips: nothing to fetch (only local-only clips named)" >&2
  else
    echo "== 3/$steps Public clips (benchmarks/media)" >&2
    uv run "${app_flags[@]}" pewpew-syncro-fetch-clips "${fetch_flags[@]}" >&2
  fi

  echo "== 4/$steps pewpew-syncro-bench --separation (the step fetches and verifies its weights first)" >&2
  status=0
  uv run "${app_flags[@]}" pewpew-syncro-bench --separation --separation-extra "$separation_extra" \
    "${seam_flags[@]}" --output "$run_dir/result.json" ${clip_args[@]+"${clip_args[@]}"} >"$block" || status=$?
fi

# The optional episode run: the whole pipeline with the voice separation on one video, its block appended to $block.
episode_status=0
episode_error=""
episode_cause=""
excerpts=()
excerpt_notes=()
excerpt_failed=0
if [[ -n "$episode" ]]; then
  episode_step=5
  [[ "$episode_only" == 1 ]] && episode_step=3
  echo "== $episode_step/$steps pewpew-syncro-bench --episode $episode --separate-voice --preset best (this takes a while)" >&2
  episode_block="$run_dir/episode-report-block.txt"
  uv run "${app_flags[@]}" pewpew-syncro-bench --episode "$episode" --separate-voice --preset best \
    --separation-extra "$separation_extra" ${model_flags[@]+"${model_flags[@]}"} ${batch_flags[@]+"${batch_flags[@]}"} --output "$run_dir/episode.json" >"$episode_block" || episode_status=$?
  {
    echo
    echo "Episode run: pewpew-syncro-bench --episode $episode_shown --separate-voice --preset best --separation-extra $separation_extra$model_shown"
    cat "$episode_block"
    if [[ "$episode_status" -ne 0 ]]; then
      echo "The episode run exited with $episode_status: a step failed or the run crashed; see the block above."
    fi
  } >>"$block"
  if [[ "$episode_status" -ne 0 ]]; then
    episode_error="the episode run exited with $episode_status (a step failed or the run crashed)"
    episode_cause="$(crash_cause "$episode_block")" # the CRASH text and the exception of a crashed report, else nothing
    [[ -z "$episode_cause" ]] || episode_error="$episode_error: ${episode_cause:0:300}"
    [[ "$episode_only" == 1 ]] || episode_error="$episode_error; the clip results are complete"
  fi

  # The first two part seams of the episode's background stem, from the worker's own part and overlap defaults.
  stem=""
  for candidate in "$run_dir"/episode-best/*.background.wav; do
    if [[ -z "$stem" && -f "$candidate" ]]; then
      stem="$candidate"
    fi
  done
  if [[ -z "$stem" ]]; then
    excerpt_failed=1; excerpt_notes+=("No background stem of the episode was written, so no seam excerpts were cut.")
  else
    # The length comes from the stem, the seams from separation_seams.seam_positions, the 20 s excerpts are sliced out
    # of the stem in Python: no ffmpeg or ffprobe is called here (see src/pewpew_syncro/benchmarks/seam_excerpts.py).
    name="$(basename "$episode")"
    name="${name%.*}"
    plan_status=0
    # --report: the second excerpt is cut at the seam with the largest background disagreement of the episode run, when
    # its result JSON has the per-seam figures; without them it is the second seam.
    plan="$(uv run "${app_flags[@]}" python -m pewpew_syncro.benchmarks.seam_excerpts "$stem" "$run_dir/excerpts" "$name" \
      --report "$run_dir/episode.json")" || plan_status=$?
    while IFS=$'\t' read -r kind first second third fourth; do
      if [[ "$kind" == "info" ]]; then
        if [[ "$second" -eq 0 ]]; then
          excerpt_notes+=("The episode ($first s) fits in one part of $third s and has no part seam: no seam excerpt was cut.")
        elif [[ "$second" -eq 1 ]]; then
          excerpt_notes+=("The episode ($first s) has only 1 part seam (parts of $third s, overlap $fourth s): one seam excerpt was cut.")
        fi
      elif [[ "$kind" == "cut" ]]; then
        excerpts+=("$fourth (seam $first at $second s, excerpt from $third s)")
      elif [[ "$kind" == "worst" ]]; then
        excerpt_notes+=("The second seam excerpt is at seam $first, the seam with the largest background disagreement of the parts ($second dB; -120 = identical).")
      elif [[ "$kind" == "error" ]]; then
        excerpt_failed=1; excerpt_notes+=("The seam excerpts could not be cut from $stem: $first")
      fi
    done <<<"$plan"
    if [[ "$plan_status" -ne 0 && "$excerpt_failed" -eq 0 ]]; then
      excerpt_failed=1; excerpt_notes+=("The seam excerpts could not be cut from $stem (the helper exited with $plan_status).")
    fi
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
if [[ "$episode_only" == 1 ]]; then
  echo "================================================================================"
else
  cat <<EOF
================================================================================
Listening excerpts (20 s per clip, mix and background, same offset):
  $run_dir/excerpts/<clip>.mix.wav
  $run_dir/excerpts/<clip>.background.wav
${seam_flags[0]:+Seam excerpt (20 s of the parted background centred on the first seam):
  $run_dir/excerpts/<clip>.background_seam1.wav
Seam_max excerpt (the same, centred on the seam with the largest background difference; only when that is not the first seam):
  $run_dir/excerpts/<clip>.background_seam_max.wav
}Result JSON: $run_dir/result.json
EOF
fi
if [[ -n "$episode" ]]; then
  if [[ "$episode_only" == 1 ]]; then
    echo "Episode run (preset best only; the clip bench was skipped, --episode-only):"
  else
    echo "Episode run (preset best only; its report block is the last part of the block above):"
  fi
  echo "  Result JSON: $run_dir/episode.json"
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
