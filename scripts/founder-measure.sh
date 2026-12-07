#!/usr/bin/env bash
# One command for the founder's RX 9070 measurements: setup, downloads, every open part, report blocks, summary.
#
#   scripts/founder-measure.sh [--episode FILE] [--dbz FILE] [--only ID[,ID]...] [--skip ID[,ID]...]
#                              [--include-hold] [--list]      (run it in the repository root)
#
# It runs every open part of docs/benchmarks/open-measurements.md (the list is PART_TABLE below, one place) by calling the
# existing scripts/bench-separation.sh and the existing pewpew-syncro-bench / pewpew-syncro-fetch-* commands. There is no
# measurement code in this script.
#   --episode FILE   the whole episode for separation-episode (and episode-merge-gap-3, which is on hold)
#   --dbz FILE       Vegeta-Vs-Goku.mp4, copied to benchmarks/clips/dbz-goku-vs-vegeta/ if it is not there yet
#   --only IDS       run only these parts (also a part that is on hold)
#   --skip IDS       leave these parts out
#   --include-hold   also run the parts that are on hold (episode-merge-gap-3)
#   --list           print the part ids with what they need and stop
# A part whose input is missing is skipped with the reason. A failing part does not stop the others.
# Every report block is saved verbatim as docs/benchmarks/bench_<mode>_<date>.md (an episode run also as .json), with home,
# cache and repository path prefixes replaced by <home>, <cache>, <data> and <repo>. Nothing is committed or pushed.
# Right before the paste block it prints one `<part> NOT RUN: <reason>` line per skipped part and one
# `<part> FAILED (exit N): <last error line>` line per failed part. It also writes docs/benchmarks/bench_run-summary_<date>.md
# (same date, suffix and redaction rules): every part with status, reason, exit code and last error line.
# Variables, all optional:
#   SEPARATION_EXTRA  rocm (default), cuda or cpu, as in scripts/bench-separation.sh
#   APP_EXTRA         extra of the app environment (default: rocm for rocm, cuda for cuda, none for cpu; rocm-gfx110x on RX 7000)
#   SKIP_SETUP=1      do not run uv sync, the fetch commands and ollama pull (everything is installed and downloaded)
#   FOUNDER_MEASURE_DATE  the YYYYMMDD of the file names (default: today)
# It sets no allocator or other environment tuning. Docs: docs/benchmarks/open-measurements.md, docs/benchmarks/bench.md
set -uo pipefail

fail() {
  echo "Error: $*" >&2
  exit 2
}
log() { echo "$*" >&2; }

[[ -f pyproject.toml && -f scripts/founder-measure.sh ]] || fail "run this script in the repository root: scripts/founder-measure.sh"

