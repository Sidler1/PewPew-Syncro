#!/usr/bin/env bash
# One command for the founder's RX 9070 measurements: setup, downloads, every open part, report blocks, summary.
#
#   scripts/founder-measure.sh [--episode FILE] [--dbz FILE] [--overlord-episode FILE --overlord-ja FILE --overlord-de FILE]
#                              [--only ID[,ID]...] [--skip ID[,ID]...] [--include-backlog] [--include-hold] [--list]
#                              (run it in the repository root)
#
# A default run runs only the parts that are still open and needed for current work (status open, group not backlog or hold,
# see docs/benchmarks/open-measurements.md; the list is PART_TABLE below, one place) by calling the existing
# scripts/bench-separation.sh and the existing pewpew-syncro-bench / pewpew-syncro-fetch-* commands. There is no
# measurement code in this script. It leaves out, and says so, the frozen tuning backlog, the parts on hold and the parts
# that are done; the Ollama models it pulls are those of the presets the selected parts name.
#   --episode FILE   the whole episode for separation-episode and separation-episode-bandit-v2 (and episode-merge-gap-3 and
#                    vad-extra-episode, which are on hold). Each runs scripts/bench-separation.sh --episode-only --episode FILE
#                    (the second with --separation-model bandit-v2-multi --inference-batch-size 1): no clip bench, unless
#                    separation-clips is selected too, which runs once on its own without --episode.
#   --dbz FILE       Vegeta-Vs-Goku.mp4, copied to benchmarks/clips/dbz-goku-vs-vegeta/ if it is not there yet (the part
#                    separation-clips-bandit-v2 needs it: it measures the same six clips as separation-clips, and the built
#                    clip built-inakura-terraces, which its setup builds with pewpew-syncro-fetch-clips --only)
#   --overlord-episode FILE, --overlord-ja FILE, --overlord-de FILE   the Overlord episode video and its Japanese and German
#                    SRT files (the same release; the part overlord-human-reference needs all three and the time ranges of
#                    benchmarks/clips/overlord-ranges.json). The part cuts the clips (python -m
#                    pewpew_syncro.benchmarks.overlord_prepare), prints the checked subtitle offset per clip, runs the bench over
#                    them with the default preset and keeps the block (with the offset lines) and the human-reference baseline.
#   --only IDS       run only these parts (also a done part, a backlog part or a part that is on hold)
#   --skip IDS       leave these parts out
#   --include-backlog  also run the frozen tuning backlog (group backlog), with the Ollama models it needs
#   --include-hold   also run the parts that are on hold (episode-merge-gap-3, vad-extra-episode)
#   --list           print the part ids with what they need and stop
# A part whose input is missing is skipped with the reason. A failing part does not stop the others.
# Every report block is saved verbatim as docs/benchmarks/bench_<mode>_<date>.md (an episode run also as .json), with home,
# cache and repository path prefixes replaced by <home>, <cache>, <data> and <repo>. Nothing is committed or pushed.
# Right before the paste block it prints one `<part> NOT RUN: <reason>` line per skipped part, one
# `<part> FAILED (exit N): <last error line>` line per failed part and one `Left out by default:` line with the counts of the
# backlog, done and hold parts it did not run. It also writes docs/benchmarks/bench_run-summary_<date>.md (same date, suffix
# and redaction rules): every part with status, reason (a part left out says why), exit code and last error line.
# Variables, all optional:
#   SEPARATION_EXTRA  rocm (default), cuda or cpu, as in scripts/bench-separation.sh
#   APP_EXTRA         extra of the app environment (default: rocm for rocm, cuda for cuda, none for cpu; rocm-gfx110x on RX 7000)
#   SKIP_SETUP=1      do not run uv sync, the fetch commands and ollama pull (everything is installed and downloaded)
#   FOUNDER_MEASURE_DATE  the YYYYMMDD of the file names (default: today)
# When a separation part ran, it also writes docs/benchmarks/listening-sheet_<date>.md (same date, suffix and redaction rules): one
# row per listening excerpt of the result JSONs of this run (src/pewpew_syncro/benchmarks/listening_sheet.py), to fill in by
# listening. The summary names it, or says `no separation part ran, no listening sheet`; a helper error is named there and does not
# fail the script. When this run measured only a non-default separation model on the clips, the newest earlier default-model clip
# result under benchmarks/results/separation is added to the sheet and named `reused, not run again`; none is a note, not an error.
# The same holds for the episode: when this run measured the episode with a non-default model only, the newest earlier
# default-model result of the same episode (same file name and audio length in the JSON, excerpt files present) is added. Where both models
# have an episode result, their seam excerpts stand side by side per seam; a seam only one model has is listed with the other marked missing.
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
#   id | group | status | needs | save | mode | repeat | command
# id     the part id of docs/benchmarks/open-measurements.md. Parts run in this order (the risky one last).
# group  separation, regression and asr are current work; backlog is the frozen tuning backlog (only with --include-backlog
#        or --only); hold only with --include-hold or --only.
# status open or done, as in the Status column of the Overview of open-measurements.md (a test keeps them equal). A default
#        run leaves a done part out (use --only ID to repeat it); a backlog part follows its group, not its status.
# needs  - (nothing), dbz (the local-only clip), episode (--episode FILE), overlord (the three --overlord-* files and the
#        time ranges in the ranges file), overlord-clips (the four Overlord clips are cut in benchmarks/clips/: checked when the
#        part runs, after overlord-human-reference has cut them), or several joined by + (dbz+episode: both)
# save   block (the report block, saved as bench_<mode>_<date>.md), block+json (also the --output JSON),
#        none (a preparation step: pull, fetch)
# mode   the <mode> of the file name; - for none
# repeat  - or repeat. A command that an earlier part of the same invocation already ran (the same words once {OUT} is left out,
#        so each part's own output file does not count) is not run again: the later part gets a copy of the earlier block (and
#        result JSON) under its own name, inherits its status, and the summary says `reused from <part>`. `repeat` marks a
#        deliberate repeat that always runs: the run2 of a pair (split-off-run2, split-on-run2, vad-pad-30-run2,
#        vad-pad-200-run2) measures the run-to-run noise of the same command.
# command  words split at spaces. A first word pewpew-* or python runs as `uv run [--extra X] ...`, other words run as they
#        are. {OUT} is the --output file (benchmarks/results/founder-measure/<time>/<mode>.json), {EPISODE} the --episode
#        file, {DE_SRT} the episode's de.srt and {REPORT} the markdown report file (<mode>.md next to {OUT}), both only for
#        dub-timing-episode. separation-clips, separation-clips-bandit-v2, separation-episode and separation-episode-bandit-v2 are
#        four invocations of scripts/bench-separation.sh, each with its own status and files: the clips one without --episode, the same
#        clips with --separation-model bandit-v2-multi --inference-batch-size 1 (the chunk count of BandIt Plus, the lowest memory; stems
#        equal to ~1e-7; file bench_separation-bandit-v2_<date>.md), the episode one
#        with --episode-only (no clip bench), and the same episode run with --separation-model bandit-v2-multi --inference-batch-size 1
#        (files bench_separation-episode-bandit-v2_<date>.md and .json). The last one does its own whole episode run (ASR included:
#        the episode run is one bench command, and its stem metrics are judged against the ASR segments of that same run), after
#        separation-episode; neither depends on the other. cue-events-dbz runs pewpew-syncro-cue-events (CPU only, no ASR, no Ollama): its
#        stdout is the markdown table itself (no report markers), kept whole as bench_cue-events-dbz_<date>.md; the script
#        hides the GPUs from it (CUDA_VISIBLE_DEVICES and HIP_VISIBLE_DEVICES empty), and with an empty app extra (cpu) it
#        adds `--extra cue-events`, the extra that holds fireredvad (the rocm and cuda extras list it already).
#        The part also asks for the Bandit v2 voice stem of the clip: it adds `--stems benchmarks/results/cue-events-stems`
#        when that folder holds `dbz-goku-vs-vegeta.voice.wav` with a sidecar `dbz-goku-vs-vegeta.voice.json` that names
#        bandit-v2-multi, the sha256 of this clip's video and of the stem (reused, nothing is separated). Otherwise it makes
#        the stem first: `python -m pewpew_syncro.benchmarks.clip_stem --clip dbz-goku-vs-vegeta --separation-model
#        bandit-v2-multi --inference-batch-size 1`, the one clip only, not the clip series, and does not depend on
#        separation-clips-bandit-v2. When no stem can be made the part runs without --stems, its stem values are n/a, and the
#        summary line says why; the next part runs all the same. The folder is under the git-ignored benchmarks/results/.
#        dub-timing-episode is a CPU hook (no GPU is visible to it, no extra GPU time): the last part, it runs
#        `python -m pewpew_syncro.benchmarks.dub_timing <de.srt> --top 10` on the de.srt that a successful episode part of this run
#        left in `<its result stem>-<preset>/<episode name>.de.srt` next to its result JSON, and keeps the markdown report as
#        bench_dub-timing-episode_<date>.md. With no such file (no episode part ran or succeeded, the file is missing) the part is
#        skipped with the reason and the script goes on.
#        overlord-human-reference: a preparation step (the cut and the offset check, its stdout is kept) and the normal bench over
#        the four Overlord clips with the default preset. Its block is saved as bench_overlord-human_<date>.md with the offset
#        lines in front, and the human-reference section with the offset lines as bench_human-reference-baseline_<date>.md.
#        overlord-separation: two invocations of scripts/bench-separation.sh on the same four named Overlord clips (--clips
#        overlord-dialogue overlord-fight overlord-quiet overlord-music), BandIt Plus (file bench_separation-overlord_<date>.md) and
#        --separation-model bandit-v2-multi --inference-batch-size 1 (bench_separation-overlord-bandit-v2_<date>.md). It runs after
#        overlord-human-reference, which cuts the clips; when a clip is not cut (video or ja.srt missing) or that preparation failed
#        in this run, the part is skipped with the reason and the script goes on. Results, stems and excerpts stay in the
#        git-ignored benchmarks/results/; the block holds figures only, no subtitle text.
# ---------------------------------------------------------------------------------------------------------------------
PART_TABLE=(
  "separation-clips|separation|done|-|block|separation|-|scripts/bench-separation.sh"
  "separation-clips-bandit-v2|separation|open|dbz|block|separation-bandit-v2|-|scripts/bench-separation.sh --separation-model bandit-v2-multi --inference-batch-size 1"
  "separation-episode|separation|open|episode|block+json|separation-episode|-|scripts/bench-separation.sh --episode-only --episode {EPISODE}"
  "separation-episode-bandit-v2|separation|open|episode|block+json|separation-episode-bandit-v2|-|scripts/bench-separation.sh --episode-only --episode {EPISODE} --separation-model bandit-v2-multi --inference-batch-size 1"
  "regression-baseline|regression|done|dbz|block|fast_best|-|pewpew-syncro-bench --preset fast best --output {OUT}"
  "vad-on-off-gpu|backlog|done|dbz|none|-|-|pewpew-syncro-fetch-clips --only priest-of-darkness-fight-1936"
  "vad-on-off-gpu|backlog|done|dbz|block|vad-on|-|pewpew-syncro-bench --preset best --clips dbz-goku-vs-vegeta priest-of-darkness-fight-1936 --output {OUT}"
  "vad-on-off-gpu|backlog|done|dbz|block|vad-off|-|pewpew-syncro-bench --preset best --clips dbz-goku-vs-vegeta priest-of-darkness-fight-1936 --no-vad --output {OUT}"
  "vad-merge-gap-gpu|backlog|done|dbz|block|vad-merge-gap-0|-|pewpew-syncro-bench --asr-only --preset best --vad-merge-gap-s 0 --output {OUT}"
  "vad-merge-gap-gpu|backlog|done|dbz|block|vad-merge-gap-1|-|pewpew-syncro-bench --asr-only --preset best --vad-merge-gap-s 1 --output {OUT}"
  "vad-merge-gap-gpu|backlog|done|dbz|block|vad-merge-gap-30|-|pewpew-syncro-bench --asr-only --preset best --vad-merge-gap-s 30 --output {OUT}"
  "vad-pad-gpu|backlog|done|dbz|block|vad-pad-30-run1|-|pewpew-syncro-bench --asr-only --preset fast best --vad-pad-ms 30 --output {OUT}"
  "vad-pad-gpu|backlog|done|dbz|block|vad-pad-200-run1|-|pewpew-syncro-bench --asr-only --preset fast best --vad-pad-ms 200 --output {OUT}"
  "vad-pad-gpu|backlog|done|dbz|block|vad-pad-30-run2|repeat|pewpew-syncro-bench --asr-only --preset fast best --vad-pad-ms 30 --output {OUT}"
  "vad-pad-gpu|backlog|done|dbz|block|vad-pad-200-run2|repeat|pewpew-syncro-bench --asr-only --preset fast best --vad-pad-ms 200 --output {OUT}"
  "translation-vram-gpu|backlog|done|-|none|-|-|ollama pull translategemma:12b"
  "translation-vram-gpu|backlog|done|-|none|-|-|ollama pull qwen3:8b"
  "translation-vram-gpu|backlog|done|-|block|translate-translategemma-12b|-|pewpew-syncro-bench --translate-only --translation-model translategemma:12b --output {OUT}"
  "translation-vram-gpu|backlog|done|-|block|translate-qwen3-8b|-|pewpew-syncro-bench --translate-only --translation-model qwen3:8b --output {OUT}"
  "translation-12b-quants|backlog|done|-|none|-|-|ollama pull hf.co/mradermacher/translategemma-12b-it-i1-GGUF:i1-IQ4_XS"
  "translation-12b-quants|backlog|done|-|none|-|-|ollama pull hf.co/mradermacher/translategemma-12b-it-i1-GGUF:i1-Q3_K_M"
  "translation-12b-quants|backlog|done|-|block|translate-12b-i1-IQ4_XS|-|pewpew-syncro-bench --translate-only --translation-model hf.co/mradermacher/translategemma-12b-it-i1-GGUF:i1-IQ4_XS --output {OUT}"
  "translation-12b-quants|backlog|done|-|block|translate-12b-i1-Q3_K_M|-|pewpew-syncro-bench --translate-only --translation-model hf.co/mradermacher/translategemma-12b-it-i1-GGUF:i1-Q3_K_M --output {OUT}"
  "translation-context-gpu|backlog|done|-|block|context-3-best|-|pewpew-syncro-bench --translate-only --preset best --translation-context 3 --output {OUT}"
  "translation-context-gpu|backlog|done|-|block|context-0-best|-|pewpew-syncro-bench --translate-only --preset best --translation-context 0 --output {OUT}"
  "translation-context-gpu|backlog|done|-|block|context-3-fast|-|pewpew-syncro-bench --translate-only --preset fast --translation-context 3 --output {OUT}"
  "translation-context-gpu|backlog|done|-|block|context-0-fast|-|pewpew-syncro-bench --translate-only --preset fast --translation-context 0 --output {OUT}"
  "translation-swap|backlog|done|-|block|swap-best-4b|-|pewpew-syncro-bench --preset best --translation-model translategemma:4b --output {OUT}"
  "translation-swap|backlog|done|-|block|swap-fast-9b|-|pewpew-syncro-bench --preset fast --translation-model qwen3.5:9b --output {OUT}"
  "asr-beams-batch1|backlog|done|-|block|beams5-batch1|-|pewpew-syncro-bench --preset best --asr-beams 5 --asr-batch-size 1 --output {OUT}"
  "batch-spread|backlog|done|-|block|fast_best-batch2|-|pewpew-syncro-bench --preset fast best --asr-batch-size 2 --output {OUT}"
  "episode-merge-gap-3|hold|open|episode|block+json|episode-merge-gap-3|-|pewpew-syncro-bench --episode {EPISODE} --preset best --vad-merge-gap-s 3 --output {OUT}"
  "vad-extra-episode|hold|open|episode|block+json|vad-extra-episode|-|pewpew-syncro-bench --episode {EPISODE} --preset best --asr-backend transformers --vad-extra firered --output {OUT}"
  "asr-split-gaps-gpu|asr|open|-|block|split-off-run1|-|pewpew-syncro-bench --asr-only --preset best --asr-backend transformers --output {OUT}"
  "asr-split-gaps-gpu|asr|open|-|block|split-on-run1|-|pewpew-syncro-bench --asr-only --preset best --asr-backend transformers --asr-split-at-gaps --output {OUT}"
  "asr-split-gaps-gpu|asr|open|-|block|split-off-run2|repeat|pewpew-syncro-bench --asr-only --preset best --asr-backend transformers --output {OUT}"
  "asr-split-gaps-gpu|asr|open|-|block|split-on-run2|repeat|pewpew-syncro-bench --asr-only --preset best --asr-backend transformers --asr-split-at-gaps --output {OUT}"
  "vad-rescue-gpu|asr|open|dbz|block|vad-rescue-off|-|pewpew-syncro-bench --asr-only --preset best --asr-backend transformers --output {OUT}"
  "vad-rescue-gpu|asr|open|dbz|block|vad-rescue-on|-|pewpew-syncro-bench --asr-only --preset best --asr-backend transformers --vad-rescue-threshold 0.3 --output {OUT}"
  "vad-extra-firered-gpu|asr|open|dbz|block|vad-extra-off|-|pewpew-syncro-bench --asr-only --preset best --asr-backend transformers --output {OUT}"
  "vad-extra-firered-gpu|asr|open|dbz|block|vad-extra-on|-|pewpew-syncro-bench --asr-only --preset best --asr-backend transformers --vad-extra firered --output {OUT}"
  "cue-events-dbz|asr|open|dbz|block|cue-events-dbz|-|pewpew-syncro-cue-events --clips dbz-goku-vs-vegeta"
  "dub-timing-episode|asr|open|episode|block|dub-timing-episode|-|python -m pewpew_syncro.benchmarks.dub_timing {DE_SRT} --top 10 --output {REPORT} --json {OUT}"
  "overlord-human-reference|asr|open|overlord|none|-|-|python -m pewpew_syncro.benchmarks.overlord_prepare {OVERLORD_EPISODE} {OVERLORD_JA} {OVERLORD_DE}"
  "overlord-human-reference|asr|open|overlord|block|overlord-human|-|pewpew-syncro-bench --clips overlord-dialogue overlord-fight overlord-quiet overlord-music --output {OUT}"
  "overlord-separation|separation|open|overlord-clips|block|separation-overlord|-|scripts/bench-separation.sh --clips overlord-dialogue overlord-fight overlord-quiet overlord-music"
  "overlord-separation|separation|open|overlord-clips|block|separation-overlord-bandit-v2|-|scripts/bench-separation.sh --clips overlord-dialogue overlord-fight overlord-quiet overlord-music --separation-model bandit-v2-multi --inference-batch-size 1"
)

