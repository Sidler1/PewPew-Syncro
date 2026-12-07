"""scripts/bench-separation.sh with fake `uv`, `pewpew-syncro-bench`, `ffmpeg` and `ffprobe` on the PATH.

The fakes stand at the process boundary only: they log their arguments and write the files the real tools would.
The seam positions come from the real helper (the fake `uv run python` runs the test's own interpreter), the expected
values are those of the worker's defaults (parts of 300 s, 5 s overlap: a seam every 295 s, 2.5 s into the overlap).
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parent.parent / "scripts" / "bench-separation.sh"
BASH = shutil.which("bash")

pytestmark = pytest.mark.skipif(BASH is None, reason="bash is not available")

FAKE_UV = """#!/usr/bin/env bash
echo "uv $*" >>"$CALLS"
case "$1" in
  sync) exit 0 ;;
  run)
    shift
    while [[ "$1" == --extra ]]; do shift 2; done
    if [[ "$1" == python ]]; then
      shift
      exec "$FAKE_PYTHON" "$@"
    fi
    exec "$@"
    ;;
esac
"""

FAKE_BENCH = """#!/usr/bin/env bash
echo "bench $*" >>"$CALLS"
output=""
episode=""
args=("$@")
for ((i = 0; i < ${#args[@]}; i++)); do
  case "${args[i]}" in
    --output) output="${args[i + 1]}" ;;
    --episode) episode="${args[i + 1]}" ;;
  esac
done
if [[ -n "$episode" ]]; then
  echo "EPISODE BLOCK mode: episode"
  echo "step table: separate_voice worker 1.0 s peak VRAM 1.0 GiB"
  stem="$(basename "$episode")"
  stem="${stem%.*}"
  for preset in fast best; do
    mkdir -p "${output%.json}-$preset"
    [[ -n "$FAKE_NO_STEM" ]] || echo wav >"${output%.json}-$preset/$stem.ja.background.wav"
  done
  exit "${FAKE_EPISODE_EXIT:-0}"
fi
echo "CLIP BLOCK mode: separation quality"
echo "Results: $output"
exit "${FAKE_CLIP_EXIT:-0}"
"""

FAKE_FFPROBE = """#!/usr/bin/env bash
echo "ffprobe $*" >>"$CALLS"
echo "$FAKE_DURATION"
"""

FAKE_FFMPEG = """#!/usr/bin/env bash
echo "ffmpeg $*" >>"$CALLS"
echo cut >"${@: -1}"
"""


def run_script(tmp_path: Path, *args: str, duration: str = "700.0", **env: str) -> subprocess.CompletedProcess[str]:
    """Run a copy of the script in a fake repository root; returns the finished process."""
    root = tmp_path / "repo"
    (root / "scripts").mkdir(parents=True)
    (root / "pyproject.toml").write_text("", encoding="utf-8")
    shutil.copy(SCRIPT, root / "scripts" / "bench-separation.sh")
    (root / "episode.mkv").write_bytes(b"video")
    fakes = tmp_path / "bin"
    fakes.mkdir()
    for name, text in {
        "uv": FAKE_UV, "pewpew-syncro-bench": FAKE_BENCH, "ffprobe": FAKE_FFPROBE, "ffmpeg": FAKE_FFMPEG,
    }.items():
        (fakes / name).write_text(text, encoding="utf-8")
        (fakes / name).chmod(0o755)
    calls = tmp_path / "calls.log"
    calls.write_text("", encoding="utf-8")
    environment = {
        "PATH": f"{fakes}{os.pathsep}/usr/bin{os.pathsep}/bin",
        "HOME": str(tmp_path / "home"),
        "CALLS": str(calls),
        "FAKE_PYTHON": sys.executable,
        "FAKE_DURATION": duration,
        "SEPARATION_EXTRA": "cpu",
        "SKIP_FETCH": "1",
        **env,
    }
    return subprocess.run(
        [BASH, "scripts/bench-separation.sh", *args], cwd=root, env=environment, capture_output=True, text=True,
        check=False,
    )


def calls_of(tmp_path: Path, prefix: str) -> list[str]:
    lines = (tmp_path / "calls.log").read_text(encoding="utf-8").splitlines()
    return [line for line in lines if line.startswith(prefix + " ")]


def test_without_episode_there_is_no_episode_run_and_the_output_is_the_clip_block_only(tmp_path):
    done = run_script(tmp_path, "--clips", "humanity-balloons-1937")

    assert done.returncode == 0
    bench = calls_of(tmp_path, "bench")
    assert len(bench) == 1 and "--separation" in bench[0] and "--episode" not in bench[0]
    assert "--clips humanity-balloons-1937" in bench[0]
    assert "CLIP BLOCK" in done.stdout and "EPISODE" not in done.stdout and "Episode" not in done.stdout
    assert calls_of(tmp_path, "ffmpeg") == [] and calls_of(tmp_path, "ffprobe") == []
    assert "== 4/4 pewpew-syncro-bench --separation" in done.stderr and "5/5" not in done.stderr
    assert done.stdout.rstrip().endswith("Result JSON: " + re.search(r"Result JSON: (\S+)", done.stdout).group(1))


def test_with_episode_the_episode_run_has_separate_voice_and_the_same_extra_and_is_appended_to_the_block(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", "--clips", "humanity-balloons-1937")

    assert done.returncode == 0, done.stderr
    clip_call, episode_call = calls_of(tmp_path, "bench")
    assert "--separation-extra cpu" in clip_call and "--episode" not in clip_call
    assert "--clips humanity-balloons-1937" in clip_call  # the other arguments still reach the clip bench
    assert "--episode episode.mkv" in episode_call and "--separate-voice" in episode_call
    assert "--separation-extra cpu" in episode_call
    assert re.search(r"--output benchmarks/results/separation/\S+/episode\.json", episode_call)  # relative, git-ignored
    block = done.stdout.index("CLIP BLOCK")
    assert block < done.stdout.index("EPISODE BLOCK") < done.stdout.index("Listening excerpts")
    assert "step table: separate_voice" in done.stdout
    saved = next(Path(tmp_path / "repo" / "benchmarks" / "results" / "separation").glob("*/report-block.txt"))
    assert "CLIP BLOCK" in saved.read_text(encoding="utf-8") and "EPISODE BLOCK" in saved.read_text(encoding="utf-8")


def test_the_two_seam_excerpts_are_cut_at_the_seams_of_the_default_parts_and_listed_relative(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", duration="700.0")

    assert done.returncode == 0, done.stderr
    cuts = calls_of(tmp_path, "ffmpeg")
    assert len(cuts) == 2
    # Seams at 297.5 s and 592.5 s (a part every 295 s, crossfaded in the last 5 s): the 20 s start 10 s before them.
    assert " -ss 287.500 -t 20 " in cuts[0] and " -ss 582.500 -t 20 " in cuts[1]
    assert "episode-best/episode.ja.background.wav" in cuts[0]
    assert "episode.background_seam1.wav" in cuts[0] and "episode.background_seam2.wav" in cuts[1]
    listing = re.findall(r"^  (benchmarks/results/separation/\S+/excerpts/episode\.background_seam\d\.wav) \((.*)\)$", done.stdout, re.MULTILINE)
    assert [text for _, text in listing] == ["seam 1 at 297.500 s, excerpt from 287.500 s", "seam 2 at 592.500 s, excerpt from 582.500 s"]
    for path, _ in listing:
        assert (tmp_path / "repo" / path).is_file()
    assert str(tmp_path) not in done.stdout  # no absolute path in what the founder pastes


def test_an_episode_with_one_seam_gets_one_excerpt_and_a_note(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", duration="400.0")

    assert done.returncode == 0, done.stderr
    assert len(calls_of(tmp_path, "ffmpeg")) == 1
    assert "only 1 part seam" in done.stdout and "background_seam1.wav" in done.stdout
    assert "background_seam2.wav" not in done.stdout


def test_an_episode_that_fits_in_one_part_has_no_seam_excerpt_and_says_so(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", duration="120.0")

    assert done.returncode == 0, done.stderr
    assert calls_of(tmp_path, "ffmpeg") == []
    assert "has no part seam" in done.stdout


def test_the_excerpt_start_is_kept_inside_the_episode(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", duration="300.5")

    assert done.returncode == 0, done.stderr
    (cut,) = calls_of(tmp_path, "ffmpeg")
    assert " -ss 280.500 -t 20 " in cut  # 297.5 - 10 would end after the 300.5 s of the episode


def test_a_failing_episode_run_still_prints_the_clip_block_and_a_clear_error(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", FAKE_EPISODE_EXIT="1")

    assert done.returncode == 1
    assert "CLIP BLOCK" in done.stdout and "EPISODE BLOCK" in done.stdout  # what the episode printed is kept
    assert "Error: the episode run exited with 1" in done.stderr
    assert "The episode run exited with 1" in done.stdout  # the pasted block says it, too
    assert str(tmp_path) not in done.stdout


def test_a_failing_episode_run_without_a_stem_cuts_nothing_and_fails(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", FAKE_EPISODE_EXIT="1", FAKE_NO_STEM="1")

    assert done.returncode == 1
    assert "CLIP BLOCK" in done.stdout
    assert calls_of(tmp_path, "ffmpeg") == []
    assert "No background stem of the episode was written" in done.stdout
    assert "Error: the episode run exited with 1" in done.stderr


def test_a_failing_clip_bench_still_runs_the_episode_and_keeps_its_exit_status(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", FAKE_CLIP_EXIT="1")

    assert done.returncode == 1
    assert len(calls_of(tmp_path, "bench")) == 2
    assert "EPISODE BLOCK" in done.stdout and "The bench exited with 1" in done.stderr


def test_an_absolute_episode_path_is_shown_relative_or_shortened_in_the_block(tmp_path):
    inside = run_script(tmp_path / "a", "--episode", str(tmp_path / "a" / "repo" / "episode.mkv"))
    other = tmp_path / "elsewhere"
    other.mkdir()
    (other / "ep.mkv").write_bytes(b"video")
    shortened = run_script(tmp_path / "b", "--episode", str(other / "ep.mkv"))

    assert "Episode run: pewpew-syncro-bench --episode episode.mkv --separate-voice" in inside.stdout
    assert "Episode run: pewpew-syncro-bench --episode .../ep.mkv --separate-voice" in shortened.stdout
    assert str(tmp_path) not in shortened.stdout


def test_a_missing_episode_file_is_refused_before_any_work_with_a_clear_message(tmp_path):
    done = run_script(tmp_path, "--episode", "no-such-episode.mkv")

    assert done.returncode == 2
    assert "Error: --episode: file not found: no-such-episode.mkv" in done.stderr
    assert (tmp_path / "calls.log").read_text(encoding="utf-8") == ""  # no uv sync, no bench


def test_episode_without_a_file_is_refused(tmp_path):
    done = run_script(tmp_path, "--episode")

    assert done.returncode == 2 and "--episode needs a video file" in done.stderr


def test_the_script_is_valid_bash_and_passes_shellcheck_when_it_is_installed():
    assert subprocess.run([BASH, "-n", str(SCRIPT)], check=False).returncode == 0
    shellcheck = shutil.which("shellcheck")
    if shellcheck is None:
        pytest.skip("shellcheck is not installed")
    done = subprocess.run([shellcheck, str(SCRIPT)], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stdout
