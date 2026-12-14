"""scripts/founder-opensubtitles-check.sh with a fake `uv` and a fake `pewpew-syncro-fetch-subtitles` on a PATH that has only the
fakes and the basic tools: no network, no real key, no ffmpeg. The fakes stand at the process boundary: they log their arguments
word by word and print what the command prints (made-up report lines, marker secrets). One test runs the real command in
process against a fake transport and feeds its real report through the script, so the script reads the real output format.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from test_opensubtitles_fetch import (
    CUES,
    Api,
    Spans,
    hash_entry,
    make_video,
    title_entry,
)

from pewpew_syncro.opensubtitles import fetch

ROOT = Path(__file__).parent.parent
SCRIPT = ROOT / "scripts" / "founder-opensubtitles-check.sh"
BASH = shutil.which("bash")

pytestmark = pytest.mark.skipif(BASH is None, reason="bash is not available")

KEY = "KEYMARKER-4f1d9c"
PASSWORD = "p|a&s/s.w*rd[1]-PWMARKER"  # characters that are special in a sed pattern
USERNAME = "usernamemarker"
CREDENTIALS = {"OPENSUBTITLES_API_KEY": KEY, "OPENSUBTITLES_USERNAME": USERNAME, "OPENSUBTITLES_PASSWORD": PASSWORD}
START = "===== PEWPEW OPENSUBTITLES CHECK ====="
END = "===== END OPENSUBTITLES CHECK ====="

FAKE_UV = """#!/usr/bin/env bash
printf 'uv' >>"$CALLS"
printf '|%s' "$@" >>"$CALLS"
echo >>"$CALLS"
case "$1" in
  sync)
    if [[ -n "$FAKE_SYNC_FAIL" ]]; then
      echo "error: failed to resolve the dependencies" >&2
      exit 1
    fi
    exit 0
    ;;
  run)
    shift
    while [[ "$1" == --extra ]]; do shift 2; done
    exec "$@"
    ;;
esac
"""

# What `pewpew-syncro-fetch-subtitles` prints: the report on stdout, messages on stderr. FAKE_LEAK adds the secrets and a home
# path to both, as a bug of the command would.
FAKE_FETCH = """#!/usr/bin/env bash
printf 'fetch' >>"$CALLS"
printf '|%s' "$@" >>"$CALLS"
echo >>"$CALLS"
[[ -n "$OPENSUBTITLES_API_KEY" && -n "$OPENSUBTITLES_PASSWORD" ]] && echo "fetch saw the credentials" >>"$CALLS"
[[ -z "$FAKE_STDOUT" ]] || printf '%s\\n' "$FAKE_STDOUT"
[[ -z "$FAKE_STDERR" ]] || printf '%s\\n' "$FAKE_STDERR" >&2
if [[ -n "$FAKE_LEAK" ]]; then
  echo "leak key $OPENSUBTITLES_API_KEY password $OPENSUBTITLES_PASSWORD in $HOME/subtitles/x.srt and $PWD/subtitles"
  echo "leak key $OPENSUBTITLES_API_KEY password $OPENSUBTITLES_PASSWORD in /home/someoneelse/work" >&2
fi
exit "${FAKE_CODE:-0}"
"""

BASIC_TOOLS = ("bash", "env", "mktemp", "rm", "grep", "sed", "head", "tail", "tee", "cat", "tr", "cut")

# A report as the command prints it (made-up values; the line formats are checked against the real command below).
REPORT = """video: Some.Show.S02E03.1080p.mkv, hash: 0000000000030d40
[ja] hash search: 1 hash-matched hit(s), 0 excluded (machine or AI translated)
[ja] chosen: Some.Show.S02E03.1080p.WEB (hash match, trusted uploader, release 80% like the file name, 120 downloads, rating 8)
[ja] saved: subtitles/Some.Show.S02E03.1080p.ja.srt (3 cues)
[ja] offset check: not needed (hash match)
[ja] quota: 17 download(s) remaining, renews 2026-12-15T00:00:00Z
[de] hash search: 0 hash-matched hit(s), 0 excluded (machine or AI translated)
[de] title search for 'Some Show' S02E03: 4 hit(s), 2 excluded (machine or AI translated)
[de] chosen: Some.Show.S02E03.720p (no hash match, not trusted, release 90% like the file name, 5 downloads, rating 0)
[de] saved: subtitles/Some.Show.S02E03.1080p.de.srt (3 cues)
[de] offset check: ok, best shift +0.05 s is within 0.3 s (overlap with speech 80% as is, 82% at the best shift)
[de] quota: 16 download(s) remaining
2 of 2 language(s) saved"""

EXPECTED_BLOCK = f"""{START}
video: episode.mkv
command: uv run --extra rocm pewpew-syncro-fetch-subtitles episode.mkv --languages ja,de
languages: ja,de
how each language was found:
  ja: hash hit, saved
  de: title fallback, saved