# ---------------------------------------------------------------------------------------------------------------------
# The part list: one line per command, fields separated by |
#   id | group | needs | save | mode | command
# id     the part id of docs/benchmarks/open-measurements.md. Parts run in this order (the risky one last).
# group  separation, regression or backlog run by default; hold only with --include-hold or --only.
# needs  - (nothing), dbz (the local-only clip), episode (--episode FILE)
# save   block (the report block, saved as bench_<mode>_<date>.md), block+json (also the --output JSON),
#        none (a preparation step: pull, fetch), shared:<id> (measured by the command of that part)
# mode   the <mode> of the file name; - for none and shared
# command  words split at spaces. A first word pewpew-* runs as `uv run [--extra X] ...`, other words run as they are.
#        {OUT} is the --output file (benchmarks/results/founder-measure/<time>/<mode>.json), {EPISODE} the --episode
#        file, {EPISODE_ARGS} is `--episode FILE` when the episode is given and separation-episode runs, else nothing.
# ---------------------------------------------------------------------------------------------------------------------
PART_TABLE=(
  "separation-clips|separation|-|block|separation|scripts/bench-separation.sh {EPISODE_ARGS}"
  "separation-episode|separation|episode|shared:separation-clips|-|-"
  "regression-baseline|regression|dbz|block|fast_best|pewpew-syncro-bench --preset fast best --output {OUT}"
  "vad-on-off-gpu|backlog|dbz|none|-|pewpew-syncro-fetch-clips --only priest-of-darkness-fight-1936"
  "vad-on-off-gpu|backlog|dbz|block|vad-on|pewpew-syncro-bench --preset best --clips dbz-goku-vs-vegeta priest-of-darkness-fight-1936 --output {OUT}"
  "vad-on-off-gpu|backlog|dbz|block|vad-off|pewpew-syncro-bench --preset best --clips dbz-goku-vs-vegeta priest-of-darkness-fight-1936 --no-vad --output {OUT}"
  "vad-merge-gap-gpu|backlog|dbz|block|vad-merge-gap-0|pewpew-syncro-bench --asr-only --preset best --vad-merge-gap-s 0 --output {OUT}"
  "vad-merge-gap-gpu|backlog|dbz|block|vad-merge-gap-1|pewpew-syncro-bench --asr-only --preset best --vad-merge-gap-s 1 --output {OUT}"
  "vad-merge-gap-gpu|backlog|dbz|block|vad-merge-gap-30|pewpew-syncro-bench --asr-only --preset best --vad-merge-gap-s 30 --output {OUT}"
  "vad-pad-gpu|backlog|dbz|block|vad-pad-30-run1|pewpew-syncro-bench --asr-only --preset fast best --vad-pad-ms 30 --output {OUT}"
  "vad-pad-gpu|backlog|dbz|block|vad-pad-200-run1|pewpew-syncro-bench --asr-only --preset fast best --vad-pad-ms 200 --output {OUT}"
  "vad-pad-gpu|backlog|dbz|block|vad-pad-30-run2|pewpew-syncro-bench --asr-only --preset fast best --vad-pad-ms 30 --output {OUT}"
  "vad-pad-gpu|backlog|dbz|block|vad-pad-200-run2|pewpew-syncro-bench --asr-only --preset fast best --vad-pad-ms 200 --output {OUT}"
  "translation-vram-gpu|backlog|-|none|-|ollama pull translategemma:12b"
  "translation-vram-gpu|backlog|-|none|-|ollama pull qwen3:8b"
  "translation-vram-gpu|backlog|-|block|translate-translategemma-12b|pewpew-syncro-bench --translate-only --translation-model translategemma:12b --output {OUT}"
  "translation-vram-gpu|backlog|-|block|translate-qwen3-8b|pewpew-syncro-bench --translate-only --translation-model qwen3:8b --output {OUT}"
  "translation-12b-quants|backlog|-|none|-|ollama pull hf.co/mradermacher/translategemma-12b-it-i1-GGUF:i1-IQ4_XS"
  "translation-12b-quants|backlog|-|none|-|ollama pull hf.co/mradermacher/translategemma-12b-it-i1-GGUF:i1-Q3_K_M"
  "translation-12b-quants|backlog|-|block|translate-12b-i1-IQ4_XS|pewpew-syncro-bench --translate-only --translation-model hf.co/mradermacher/translategemma-12b-it-i1-GGUF:i1-IQ4_XS --output {OUT}"
  "translation-12b-quants|backlog|-|block|translate-12b-i1-Q3_K_M|pewpew-syncro-bench --translate-only --translation-model hf.co/mradermacher/translategemma-12b-it-i1-GGUF:i1-Q3_K_M --output {OUT}"
  "translation-context-gpu|backlog|-|block|context-3-best|pewpew-syncro-bench --translate-only --preset best --translation-context 3 --output {OUT}"
  "translation-context-gpu|backlog|-|block|context-0-best|pewpew-syncro-bench --translate-only --preset best --translation-context 0 --output {OUT}"
  "translation-context-gpu|backlog|-|block|context-3-fast|pewpew-syncro-bench --translate-only --preset fast --translation-context 3 --output {OUT}"
  "translation-context-gpu|backlog|-|block|context-0-fast|pewpew-syncro-bench --translate-only --preset fast --translation-context 0 --output {OUT}"
  "translation-swap|backlog|-|block|swap-best-4b|pewpew-syncro-bench --preset best --translation-model translategemma:4b --output {OUT}"
  "translation-swap|backlog|-|block|swap-fast-9b|pewpew-syncro-bench --preset fast --translation-model qwen3.5:9b --output {OUT}"
  "asr-beams-batch1|backlog|-|block|beams5-batch1|pewpew-syncro-bench --preset best --asr-beams 5 --asr-batch-size 1 --output {OUT}"
  "batch-spread|backlog|-|block|fast_best-batch2|pewpew-syncro-bench --preset fast best --asr-batch-size 2 --output {OUT}"
  "episode-merge-gap-3|hold|episode|block+json|episode-merge-gap-3|pewpew-syncro-bench --episode {EPISODE} --preset best --vad-merge-gap-s 3 --output {OUT}"
  "asr-split-gaps-gpu|backlog|-|block|split-off-run1|pewpew-syncro-bench --asr-only --preset best --asr-backend transformers --output {OUT}"
  "asr-split-gaps-gpu|backlog|-|block|split-on-run1|pewpew-syncro-bench --asr-only --preset best --asr-backend transformers --asr-split-at-gaps --output {OUT}"
  "asr-split-gaps-gpu|backlog|-|block|split-off-run2|pewpew-syncro-bench --asr-only --preset best --asr-backend transformers --output {OUT}"
  "asr-split-gaps-gpu|backlog|-|block|split-on-run2|pewpew-syncro-bench --asr-only --preset best --asr-backend transformers --asr-split-at-gaps --output {OUT}"
)