DBZ_DIR="benchmarks/clips/dbz-goku-vs-vegeta"
DBZ_FILE="$DBZ_DIR/Vegeta-Vs-Goku.mp4"
KEPT_DIR="docs/benchmarks"
# The voice stem of the dbz clip for cue-events-dbz: `<clip>.voice.wav`, the layout of `cue_events --stems`, and its sidecar.
CUE_STEM_CLIP="dbz-goku-vs-vegeta"
CUE_STEM_MODEL="bandit-v2-multi"
CUE_STEM_DIR="benchmarks/results/cue-events-stems" # git-ignored (benchmarks/results/)
CUE_STEM_FILE="$CUE_STEM_DIR/$CUE_STEM_CLIP.voice.wav"
CUE_STEM_SIDECAR="$CUE_STEM_DIR/$CUE_STEM_CLIP.voice.json"

OVERLORD_CLIPS="overlord-dialogue overlord-fight overlord-quiet overlord-music"
OVERLORD_RANGES="benchmarks/clips/overlord-ranges.json"

# ---- arguments ------------------------------------------------------------------------------------------------------
episode=""
dbz_source=""
overlord_episode=""
overlord_ja=""
overlord_de=""
only=()
skip=()
include_hold=0
include_backlog=0
list_only=0
overlord_set() { # overlord_set OPTION FILE
  case "$1" in
    --overlord-episode) overlord_episode="$2" ;;
    --overlord-ja) overlord_ja="$2" ;;
    --overlord-de) overlord_de="$2" ;;
  esac
}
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
    --overlord-episode | --overlord-ja | --overlord-de)
      [[ $# -ge 2 && -n "$2" && "$2" != --* ]] || fail "$1 needs a file: $1 FILE"
      overlord_set "$1" "$2"
      shift 2
      ;;
    --overlord-episode=* | --overlord-ja=* | --overlord-de=*)
      [[ -n "${1#*=}" ]] || fail "${1%%=*} needs a file: ${1%%=*} FILE"
      overlord_set "${1%%=*}" "${1#*=}"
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
    --include-backlog)
      include_backlog=1
      shift
      ;;
    --list)
      list_only=1
      shift
      ;;
    -h | --help)
      echo "usage: scripts/founder-measure.sh [--episode FILE] [--dbz FILE] [--overlord-episode FILE --overlord-ja FILE --overlord-de FILE] [--only ID[,ID]...] [--skip ID[,ID]...] [--include-backlog] [--include-hold] [--list]"
      exit 0
      ;;
    *) fail "unknown argument: $1 (see scripts/founder-measure.sh --help)" ;;
  esac
