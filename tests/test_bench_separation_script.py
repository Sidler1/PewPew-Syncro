"""scripts/bench-separation.sh with fake `uv` and `pewpew-syncro-bench` on a PATH without ffmpeg and ffprobe.

The fakes stand at the process boundary only: they log their arguments and write the files the real tools would; the
fake episode bench writes a real (low sample rate) WAV background stem. The PATH holds only the fakes and the basic
tools bash and the script need, so a call of a system ffmpeg or ffprobe would fail. The excerpts are cut by the real
helper (the fake `uv run python` runs the test's own interpreter); the expected values are those of the worker's
defaults (parts of 300 s, 5 s overlap: a seam every 295 s, 2.5 s into the overlap).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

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
presets=()
args=("$@")
for ((i = 0; i < ${#args[@]}; i++)); do
  case "${args[i]}" in
    --output) output="${args[i + 1]}" ;;
    --episode) episode="${args[i + 1]}" ;;
    --preset) presets+=("${args[i + 1]}") ;;
  esac
done
if [[ -n "$episode" ]]; then
  echo "EPISODE BLOCK mode: episode"
  echo "step table: separate_voice worker 1.0 s peak VRAM 1.0 GiB"
  [[ -z "$FAKE_EPISODE_BLOCK" ]] || printf '%s\\n' "$FAKE_EPISODE_BLOCK" # a report block the test gives, e.g. a crashed one
  stem="$(basename "$episode")"
  stem="${stem%.*}"
  [[ -z "$FAKE_EPISODE_JSON" ]] || printf '%s' "$FAKE_EPISODE_JSON" >"$output" # the result JSON, when the test gives one
  [[ "${#presets[@]}" -gt 0 ]] || presets=(fast best) # like the real bench: without --preset an episode runs both
  for preset in "${presets[@]}"; do
    mkdir -p "${output%.json}-$preset"
    [[ -n "$FAKE_NO_STEM" ]] || cat "$FAKE_STEM" >"${output%.json}-$preset/$stem.ja.background.wav"
  done
  exit "${FAKE_EPISODE_EXIT:-0}"
fi
echo "CLIP BLOCK mode: separation quality"
echo "Results: $output"
exit "${FAKE_CLIP_EXIT:-0}"
"""

FAKE_FETCH = """#!/usr/bin/env bash
echo "fetch $*" >>"$CALLS"
"""

RATE = 100  # samples per second of the fake stem: small files, the arithmetic does not depend on the rate
BASIC_TOOLS = ("bash", "env", "date", "mkdir", "basename", "cat")


def write_stem(path: Path, seconds: float) -> None:
    """A mono float WAV of `seconds` whose sample N has the value N, so an excerpt shows where it starts."""
    sf.write(path, np.arange(round(seconds * RATE), dtype=np.float32), RATE, subtype="FLOAT")


def sanitized_path(directory: Path) -> str:
    """A PATH of the fakes and links to the basic tools only; it has no ffmpeg, ffprobe or other media tool."""
    tools = directory / "tools"
    tools.mkdir()
    for name in BASIC_TOOLS:
        found = shutil.which(name)
        assert found, f"{name} is needed by the script"
        (tools / name).symlink_to(found)
    path = f"{directory / 'bin'}{os.pathsep}{tools}"
    assert shutil.which("ffmpeg", path=path) is None and shutil.which("ffprobe", path=path) is None
    return path