DBZ_DIR="benchmarks/clips/dbz-goku-vs-vegeta"
DBZ_FILE="$DBZ_DIR/Vegeta-Vs-Goku.mp4"
KEPT_DIR="docs/benchmarks"

# ---- arguments ------------------------------------------------------------------------------------------------------
episode=""
dbz_source=""
only=()
skip=()
include_hold=0
list_only=0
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
    --dbz)
      [[ $# -ge 2 && -n "$2" && "$2" != --* ]] || fail "--dbz needs the file Vegeta-Vs-Goku.mp4: --dbz FILE"
      dbz_source="$2"
      shift 2
      ;;
    --dbz=*)
      dbz_source="${1#--dbz=}"
      [[ -n "$dbz_source" ]] || fail "--dbz needs the file Vegeta-Vs-Goku.mp4: --dbz FILE"
      shift
      ;;
    --only | --skip)
      [[ $# -ge 2 && -n "$2" && "$2" != --* ]] || fail "$1 needs part ids: $1 ID[,ID]..."
      for item in ${2//,/ }; do
        if [[ "$1" == --only ]]; then only+=("$item"); else skip+=("$item"); fi
      done
      shift 2
      ;;
    --include-hold)
      include_hold=1
      shift
      ;;
    --list)
      list_only=1
      shift
      ;;
    -h | --help)
      echo "usage: scripts/founder-measure.sh [--episode FILE] [--dbz FILE] [--only ID[,ID]...] [--skip ID[,ID]...] [--include-hold] [--list]"
      exit 0
      ;;
    *) fail "unknown argument: $1 (see scripts/founder-measure.sh --help)" ;;
  esac
done

# The ids of the table, in order, once each.
part_ids=()
part_group=()
part_needs=()
for line in "${PART_TABLE[@]}"; do
  IFS='|' read -r id group needs _ <<<"$line"
  known=0
  for seen in ${part_ids[@]+"${part_ids[@]}"}; do
    [[ "$seen" == "$id" ]] && known=1
  done
  if [[ "$known" == 0 ]]; then
    part_ids+=("$id")
    part_group+=("$group")
    part_needs+=("$needs")
  fi
done
for wanted in ${only[@]+"${only[@]}"} ${skip[@]+"${skip[@]}"}; do
  found=0
  for id in "${part_ids[@]}"; do
    [[ "$id" == "$wanted" ]] && found=1
  done
  [[ "$found" == 1 ]] || fail "unknown part id: $wanted (see scripts/founder-measure.sh --list)"
done

if [[ "$list_only" == 1 ]]; then
  for i in "${!part_ids[@]}"; do
    printf '%s\tgroup %s\tneeds %s\n' "${part_ids[i]}" "${part_group[i]}" "${part_needs[i]}"
  done
  exit 0
fi

if [[ -n "$episode" && ! -f "$episode" ]]; then
  fail "--episode: file not found: $episode"
fi
if [[ -n "$dbz_source" && ! -f "$dbz_source" ]]; then
  fail "--dbz: file not found: $dbz_source"
