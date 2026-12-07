#!/usr/bin/env bash
# One command for the separation quality bench: setup, public clips, weights, run, report block.
#
#   scripts/bench-separation.sh [--clips NAME ...]     (run it in the repository root)
#
# Any argument is passed on to `pewpew-syncro-bench --separation` (for example --clips NAME ...); the clip
# fetch is then limited to those clips.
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

echo "== 1/4 Separation environment (.venv-separation, extra separation-$separation_extra)" >&2
UV_PROJECT_ENVIRONMENT=.venv-separation uv sync --extra "separation-$separation_extra"

echo "== 2/4 App environment (.venv${app_extra:+, extra $app_extra})" >&2
uv sync "${app_flags[@]}"

# With --clips NAME ... only those clips are fetched, else all (about 3.4 GB of sources on the first run).
only=()
collecting=0
for arg in "$@"; do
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
  echo "== 3/4 Public clips: skipped (SKIP_FETCH=1)" >&2
else
  echo "== 3/4 Public clips (benchmarks/media)" >&2
  uv run "${app_flags[@]}" pewpew-syncro-fetch-clips "${fetch_flags[@]}" >&2
fi

echo "== 4/4 pewpew-syncro-bench --separation (the step fetches and verifies its weights first)" >&2
status=0
uv run "${app_flags[@]}" pewpew-syncro-bench --separation --separation-extra "$separation_extra" \
  "${seam_flags[@]}" --output "$run_dir/result.json" "$@" >"$block" || status=$?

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
if [[ "$status" -ne 0 ]]; then
  echo "The bench exited with $status: a clip failed, no clip ran or the run crashed; see the block above." >&2
fi
exit "$status"