done

# The ids of the table, in order, once each.
part_ids=()
part_group=()
part_status_of=() # open or done, from the table (part_status below holds the result of the run)
part_needs=()
for line in "${PART_TABLE[@]}"; do
  IFS='|' read -r id group status needs _ <<<"$line"
  known=0
  for seen in ${part_ids[@]+"${part_ids[@]}"}; do
    [[ "$seen" == "$id" ]] && known=1
  done
  if [[ "$known" == 0 ]]; then
    part_ids+=("$id")
    part_group+=("$group")
    part_status_of+=("$status")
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

cue_events_answered_by() { # cue_events_answered_by : the kept block that holds both recovered lines with numbers, nothing if none does
  local kept_file
  for kept_file in "$KEPT_DIR"/bench_cue-events-dbz_*.md; do
    [[ -f "$kept_file" ]] || continue
    if grep -Eq '^lost on the mix / recovered on the stem \(speech\): [0-9]+ / [0-9]+$' "$kept_file" &&
      grep -Eq '^lost on the mix / recovered on the stem \(vocalization\): [0-9]+ / [0-9]+$' "$kept_file"; then
      echo "$kept_file"
      return
    fi
  done
}

if [[ "$list_only" == 1 ]]; then
  for i in "${!part_ids[@]}"; do
    printf '%s\tgroup %s\tstatus %s\tneeds %s\n' "${part_ids[i]}" "${part_group[i]}" "${part_status_of[i]}" "${part_needs[i]}"
    if [[ "${part_ids[i]}" == cue-events-dbz ]]; then # the reason goes to stderr: every stdout line stays `id<TAB>group<TAB>status<TAB>needs`
      answered="$(cue_events_answered_by)"
      if [[ -n "$answered" ]]; then
        echo "${part_ids[i]}: the stem values are kept in $answered" >&2
      else
        echo "${part_ids[i]}: open only for the stem values: no kept block has the lines \`lost on the mix / recovered on the stem (speech|vocalization)\`; a run reuses or makes the $CUE_STEM_MODEL voice stem of $CUE_STEM_CLIP (batch size 1)" >&2
      fi
    fi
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
left_out_reason() { # left_out_reason ID : prints why the part does not run, nothing when it runs
  local id="$1" group="" status="" i
  for i in "${!part_ids[@]}"; do
    if [[ "${part_ids[i]}" == "$id" ]]; then
      group="${part_group[i]}"
      status="${part_status_of[i]}"
    fi
  done
  if in_list "$id" ${skip[@]+"${skip[@]}"}; then
    echo "left out by --skip"
  elif [[ "${#only[@]}" -gt 0 ]]; then
    in_list "$id" "${only[@]}" || echo "not selected"
  else
    case "$group" in
      hold) [[ "$include_hold" == 1 ]] || echo "hold: pass --include-hold" ;;
      backlog) [[ "$include_backlog" == 1 ]] || echo "backlog: pass --include-backlog" ;;
      *) [[ "$status" != done ]] || echo "done: use --only ID to repeat" ;;
    esac
  fi
}
selected() { # selected ID : the part runs
  [[ -z "$(left_out_reason "$1")" ]]
}