fi

in_list() { # in_list WORD LIST... : success when WORD is one of LIST
  local word="$1" item
  shift
  for item in "$@"; do
    [[ "$item" == "$word" ]] && return 0
  done
  return 1
}
selected() { # selected ID
  local id="$1" group="" i
  for i in "${!part_ids[@]}"; do
    [[ "${part_ids[i]}" == "$id" ]] && group="${part_group[i]}"
  done
  if in_list "$id" ${skip[@]+"${skip[@]}"}; then return 1; fi
  if [[ "${#only[@]}" -gt 0 ]]; then
    in_list "$id" "${only[@]}"
    return
  fi
  [[ "$group" != hold || "$include_hold" == 1 ]]
}

command -v uv >/dev/null 2>&1 || fail "uv is not installed (https://docs.astral.sh/uv/)"

separation_extra="${SEPARATION_EXTRA:-rocm}"
case "$separation_extra" in
  rocm | cuda) app_extra="${APP_EXTRA-$separation_extra}" ;;
  cpu) app_extra="${APP_EXTRA-}" ;;
  *) fail "SEPARATION_EXTRA must be rocm, cuda or cpu, not '$separation_extra'" ;;
esac
export SEPARATION_EXTRA="$separation_extra" APP_EXTRA="$app_extra" # scripts/bench-separation.sh reads both
app_flags=()
if [[ -n "$app_extra" ]]; then
  app_flags=(--extra "$app_extra")
fi
# uv warns when a VIRTUAL_ENV of the shell differs from the project environment.
unset VIRTUAL_ENV

date_stamp="${FOUNDER_MEASURE_DATE:-$(date +%Y%m%d)}"
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
out_dir="benchmarks/results/founder-measure/$stamp" # git-ignored: logs and result JSON
mkdir -p "$out_dir" "$KEPT_DIR" || fail "cannot create $out_dir"

# ---- path redaction (rule: no home or cache prefix, so no account name, in a committed block) ----------------------
sed_literal() { printf '%s' "$1" | sed -e 's#[][\.*^$|/]#\\&#g'; } # a literal for a sed pattern with | as delimiter
redact_script="$out_dir/redact.sed"
: >"$redact_script"
add_prefix() { # add_prefix PATH PLACEHOLDER, only for a real prefix (not empty, not /)
  local prefix="${1%/}"
  [[ -n "$prefix" ]] || return 0
  printf 's|%s|%s|g\n' "$(sed_literal "$prefix")" "$2" >>"$redact_script"
}
add_prefix "${PWD:-}" "<repo>"
add_prefix "${XDG_CACHE_HOME:-${HOME:-}/.cache}" "<cache>"
add_prefix "${UV_CACHE_DIR:-}" "<cache>"
add_prefix "${XDG_DATA_HOME:-${HOME:-}/.local/share}" "<data>"
add_prefix "${HOME:-}" "<home>"
{ # any other home folder (another account, a path of a copied log)
  echo 's|/home/[^/[:space:]"'"'"']*|<home>|g'
  echo 's|/Users/[^/[:space:]"'"'"']*|<home>|g'
} >>"$redact_script"
redact() { sed -f "$redact_script" "$1"; }

# ---- results --------------------------------------------------------------------------------------------------------
setup_failures=()
written=()      # files written to docs/benchmarks
saved_blocks=() # the same blocks, for the combined output
part_status=()  # per part id: ok, failed, skipped, off
part_detail=()
part_code=()    # per part id: the exit code of the first failed command (failed parts only)
part_last=()    # per part id: the last error line of that command (failed parts only)
for _ in "${part_ids[@]}"; do
  part_status+=("off")
  part_detail+=("")
  part_code+=("")
  part_last+=("")
done
set_result() { # set_result ID STATUS DETAIL [EXIT_CODE ERROR_LINE]
  local i
  for i in "${!part_ids[@]}"; do
    if [[ "${part_ids[i]}" == "$1" ]]; then
      part_status[i]="$2"
      part_detail[i]="$3"
      part_code[i]="${4:-}"
      part_last[i]="${5:-}"
    fi
  done
}
result_of() { # result_of ID FIELD(status|detail|code|last)
  local i
  for i in "${!part_ids[@]}"; do
    if [[ "${part_ids[i]}" == "$1" ]]; then
      case "$2" in
        status) echo "${part_status[i]}" ;;
        code) echo "${part_code[i]}" ;;
        last) echo "${part_last[i]}" ;;
        *) echo "${part_detail[i]}" ;;
      esac
    fi
  done
}