def run_script(
    tmp_path: Path, *args: str, duration: float = 700.0, garbage_stem: bool = False, local_only: tuple[str, ...] = (),
    taken_stamp: str | None = None, **env: str,
) -> subprocess.CompletedProcess[str]:
    """Run a copy of the script in a fake repository root; returns the finished process."""
    root = tmp_path / "repo"
    (root / "scripts").mkdir(parents=True)
    (root / "pyproject.toml").write_text("", encoding="utf-8")
    shutil.copy(SCRIPT, root / "scripts" / "bench-separation.sh")
    (root / "episode.mkv").write_bytes(b"video")
    for clip in local_only:  # clips whose metadata marks them local only (set up by hand, never fetched)
        (root / "benchmarks" / "clips" / clip).mkdir(parents=True)
        (root / "benchmarks" / "clips" / clip / "metadata.json").write_text('{"local_only": true}', encoding="utf-8")
    fakes = tmp_path / "bin"
    fakes.mkdir()
    for name, text in {"uv": FAKE_UV, "pewpew-syncro-bench": FAKE_BENCH, "pewpew-syncro-fetch-clips": FAKE_FETCH}.items():
        (fakes / name).write_text(text, encoding="utf-8")
        (fakes / name).chmod(0o755)
    if taken_stamp:  # the clock stands still and an earlier run already holds the folder of that second
        (fakes / "date").write_text(f"#!/usr/bin/env bash\necho {taken_stamp}\n", encoding="utf-8")
        (fakes / "date").chmod(0o755)
        earlier = root / "benchmarks" / "results" / "separation" / taken_stamp
        (earlier / "excerpts").mkdir(parents=True)
        (earlier / "excerpts" / "episode.background_seam1.wav").write_text("earlier run", encoding="utf-8")
    stem = tmp_path / "fake-stem.wav"
    if garbage_stem:
        stem.write_bytes(b"this is not a wav file")
    else:
        write_stem(stem, duration)
    calls = tmp_path / "calls.log"
    calls.write_text("", encoding="utf-8")
    environment = {
        "PATH": sanitized_path(tmp_path),
        "HOME": str(tmp_path / "home"),
        "CALLS": str(calls),
        "FAKE_PYTHON": sys.executable,
        "FAKE_STEM": str(stem),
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
    assert excerpt_files(tmp_path) == []
    assert "== 4/4 pewpew-syncro-bench --separation" in done.stderr and "5/5" not in done.stderr
    assert done.stdout.rstrip().endswith("Result JSON: " + re.search(r"Result JSON: (\S+)", done.stdout).group(1))


def test_local_only_clips_named_with_clips_are_not_fetched_but_reach_the_bench(tmp_path):
    done = run_script(
        tmp_path, "--clips", "humanity-balloons-1937", "overlord-dialogue", local_only=("overlord-dialogue",), SKIP_FETCH="0"
    )

    assert done.returncode == 0, done.stderr
    assert calls_of(tmp_path, "fetch") == ["fetch --only humanity-balloons-1937"]
    assert "--clips humanity-balloons-1937 overlord-dialogue" in calls_of(tmp_path, "bench")[0]


def test_nothing_is_fetched_when_only_local_only_clips_are_named(tmp_path):
    done = run_script(tmp_path, "--clips", "overlord-dialogue", local_only=("overlord-dialogue",), SKIP_FETCH="0")

    assert done.returncode == 0, done.stderr
    assert calls_of(tmp_path, "fetch") == []
    assert "nothing to fetch" in done.stderr
    assert "--clips overlord-dialogue" in calls_of(tmp_path, "bench")[0]


def test_a_separation_model_reaches_the_clip_bench_and_the_episode_run_and_is_named_in_the_block(tmp_path):
    done = run_script(tmp_path, "--separation-model", "bandit-v2-multi", "--episode", "episode.mkv", "--clips", "humanity-balloons-1937")

    assert done.returncode == 0, done.stderr
    clip_call, episode_call = calls_of(tmp_path, "bench")
    assert "--separation-model bandit-v2-multi" in clip_call and "--clips humanity-balloons-1937" in clip_call
    assert "--separation-model bandit-v2-multi" in episode_call and "--separate-voice" in episode_call
    assert "--separation-extra cpu --separation-model bandit-v2-multi" in done.stdout  # the "Episode run:" line names it


def test_the_equals_form_of_the_separation_model_also_reaches_the_episode_run(tmp_path):
    done = run_script(tmp_path, "--separation-model=bandit-v2-multi", "--episode", "episode.mkv")

    assert done.returncode == 0, done.stderr
    clip_call, episode_call = calls_of(tmp_path, "bench")
    assert "--separation-model=bandit-v2-multi" in clip_call
    assert "--separation-model bandit-v2-multi" in episode_call


def test_an_inference_batch_size_reaches_the_clip_bench_only_when_given(tmp_path):
    lowered = run_script(tmp_path, "--inference-batch-size", "2", "--clips", "humanity-balloons-1937")

    assert lowered.returncode == 0, lowered.stderr
    [clip_call] = calls_of(tmp_path, "bench")
    assert "--inference-batch-size 2" in clip_call and "--clips humanity-balloons-1937" in clip_call


def test_an_inference_batch_size_reaches_the_clip_bench_and_the_episode_run_and_is_named_in_the_block(tmp_path):
    done = run_script(tmp_path, "--inference-batch-size", "1", "--episode", "episode.mkv", "--clips", "humanity-balloons-1937")

    assert done.returncode == 0, done.stderr
    clip_call, episode_call = calls_of(tmp_path, "bench")
    assert "--inference-batch-size 1" in clip_call and "--clips humanity-balloons-1937" in clip_call
    assert "--inference-batch-size 1" in episode_call and "--separate-voice" in episode_call
    assert "--separation-extra cpu --inference-batch-size 1" in done.stdout  # the "Episode run:" line names it


def test_the_equals_form_of_the_inference_batch_size_also_reaches_the_episode_run(tmp_path):
    done = run_script(tmp_path, "--inference-batch-size=2", "--episode", "episode.mkv")

    assert done.returncode == 0, done.stderr
    clip_call, episode_call = calls_of(tmp_path, "bench")
    assert "--inference-batch-size=2" in clip_call
    assert "--inference-batch-size 2" in episode_call


def test_with_episode_only_the_model_and_the_batch_size_reach_the_episode_run(tmp_path):
    done = run_script(
        tmp_path, "--episode-only", "--episode", "episode.mkv", "--separation-model", "bandit-v2-multi",
        "--inference-batch-size", "1",
    )

    assert done.returncode == 0, done.stderr
    (episode_call,) = calls_of(tmp_path, "bench")  # no clip bench
    assert "--episode episode.mkv --separate-voice --preset best" in episode_call
    assert "--separation-model bandit-v2-multi --inference-batch-size 1 --output" in episode_call
    assert "--separation-extra cpu --separation-model bandit-v2-multi --inference-batch-size 1" in done.stdout


def test_with_episode_only_the_equals_forms_and_any_order_reach_the_episode_run(tmp_path):
    done = run_script(
        tmp_path, "--inference-batch-size=1", "--episode-only", "--separation-model=bandit-v2-multi", "--episode", "episode.mkv"
    )

    assert done.returncode == 0, done.stderr
    (episode_call,) = calls_of(tmp_path, "bench")
    assert "--separation-model bandit-v2-multi --inference-batch-size 1 --output" in episode_call


def test_with_episode_only_and_without_the_options_the_episode_command_is_as_before(tmp_path):
    done = run_script(tmp_path, "--episode-only", "--episode", "episode.mkv")

    assert done.returncode == 0, done.stderr
    (episode_call,) = calls_of(tmp_path, "bench")
    assert "--separation-model" not in episode_call and "--inference-batch-size" not in episode_call
    assert "--separation-extra cpu --output" in episode_call


@pytest.mark.parametrize("flag", ["--separation-model", "--inference-batch-size"])
def test_an_option_without_a_value_is_refused_before_any_work(tmp_path, flag):
    done = run_script(tmp_path, "--episode-only", "--episode", "episode.mkv", flag)

    assert done.returncode == 2 and f"{flag} needs" in done.stderr
    assert (tmp_path / "calls.log").read_text(encoding="utf-8") == ""


def test_episode_only_still_refuses_other_clip_bench_arguments_next_to_the_two_options(tmp_path):
    done = run_script(
        tmp_path, "--episode-only", "--episode", "episode.mkv", "--inference-batch-size", "1", "--clips", "humanity-balloons-1937"
    )

    assert done.returncode == 2 and "--episode-only runs no clip bench" in done.stderr
    assert "(got: --clips humanity-balloons-1937)" in done.stderr
    assert (tmp_path / "calls.log").read_text(encoding="utf-8") == ""


def test_without_an_inference_batch_size_no_such_option_is_added_anywhere(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv")

    assert done.returncode == 0, done.stderr
    assert not [call for call in calls_of(tmp_path, "bench") if "--inference-batch-size" in call]


def test_without_a_separation_model_no_model_option_is_added_anywhere(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", "--clips", "humanity-balloons-1937")

    assert done.returncode == 0, done.stderr
    assert not [call for call in calls_of(tmp_path, "bench") if "--separation-model" in call]
    assert "--separation-model" not in done.stdout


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


def test_a_run_in_the_same_second_as_an_earlier_one_gets_its_own_folder_and_keeps_the_earlier_excerpts(tmp_path):
    stamp = "20261231T120000Z"
    done = run_script(tmp_path, "--episode-only", "--episode", "episode.mkv", taken_stamp=stamp)

    assert done.returncode == 0, done.stderr
    base = tmp_path / "repo" / "benchmarks" / "results" / "separation"
    assert sorted(path.name for path in base.iterdir()) == [stamp, f"{stamp}-2"]
    assert (base / stamp / "excerpts" / "episode.background_seam1.wav").read_text(encoding="utf-8") == "earlier run"
    assert f"Result JSON: benchmarks/results/separation/{stamp}-2/episode.json" in done.stdout
    assert (base / f"{stamp}-2" / "excerpts" / "episode.background_seam1.wav").stat().st_size > 0


def excerpt_files(tmp_path: Path) -> list[Path]:
    folder = tmp_path / "repo" / "benchmarks" / "results" / "separation"
    return sorted(folder.glob("*/excerpts/episode.background_seam*.wav"))


def test_the_episode_run_is_for_the_preset_best_only_and_its_stem_gives_the_excerpts(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", duration=700.0)

    assert done.returncode == 0, done.stderr
    (episode_call,) = [call for call in calls_of(tmp_path, "bench") if "--episode" in call]
    words = episode_call.split()
    assert [words[i + 1] for i, word in enumerate(words) if word == "--preset"] == ["best"]  # one preset, no other
    assert "fast" not in words
    run_dir = next((tmp_path / "repo" / "benchmarks" / "results" / "separation").iterdir())
    assert (run_dir / "episode-best" / "episode.ja.background.wav").is_file()
    assert not (run_dir / "episode-fast").exists()  # the fake bench ran no fast preset, so none was separated
    assert len(excerpt_files(tmp_path)) == 2  # cut from the stem of the best run
    assert "episode-fast" not in done.stdout and "episode-fast" not in done.stderr
    assert "Result JSON: benchmarks/results/separation/" in done.stdout
    assert re.search(r"Episode run: pewpew-syncro-bench --episode episode\.mkv --separate-voice --preset best ", done.stdout)


def test_the_test_path_has_no_system_ffmpeg_or_ffprobe(tmp_path):
    path = sanitized_path(tmp_path)

    assert shutil.which("ffmpeg", path=path) is None and shutil.which("ffprobe", path=path) is None


def test_the_two_seam_excerpts_are_cut_at_the_seams_of_the_default_parts_and_listed_relative(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", duration=700.0)

    assert done.returncode == 0, done.stderr
    first, second = excerpt_files(tmp_path)
    assert (first.name, second.name) == ("episode.background_seam1.wav", "episode.background_seam2.wav")
    # Seams at 297.5 s and 592.5 s (a part every 295 s, crossfaded in the last 5 s): the 20 s start 10 s before them.
    for path, start in ((first, 287.5), (second, 582.5)):
        data, rate = sf.read(path, dtype="float32")
        assert sf.info(path).subtype == "FLOAT" and rate == RATE
        assert len(data) == 20 * RATE  # 20 s
        assert data[0] == start * RATE and data[-1] == start * RATE + 20 * RATE - 1  # the stem's samples, in order
    listing = re.findall(r"^  (benchmarks/results/separation/\S+/excerpts/episode\.background_seam\d\.wav) \((.*)\)$", done.stdout, re.MULTILINE)
    assert [text for _, text in listing] == ["seam 1 at 297.500 s, excerpt from 287.500 s", "seam 2 at 592.500 s, excerpt from 582.500 s"]
    for path, _ in listing:
        assert (tmp_path / "repo" / path).is_file()
    assert str(tmp_path) not in done.stdout  # no absolute path in what the founder pastes
    assert not [line for line in (tmp_path / "calls.log").read_text(encoding="utf-8").splitlines() if "ff" in line.split()[0]]


def test_the_second_excerpt_is_cut_at_the_worst_background_seam_of_the_episode_json_and_the_note_names_it(tmp_path):
    seams = [{"seam_s": 0.0, "disagreement_db": db, "max_abs_diff": 0.1} for db in (-30.0, -40.0, -20.0, -35.0)]
    report = json.dumps({"total": {"separation": {"seams": {"voice": [], "background": seams}}}})

    done = run_script(tmp_path, "--episode", "episode.mkv", duration=1200.0, FAKE_EPISODE_JSON=report)

    assert done.returncode == 0, done.stderr
    assert [path.name for path in excerpt_files(tmp_path)] == ["episode.background_seam1.wav", "episode.background_seam3.wav"]
    assert "(seam 3 at 887.500 s, excerpt from 877.500 s)" in done.stdout
    assert "Note: The second seam excerpt is at seam 3, the seam with the largest background disagreement of the parts (-20.0 dB" in done.stdout


def test_an_episode_json_without_seam_figures_keeps_the_second_seam_and_adds_no_note(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", duration=1200.0, FAKE_EPISODE_JSON='{"total": {}}')

    assert done.returncode == 0, done.stderr
    assert [path.name for path in excerpt_files(tmp_path)] == ["episode.background_seam1.wav", "episode.background_seam2.wav"]
    assert "largest background disagreement" not in done.stdout


def test_an_episode_with_one_seam_gets_one_excerpt_and_a_note(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", duration=400.0)

    assert done.returncode == 0, done.stderr
    assert [path.name for path in excerpt_files(tmp_path)] == ["episode.background_seam1.wav"]
    assert "only 1 part seam" in done.stdout and "background_seam1.wav" in done.stdout
    assert "background_seam2.wav" not in done.stdout


def test_an_episode_that_fits_in_one_part_has_no_seam_excerpt_and_says_so(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", duration=120.0)

    assert done.returncode == 0, done.stderr
    assert excerpt_files(tmp_path) == []
    assert "has no part seam" in done.stdout


def test_the_excerpt_start_is_kept_inside_the_episode(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", duration=300.5)

    assert done.returncode == 0, done.stderr
    (path,) = excerpt_files(tmp_path)
    data, _ = sf.read(path, dtype="float32")
    assert len(data) == 20 * RATE and data[0] == 280.5 * RATE  # 297.5 - 10 would end after the 300.5 s of the episode


def test_an_unreadable_stem_cuts_nothing_and_fails_with_a_note(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", garbage_stem=True)

    assert done.returncode == 1
    assert excerpt_files(tmp_path) == []
    assert "CLIP BLOCK" in done.stdout and "EPISODE BLOCK" in done.stdout
    assert "The seam excerpts could not be cut" in done.stdout
    assert "Error: the seam excerpts of the episode could not be cut" in done.stderr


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
    assert excerpt_files(tmp_path) == []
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


def test_episode_only_runs_the_setup_and_the_episode_step_and_cuts_the_excerpts_without_a_clip_bench(tmp_path):
    done = run_script(tmp_path, "--episode-only", "--episode", "episode.mkv", duration=700.0, SKIP_FETCH="")

    assert done.returncode == 0, done.stderr
    (episode_call,) = calls_of(tmp_path, "bench")  # the only bench call; no clip bench
    assert "--episode episode.mkv" in episode_call and "--separate-voice" in episode_call
    assert "--preset best" in episode_call and "--separation-extra cpu" in episode_call
    assert "--separation " not in episode_call and "--seam-part-seconds" not in episode_call
    assert [line for line in calls_of(tmp_path, "uv") if "sync" in line]  # the environments were set up
    assert calls_of(tmp_path, "fetch") == []  # SKIP_FETCH is unset: still no fetch
    assert len(excerpt_files(tmp_path)) == 2
    assert "== 3/3 pewpew-syncro-bench --episode episode.mkv" in done.stderr and "/5" not in done.stderr


def test_the_episode_only_block_has_the_episode_part_and_a_header_saying_the_clip_bench_was_skipped(tmp_path):
    done = run_script(tmp_path, "--episode-only", "--episode", "episode.mkv")

    assert done.returncode == 0, done.stderr
    assert "Clip bench skipped (--episode-only)" in done.stdout
    assert "EPISODE BLOCK" in done.stdout and "CLIP BLOCK" not in done.stdout
    assert done.stdout.index("Clip bench skipped") < done.stdout.index("EPISODE BLOCK")
    assert "Listening excerpts" not in done.stdout and "result.json" not in done.stdout
    assert "Seam excerpts of the episode" in done.stdout and "episode.json" in done.stdout
    saved = next(Path(tmp_path / "repo" / "benchmarks" / "results" / "separation").glob("*/report-block.txt"))
    assert saved.read_text(encoding="utf-8").startswith("Clip bench skipped")
    assert str(tmp_path) not in done.stdout


def test_episode_only_without_episode_fails_clearly_before_any_work(tmp_path):
    done = run_script(tmp_path, "--episode-only")

    assert done.returncode == 2
    assert "Error: --episode-only needs the episode file: --episode-only --episode FILE" in done.stderr
    assert (tmp_path / "calls.log").read_text(encoding="utf-8") == ""


def test_episode_only_with_a_missing_episode_file_is_refused_before_any_work(tmp_path):
    done = run_script(tmp_path, "--episode-only", "--episode", "no-such-episode.mkv")

    assert done.returncode == 2 and "Error: --episode: file not found: no-such-episode.mkv" in done.stderr
    assert (tmp_path / "calls.log").read_text(encoding="utf-8") == ""


def test_episode_only_refuses_clip_bench_arguments(tmp_path):
    done = run_script(tmp_path, "--episode-only", "--episode", "episode.mkv", "--clips", "humanity-balloons-1937")

    assert done.returncode == 2 and "--episode-only runs no clip bench" in done.stderr
    assert (tmp_path / "calls.log").read_text(encoding="utf-8") == ""


def test_a_failing_episode_only_run_keeps_its_exit_status_and_does_not_claim_clip_results(tmp_path):
    done = run_script(tmp_path, "--episode-only", "--episode", "episode.mkv", FAKE_EPISODE_EXIT="1")

    assert done.returncode == 1
    assert "Error: the episode run exited with 1" in done.stderr and "clip results" not in done.stderr


def test_the_script_is_valid_bash_and_passes_shellcheck_when_it_is_installed():
    assert subprocess.run([BASH, "-n", str(SCRIPT)], check=False).returncode == 0
    shellcheck = shutil.which("shellcheck")
    if shellcheck is None:
        pytest.skip("shellcheck is not installed")
    done = subprocess.run([shellcheck, str(SCRIPT)], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stdout


CRASHED_EPISODE_BLOCK = """===== PEWPEW BENCH REPORT =====
status: CRASHED

CRASH in preset best, clip episode, step separate_voice; results above are partial.
Traceback (most recent call last):
KeyError: 'a'

The above exception was the direct cause of the following exception:

Traceback (most recent call last):
ModuleNotFoundError: No module named 'torch'

result JSON (one line per preset):
{"crash":{"step":"separate_voice"}}
===== END REPORT ====="""
CRASH_CAUSE = "CRASH in preset best, clip episode, step separate_voice: ModuleNotFoundError: No module named 'torch'"


def test_a_crashed_episode_run_puts_its_cause_in_the_error_message_and_keeps_the_exit_status(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", FAKE_EPISODE_EXIT="1", FAKE_EPISODE_BLOCK=CRASHED_EPISODE_BLOCK)

    assert done.returncode == 1
    assert (
        f"Error: the episode run exited with 1 (a step failed or the run crashed): {CRASH_CAUSE}; the clip results are complete"
        in done.stderr.splitlines()
    )
    assert "The episode run exited with 1: a step failed or the run crashed; see the block above." in done.stdout


def test_a_crashed_episode_only_run_names_its_cause_without_the_clip_note(tmp_path):
    done = run_script(
        tmp_path, "--episode-only", "--episode", "episode.mkv", FAKE_EPISODE_EXIT="3", FAKE_EPISODE_BLOCK=CRASHED_EPISODE_BLOCK
    )

    assert done.returncode == 3
    assert f"Error: the episode run exited with 3 (a step failed or the run crashed): {CRASH_CAUSE}" in done.stderr.splitlines()


def test_a_failing_episode_run_without_a_crashed_report_keeps_the_present_message(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", FAKE_EPISODE_EXIT="1")

    assert done.returncode == 1
    assert (
        "Error: the episode run exited with 1 (a step failed or the run crashed); the clip results are complete"
        in done.stderr.splitlines()
    )


def test_a_report_that_is_not_crashed_adds_no_cause_to_a_failing_episode_run(tmp_path):
    block = CRASHED_EPISODE_BLOCK.replace("status: CRASHED", "status: completed with failed clips")
    done = run_script(tmp_path, "--episode", "episode.mkv", FAKE_EPISODE_EXIT="1", FAKE_EPISODE_BLOCK=block)

    assert done.returncode == 1
    assert (
        "Error: the episode run exited with 1 (a step failed or the run crashed); the clip results are complete"
        in done.stderr.splitlines()
    )