preset_model() { # preset_model PRESET : the Ollama model of the preset (src/pewpew_syncro/config.py, PRESETS)
  case "$1" in
    best) echo "qwen3.5:9b" ;;
    fast) echo "translategemma:4b" ;;
  esac
}
part_models() { # part_models ID : the Ollama models of the presets that the translating commands of the part name
  local id="$1" line lid save cmd token collecting
  local tokens=() presets=()
  for line in "${PART_TABLE[@]}"; do
    IFS='|' read -r lid _ _ _ save _ _ cmd <<<"$line"
    [[ "$lid" == "$id" && "$save" != none ]] || continue
    read -ra tokens <<<"$cmd"
    presets=()
    case "${tokens[0]}" in
      pewpew-syncro-bench)
        # --asr-only and --vad-only need no Ollama; a bench without --preset runs the default preset, best
        if in_list --asr-only "${tokens[@]}" || in_list --vad-only "${tokens[@]}"; then continue; fi
        collecting=0
        for token in "${tokens[@]}"; do
          if [[ "$token" == --preset ]]; then
            collecting=1
          elif [[ "$token" == --* ]]; then
            collecting=0
          elif [[ "$collecting" == 1 ]]; then
            presets+=("$token")
          fi
        done
        [[ "${#presets[@]}" -gt 0 ]] || presets=(best)
        ;;
      scripts/bench-separation.sh)
        # the clip bench translates nothing; its episode run is `--preset best`
        if in_list --episode-only "${tokens[@]}" || in_list --episode "${tokens[@]}"; then presets=(best); fi
        ;;
    esac
    for token in ${presets[@]+"${presets[@]}"}; do
      preset_model "$token"
    done
  done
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
elif selected cue-events-dbz; then
  app_flags=(--extra cue-events) # no GPU extra, so fireredvad comes from the extra of the cue-events analysis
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
sheet_inputs=() # the result JSONs of the separation parts that ran, for the listening sheet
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