step=0
run_status=0
run_error=""
run_out=""
run_err=""
error_line() { # error_line STATUS ERRFILE OUTFILE : the last error line of a failed command, redacted, at most 300 chars
  local line=""
  line="$(grep -E '^([A-Za-z_.]*(Error|Exception)|Error):' "$2" 2>/dev/null | tail -n 1)"
  [[ -n "$line" ]] || line="$(grep -i 'error\|exited\|failed\|not found' "$2" 2>/dev/null | tail -n 1)"
  [[ -n "$line" ]] || line="$(grep -v '^[[:space:]]*$' "$2" 2>/dev/null | tail -n 1)"
  [[ -n "$line" ]] || line="$(grep -v '^[[:space:]]*$' "$3" 2>/dev/null | tail -n 1)"
  [[ -n "$line" ]] || line="exit status $1"
  printf '%s' "$line" | sed -f "$redact_script" | cut -c1-300
}
run_command() { # run_command NAME WORD... : runs one command, logs in $out_dir, sets run_status, run_error, run_out, run_err
  local name="$1"
  shift
  step=$((step + 1))
  run_out="$out_dir/$(printf '%02d' "$step")-$name.out"
  run_err="$out_dir/$(printf '%02d' "$step")-$name.err"
  local words=()
  if [[ "$1" == pewpew-* ]]; then
    words=(uv run ${app_flags[@]+"${app_flags[@]}"} "$@")
  else
    words=("$@")
  fi
  log "== $name: ${words[*]}"
  "${words[@]}" 2>&1 >"$run_out" | tee "$run_err" >&2
  run_status="${PIPESTATUS[0]}"
  run_error=""
  if [[ "$run_status" -ne 0 ]]; then
    run_error="$(error_line "$run_status" "$run_err" "$run_out")"
  fi
}

# ---- setup ----------------------------------------------------------------------------------------------------------
setup_step() { # setup_step LABEL WORD... : a failed setup step is reported at the end; the parts run all the same
  local label="$1"
  shift
  run_command "setup-$label" "$@"
  if [[ "$run_status" -ne 0 ]]; then
    setup_failures+=("$label: $run_error")
  fi
}
if [[ "${SKIP_SETUP:-}" == "1" ]]; then
  log "== Setup skipped (SKIP_SETUP=1)"
else
  log "== Setup 1/5 Separation environment (.venv-separation, extra separation-$separation_extra)"
  UV_PROJECT_ENVIRONMENT=.venv-separation setup_step separation-env uv sync --extra "separation-$separation_extra"
  log "== Setup 2/5 App environment (.venv${app_extra:+, extra $app_extra})"
  setup_step app-env uv sync ${app_flags[@]+"${app_flags[@]}"}
  log "== Setup 3/5 Public clips (benchmarks/media)"
  setup_step fetch-clips pewpew-syncro-fetch-clips
  log "== Setup 4/5 Model files"
  setup_step fetch-models pewpew-syncro-fetch-models
  log "== Setup 5/5 Ollama models"
  if command -v ollama >/dev/null 2>&1; then
    setup_step pull-qwen ollama pull qwen3.5:9b
    setup_step pull-translategemma ollama pull translategemma:4b
  else
    setup_failures+=("ollama pull: ollama is not installed or not on the PATH")
    log "ollama is not on the PATH: the parts that translate will fail"
  fi
fi

# ---- the local-only clip --------------------------------------------------------------------------------------------
dbz_ok=0
dbz_reason=""
if [[ ! -f "$DBZ_FILE" && -n "$dbz_source" ]]; then
  mkdir -p "$DBZ_DIR" && cp "$dbz_source" "$DBZ_FILE" && log "== Copied the dbz clip into $DBZ_FILE"
