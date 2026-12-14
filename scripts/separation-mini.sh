#!/usr/bin/env bash
# The mini set of the voice separation on the CPU: one model, two runs, one after the other in the foreground.
#
#   scripts/separation-mini.sh [--separation-model bandit-plus|bandit-v2-multi] [--inference-batch-size N]
#                                                                  (run it in the repository root)
#
#   1. the built clip built-inakura-terraces (60 s, true stems, reference-based values):
#        SEPARATION_EXTRA=cpu SEAM_PART_SECONDS=0 SKIP_FETCH=1 scripts/bench-separation.sh --clips built-inakura-terraces
#          --separation-model MODEL [--inference-batch-size N]
#   2. one film window of 30 s, sisters-gion-1936 (44.2-74.2 s): BandIt Plus puts its speech into `effects`, Bandit v2 into
#      `speech`, so the Silero shares per stem show the direction:
#        uv run python -m pewpew_syncro.benchmarks.stem_window --clips sisters-gion-1936 --separation-model MODEL
#          [--inference-batch-size N] --out benchmarks/results/separation-mini/<UTC time>/stem-window --no-stem-cache
#
# The wall times are measured, so the film window runs with --no-stem-cache: the stem cache never serves a timed run.
#
# Default model: bandit-plus. bandit-v2-multi needs its weights first (`uv run pewpew-syncro-fetch-models
# --separation-model bandit-v2-multi --only-separation`); --inference-batch-size 1 lowers its RAM peak. Outputs and logs
# go to benchmarks/results/separation-mini/<UTC time>/ (git-ignored, relative paths). It prints each run's output, the
# wall time per run and the total, exits non-zero when a run fails, and refuses to start while another mini set or a
# separation worker runs. Nothing runs in the background.
set -euo pipefail

BUILT_CLIP="built-inakura-terraces"
FILM_CLIP="sisters-gion-1936"
LOCK="benchmarks/results/separation-mini.lock"

fail() {
  echo "Error: $*" >&2
  exit 2
}

[[ -f pyproject.toml && -f scripts/separation-mini.sh ]] || fail "run this script in the repository root: scripts/separation-mini.sh"

model="bandit-plus"
batch=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --separation-model)
      [[ $# -ge 2 && -n "$2" ]] || fail "--separation-model needs a model: --separation-model bandit-plus|bandit-v2-multi"
      model="$2"
      shift 2
      ;;
    --separation-model=*)
      model="${1#--separation-model=}"
      shift
      ;;
    --inference-batch-size)
      [[ $# -ge 2 && -n "$2" ]] || fail "--inference-batch-size needs a number: --inference-batch-size N"
      batch=(--inference-batch-size "$2")
      shift 2
      ;;
    --inference-batch-size=*)
      batch=(--inference-batch-size "${1#--inference-batch-size=}")
      shift
      ;;
    *) fail "unknown argument '$1'; usage: scripts/separation-mini.sh [--separation-model MODEL] [--inference-batch-size N]" ;;
  esac
done
case "$model" in
  bandit-plus | bandit-v2-multi) ;;
  *) fail "--separation-model must be bandit-plus or bandit-v2-multi, not '$model'" ;;
esac

command -v uv >/dev/null 2>&1 || fail "uv is not installed (https://docs.astral.sh/uv/)"
[[ -x .venv-separation/bin/python ]] ||
  fail "the separation environment .venv-separation is missing; build it with: UV_PROJECT_ENVIRONMENT=.venv-separation uv sync --extra separation-cpu"
for clip in "$BUILT_CLIP" "$FILM_CLIP"; do
  [[ -f "benchmarks/media/$clip/clip.mkv" ]] || fail "the clip $clip is not fetched; fetch or build it with: uv run pewpew-syncro-fetch-clips --only $clip"
done

# One mini set at a time (a lock folder with the pid of the script), and no separation worker of someone else.
mkdir -p benchmarks/results
if ! mkdir "$LOCK" 2>/dev/null; then
  other="$(cat "$LOCK/pid" 2>/dev/null || true)"
  if [[ -n "$other" ]] && kill -0 "$other" 2>/dev/null; then
    fail "another mini set is running (pid $other); wait for it"
  fi
  rm -rf "$LOCK"
  mkdir "$LOCK" || fail "could not take the lock $LOCK"
fi
echo "$$" >"$LOCK/pid"
trap 'rm -rf "$LOCK"' EXIT
if command -v pgrep >/dev/null 2>&1 && pgrep -f "pewpew_syncro.separation_worker" >/dev/null; then
  fail "a separation worker is running; the mini set runs alone, wait for it"
fi

unset VIRTUAL_ENV # uv warns when it differs from the project environment
run_dir="benchmarks/results/separation-mini/$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$run_dir"
echo "Mini set: model $model${batch[*]:+ ${batch[*]}}, CPU, outputs in $run_dir" >&2

run_one() { # run_one LABEL LOGFILE COMMAND...: prints the output, keeps it in LOGFILE, stops the script when the run fails
  local label="$1" log="$2" began="$SECONDS" code=0
  shift 2
  echo "== $label" >&2
  "$@" 2>&1 | tee "$log" || code=$?
  local took=$((SECONDS - began))
  echo "== $label: $took s (exit $code)" >&2
  times+=("$label: $took s")
  [[ "$code" -eq 0 ]] || { echo "Error: $label failed with exit $code; see $log" >&2; exit "$code"; }
}

times=()
total_began="$SECONDS"
run_one "1/2 built clip $BUILT_CLIP" "$run_dir/built-clip.txt" \
  env -u APP_EXTRA SEPARATION_EXTRA=cpu SEAM_PART_SECONDS=0 SKIP_FETCH=1 \
  scripts/bench-separation.sh --clips "$BUILT_CLIP" --separation-model "$model" ${batch[@]+"${batch[@]}"}
run_one "2/2 film window $FILM_CLIP" "$run_dir/stem-window.md" \
  uv run python -m pewpew_syncro.benchmarks.stem_window --clips "$FILM_CLIP" --separation-model "$model" \
  ${batch[@]+"${batch[@]}"} --out "$run_dir/stem-window" --no-stem-cache

echo "== Wall time per run" >&2
printf '  %s\n' "${times[@]}" >&2
echo "  total: $((SECONDS - total_began)) s" >&2
echo "Outputs: $run_dir/built-clip.txt, $run_dir/stem-window.md" >&2
