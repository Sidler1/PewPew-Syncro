#!/usr/bin/env bash
# One command for the listening check of the annotated fight-clip lines: setup, public clip, local clip check,
# checklist TSV and listening excerpts.
#
#   scripts/check-lines.sh [--clips NAME ...]     (run it in the repository root)
#
# Any argument is passed on to python -m pewpew_syncro.benchmarks.check_lines (--clips, --output, --media).
# Variables, all optional:
#   SEPARATION_EXTRA  rocm, cuda or cpu: the extra of an existing separation environment (default: cpu)
#   SKIP_FETCH=1      do not run pewpew-syncro-fetch-clips (the clip is already in benchmarks/media)
# The output goes to benchmarks/results/check-lines/ (git-ignored); nothing of it is ever committed.
# Docs: docs/benchmarks/vocalizations.md#listening-check
set -euo pipefail

fail() {
  echo "Error: $*" >&2
  exit 2
}

[[ -f pyproject.toml && -f scripts/check-lines.sh ]] || fail "run this script in the repository root: scripts/check-lines.sh"
command -v uv >/dev/null 2>&1 || fail "uv is not installed (https://docs.astral.sh/uv/)"

# uv warns when a VIRTUAL_ENV of the shell differs from the project environment.
unset VIRTUAL_ENV

output="benchmarks/results/check-lines"
separation_extra="${SEPARATION_EXTRA:-cpu}"

echo "== 1/3 App environment (.venv)" >&2
uv sync

# Public clips with an annotation are fetched; a local-only clip (its metadata says "local_only": true) has nothing to fetch.
public=()
for annotation in benchmarks/clips/*/vocalizations.tsv; do
  folder="$(dirname "$annotation")"
  if ! grep -q '"local_only": *true' "$folder/metadata.json"; then
    public+=("$(basename "$folder")")
  fi
done

if [[ "${SKIP_FETCH:-}" == "1" ]]; then
  echo "== 2/3 Public clips: skipped (SKIP_FETCH=1)" >&2
else
  echo "== 2/3 Public clips (benchmarks/media): ${public[*]}" >&2
  uv run pewpew-syncro-fetch-clips --only "${public[@]}" >&2
fi

echo "== 3/3 Local clip check, checklist and excerpts ($output)" >&2
uv run python -m pewpew_syncro.benchmarks.check_lines --output "$output" --separation-extra "$separation_extra" "$@"

echo "Checklist: $output/checklist.tsv (fill in heard and text_ok); excerpts: $output/excerpts/"