step=0
run_status=0
run_error=""
run_out=""
run_err=""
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
no_progress() { grep -Ev 'peak RSS after|^== ' "$1" 2>/dev/null; } # a file without its progress lines (never an error)
error_line() { # error_line STATUS ERRFILE OUTFILE : the error line of a failed command, redacted, at most 300 chars
  local line=""
  line="$(crash_cause "$3" "$2")" # a crashed bench report comes first: its CRASH text and the exception of its trace
  [[ -n "$line" ]] || line="$(no_progress "$2" | grep -E '^([A-Za-z_][A-Za-z0-9_.]*)?(Error|Exception):' | tail -n 1)"
  [[ -n "$line" ]] || line="$(no_progress "$2" | grep -i 'error\|exited\|failed\|not found' | tail -n 1)"
  [[ -n "$line" ]] || line="$(no_progress "$2" | grep -v '^[[:space:]]*$' | tail -n 1)"
  [[ -n "$line" ]] || line="$(no_progress "$3" | grep -v '^[[:space:]]*$' | tail -n 1)"
  if [[ -z "$line" ]]; then
    if [[ -n "$(cat "$2" "$3" 2>/dev/null | grep -v '^[[:space:]]*$' | head -n 1)" ]]; then
      line="no error line found" # the output holds progress lines only
    else
      line="exit status $1"
    fi
  fi
  printf '%s' "$line" | sed -f "$redact_script" | cut -c1-300
}
run_command() { # run_command NAME WORD... : runs one command, logs in $out_dir, sets run_status, run_error, run_out, run_err
  local name="$1"
  shift
  step=$((step + 1))
  run_out="$out_dir/$(printf '%02d' "$step")-$name.out"
  run_err="$out_dir/$(printf '%02d' "$step")-$name.err"
  local words=()
  if [[ "$1" == pewpew-* || "$1" == python ]]; then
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

# ---- the Bandit v2 voice stem of the dbz clip (for cue-events-dbz) -----------------------------------------------------
json_text() { # json_text FILE KEY : the string value of a flat key of the sidecar written by clip_stem, empty if absent
  sed -n "s/^ *\"$2\": *\"\\([^\"]*\\)\".*/\\1/p" "$1" 2>/dev/null | head -n 1
}
cue_stem_reusable() { # success when the kept stem is a bandit-v2-multi stem of the current video of this clip, unchanged
  [[ "$dbz_ok" == 1 && -f "$CUE_STEM_FILE" && -f "$CUE_STEM_SIDECAR" ]] || return 1
  [[ "$(json_text "$CUE_STEM_SIDECAR" separation_model)" == "$CUE_STEM_MODEL" ]] || return 1
  [[ "$(json_text "$CUE_STEM_SIDECAR" video_sha256)" == "$actual" ]] || return 1
  [[ "$(json_text "$CUE_STEM_SIDECAR" stem_sha256)" == "$(sha256sum "$CUE_STEM_FILE" | cut -d' ' -f1)" ]]
}
cue_stem_used=0
cue_stem_note="" # what the part's summary line says about the stem
prepare_cue_stem() { # sets cue_stem_used (1: pass --stems) and cue_stem_note; never fails the part
  cue_stem_used=0
  if cue_stem_reusable; then
    cue_stem_used=1
    cue_stem_note="voice stem reused ($CUE_STEM_MODEL, $CUE_STEM_FILE)"
    log "== cue-events-dbz: $cue_stem_note"
    return
  fi
  log "== cue-events-dbz: no kept $CUE_STEM_MODEL stem of the current clip; separating only $CUE_STEM_CLIP (batch size 1)"
  run_command "cue-events-stem" python -m pewpew_syncro.benchmarks.clip_stem --clip "$CUE_STEM_CLIP" \
    --separation-model "$CUE_STEM_MODEL" --separation-extra "$separation_extra" --inference-batch-size 1 --out "$CUE_STEM_DIR"
  if [[ "$run_status" -eq 0 ]] && cue_stem_reusable; then
    cue_stem_used=1
    cue_stem_note="voice stem made ($CUE_STEM_MODEL, batch size 1, $CUE_STEM_FILE)"
  else
    [[ "$run_status" -ne 0 ]] || run_error="the stem step wrote no valid stem and sidecar in $CUE_STEM_DIR"
    cue_stem_note="stem values n/a, no voice stem: $run_error"
    log "== cue-events-dbz: $cue_stem_note; the part runs without --stems"
  fi
}

# ---- the Overlord inputs (episode, JA and DE subtitles, time ranges in the ranges file) --------------------------------------
overlord_ok=0
overlord_reason=""
check_overlord() { # sets overlord_ok and overlord_reason: every problem, joined by "; "
  local problems=() what option file flat entry name field missing
  for what in "episode video|--overlord-episode|$overlord_episode" "JA subtitle file|--overlord-ja|$overlord_ja" "DE subtitle file|--overlord-de|$overlord_de"; do
    IFS='|' read -r what option file <<<"$what"
    if [[ -z "$file" ]]; then
      problems+=("no Overlord $what: run the script again with $option FILE")
    elif [[ ! -f "$file" ]]; then
      problems+=("the Overlord $what $file does not exist ($option)")
    fi
  done
  if [[ ! -f "$OVERLORD_RANGES" ]]; then
    problems+=("$OVERLORD_RANGES is missing")
  else
    flat="$(tr -d ' \t\r\n' <"$OVERLORD_RANGES")"
    for name in $OVERLORD_CLIPS; do
      entry="$(printf '%s' "$flat" | sed -n "s/.*\"$name\":{\([^}]*\)}.*/\1/p")"
      missing=""
      for field in start end; do
        if [[ "$entry" != *"\"$field\":"* || "$entry" == *"\"$field\":null"* ]]; then missing+="${missing:+ and }$field"; fi
      done
      [[ -z "$missing" ]] || problems+=("the range of $name has no $missing in $OVERLORD_RANGES: enter the times there")
    done
    if [[ "$flat" != *'"release":"'* ]]; then
      problems+=("the release name is not set in $OVERLORD_RANGES: enter it there")
    fi
  fi
  if [[ "${#problems[@]}" -eq 0 ]]; then
    overlord_ok=1
    return
  fi
  for what in "${problems[@]}"; do
    overlord_reason+="${overlord_reason:+; }$what"
  done
}
check_overlord
[[ "$overlord_ok" == 1 ]] || log "Overlord inputs: $overlord_reason"