fi
if [[ ! -f "$DBZ_FILE" ]]; then
  dbz_reason="$DBZ_FILE is missing: copy Vegeta-Vs-Goku.mp4 there or run the script again with --dbz FILE"
else
  expected="$(grep -o '"sha256": *"[0-9a-f]*"' "$DBZ_DIR/metadata.json" 2>/dev/null | head -n 1 | grep -o '[0-9a-f]\{64\}')"
  actual="$(sha256sum "$DBZ_FILE" | cut -d' ' -f1)"
  if [[ -n "$expected" && "$actual" != "$expected" ]]; then
    dbz_reason="$DBZ_FILE has the sha256 $actual, not the $expected of $DBZ_DIR/metadata.json: copy the right Vegeta-Vs-Goku.mp4"
  else
    dbz_ok=1
  fi
fi
[[ "$dbz_ok" == 1 ]] || log "dbz clip: $dbz_reason"

# ---- saving a block -------------------------------------------------------------------------------------------------
save_name=""
claim_name() { # claim_name MODE : sets save_name to bench_<mode>_<date>[_N], a name no file has yet
  local base="bench_${1}_${date_stamp}" n=1
  save_name="$base"
  while [[ -e "$KEPT_DIR/$save_name.md" || -e "$KEPT_DIR/$save_name.json" ]]; do
    n=$((n + 1))
    save_name="${base}_$n"
  done
}
save_note=""
save_block() { # save_block MODE BLOCKFILE [JSONFILE] : writes the redacted files; return 1 and save_note if there is no block
  local mode="$1" block="$2" json="${3:-}"
  save_note=""
  if [[ ! -s "$block" ]]; then
    save_note="no report block in the output"
    return 1
  fi
  claim_name "$mode"
  local target="$KEPT_DIR/$save_name.md" changed
  redact "$block" >"$target"
  changed="$(diff "$block" "$target" | grep -c '^<')"
  local failed_note=""
  [[ "$run_status" -eq 0 ]] || failed_note=" [the run failed: a crash block, not a result]"
  written+=("$target (${changed} lines with a path prefix redacted)$failed_note")
  saved_blocks+=("$target")
  if [[ -n "$json" && -f "$json" ]]; then
    redact "$json" >"$KEPT_DIR/$save_name.json"
    written+=("$KEPT_DIR/$save_name.json")
  elif [[ -n "$json" ]]; then
    save_note="the result file $json was not written"
  fi
}
marked_block() { # marked_block OUTFILE > the report block between the two marker lines
  sed -n '/^===== PEWPEW BENCH REPORT =====$/,/^===== END REPORT =====$/p' "$1"
}

# ---- the parts ------------------------------------------------------------------------------------------------------
build_words() { # build_words COMMAND OUTFILE : words of the command in the array `words`
  local token
  words=()
  # shellcheck disable=SC2086 # the command words are split on purpose; globbing is off
  for token in $1; do
    case "$token" in
      "{OUT}") words+=("$2") ;;
      "{EPISODE}") words+=("$episode") ;;
      "{EPISODE_ARGS}")
        if [[ -n "$episode" ]] && selected separation-episode; then
          words+=(--episode "$episode")
        fi
        ;;
      *) words+=("$token") ;;
    esac
  done
}

