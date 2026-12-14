#!/usr/bin/env bash
# One command for the founder's OpenSubtitles check: setup, the subtitle fetch on one video file, one block to paste.
#
#   scripts/founder-opensubtitles-check.sh VIDEO [--languages ja,de] [--title T --season N --episode N]
#                                          (run it in the repository root)
#
# It needs the three environment variables OPENSUBTITLES_API_KEY, OPENSUBTITLES_USERNAME and OPENSUBTITLES_PASSWORD (your own
# OpenSubtitles API key and account, exported in the shell). A missing one is named and nothing is called. Then it checks that
# VIDEO exists, runs `uv sync` (the app environment, as scripts/founder-measure.sh does) and runs
#   uv run [--extra X] pewpew-syncro-fetch-subtitles VIDEO --languages LIST [--title T] [--season N] [--episode N]
# once. No GPU is needed (the subtitle offset check runs the Silero VAD on the CPU). The subtitles are saved by the command in
# subtitles/ (git-ignored); nothing is committed or pushed.
#
# stdout is only the instruction and ONE block between the lines `===== PEWPEW OPENSUBTITLES CHECK =====` and
# `===== END OPENSUBTITLES CHECK =====`: the video name, the command, per language how it was found (hash hit or title fallback)
# and whether it was saved, the report of the command (hits found, machine or AI translated hits excluded, the chosen subtitle
# with its release name and flags, the checked offset with its verdict, the remaining quota), its messages (stderr) and its
# exit status with the meaning. A failing command is shown in the block with its message. The block holds no subtitle text
# (the command prints none). The values of the API key and the password, if one ever showed up, are replaced by <redacted>, and
# home, cache and repository path prefixes by <home>, <cache>, <data> and <repo>, as scripts/founder-measure.sh does. The
# script never prints the environment. Progress goes to stderr.
# Exit status: 0 when the command succeeded, 1 when it or the setup failed, 2 when this script was called wrongly or the
# environment variables or the video file are missing.
# Variables, all optional (the same as in scripts/founder-measure.sh):
#   SEPARATION_EXTRA  rocm (default), cuda or cpu: picks the extra of the app environment
#   APP_EXTRA         extra of the app environment (default: rocm for rocm, cuda for cuda, none for cpu; rocm-gfx110x on RX 7000)
#   SKIP_SETUP=1      do not run uv sync (everything is installed)
set -uo pipefail

USAGE="usage: scripts/founder-opensubtitles-check.sh VIDEO [--languages ja,de] [--title T --season N --episode N]"
START_MARK="===== PEWPEW OPENSUBTITLES CHECK ====="
END_MARK="===== END OPENSUBTITLES CHECK ====="

fail() {
  echo "Error: $*" >&2
  exit 2
}
log() { echo "$*" >&2; }

[[ -f pyproject.toml && -f scripts/founder-opensubtitles-check.sh ]] || fail "run this script in the repository root: scripts/founder-opensubtitles-check.sh"

# ---- arguments ------------------------------------------------------------------------------------------------------
video=""
languages="ja,de"
title=""
season=""
episode=""
set_option() { # set_option OPTION VALUE
  case "$1" in
    --languages) languages="$2" ;;
    --title) title="$2" ;;
    --season | --episode)
      [[ "$2" =~ ^[0-9]+$ ]] || fail "$1 needs a number, not '$2'"
      if [[ "$1" == --season ]]; then season="$2"; else episode="$2"; fi
      ;;
  esac
}
while [[ $# -gt 0 ]]; do
  case "$1" in
    -h | --help)
      echo "$USAGE"
      exit 0
      ;;
    --languages | --title | --season | --episode)
      [[ $# -ge 2 && -n "$2" && "$2" != --* ]] || fail "$1 needs a value: $1 VALUE"
      set_option "$1" "$2"
      shift 2
      ;;
    --languages=* | --title=* | --season=* | --episode=*)
      [[ -n "${1#*=}" ]] || fail "${1%%=*} needs a value: ${1%%=*} VALUE"
      set_option "${1%%=*}" "${1#*=}"
      shift
      ;;
    -*) fail "unknown argument: $1 (see scripts/founder-opensubtitles-check.sh --help)" ;;
    *)
      [[ -z "$video" ]] || fail "only one video file is expected, got a second one: $1"
      video="$1"
      shift
      ;;
  esac
done
[[ -n "$video" ]] || fail "no video file given. $USAGE"

# ---- the credentials (only checked here, never printed) ---------------------------------------------------------------
missing=()
for name in OPENSUBTITLES_API_KEY OPENSUBTITLES_USERNAME OPENSUBTITLES_PASSWORD; do
  value="${!name:-}"
  [[ -n "${value//[[:space:]]/}" ]] || missing+=("$name")
done
if [[ "${#missing[@]}" -gt 0 ]]; then
  joined=""
  for name in "${missing[@]}"; do
    joined+="${joined:+, }$name"
  done
  fail "missing environment variables: $joined. Export them in this shell (your OpenSubtitles API key, user name and password) and run the script again. Nothing was called."
fi

[[ -f "$video" ]] || fail "the video file $video does not exist (or is not a file)"
command -v uv >/dev/null 2>&1 || fail "uv is not installed (https://docs.astral.sh/uv/)"

separation_extra="${SEPARATION_EXTRA:-rocm}"
case "$separation_extra" in
  rocm | cuda) app_extra="${APP_EXTRA-$separation_extra}" ;;
  cpu) app_extra="${APP_EXTRA-}" ;;
  *) fail "SEPARATION_EXTRA must be rocm, cuda or cpu, not '$separation_extra'" ;;