report of the command (hits found, excluded, chosen subtitle, offset check, quota):
""" + "".join(f"  {line}\n" for line in REPORT.splitlines()) + f"""exit status: 0 (all languages saved)
{END}
"""


def sanitized_path(directory: Path) -> str:
    """The fakes first, then links to the basic tools only: no ffmpeg, git or other tool."""
    tools = directory / "tools"
    tools.mkdir()
    for name in BASIC_TOOLS:
        found = shutil.which(name)
        assert found, f"{name} is needed by the script"
        (tools / name).symlink_to(found)
    return f"{directory / 'bin'}{os.pathsep}{tools}"


def make_repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    (root / "scripts").mkdir(parents=True)
    (root / "pyproject.toml").write_text("", encoding="utf-8")
    shutil.copy(SCRIPT, root / "scripts" / "founder-opensubtitles-check.sh")
    (root / "episode.mkv").write_bytes(b"fake video")
    return root


def run_script(tmp_path: Path, *args: str, credentials: dict[str, str] | None = None, **env: str):
    """Run a copy of the script in a fake repository root; returns the finished process."""
    root = make_repo(tmp_path)
    fakes = tmp_path / "bin"
    fakes.mkdir()
    for name, text in {"uv": FAKE_UV, "pewpew-syncro-fetch-subtitles": FAKE_FETCH}.items():
        (fakes / name).write_text(text, encoding="utf-8")
        (fakes / name).chmod(0o755)
    calls = tmp_path / "calls.log"
    calls.write_text("", encoding="utf-8")
    home = tmp_path / "home" / "alice"
    home.mkdir(parents=True, exist_ok=True)
    environment = {
        "PATH": sanitized_path(tmp_path),
        "HOME": str(home),
        "CALLS": str(calls),
        "TMPDIR": str(tmp_path),
        "SEPARATION_EXTRA": "rocm",
        **(CREDENTIALS if credentials is None else credentials),
        **env,
    }
    return subprocess.run(
        [BASH, "scripts/founder-opensubtitles-check.sh", *args], cwd=root, env=environment, capture_output=True, text=True,
        check=False,
    )


def calls_of(tmp_path: Path) -> list[str]:
    return (tmp_path / "calls.log").read_text(encoding="utf-8").splitlines()


def block_of(done: subprocess.CompletedProcess[str]) -> str:
    """The text from the start marker line to the end marker line, with a final newline."""
    lines = done.stdout.splitlines()
    return "\n".join(lines[lines.index(START) : lines.index(END) + 1]) + "\n"


def test_the_script_is_valid_bash_and_passes_shellcheck_when_it_is_installed():
    assert subprocess.run([BASH, "-n", str(SCRIPT)], check=False).returncode == 0
    shellcheck = shutil.which("shellcheck")
    if shellcheck is None:
        pytest.skip("shellcheck is not installed")
    done = subprocess.run([shellcheck, str(SCRIPT)], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stdout


def test_the_usage_is_printed_and_nothing_is_called(tmp_path):
    done = run_script(tmp_path, "--help")

    assert done.returncode == 0 and done.stderr == ""
    assert done.stdout == "usage: scripts/founder-opensubtitles-check.sh VIDEO [--languages ja,de] [--title T --season N --episode N]\n"
    assert calls_of(tmp_path) == []


def test_it_syncs_then_runs_the_exact_command_with_the_default_languages(tmp_path):
    done = run_script(tmp_path, "episode.mkv", FAKE_STDOUT=REPORT)

    assert done.returncode == 0, done.stderr
    assert calls_of(tmp_path) == [
        "uv|sync|--extra|rocm",
        "uv|run|--extra|rocm|pewpew-syncro-fetch-subtitles|episode.mkv|--languages|ja,de",
        "fetch|episode.mkv|--languages|ja,de",
        "fetch saw the credentials",  # the command gets the variables from the environment, not from the command line
    ]
    assert KEY not in "".join(calls_of(tmp_path)).replace("fetch saw the credentials", "")


def test_the_options_are_passed_on_word_by_word(tmp_path):
    done = run_script(
        tmp_path, "episode.mkv", "--languages", "ja", "--title", "Some Show", "--season", "2", "--episode=3", FAKE_STDOUT=REPORT
    )

    assert done.returncode == 0, done.stderr
    assert calls_of(tmp_path)[1:3] == [
        "uv|run|--extra|rocm|pewpew-syncro-fetch-subtitles|episode.mkv|--languages|ja|--title|Some Show|--season|2|--episode|3",
        "fetch|episode.mkv|--languages|ja|--title|Some Show|--season|2|--episode|3",
    ]
    assert "command: uv run --extra rocm pewpew-syncro-fetch-subtitles episode.mkv --languages ja --title 'Some Show' --season 2 --episode 3" in done.stdout


def test_the_cpu_extra_has_no_app_extra_and_skip_setup_runs_no_sync(tmp_path):
    cpu = run_script(tmp_path / "cpu", "episode.mkv", SEPARATION_EXTRA="cpu")
    skipped = run_script(tmp_path / "skipped", "episode.mkv", SKIP_SETUP="1", APP_EXTRA="cuda")

    assert cpu.returncode == 0 and skipped.returncode == 0
    assert calls_of(tmp_path / "cpu")[:2] == ["uv|sync", "uv|run|pewpew-syncro-fetch-subtitles|episode.mkv|--languages|ja,de"]
    assert calls_of(tmp_path / "skipped")[0] == "uv|run|--extra|cuda|pewpew-syncro-fetch-subtitles|episode.mkv|--languages|ja,de"
    assert "Setup skipped" in skipped.stderr


def test_the_block_between_the_markers_is_exactly_the_report_with_the_found_how_and_the_exit_status(tmp_path):
    done = run_script(tmp_path, "episode.mkv", FAKE_STDOUT=REPORT)

    assert done.returncode == 0, done.stderr
    assert block_of(done) == EXPECTED_BLOCK
    assert done.stdout.count(START) == 2 and done.stdout.count(END) == 2  # once in the instruction, once as the marker line
    assert done.stdout.rstrip("\n").endswith(END)  # nothing after the end marker
    assert done.stdout.startswith("\nPaste everything from the line ===== PEWPEW OPENSUBTITLES CHECK =====")


def test_the_real_report_of_the_command_is_read_correctly(tmp_path, capsys):
    api = Api(hash_hits=[hash_entry("1001", "ja")], title_hits=[title_entry("2001", "de"), title_entry("2002", "ru")])
    (tmp_path / "media").mkdir()
    video = make_video(tmp_path / "media")
    out_dir = tmp_path / "saved"
    code = fetch.main(
        [str(video), "--languages", "ja,de,ru,fr", "--output-dir", str(out_dir)],
        env={"OPENSUBTITLES_API_KEY": "k", "OPENSUBTITLES_USERNAME": "u", "OPENSUBTITLES_PASSWORD": "p"},
        transport=api, speech_spans=Spans(CUES),
    )
    real = capsys.readouterr().out
    assert code == 7  # fr has no hit
    assert "[ja] offset check: not needed (hash match)" in real and "[de] offset check: " in real

    done = run_script(tmp_path / "run", "episode.mkv", "--languages", "ja,de,ru,fr", FAKE_STDOUT=real.rstrip("\n"), FAKE_CODE="7")

    assert done.returncode == 1
    block = block_of(done)
    assert "  ja: hash hit, saved\n  de: title fallback, saved\n  ru: title fallback, saved\n  fr: no hit, not saved\n" in block
    assert "exit status: 7 (no hit)" in block
    assert "[fr] FAILED: no subtitle found for title 'Some Show'" in block


def test_a_failing_command_is_shown_in_the_block_with_its_message_and_the_script_fails(tmp_path):
    report = (
        "video: Some.Show.S02E03.1080p.mkv, hash: 0000000000030d40\n"
        "[ja] hash search: 1 hash-matched hit(s), 0 excluded (machine or AI translated)\n"
        "[ja] chosen: Some.Show.S02E03.1080p.WEB (hash match)\n"
        "[ja] saved: subtitles/Some.Show.S02E03.1080p.ja.srt (3 cues)\n"
        "[ja] offset check: not needed (hash match)\n"
        "[de] hash search: 1 hash-matched hit(s), 0 excluded (machine or AI translated)\n"
        "[de] chosen: Some.Show.S02E03.1080p.WEB (hash match)\n"
        "[de] FAILED: the download quota is used up; remaining: 0; renewed in 3 hours\n"
        "1 of 2 language(s) saved"
    )
    done = run_script(tmp_path, "episode.mkv", FAKE_STDOUT=report, FAKE_CODE="6")

    assert done.returncode == 1
    block = block_of(done)
    assert "  ja: hash hit, saved\n  de: hash hit, not saved\n" in block
    assert "  [de] FAILED: the download quota is used up; remaining: 0; renewed in 3 hours\n" in block
    assert "  1 of 2 language(s) saved\n" in block
    assert block.endswith(f"exit status: 6 (download quota reached)\n{END}\n")


@pytest.mark.parametrize(
    ("code", "meaning"),
    [
        (2, "bad input, or no title for the title search"),
        (3, "credentials missing"),
        (4, "login refused: wrong user name or password"),
        (5, "API key invalid"),
        (7, "no hit"),
        (8, "network, server, rate limit or other API failure"),
        (9, "the command failed"),
    ],
)
def test_every_exit_status_of_the_command_is_named_in_the_block(tmp_path, code, meaning):
    message = "the file name gives no title for a title search; pass --title (and --season, --episode)"
    done = run_script(tmp_path, "episode.mkv", FAKE_STDERR=message, FAKE_CODE=str(code))

    assert done.returncode == 1
    block = block_of(done)
    assert f"messages of the command (stderr, the last 40 lines):\n  {message}\n" in block
    assert f"exit status: {code} ({meaning})\n{END}" in block


def test_a_failing_setup_is_shown_in_the_block_and_the_command_is_not_run(tmp_path):
    done = run_script(tmp_path, "episode.mkv", FAKE_SYNC_FAIL="1")

    assert done.returncode == 1
    assert [call for call in calls_of(tmp_path) if call.startswith("fetch")] == []
    assert block_of(done) == (
        f"{START}\nvideo: episode.mkv\n"
        "command: uv run --extra rocm pewpew-syncro-fetch-subtitles episode.mkv --languages ja,de\n"
        "languages: ja,de\nnot run: setup failed\n"
        f"setup: uv sync failed (exit 1): error: failed to resolve the dependencies\nexit status: not run\n{END}\n"
    )


MISSING = [
    (["OPENSUBTITLES_API_KEY"], "OPENSUBTITLES_API_KEY"),
    (["OPENSUBTITLES_USERNAME"], "OPENSUBTITLES_USERNAME"),
    (["OPENSUBTITLES_PASSWORD"], "OPENSUBTITLES_PASSWORD"),
    (["OPENSUBTITLES_API_KEY", "OPENSUBTITLES_PASSWORD"], "OPENSUBTITLES_API_KEY, OPENSUBTITLES_PASSWORD"),
    (list(CREDENTIALS), "OPENSUBTITLES_API_KEY, OPENSUBTITLES_USERNAME, OPENSUBTITLES_PASSWORD"),
]


@pytest.mark.parametrize(("absent", "named"), MISSING, ids=[named for _, named in MISSING])
def test_each_missing_variable_is_named_and_nothing_is_called(tmp_path, absent, named):
    present = {name: value for name, value in CREDENTIALS.items() if name not in absent}
    done = run_script(tmp_path, "episode.mkv", credentials=present)

    assert done.returncode == 2
    assert done.stderr == (
        f"Error: missing environment variables: {named}. Export them in this shell (your OpenSubtitles API key, user name "
        "and password) and run the script again. Nothing was called.\n"
    )
    assert done.stdout == ""
    assert calls_of(tmp_path) == []  # not even uv sync


def test_a_variable_with_only_blanks_counts_as_missing(tmp_path):
    done = run_script(tmp_path, "episode.mkv", credentials={**CREDENTIALS, "OPENSUBTITLES_USERNAME": "   "})

    assert done.returncode == 2
    assert "missing environment variables: OPENSUBTITLES_USERNAME." in done.stderr
    assert calls_of(tmp_path) == []


def test_a_missing_video_file_is_named_and_nothing_is_called(tmp_path):
    done = run_script(tmp_path, "no-such.mkv")

    assert done.returncode == 2
    assert done.stderr == "Error: the video file no-such.mkv does not exist (or is not a file)\n"
    assert done.stdout == "" and calls_of(tmp_path) == []


@pytest.mark.parametrize(
    ("args", "message"),
    [
        ((), "Error: no video file given. usage: scripts/founder-opensubtitles-check.sh VIDEO"),
        (("episode.mkv", "--wat"), "Error: unknown argument: --wat (see scripts/founder-opensubtitles-check.sh --help)"),
        (("episode.mkv", "--languages"), "Error: --languages needs a value: --languages VALUE"),
        (("episode.mkv", "--title="), "Error: --title needs a value: --title VALUE"),
        (("episode.mkv", "--season", "two"), "Error: --season needs a number, not 'two'"),
        (("episode.mkv", "other.mkv"), "Error: only one video file is expected, got a second one: other.mkv"),
    ],
)
def test_usage_errors_are_refused_before_any_call(tmp_path, args, message):
    done = run_script(tmp_path, *args)

    assert done.returncode == 2
    assert done.stderr.startswith(message)
    assert calls_of(tmp_path) == []


def test_key_and_password_never_appear_even_when_the_command_leaks_them(tmp_path):
    done = run_script(tmp_path, "episode.mkv", FAKE_STDOUT=REPORT, FAKE_LEAK="1", FAKE_CODE="8")

    assert done.returncode == 1
    everything = done.stdout + done.stderr
    for secret in (KEY, PASSWORD, "PWMARKER", "KEYMARKER", USERNAME):
        assert secret not in everything
    assert "leak key <redacted> password <redacted> in <home>/subtitles/x.srt and <repo>/subtitles" in done.stdout
    assert "leak key <redacted> password <redacted> in <home>/work" in done.stdout  # the stderr line


def test_home_and_repository_prefixes_are_replaced_in_the_block_and_the_environment_is_never_printed(tmp_path):
    video = tmp_path / "home" / "alice" / "Videos" / "episode.mkv"
    video.parent.mkdir(parents=True)
    video.write_bytes(b"fake video")
    done = run_script(tmp_path, str(video), FAKE_LEAK="1", FAKE_STDOUT=f"saved in {tmp_path / 'repo'}/subtitles and /home/someoneelse/x")

    assert done.returncode == 0, done.stderr
    block = block_of(done)
    assert "command: uv run --extra rocm pewpew-syncro-fetch-subtitles <home>/Videos/episode.mkv --languages ja,de" in block
    assert "video: episode.mkv" in block
    assert "saved in <repo>/subtitles and <home>/x" in block
    assert "alice" not in block and "someoneelse" not in block and str(tmp_path) not in block
    for variable in ("OPENSUBTITLES_", "CALLS", "TMPDIR", "SEPARATION_EXTRA"):
        assert variable not in done.stdout


def test_the_script_never_prints_the_environment():
    text = SCRIPT.read_text(encoding="utf-8")
    code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))

    assert not re.search(r"\b(printenv|env|set -x|set -v|declare -p|export -p|compgen -e)\b", code)
    assert not re.search(r"\$\{!\w*[*@]\}", code)  # no listing of variable names
    assert "git commit" not in text and "git push" not in text