run_part() { # run_part ID
  local id="$1" line lid needs save mode cmd part_failed=0 part_error="" runs=0 ok_runs=0 prepared=1 first_needs=""
  local first_code="" first_last=""
  for line in "${PART_TABLE[@]}"; do
    IFS='|' read -r lid _ needs _ <<<"$line"
    [[ "$lid" == "$id" ]] && first_needs="$needs" && break
  done
  case "$first_needs" in
    dbz)
      if [[ "$dbz_ok" != 1 ]]; then
        set_result "$id" skipped "needs the dbz clip: $dbz_reason"
        return
      fi
      ;;
    episode)
      if [[ -z "$episode" ]]; then
        set_result "$id" skipped "needs the episode file: run the script again with --episode FILE"
        return
      fi
      ;;
  esac
  for line in "${PART_TABLE[@]}"; do
    IFS='|' read -r lid _ needs save mode cmd <<<"$line"
    [[ "$lid" == "$id" ]] || continue
    case "$save" in
      shared:*) return ;; # measured by the command of another part, whose result it takes over at the end
    esac
    if [[ "$prepared" == 0 ]]; then
      continue # a preparation step of this part failed: its measurements cannot run
    fi
    local out_file="$out_dir/$mode.json" words=()
    build_words "$cmd" "$out_file"
    if [[ "$save" == none ]]; then
      run_command "$id-prepare" "${words[@]}"
      if [[ "$run_status" -ne 0 ]]; then
        part_failed=1
        prepared=0
        part_error="${words[*]}: $run_error"
        first_code="$run_status"
        first_last="$run_error"
      fi
      continue
    fi
    runs=$((runs + 1))
    run_command "$mode" "${words[@]}"
    local block_file="$out_dir/$mode.block" json_file=""
    if [[ "$id" == separation-clips ]]; then
      # scripts/bench-separation.sh saves the one block (clips, and the episode run appended) and names it.
      local saved_as
      saved_as="$(sed -n 's/^The block is also saved as //p' "$run_out" | head -n 1)"
      if [[ -n "$saved_as" && -f "$saved_as" ]]; then cp "$saved_as" "$block_file"; else marked_block "$run_out" >"$block_file"; fi
      if grep -q 'Result JSON: .*episode\.json' "$run_out"; then
        json_file="$(sed -n 's/^ *Result JSON: \(.*episode\.json\)$/\1/p' "$run_out" | head -n 1)"
      fi
    else
      marked_block "$run_out" >"$block_file"
      [[ "$save" == block+json ]] && json_file="$out_file"
    fi
    if save_block "$mode" "$block_file" "$json_file"; then
      [[ -z "$save_note" ]] || log "note: $save_note"
    elif [[ "$run_status" -eq 0 ]]; then
      run_status=1 # exit 0 without a report block is not a measurement
      run_error="$save_note"
    fi
    if [[ "$run_status" -ne 0 ]]; then
      part_failed=1
      if [[ -z "$part_error" ]]; then
        part_error="$mode: $run_error"
        first_code="$run_status"
        first_last="$run_error"
      fi
    else
      ok_runs=$((ok_runs + 1))
    fi
  done
  if [[ "$part_failed" == 1 && "$prepared" == 0 ]]; then
    set_result "$id" failed "$part_error (preparation failed; $ok_runs of its runs ran ok)" "$first_code" "$first_last"
  elif [[ "$part_failed" == 1 ]]; then
    set_result "$id" failed "$part_error ($ok_runs of $runs runs ok)" "$first_code" "$first_last"
  else
    set_result "$id" ok "$runs run$([[ "$runs" -eq 1 ]] || echo s)"
  fi
}

set -f # no globbing of the command words
any_part=0
for id in "${part_ids[@]}"; do
  if selected "$id"; then
    any_part=1
    # separation-episode shares the separation-clips command; make sure it runs when only the episode part is selected
    if [[ "$id" == separation-episode ]]; then
      if selected separation-clips; then continue; fi
      if [[ -z "$episode" ]]; then
        set_result "$id" skipped "needs the episode file: run the script again with --episode FILE"
        continue
      fi
      run_part separation-clips
      set_result separation-episode "$(result_of separation-clips status)" "$(result_of separation-clips detail) (the run of separation-clips)" \
        "$(result_of separation-clips code)" "$(result_of separation-clips last)"
      set_result separation-clips off ""
      continue
    fi
    log "== Part $id"
    run_part "$id"
  fi
done
set +f
if [[ "$any_part" == 0 ]]; then
  log "No part selected."
fi
# separation-episode takes over the result of the one run that measured both
if selected separation-episode && selected separation-clips; then
  if [[ -z "$episode" ]]; then
    set_result separation-episode skipped "needs the episode file: run the script again with --episode FILE"
  else
    set_result separation-episode "$(result_of separation-clips status)" "$(result_of separation-clips detail) (the same run as separation-clips)" \
      "$(result_of separation-clips code)" "$(result_of separation-clips last)"
  fi
fi