esac
app_flags=()
[[ -z "$app_extra" ]] || app_flags=(--extra "$app_extra")
# uv warns when a VIRTUAL_ENV of the shell differs from the project environment.
unset VIRTUAL_ENV

# ---- redaction: secrets and path prefixes, in a private temporary folder ---------------------------------------------
umask 077
work="$(mktemp -d)" || fail "cannot create a temporary folder"
trap 'rm -rf "$work"' EXIT
sed_literal() { printf '%s' "$1" | sed -e 's#[][\.*^$|/]#\\&#g'; } # a literal for a sed pattern with | as delimiter
redact_script="$work/redact.sed"
: >"$redact_script"
for name in OPENSUBTITLES_API_KEY OPENSUBTITLES_PASSWORD; do # a value shorter than 4 characters would garble the block
  value="${!name}"
  if [[ "${#value}" -ge 4 && "$value" != *$'\n'* ]]; then
    printf 's|%s|<redacted>|g\n' "$(sed_literal "$value")" >>"$redact_script"
  fi
done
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

# ---- setup and the command ---------------------------------------------------------------------------------------------
quoted() { # quoted WORD... : the words as one line, in single quotes where a word needs them
  local word out=""
  for word in "$@"; do
    if [[ "$word" =~ ^[A-Za-z0-9_@%+=:,./-]+$ ]]; then
      out+="${out:+ }$word"
    else
      out+="${out:+ }'${word//\'/\'\\\'\'}'"
    fi
  done
  printf '%s' "$out"
}
cmd=(uv run ${app_flags[@]+"${app_flags[@]}"} pewpew-syncro-fetch-subtitles "$video" --languages "$languages")
[[ -z "$title" ]] || cmd+=(--title "$title")
[[ -z "$season" ]] || cmd+=(--season "$season")
[[ -z "$episode" ]] || cmd+=(--episode "$episode")

setup_error=""
status=""
if [[ "${SKIP_SETUP:-}" == "1" ]]; then
  log "== Setup skipped (SKIP_SETUP=1)"
else
  log "== Setup: uv sync${app_extra:+ --extra $app_extra}"
  uv sync ${app_flags[@]+"${app_flags[@]}"} 2>&1 >/dev/null | tee "$work/sync.err" >&2
  sync_status="${PIPESTATUS[0]}"
  if [[ "$sync_status" -ne 0 ]]; then
    last="$(grep -v '^[[:space:]]*$' "$work/sync.err" 2>/dev/null | tail -n 1)"
    setup_error="uv sync failed (exit $sync_status): ${last:-no error line}"
  fi
fi
: >"$work/out"
: >"$work/err"
if [[ -z "$setup_error" ]]; then
  log "== Running: $(quoted "${cmd[@]}")"
  "${cmd[@]}" >"$work/out" 2>"$work/err"
  status=$?
fi

# ---- the block ------------------------------------------------------------------------------------------------------------
status_meaning() { # status_meaning CODE : the exit codes of src/pewpew_syncro/opensubtitles/fetch.py
  case "$1" in
    0) echo "all languages saved" ;;
    2) echo "bad input, or no title for the title search" ;;
    3) echo "credentials missing" ;;
    4) echo "login refused: wrong user name or password" ;;
    5) echo "API key invalid" ;;
    6) echo "download quota reached" ;;
    7) echo "no hit" ;;
    8) echo "network, server, rate limit or other API failure" ;;
    *) echo "the command failed" ;;
  esac
}
how_found() { # how_found LANG : "hash hit, saved", "title fallback, not saved", ...
  local lang="$1" method="no hit" hash_hits saved="not saved"
  hash_hits="$(sed -n "s/^\[$lang\] hash search: \([0-9][0-9]*\) hash-matched.*/\1/p" "$work/out" | head -n 1)"
  if grep -qF "[$lang] title search for" "$work/out"; then
    method="title fallback"
  elif [[ "${hash_hits:-0}" -gt 0 ]] || grep -qF "[$lang] saved: " "$work/out"; then
    method="hash hit"
  fi
  grep -qF "[$lang] saved: " "$work/out" && saved="saved"
  echo "$method, $saved"
}

{
  echo "$START_MARK"
  echo "video: ${video##*/}"
  echo "command: $(quoted "${cmd[@]}")"
  echo "languages: $languages"
  if [[ -z "$setup_error" ]]; then
    echo "how each language was found:"
    IFS=',' read -ra wanted <<<"${languages,,}"
    for lang in "${wanted[@]}"; do
      lang="${lang//[[:space:]]/}"
      [[ -n "$lang" ]] || continue
      echo "  $lang: $(how_found "$lang")"
    done
    echo "report of the command (hits found, excluded, chosen subtitle, offset check, quota):"
    tail -n 200 "$work/out" | sed 's/^/  /'
    if [[ -s "$work/err" ]]; then
      echo "messages of the command (stderr, the last 40 lines):"
      tail -n 40 "$work/err" | sed 's/^/  /'
    fi
    echo "exit status: $status ($(status_meaning "$status"))"
  else
    echo "not run: setup failed"
    echo "setup: $setup_error"
    echo "exit status: not run"
  fi
  echo "$END_MARK"
} >"$work/block"

echo
echo "Paste everything from the line $START_MARK to the line $END_MARK into the chat."
echo "It holds no subtitle text, no key or password and no local path prefix. The subtitle files stay in subtitles/ (git-ignored)."
echo
sed -f "$redact_script" "$work/block"

if [[ -n "$setup_error" || "$status" -ne 0 ]]; then
  exit 1
fi
exit 0