overlord_prepare_failed="" # the error line of a failed preparation step of overlord-human-reference in this run
overlord_clips_reason=""
check_overlord_clips() { # sets overlord_clips_reason: why the four Overlord clips are not set up, empty when they are
  local name folder video problems=() had_noglob=0 candidate
  overlord_clips_reason=""
  [[ $- == *f* ]] && had_noglob=1
  set +f
  for name in $OVERLORD_CLIPS; do
    folder="benchmarks/clips/$name"
    video=0
    for candidate in "$folder"/*.mkv "$folder"/*.mp4 "$folder"/*.webm; do
      [[ -f "$candidate" ]] && video=1
    done
    if [[ "$video" == 0 ]]; then
      problems+=("$name has no video in $folder")
    elif [[ ! -s "$folder/ja.srt" ]]; then
      problems+=("$name has no ja.srt in $folder")
    fi
  done
  [[ "$had_noglob" == 0 ]] || set -f
  if [[ "${#problems[@]}" -gt 0 ]]; then
    local joined=""
    for name in "${problems[@]}"; do joined+="${joined:+; }$name"; done
    overlord_clips_reason="the Overlord clips are not set up ($joined): the part overlord-human-reference cuts them (--overlord-episode FILE --overlord-ja FILE --overlord-de FILE)"
  elif [[ -n "$overlord_prepare_failed" ]]; then
    overlord_clips_reason="the preparation step of overlord-human-reference failed in this run, so the clips may be incomplete: $overlord_prepare_failed"
  fi
}

missing_input() { # missing_input ID : prints why the part cannot run (its needs), nothing when its input is there
  local id="$1" line lid needs need
  for line in "${PART_TABLE[@]}"; do
    IFS='|' read -r lid _ _ needs _ <<<"$line"
    [[ "$lid" == "$id" ]] || continue
    for need in ${needs//+/ }; do
      case "$need" in
        dbz) [[ "$dbz_ok" == 1 ]] || { echo "needs the dbz clip: $dbz_reason"; return; } ;;
        episode) [[ -n "$episode" ]] || { echo "needs the episode file: run the script again with --episode FILE"; return; } ;;
        overlord) [[ "$overlord_ok" == 1 ]] || { echo "needs the Overlord inputs: $overlord_reason"; return; } ;;
      esac
    done
    return
  done
}

needed_models=() # the Ollama models of the presets that the selected parts name, each once
for id in "${part_ids[@]}"; do
  selected "$id" || continue
  [[ -z "$(missing_input "$id")" ]] || continue # a part that is skipped for a missing input needs no model
  for model in $(part_models "$id"); do
    in_list "$model" ${needed_models[@]+"${needed_models[@]}"} || needed_models+=("$model")
  done
done
cue_stem_needed=0 # cue-events-dbz runs and has no reusable stem: its setup fetches the Bandit v2 weights too
if selected cue-events-dbz && [[ -z "$(missing_input cue-events-dbz)" ]] && ! cue_stem_reusable; then
  cue_stem_needed=1
fi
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
  log "== Setup 5/5 Ollama models (the presets of the selected parts: ${needed_models[*]:-none})"
  if [[ "${#needed_models[@]}" -eq 0 ]]; then
    log "no selected part translates: nothing to pull"
  elif command -v ollama >/dev/null 2>&1; then
    for model in "${needed_models[@]}"; do
      setup_step "pull-${model//[^A-Za-z0-9]/-}" ollama pull "$model"
    done
  else
    setup_failures+=("ollama pull: ollama is not installed or not on the PATH")
    log "ollama is not on the PATH: the parts that translate will fail"
  fi
  for firered_part in vad-extra-firered-gpu vad-extra-episode cue-events-dbz; do # both need the FireRedVAD weights; fetched once
    if selected "$firered_part" && [[ -z "$(missing_input "$firered_part")" ]]; then
      log "== Setup (for the part $firered_part) FireRedVAD weights (2.4 MB)"
      setup_step fetch-firered pewpew-syncro-fetch-models --cue-events --only-cue-events
      break
    fi
  done
  if selected separation-clips-bandit-v2; then
    log "== Setup (for the part separation-clips-bandit-v2) Bandit v2 multi weights"
    setup_step fetch-bandit-v2 pewpew-syncro-fetch-models --separation-model bandit-v2-multi --only-separation
    # The built clip with true stems (scored against them: SI-SDR and speech leak) is one more clip of this part: it is built
    # from public sources by the same fetch command, and the bench takes every clip with a ja.srt. The general fetch above
    # already built it; this step names it, so the part does not depend on that, and is a no-op when the build exists.
    log "== Setup (for the part separation-clips-bandit-v2) built clip built-inakura-terraces"
    setup_step fetch-built-clip pewpew-syncro-fetch-clips --only built-inakura-terraces
    cue_stem_needed=0 # fetched above, once
  elif selected overlord-separation && { { selected overlord-human-reference && [[ "$overlord_ok" == 1 ]]; } || { check_overlord_clips; [[ -z "$overlord_clips_reason" ]]; }; }; then
    # the same fetch as above, once: the weights of the second command of overlord-separation (only when its clips are, or will be, cut)
    log "== Setup (for the part overlord-separation) Bandit v2 multi weights"
    setup_step fetch-bandit-v2 pewpew-syncro-fetch-models --separation-model bandit-v2-multi --only-separation
    cue_stem_needed=0 # fetched above, once
  elif selected separation-episode-bandit-v2 && [[ -z "$(missing_input separation-episode-bandit-v2)" ]]; then
    # the same fetch, once (the branches above fetch it already when their part runs); a part with no episode file needs none
    log "== Setup (for the part separation-episode-bandit-v2) Bandit v2 multi weights"
    setup_step fetch-bandit-v2 pewpew-syncro-fetch-models --separation-model bandit-v2-multi --only-separation
    cue_stem_needed=0 # fetched above, once
  fi
  if [[ "$cue_stem_needed" == 1 ]]; then
    # the stem of the dbz clip is separated by cue-events-dbz itself (one clip, bandit-v2-multi), not by separation-clips-bandit-v2
    log "== Setup (for the part cue-events-dbz) Bandit v2 multi weights"
    setup_step fetch-bandit-v2 pewpew-syncro-fetch-models --separation-model bandit-v2-multi --only-separation
  fi
fi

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
      "{DE_SRT}") words+=("$de_srt") ;;
      "{OVERLORD_EPISODE}") words+=("$overlord_episode") ;;
      "{OVERLORD_JA}") words+=("$overlord_ja") ;;
      "{OVERLORD_DE}") words+=("$overlord_de") ;;
      "{REPORT}") words+=("${2%.json}.md") ;;
      *) words+=("$token") ;;
    esac
  done
}

# The commands this invocation has run, to run none twice: the key is the command words with the {OUT} file left out.
seen_keys=()
seen_part=()
seen_mode=()
seen_status=()
seen_error=()
episode_results=() # the result JSONs of the episode parts of this run that succeeded, for dub-timing-episode
de_srt=""
de_srt_reason=""
find_episode_srt() { # find_episode_srt : sets de_srt to the episode's de.srt next to a successful episode run, else de_srt_reason
  local name json preset
  de_srt=""
  de_srt_reason=""
  name="$(basename "$episode")"
  name="${name%.*}"
  if [[ "${#episode_results[@]}" -eq 0 ]]; then
    de_srt_reason="no episode part of this run succeeded, so there is no episode de.srt (separation-episode, or an episode part on hold such as vad-extra-episode, must run and succeed first)"
    return
  fi
  for json in "${episode_results[@]}"; do
    for preset in best fast; do # the pipeline folder is <result stem>-<preset> next to the result JSON
      if [[ -f "${json%.json}-$preset/$name.de.srt" ]]; then
        de_srt="${json%.json}-$preset/$name.de.srt"
        return
      fi
    done
  done
  de_srt_reason="$(printf '%s' "no $name.de.srt in ${episode_results[0]%.json}-best/ (the episode run wrote none)" | sed -f "$redact_script")"
}

command_key() { # command_key OUTFILE : the words of the command with the {OUT} and {REPORT} files replaced by fixed tokens
  local key="${words[*]}" out_token='{OUT}' report_token='{REPORT}'
  key="${key//"${1%.json}.md"/"$report_token"}"
  printf '%s' "${key//"$1"/"$out_token"}"
}
seen_index() { # seen_index KEY : prints the index of the first run of that command, nothing when it was not run yet
  local i
  for i in "${!seen_keys[@]}"; do
    if [[ "${seen_keys[i]}" == "$1" ]]; then
      echo "$i"
      return
    fi
  done
}

overlord_block() { # overlord_block BLOCKFILE : puts the offset lines of the prepare step in front of a non-empty block
  local block="$1" prepared="$out_dir/overlord-prepare.txt"
  [[ -s "$block" ]] || return 0
  {
    echo "Subtitle offset per clip (python -m pewpew_syncro.benchmarks.overlord_prepare; the offset is in $OVERLORD_RANGES):"
    cat "$prepared"
    echo
    cat "$block"
  } >"$block.with-offsets"
  mv "$block.with-offsets" "$block"
}
write_baseline() { # write_baseline BLOCKFILE BLOCKNAME : writes bench_human-reference-baseline_<date>.md; return 1 and save_note if there is no human section
  local block="$1" block_name="$2" raw="$out_dir/human-reference-baseline.raw" target changed section
  section="$(sed -n '/^human reference clips (/,/^===== END REPORT =====$/p' "$block" | sed '$d')"
  if [[ -z "$section" ]]; then
    save_note="no human-reference section in the report block (were all Overlord clips skipped?)"
    return 1
  fi
  {
    echo "# Human-reference baseline $date_stamp"
    echo
    echo "Written by scripts/founder-measure.sh (part overlord-human-reference): the default preset on the four Overlord clips, scored against the human Japanese and German subtitles. Episode label, release and the checked offsets: $OVERLORD_RANGES."
    echo
    echo "Subtitle offset per clip:"
    echo
    sed 's/^/- /' "$out_dir/overlord-prepare.txt"
    echo
    echo "Human-reference section of the report block (the whole block: $block_name.md):"
    echo
    echo '```'
    printf '%s\n' "$section"
    echo '```'
  } >"$raw"
  claim_name human-reference-baseline
  target="$KEPT_DIR/$save_name.md"
  redact "$raw" >"$target"
  changed="$(diff "$raw" "$target" | grep -c '^<')"
  written+=("$target (${changed} lines with a path prefix redacted)")
}

run_part() { # run_part ID
  local id="$1" line lid needs save mode repeat cmd part_failed=0 reuse_text="" part_error="" runs=0 ok_runs=0 prepared=1 skip_reason=""
  local first_code="" first_last="" block_name="" baseline_name=""
  skip_reason="$(missing_input "$id")"
  if [[ -n "$skip_reason" ]]; then
    set_result "$id" skipped "$skip_reason"
    return
  fi
  if [[ "$id" == dub-timing-episode ]]; then # the hook after the episode parts: no de.srt is a skip, never a failure
    find_episode_srt
    if [[ -n "$de_srt_reason" ]]; then
      set_result "$id" skipped "$de_srt_reason"
      return
    fi
  fi
  if [[ "$id" == overlord-separation ]]; then # after overlord-human-reference has cut the clips: not cut is a skip, never a failure
    check_overlord_clips
    if [[ -n "$overlord_clips_reason" ]]; then
      set_result "$id" skipped "$overlord_clips_reason"
      return
    fi
  fi
  if [[ "$id" == cue-events-dbz ]]; then # the Bandit v2 voice stem of the clip: reused, made, or n/a with the reason
    prepare_cue_stem
  fi
  for line in "${PART_TABLE[@]}"; do
    IFS='|' read -r lid _ _ needs save mode repeat cmd <<<"$line"
    [[ "$lid" == "$id" ]] || continue
    if [[ "$prepared" == 0 ]]; then
      continue # a preparation step of this part failed: its measurements cannot run
    fi
    local out_file="$out_dir/$mode.json" words=()
    build_words "$cmd" "$out_file"
    [[ "$id" != cue-events-dbz || "$cue_stem_used" != 1 ]] || words+=(--stems "$CUE_STEM_DIR")
    if [[ "$save" == none ]]; then
      run_command "$id-prepare" "${words[@]}"
      if [[ "$run_status" -ne 0 ]]; then
        part_failed=1
        prepared=0
        part_error="${words[*]}: $run_error"
        first_code="$run_status"
        first_last="$run_error"
        [[ "$id" != overlord-human-reference ]] || overlord_prepare_failed="$run_error"
      elif [[ "$id" == overlord-human-reference ]]; then
        cp "$run_out" "$out_dir/overlord-prepare.txt" # the offset line per clip, for the block and the baseline
      fi
      continue
    fi
    runs=$((runs + 1))
    local block_file="$out_dir/$mode.block" json_file="" key seen=""
    key="$(command_key "$out_file")"
    [[ "$repeat" == repeat ]] || seen="$(seen_index "$key")"
    if [[ -n "$seen" ]]; then
      # The same command was already run in this invocation: not run again. This part gets a copy of that block (and result
      # JSON) under its own name and the status of that run; save_block below redacts the copy like any block.
      reuse_text+=", reused from ${seen_part[seen]} (${seen_mode[seen]})"
      log "== $mode: the same command as ${seen_mode[seen]} of ${seen_part[seen]}, not run again (its block and status are reused)"
      cp "$out_dir/${seen_mode[seen]}.block" "$block_file" 2>/dev/null || : >"$block_file"
      [[ "$save" != block+json ]] || cp "$out_dir/${seen_mode[seen]}.json" "$out_file" 2>/dev/null || :
      [[ "$save" != block+json ]] || json_file="$out_file"
      run_status="${seen_status[seen]}"
      run_error="${seen_error[seen]}"
    else
      if [[ "$id" == cue-events-dbz || "$id" == dub-timing-episode ]]; then # CPU only: no GPU is visible to it
        CUDA_VISIBLE_DEVICES="" HIP_VISIBLE_DEVICES="" run_command "$mode" "${words[@]}"
      else
        run_command "$mode" "${words[@]}"
      fi
      if [[ "$id" == cue-events-dbz ]]; then
        cp "$run_out" "$block_file" # the whole stdout is the markdown table; notes go to stderr
      elif [[ "$id" == dub-timing-episode ]]; then
        cp "${out_file%.json}.md" "$block_file" 2>/dev/null || : >"$block_file" # the report file of --output
      elif [[ "$id" == separation-clips || "$id" == separation-clips-bandit-v2 || "$id" == separation-episode || "$id" == separation-episode-bandit-v2 || "$id" == overlord-separation ]]; then
        # scripts/bench-separation.sh saves its block (the clips, or with --episode-only the episode run) and names it.
        local saved_as
        saved_as="$(sed -n 's/^The block is also saved as //p' "$run_out" | head -n 1)"
        if [[ -n "$saved_as" && -f "$saved_as" ]]; then cp "$saved_as" "$block_file"; else marked_block "$run_out" >"$block_file"; fi
        if grep -q 'Result JSON: .*episode\.json' "$run_out"; then
          json_file="$(sed -n 's/^ *Result JSON: \(.*episode\.json\)$/\1/p' "$run_out" | head -n 1)"
        fi
        # The result JSONs of this run, for the listening sheet (a clip run prints `Result JSON: .../result.json`, an
        # --episode-only run only the episode one).
        local clips_json
        clips_json="$(sed -n 's/^Result JSON: \(.*result\.json\)$/\1/p' "$run_out" | head -n 1)"
        [[ -z "$clips_json" || ! -f "$clips_json" ]] || sheet_inputs+=("$clips_json")
        [[ -z "$json_file" || ! -f "$json_file" ]] || sheet_inputs+=("$json_file")
      elif [[ "$id" == overlord-human-reference ]]; then
        marked_block "$run_out" >"$block_file"
        overlord_block "$block_file"
      else
        marked_block "$run_out" >"$block_file"
        [[ "$save" == block+json ]] && json_file="$out_file"
      fi
    fi
    if save_block "$mode" "$block_file" "$json_file"; then
      [[ -z "$save_note" ]] || log "note: $save_note"
    elif [[ "$run_status" -eq 0 ]]; then
      run_status=1 # exit 0 without a report block is not a measurement
      run_error="$save_note"
    fi
    if [[ "$id" == overlord-human-reference ]]; then
      block_name="$save_name"
      if [[ "$run_status" -eq 0 ]]; then
        if write_baseline "$block_file" "$block_name"; then baseline_name="$save_name"; else run_status=1; run_error="$save_note"; fi
      fi
    fi
    if [[ -z "$seen" ]]; then # a command that ran is remembered; a later part with the same words reuses it
      seen_keys+=("$key")
      seen_part+=("$id")
      seen_mode+=("$mode")
      seen_status+=("$run_status")
      seen_error+=("$run_error")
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
      if [[ -z "$seen" && "$needs" == *episode* && "$save" == block+json && -n "$json_file" && -f "$json_file" ]]; then
        episode_results+=("$json_file") # an episode run that succeeded: dub-timing-episode reads its de.srt
      fi
    fi
  done
  if [[ "$part_failed" == 1 && "$prepared" == 0 ]]; then
    set_result "$id" failed "$part_error (preparation failed; $ok_runs of its runs ran ok)$reuse_text" "$first_code" "$first_last"
  elif [[ "$part_failed" == 1 ]]; then
    set_result "$id" failed "$part_error ($ok_runs of $runs runs ok)$reuse_text" "$first_code" "$first_last"
  elif [[ "$id" == cue-events-dbz ]]; then
    set_result "$id" ok "1 run, the table is kept as $save_name.md; $cue_stem_note$reuse_text"
  elif [[ "$id" == overlord-human-reference ]]; then
    set_result "$id" ok "1 run, the block is kept as $block_name.md, the baseline as $baseline_name.md$reuse_text"
  elif [[ "$id" == dub-timing-episode ]]; then
    set_result "$id" ok "1 run on $de_srt, the report is kept as $save_name.md$reuse_text"
  else
    set_result "$id" ok "$runs run$([[ "$runs" -eq 1 ]] || echo s)$reuse_text"
  fi
}

set -f # no globbing of the command words
any_part=0
for id in "${part_ids[@]}"; do
  if selected "$id"; then
    any_part=1
    log "== Part $id"
    run_part "$id"
  else
    set_result "$id" off "$(left_out_reason "$id")"
  fi
done
set +f
if [[ "$any_part" == 0 ]]; then
  log "No part selected."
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
          detail="${detail:-not selected}"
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

# ---- the listening sheet ----------------------------------------------------------------------------------------------
# One row per separation excerpt of the parts that ran (src/pewpew_syncro/benchmarks/listening_sheet.py, standard library
# only), saved as docs/benchmarks/listening-sheet_<date>[_N].md with the same path redaction. A helper error never fails the
# script: it is named in the summary.
sheet_line=""
sheet_extra="" # more summary lines: the earlier run reused for the default model's rows, or the note that there is none
write_listening_sheet() { # sets sheet_line (the summary line) and lists the sheet in `written`
  local err="$out_dir/listening-sheet.err" out status path
  if [[ "${#sheet_inputs[@]}" -eq 0 ]]; then # no result file: nothing to read, the helper is not started
    sheet_line="no separation part ran, no listening sheet"
    return
  fi
  # shellcheck disable=SC2068 # the result file names hold no spaces; an empty list adds no argument
  out="$(uv run ${app_flags[@]+"${app_flags[@]}"} python -m pewpew_syncro.benchmarks.listening_sheet \
    --out-dir "$KEPT_DIR" --date "$date_stamp" --reuse-from benchmarks/results/separation \
    ${sheet_inputs[@]+"${sheet_inputs[@]}"} 2>"$err")"
  status=$?
  out="$(printf '%s' "$out" | sed -f "$redact_script" | head -n 3)"
  if [[ "$status" -ne 0 || -z "$out" ]]; then
    local line
    line="$(error_line "$status" "$err" /dev/null)"
    sheet_line="listening sheet FAILED (exit $status): $line"
    return
  fi
  sheet_line="$(printf '%s\n' "$out" | head -n 1)"
  sheet_extra="$(printf '%s\n' "$out" | tail -n +2)"
  out="$sheet_line"
  path="$(printf '%s' "$out" | sed -n 's/^listening sheet: \(.*\) ([0-9]* rows)$/\1/p')"
  if [[ -n "$path" ]]; then
    written+=("$path (listening sheet, not a report block)")
  fi
}
write_listening_sheet

left_out_counts() { # left_out_counts : "backlog 9, done 2, hold 1" for the parts a default run left out, empty if none
  local kind i n text=""
  for kind in backlog done hold; do
    n=0
    for i in "${!part_ids[@]}"; do
      [[ "${part_status[i]}" == off && "${part_detail[i]}" == "$kind:"* ]] && n=$((n + 1))
    done
    [[ "$n" -eq 0 ]] || text+="${text:+, }$kind $n"
  done
  printf '%s' "$text"
}

print_prominent_lines() { # one line per skipped part (NOT RUN) and per failed part (FAILED), before the paste block
  local i shown=0 left_out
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
  left_out="$(left_out_counts)"
  if [[ -n "$left_out" ]]; then
    [[ "$shown" == 1 ]] || echo
    echo "Left out by default: $left_out (the summary below names them and how to run them)"
  fi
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
    *)
      case "${part_detail[i]}" in
        backlog:* | done:* | hold:*) ;; # left out by default: one grouped line per reason below
        *) printf '  not run  %-26s (%s)\n' "${part_ids[i]}" "${part_detail[i]:-not selected}" ;;
      esac
      ;;
  esac
done
for kind in backlog done hold; do # the parts a default run leaves out, grouped by reason
  list=""
  count=0
  hint=""
  for i in "${!part_ids[@]}"; do
    if [[ "${part_status[i]}" == off && "${part_detail[i]}" == "$kind:"* ]]; then
      list+="${list:+, }${part_ids[i]}"
      count=$((count + 1))
      hint="${part_detail[i]#*: }"
    fi
  done
  [[ "$count" -eq 0 ]] || printf '  not run  %s (%s): %s -- %s\n' "$kind" "$count" "$list" "$hint"
done
if [[ "${#setup_failures[@]}" -gt 0 ]]; then
  echo "Setup steps that failed (the parts ran all the same):"
  printf '  %s\n' "${setup_failures[@]}"
fi
echo "== Listening sheet"
echo "  $sheet_line"
while IFS= read -r extra_line; do [[ -z "$extra_line" ]] || printf '  %s\n' "$extra_line"; done <<<"$sheet_extra"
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