# ---- the run summary file and the prominent lines ---------------------------------------------------------------------
cell() { printf '%s' "${1//|/\\|}"; } # a table cell: a | in the text must not end the cell
write_summary() { # writes docs/benchmarks/bench_run-summary_<date>[_N].md (redacted) and lists it in `written`
  local raw="$out_dir/run-summary.raw" i status code last detail target changed
  {
    echo "# Founder measurement run summary $date_stamp"
    echo
    echo "Written by scripts/founder-measure.sh (run at $stamp UTC, separation extra $separation_extra, episode file: $([[ -n "$episode" ]] && echo given || echo "not given"))."
    echo
    echo "| part | status | exit code | detail or reason | last error line |"
    echo "|---|---|---|---|---|"
    for i in "${!part_ids[@]}"; do
      status="${part_status[i]}"
      detail="${part_detail[i]}"
      code="-"
      last="-"
      case "$status" in
        failed)
          code="${part_code[i]:--}"
          last="${part_last[i]:--}"
          ;;
        off)
          status="not run"
          detail="not selected or on hold"
          ;;
      esac
      printf '| %s | %s | %s | %s | %s |\n' "${part_ids[i]}" "$status" "$code" "$(cell "$detail")" "$(cell "$last")"
    done
    if [[ "${#setup_failures[@]}" -gt 0 ]]; then
      echo
      echo "Setup steps that failed (the parts ran all the same):"
      echo
      printf -- '- %s\n' "${setup_failures[@]}"
    fi
  } >"$raw"
  claim_name run-summary
  target="$KEPT_DIR/$save_name.md"
  redact "$raw" >"$target"
  changed="$(diff "$raw" "$target" | grep -c '^<')"
  written+=("$target (${changed} lines with a path prefix redacted)")
}
write_summary

print_prominent_lines() { # one line per skipped part (NOT RUN) and per failed part (FAILED), before the paste block
  local i shown=0
  for i in "${!part_ids[@]}"; do
    case "${part_status[i]}" in
      skipped)
        [[ "$shown" == 1 ]] || echo
        shown=1
        printf '%s NOT RUN: %s\n' "${part_ids[i]}" "${part_detail[i]}"
        ;;
      failed)
        [[ "$shown" == 1 ]] || echo
        shown=1
        printf '%s FAILED (exit %s): %s\n' "${part_ids[i]}" "${part_code[i]:-?}" "${part_last[i]:-no error line}"
        ;;
    esac
  done
}

# ---- output ---------------------------------------------------------------------------------------------------------
print_prominent_lines
cat <<EOF

================================================================================
Paste everything between the two lines below (every saved report block) into the chat.
Each block is also saved in $KEPT_DIR/ (see the list of files after the summary).
================================================================================
EOF
for file in ${saved_blocks[@]+"${saved_blocks[@]}"}; do
  echo "----- ${file##*/} -----"
  cat "$file"
done
echo "================================================================================"
echo
echo "== Summary"
failed=0
for i in "${!part_ids[@]}"; do
  case "${part_status[i]}" in
    ok) printf '  ok       %-26s %s\n' "${part_ids[i]}" "${part_detail[i]}" ;;
    failed)
      printf '  failed   %-26s %s\n' "${part_ids[i]}" "${part_detail[i]}"
      failed=$((failed + 1))
      ;;
    skipped) printf '  skipped  %-26s %s\n' "${part_ids[i]}" "${part_detail[i]}" ;;
    *) printf '  not run  %-26s %s\n' "${part_ids[i]}" "(not selected or on hold)" ;;
  esac
done
if [[ "${#setup_failures[@]}" -gt 0 ]]; then
  echo "Setup steps that failed (the parts ran all the same):"
  printf '  %s\n' "${setup_failures[@]}"
fi
echo
if [[ "${#written[@]}" -gt 0 ]]; then
  echo "Files written (docs/benchmarks, not committed):"
  printf '  %s\n' "${written[@]}"
else
  echo "No report file was written."
fi
cat <<EOF
Each file holds its report block unchanged except that home, cache and repository path prefixes were replaced by <home>,
<cache>, <data> and <repo> (the lines counted above). Logs and the result JSON are in $out_dir/ (git-ignored).
Nothing was committed or pushed; the files listed above are the ones to commit.
EOF
if [[ "$failed" -gt 0 ]]; then
  echo "$failed part(s) failed; the others ran." >&2
  exit 1
fi
exit 0
