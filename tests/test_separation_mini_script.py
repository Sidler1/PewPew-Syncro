"""scripts/separation-mini.sh with a fake `uv` and a fake scripts/bench-separation.sh on a PATH of the fakes and basic tools.

The fakes stand at the process boundary: they log their start and end (so the order and the absence of overlap show) and
print a line. The expected command strings come from the task's spec (the built clip through bench-separation.sh on the
CPU, then the film window through stem_window), not from the script.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parent.parent / "scripts" / "separation-mini.sh"
BASH = shutil.which("bash")

pytestmark = pytest.mark.skipif(BASH is None, reason="bash is not available")

BASIC_TOOLS = ("bash", "env", "date", "mkdir", "cat", "tee", "rm")

FAKE_BENCH_SCRIPT = """#!/usr/bin/env bash
echo "start bench-separation $* [SEPARATION_EXTRA=${SEPARATION_EXTRA-} SEAM_PART_SECONDS=${SEAM_PART_SECONDS-} SKIP_FETCH=${SKIP_FETCH-} APP_EXTRA=${APP_EXTRA-unset}]" >>"$CALLS"
echo "CLIP BLOCK separation quality"
[[ -z "$FAKE_BENCH_FAIL" ]] || exit "$FAKE_BENCH_FAIL"
echo "end bench-separation" >>"$CALLS"
"""

FAKE_UV = """#!/usr/bin/env bash
echo "start uv $*" >>"$CALLS"
echo "STEM WINDOW TABLE"
[[ -z "$FAKE_UV_FAIL" ]] || exit "$FAKE_UV_FAIL"
echo "end uv" >>"$CALLS"
"""

FAKE_PGREP = """#!/usr/bin/env bash
exit "${FAKE_PGREP_EXIT:-1}"
"""


def make_path(directory: Path, *, pgrep: bool = False) -> str:
    """A PATH of the fake `uv` and links to the basic tools only."""
    fakes = directory / "bin"
    fakes.mkdir()
    for name, text in {"uv": FAKE_UV, **({"pgrep": FAKE_PGREP} if pgrep else {})}.items():
        (fakes / name).write_text(text, encoding="utf-8")
        (fakes / name).chmod(0o755)
    for name in BASIC_TOOLS:
        found = shutil.which(name)
        assert found, f"{name} is needed by the script"
        (fakes / name).symlink_to(found)
    return str(fakes)


def run_script(
    tmp_path: Path, *args: str, venv: bool = True, media: tuple[str, ...] = ("built-inakura-terraces", "sisters-gion-1936"),
    pgrep: bool = False, lock_pid: str | None = None, **env: str,
) -> subprocess.CompletedProcess[str]:
    """Run a copy of the script in a fake repository root."""
    root = tmp_path / "repo"
    (root / "scripts").mkdir(parents=True)
    (root / "pyproject.toml").write_text("", encoding="utf-8")
    shutil.copy(SCRIPT, root / "scripts" / "separation-mini.sh")
    bench = root / "scripts" / "bench-separation.sh"
    bench.write_text(FAKE_BENCH_SCRIPT, encoding="utf-8")
    bench.chmod(0o755)
    if venv:
        (root / ".venv-separation" / "bin").mkdir(parents=True)
        python = root / ".venv-separation" / "bin" / "python"
        python.write_text("", encoding="utf-8")
        python.chmod(0o755)
    for clip in media:
        (root / "benchmarks" / "media" / clip).mkdir(parents=True)
        (root / "benchmarks" / "media" / clip / "clip.mkv").write_bytes(b"video")
    if lock_pid is not None:
        (root / "benchmarks" / "results" / "separation-mini.lock").mkdir(parents=True)
        (root / "benchmarks" / "results" / "separation-mini.lock" / "pid").write_text(lock_pid, encoding="utf-8")
    calls = tmp_path / "calls.log"
    calls.write_text("", encoding="utf-8")
    environment = {"PATH": make_path(tmp_path, pgrep=pgrep), "HOME": str(tmp_path / "home"), "CALLS": str(calls), **env}
    return subprocess.run(
        [BASH, "scripts/separation-mini.sh", *args], cwd=root, env=environment, capture_output=True, text=True, check=False
    )


def calls(tmp_path: Path) -> list[str]:
    return (tmp_path / "calls.log").read_text(encoding="utf-8").splitlines()


def run_dir(tmp_path: Path) -> str:
    [folder] = (tmp_path / "repo" / "benchmarks" / "results" / "separation-mini").iterdir()
    return f"benchmarks/results/separation-mini/{folder.name}"


def test_the_built_clip_runs_first_then_the_film_window_one_after_the_other_with_the_default_model(tmp_path):
    done = run_script(tmp_path, SEPARATION_EXTRA="rocm", APP_EXTRA="rocm")

    assert done.returncode == 0, done.stderr
    folder = run_dir(tmp_path)
    assert calls(tmp_path) == [
        ("start bench-separation --clips built-inakura-terraces --separation-model bandit-plus "
         "[SEPARATION_EXTRA=cpu SEAM_PART_SECONDS=0 SKIP_FETCH=1 APP_EXTRA=unset]"),
        "end bench-separation",
        ("start uv run python -m pewpew_syncro.benchmarks.stem_window --clips sisters-gion-1936 "
         f"--separation-model bandit-plus --out {folder}/stem-window --no-stem-cache"),
        "end uv",
    ]
    assert "CLIP BLOCK" in done.stdout and "STEM WINDOW TABLE" in done.stdout  # each run's output is printed
    assert "CLIP BLOCK" in (tmp_path / "repo" / folder / "built-clip.txt").read_text(encoding="utf-8")
    assert "STEM WINDOW TABLE" in (tmp_path / "repo" / folder / "stem-window.md").read_text(encoding="utf-8")


def test_the_timed_film_window_run_never_uses_the_stem_cache(tmp_path):
    done = run_script(tmp_path)

    assert done.returncode == 0, done.stderr
    [film] = [line for line in calls(tmp_path) if "stem_window" in line]
    assert film.endswith(" --no-stem-cache") and "--stem-cache " not in film


def test_the_model_and_the_batch_size_reach_both_runs(tmp_path):
    done = run_script(tmp_path, "--separation-model", "bandit-v2-multi", "--inference-batch-size", "1")

    assert done.returncode == 0, done.stderr
    first, _, second, _ = calls(tmp_path)
    assert first.startswith(
        "start bench-separation --clips built-inakura-terraces --separation-model bandit-v2-multi --inference-batch-size 1 ["
    )
    assert second.startswith(
        "start uv run python -m pewpew_syncro.benchmarks.stem_window --clips sisters-gion-1936 "
        "--separation-model bandit-v2-multi --inference-batch-size 1 --out benchmarks/results/separation-mini/"
    )


def test_the_equals_forms_are_accepted(tmp_path):
    done = run_script(tmp_path, "--separation-model=bandit-v2-multi", "--inference-batch-size=2")

    assert done.returncode == 0, done.stderr
    assert "--separation-model bandit-v2-multi --inference-batch-size 2 [" in calls(tmp_path)[0]


def test_without_a_batch_size_no_such_option_is_passed(tmp_path):
    done = run_script(tmp_path)

    assert done.returncode == 0, done.stderr
    assert not [line for line in calls(tmp_path) if "--inference-batch-size" in line]


def test_the_wall_time_per_run_and_the_total_are_printed_and_the_paths_are_relative(tmp_path):
    done = run_script(tmp_path)

    assert done.returncode == 0, done.stderr
    assert "1/2 built clip built-inakura-terraces: " in done.stderr and "2/2 film window sisters-gion-1936: " in done.stderr
    assert "  total: " in done.stderr and " s" in done.stderr
    assert str(tmp_path) not in done.stdout + done.stderr  # no absolute path in anything it prints


def test_a_failing_first_run_stops_the_script_with_its_exit_code_and_the_second_run_does_not_start(tmp_path):
    done = run_script(tmp_path, FAKE_BENCH_FAIL="3")

    assert done.returncode == 3
    assert [line.split(" [")[0] for line in calls(tmp_path)] == [
        "start bench-separation --clips built-inakura-terraces --separation-model bandit-plus"
    ]
    assert "1/2 built clip built-inakura-terraces failed with exit 3" in done.stderr


def test_a_failing_second_run_gives_a_non_zero_exit(tmp_path):
    done = run_script(tmp_path, FAKE_UV_FAIL="1")

    assert done.returncode == 1
    assert "2/2 film window sisters-gion-1936 failed with exit 1" in done.stderr


@pytest.mark.parametrize("bad", [("--separation-model", "whisper"), ("--episode", "x.mkv"), ("--separation-model",)])
def test_an_unknown_model_or_argument_is_refused_before_any_run(tmp_path, bad):
    done = run_script(tmp_path, *bad)

    assert done.returncode == 2
    assert calls(tmp_path) == []


def test_a_missing_separation_environment_names_the_command_that_builds_it(tmp_path):
    done = run_script(tmp_path, venv=False)

    assert done.returncode == 2 and calls(tmp_path) == []
    assert "UV_PROJECT_ENVIRONMENT=.venv-separation uv sync --extra separation-cpu" in done.stderr


def test_a_missing_clip_names_the_command_that_fetches_it(tmp_path):
    done = run_script(tmp_path, media=("built-inakura-terraces",))

    assert done.returncode == 2 and calls(tmp_path) == []
    assert "uv run pewpew-syncro-fetch-clips --only sisters-gion-1936" in done.stderr


def test_a_running_mini_set_blocks_a_second_one_and_a_stale_lock_does_not(tmp_path):
    other = subprocess.Popen(["sleep", "30"])  # a live pid to stand for the other script
    try:
        busy = run_script(tmp_path, lock_pid=str(other.pid))
    finally:
        other.kill()
        other.wait()

    assert busy.returncode == 2 and calls(tmp_path) == []
    assert f"another mini set is running (pid {other.pid})" in busy.stderr

    second = tmp_path / "second"
    second.mkdir()
    stale = run_script(second, lock_pid=str(other.pid))
    assert stale.returncode == 0, stale.stderr  # the pid is gone now: the lock is taken over


def test_the_lock_is_removed_after_a_run_and_after_a_failed_run(tmp_path):
    done = run_script(tmp_path)
    assert done.returncode == 0
    assert not (tmp_path / "repo" / "benchmarks" / "results" / "separation-mini.lock").exists()

    again = tmp_path / "again"
    again.mkdir()
    failed = run_script(again, FAKE_BENCH_FAIL="1")
    assert failed.returncode == 1
    assert not (again / "repo" / "benchmarks" / "results" / "separation-mini.lock").exists()


def test_a_running_separation_worker_blocks_the_start(tmp_path):
    done = run_script(tmp_path, pgrep=True, FAKE_PGREP_EXIT="0")

    assert done.returncode == 2 and calls(tmp_path) == []
    assert "a separation worker is running" in done.stderr
