"""scripts/founder-measure.sh with fake `uv`, `pewpew-syncro-bench`, fetch commands, `ollama` and a fake
scripts/bench-separation.sh on a PATH that has only the fakes and the basic tools: no GPU, no network, no ffmpeg or ffprobe,
no git. The fakes stand at the process boundary: they log their arguments and write what the real tools would print and
write. The expected file names and statuses come from docs/benchmarks/open-measurements.md and docs/benchmarks/bench.md,
not from the script.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
SCRIPT = ROOT / "scripts" / "founder-measure.sh"
DOC = ROOT / "docs" / "benchmarks" / "open-measurements.md"
BASH = shutil.which("bash")

pytestmark = pytest.mark.skipif(BASH is None, reason="bash is not available")

DATE = "20261231"
DBZ_BYTES = b"fake dbz video"
DBZ_SHA = hashlib.sha256(DBZ_BYTES).hexdigest()

FAKE_UV = """#!/usr/bin/env bash
echo "uv $* [UV_PROJECT_ENVIRONMENT=${UV_PROJECT_ENVIRONMENT-}]" >>"$CALLS"
case "$1" in
  sync) exit 0 ;;
  run)
    shift
    while [[ "$1" == --extra ]]; do shift 2; done
    exec "$@"
    ;;
esac
"""

FAKE_BENCH = """#!/usr/bin/env bash
echo "bench $*" >>"$CALLS"
output=""
args=("$@")
for ((i = 0; i < ${#args[@]}; i++)); do
  [[ "${args[i]}" == --output ]] && output="${args[i + 1]}"
done
if [[ -n "$output" ]]; then
  mkdir -p "${output%/*}"
  echo "{\\"result\\": true, \\"cache\\": \\"$HOME/.cache/pewpew/x\\"}" >"$output"
fi
if [[ -n "$FAKE_FAIL" && " $* " == *"$FAKE_FAIL"* && ( -n "${FAKE_FAIL_OUT+set}" || -n "${FAKE_FAIL_ERR+set}" ) ]]; then
  [[ -z "${FAKE_FAIL_OUT+set}" ]] || printf '%s\\n' "$FAKE_FAIL_OUT" # the test's own stdout and stderr of the crashed run
  [[ -z "${FAKE_FAIL_ERR+set}" ]] || printf '%s\\n' "$FAKE_FAIL_ERR" >&2
  exit "${FAKE_FAIL_CODE:-1}"
fi
if [[ -n "$FAKE_FAIL" && " $* " == *"$FAKE_FAIL"* ]]; then
  echo "===== PEWPEW BENCH REPORT ====="
  echo "status: CRASHED"
  echo "===== END REPORT ====="
  echo "Traceback (most recent call last):" >&2
  echo '  File "bench.py", line 1, in run' >&2
  echo "${FAKE_FAIL_LINE:-RuntimeError: GPU went away}" >&2
  exit "${FAKE_FAIL_CODE:-1}"
fi
if [[ -n "$FAKE_NO_BLOCK" && " $* " == *"$FAKE_NO_BLOCK"* ]]; then
  echo "nothing to report"
  exit 0
fi
echo "progress line before the block"
echo "===== PEWPEW BENCH REPORT ====="
echo "status: ok"
echo "args: $*"
echo "cache: $HOME/.cache/pewpew/model.bin"
echo "repo: $PWD/benchmarks/media/clip.mkv"
echo "other: /home/someoneelse/work/file"
if [[ " $* " == *" overlord-dialogue "* && -z "$FAKE_NO_HUMAN" ]]; then
  echo
  echo "human reference clips (CER against the human Japanese subtitles, chrF against the human German subtitles); own totals, not part of the TOTAL above or of the baseline comparison"
  echo "note: chrF against the human German translation is not comparable with the machine-reference baseline (freer translation, different segmentation)"
  echo "| clip | scene | CER | chrF | time s |"
  echo "| overlord-dialogue | dialogue | 0.100 | 50.0 | 10.0 |"
  echo "| HUMAN TOTAL |  | 0.100 | 50.0 | 10.0 |"
fi
echo "===== END REPORT ====="
"""

FAKE_CUE_EVENTS = """#!/usr/bin/env bash
echo "cue $* [CUDA_VISIBLE_DEVICES=${CUDA_VISIBLE_DEVICES-unset} HIP_VISIBLE_DEVICES=${HIP_VISIBLE_DEVICES-unset}]" >>"$CALLS"
if [[ -n "$LINK_DRIVER" ]]; then exec "$LINK_PYTHON" "$LINK_DRIVER" cue "$@"; fi  # the real cue_events, see LINK_DRIVER
echo "Note: a clip was skipped" >&2
if [[ -n "$FAKE_CUE_FAIL" ]]; then
  echo "No clip was analysed: no report written." >&2
  exit 1
fi
echo "# Cue events"
echo
echo "## dbz-goku-vs-vegeta"
echo
echo "| cue | text | kind |"
echo "| --- | --- | --- |"
echo "| 3 | a line from $HOME/.cache/x | speech |"
"""

# `python` of the fakes: the dub_timing module is stubbed at the process boundary (it logs its arguments and the GPU variables
# and writes a report and a JSON like the real one); every other `python -m ...` call runs the real interpreter.
FAKE_PYTHON = """#!/usr/bin/env bash
if [[ " $* " == *" pewpew_syncro.benchmarks.overlord_prepare "* ]]; then
  echo "prepare $*" >>"$CALLS"
  if [[ -n "$FAKE_PREPARE_FAIL" ]]; then
    echo "overlord-fight: the range ends at 00:25:00, after the end of the episode (1440.0 s)" >&2
    exit 2
  fi
  echo "overlord-dialogue: applied offset +0.00 s, best +0.02 s, overlap at applied 80%, at best 82%: ok (within 0.3 s); offset +0.00 s written to overlord-ranges.json"
  echo "overlord-fight: applied offset +0.00 s, best +0.00 s, overlap at applied 40%, at best 41%: WEAK estimate (low or flat overlap, the VAD is less reliable here), not applied; check by ear; offset +0.00 s written to overlord-ranges.json"
  echo "overlord-quiet: applied offset +0.00 s, best -1.20 s, overlap at applied 10%, at best 75%: WARNING shift beyond 0.3 s, not applied; rerun with --offset overlord-quiet -1.20; offset left unset"
  echo "overlord-music: applied offset +0.00 s, best +0.00 s, overlap at applied 50%, at best 50%: WEAK estimate (low or flat overlap, the VAD is less reliable here), not applied; check by ear; offset +0.00 s written to overlord-ranges.json"
  echo "cut into $PWD/benchmarks/clips"
  for name in overlord-dialogue overlord-fight overlord-quiet overlord-music; do # the cut: a video and the Japanese subtitles per clip
    mkdir -p "benchmarks/clips/$name"
    echo "video" >"benchmarks/clips/$name/clip.mkv"
    echo "1" >"benchmarks/clips/$name/ja.srt"
  done
  exit 0
fi
if [[ " $* " == *" pewpew_syncro.benchmarks.clip_stem "* ]]; then
  echo "clipstem $* [CUDA_VISIBLE_DEVICES=${CUDA_VISIBLE_DEVICES-unset}]" >>"$CALLS"
  if [[ -n "$FAKE_STEM_FAIL" ]]; then
    echo "Error: the voice separation failed: out of memory" >&2
    exit 1
  fi
  if [[ -n "$LINK_DRIVER" ]]; then exec "$LINK_PYTHON" "$LINK_DRIVER" stem "$@"; fi  # the real clip_stem, see LINK_DRIVER
  args=("$@")
  clip=""
  model=""
  stem_out=""
  for ((i = 0; i < ${#args[@]}; i++)); do
    [[ "${args[i]}" == --clip ]] && clip="${args[i + 1]}"
    [[ "${args[i]}" == --separation-model ]] && model="${args[i + 1]}"
    [[ "${args[i]}" == --out ]] && stem_out="${args[i + 1]}"
  done
  mkdir -p "$stem_out"
  printf 'voice stem audio' >"$stem_out/$clip.voice.wav"
  if [[ -z "$FAKE_STEM_NO_SIDECAR" ]]; then
    video_sha="$(sha256sum "benchmarks/clips/$clip/Vegeta-Vs-Goku.mp4" | cut -d' ' -f1)"
    stem_sha="$(sha256sum "$stem_out/$clip.voice.wav" | cut -d' ' -f1)"
    printf '{\\n "clip": "%s",\\n "separation_model": "%s",\\n "stem_sha256": "%s",\\n "video_sha256": "%s"\\n}\\n' \\
      "$clip" "$model" "$stem_sha" "$video_sha" >"$stem_out/$clip.voice.json"
  fi
  echo "Voice stem of $clip ($model): $PWD/$stem_out/$clip.voice.wav"
  exit 0
fi
if [[ " $* " != *" pewpew_syncro.benchmarks.dub_timing "* ]]; then
  exec "$REAL_PYTHON" "$@"
fi
echo "dubtiming $* [CUDA_VISIBLE_DEVICES=${CUDA_VISIBLE_DEVICES-unset} HIP_VISIBLE_DEVICES=${HIP_VISIBLE_DEVICES-unset}]" >>"$CALLS"
args=("$@")
srt="${args[2]}"
output=""
json=""
for ((i = 0; i < ${#args[@]}; i++)); do
  [[ "${args[i]}" == --output ]] && output="${args[i + 1]}"
  [[ "${args[i]}" == --json ]] && json="${args[i + 1]}"
done
[[ -f "$srt" ]] || { echo "cannot read $srt" >&2; exit 2; }
report() {
  echo "# Dub timing"
  echo
  echo "| file | cues | share above 1.0 |"
  echo "| --- | --- | --- |"
  echo "| ${srt##*/} | 2 | 0.50 |"
  echo
  echo "Read from $HOME/.cache/pewpew/episode and $PWD/$srt"
}
report | tee "$output"
echo '{"files": []}' >"$json"
"""

FAKE_FETCH = """#!/usr/bin/env bash
echo "fetch $(basename "$0") $*" >>"$CALLS"
if [[ -n "$FAKE_FETCH_FAIL" && "$*" == *"$FAKE_FETCH_FAIL"* ]]; then
  echo "Error: the download of the weights failed" >&2
  exit 1
fi
"""

FAKE_OLLAMA = """#!/usr/bin/env bash
echo "ollama $*" >>"$CALLS"
if [[ -n "$FAKE_PULL_FAIL" && "$*" == *"$FAKE_PULL_FAIL"* ]]; then
  echo "Error: pull model manifest: file does not exist" >&2
  exit 1
fi
"""

FAKE_SEPARATION = """#!/usr/bin/env bash
echo "separation $*" >>"$CALLS"
mode=clips
[[ " $* " == *" --episode-only "* ]] && mode=episode
if [[ " $* " == *" --separation-model bandit-v2-multi "* ]]; then
  [[ "$mode" == episode ]] && mode=episode-bandit-v2 || mode=bandit-v2
fi
run_dir="benchmarks/results/separation/20261231T000000Z-$mode"
mkdir -p "$run_dir/excerpts"
{
  echo "===== PEWPEW BENCH REPORT ====="
  echo "status: ok"
  echo "separation block, home $HOME/.cache/w"
  echo "separation args: $*"
  echo "===== END REPORT ====="
} >"$run_dir/report-block.txt"
model_setting=""
[[ " $* " == *" --separation-model bandit-v2-multi "* ]] && model_setting=', "separation_model": "bandit-v2-multi"'
if [[ " $* " != *" --episode-only "* ]]; then
  echo '{"mode": "separation", "settings": {"language": "ja"'"$model_setting"'}, "clips": {"clip-a": {' \\
    '"voice_leakage": 0.1, "leakage_floor": 0.02, "voice_rms_in_cues_db": -3.5,' \\
    '"excerpts": {"mix": "excerpts/clip-a.mix.wav", "background": "excerpts/clip-a.background.wav"}}}}' >"$run_dir/result.json"
fi
if [[ " $* " == *" --episode "* ]]; then
  # the episode JSON names the video and its audio length; the tests set the seam excerpts and a different length per model
  audio="${FAKE_EPISODE_AUDIO:-1422.1}"
  seams="${FAKE_SEAMS_PLUS:-1}"
  if [[ "$mode" == episode-bandit-v2 ]]; then
    audio="${FAKE_EPISODE_AUDIO_V2:-$audio}"
    seams="${FAKE_SEAMS_V2:-1}"
  fi
  echo '{"mode": "episode", "episode": "episode.mkv", "settings": {"language": "ja"'"$model_setting"'}, "clips": {"episode": {' \\
    '"audio_seconds": '"$audio"', "separation_quality": {"voice_leakage": 0.2, "leakage_floor": 0.04, "voice_rms_in_cues_db": -4.0}}}}' >"$run_dir/episode.json"
  for seam in $seams; do : >"$run_dir/excerpts/episode.background_seam$seam.wav"; done
  mkdir -p "$run_dir/episode-best"
  [[ -n "$FAKE_NO_DE_SRT" ]] || printf '1\\n00:00:01,000 --> 00:00:02,000\\nHallo\\n' >"$run_dir/episode-best/episode.de.srt"
fi
echo "The block is also saved as $run_dir/report-block.txt"
cat "$run_dir/report-block.txt"
[[ " $* " == *" --episode-only "* ]] || echo "Result JSON: $run_dir/result.json"
if [[ " $* " == *" --episode "* ]]; then
  echo "  Result JSON: $run_dir/episode.json"
fi
if [[ -n "$FAKE_SEPARATION_EXIT" && ( -z "$FAKE_SEPARATION_FAIL_ON" || "$FAKE_SEPARATION_FAIL_ON" == "$mode" ) ]]; then
  [[ -z "$FAKE_SEPARATION_CRASHED" ]] || printf '%s\\n' "$FAKE_SEPARATION_CRASHED" # the crashed report the real script appends to its block
  echo "Error: the $mode run exited with 1 (a step failed or the run crashed)${FAKE_SEPARATION_CAUSE:+: $FAKE_SEPARATION_CAUSE}" >&2
  exit "$FAKE_SEPARATION_EXIT"
fi
"""

BASIC_TOOLS = (
    "bash", "env", "date", "mkdir", "basename", "cat", "sed", "grep", "tee", "tail", "head", "cut", "diff", "sha256sum",
    "cp", "rm", "wc", "sort", "tr", "mv",
)


def sanitized_path(directory: Path) -> str:
    """The fakes first, then links to the basic tools only: no ffmpeg, ffprobe, git or other media tool."""
    tools = directory / "tools"
    tools.mkdir()
    for name in BASIC_TOOLS:
        found = shutil.which(name)
        assert found, f"{name} is needed by the script"
        (tools / name).symlink_to(found)
    (tools / "python").symlink_to(sys.executable)  # for `uv run python -m ...`; the helpers it runs are standard library only
    path = f"{directory / 'bin'}{os.pathsep}{tools}"
    for missing in ("ffmpeg", "ffprobe", "git"):
        assert shutil.which(missing, path=path) is None
    return path


OVERLORD_CLIPS = ("overlord-dialogue", "overlord-fight", "overlord-quiet", "overlord-music")
OVERLORD_RANGES = "benchmarks/clips/overlord-ranges.json"
OVERLORD_ARGS = ("--overlord-episode", "overlord-episode.mkv", "--overlord-ja", "ja.srt", "--overlord-de", "de.srt")


def overlord_ranges(release: str | None = "Fake.Release.1080p", **unset: str) -> dict:
    """The ranges file with every range set; `unset` maps a clip to the field to null (e.g. overlord-fight="end")."""
    clips = {name: {"start": "10:00", "end": "10:40", "offset": None} for name in OVERLORD_CLIPS}
    for name, field in unset.items():
        clips[name.replace("_", "-")][field] = None
    return {"episode": "Fake episode", "release": release, "clips": clips}


def write_overlord_inputs(root: Path, ranges: dict | None = None) -> None:
    for name in ("overlord-episode.mkv", "ja.srt", "de.srt"):
        (root / name).write_bytes(b"fake")
    path = root / OVERLORD_RANGES
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(overlord_ranges() if ranges is None else ranges, indent=2) + "\n", encoding="utf-8")


def make_repo(tmp_path: Path, *, dbz: bool = True, dbz_bytes: bytes = DBZ_BYTES) -> Path:
    root = tmp_path / "repo"
    (root / "scripts").mkdir(parents=True)
    (root / "docs" / "benchmarks").mkdir(parents=True)
    (root / "pyproject.toml").write_text("", encoding="utf-8")
    shutil.copy(SCRIPT, root / "scripts" / "founder-measure.sh")
    (root / "scripts" / "bench-separation.sh").write_text(FAKE_SEPARATION, encoding="utf-8")
    (root / "scripts" / "bench-separation.sh").chmod(0o755)
    clip = root / "benchmarks" / "clips" / "dbz-goku-vs-vegeta"
    clip.mkdir(parents=True)
    (clip / "metadata.json").write_text(f'{{"source": {{"sha256": "{DBZ_SHA}"}}}}', encoding="utf-8")
    if dbz:
        (clip / "Vegeta-Vs-Goku.mp4").write_bytes(dbz_bytes)
    (root / "episode.mkv").write_bytes(b"video")
    write_overlord_inputs(root)
    return root


def run_script(
    tmp_path: Path, *args: str, dbz: bool = True, dbz_bytes: bytes = DBZ_BYTES, before: Callable[[Path], None] | None = None,
    **env: str,
):
    """Run a copy of the script in a fake repository root; returns the finished process. `before` gets the root first."""
    root = make_repo(tmp_path, dbz=dbz, dbz_bytes=dbz_bytes)
    if before is not None:
        before(root)
    fakes = tmp_path / "bin"
    fakes.mkdir()
    for name, text in {
        "uv": FAKE_UV,
        "pewpew-syncro-bench": FAKE_BENCH,
        "pewpew-syncro-cue-events": FAKE_CUE_EVENTS,
        "pewpew-syncro-fetch-clips": FAKE_FETCH,
        "pewpew-syncro-fetch-models": FAKE_FETCH,
        "ollama": FAKE_OLLAMA,
        "python": FAKE_PYTHON,
    }.items():
        (fakes / name).write_text(text, encoding="utf-8")
        (fakes / name).chmod(0o755)
    calls = tmp_path / "calls.log"
    calls.write_text("", encoding="utf-8")
    home = tmp_path / "home" / "alice"
    home.mkdir(parents=True)
    environment = {
        "PATH": sanitized_path(tmp_path),
        "HOME": str(home),
        "CALLS": str(calls),
        "SEPARATION_EXTRA": "rocm",
        "FOUNDER_MEASURE_DATE": DATE,
        "PYTHONPATH": str(ROOT / "src"),
        "REAL_PYTHON": str(tmp_path / "tools" / "python"),  # the same interpreter link as without the fake
        **env,
    }
    return subprocess.run(
        [BASH, "scripts/founder-measure.sh", *args], cwd=root, env=environment, capture_output=True, text=True,
        check=False,
    )


def calls_of(tmp_path: Path, prefix: str) -> list[str]:
    lines = (tmp_path / "calls.log").read_text(encoding="utf-8").splitlines()
    return [line.rstrip() for line in lines if line.startswith(prefix + " ")]


def kept(tmp_path: Path) -> list[str]:
    return sorted(path.name for path in (tmp_path / "repo" / "docs" / "benchmarks").iterdir())


def summary_line(done: subprocess.CompletedProcess[str], part: str) -> str:
    (line,) = [line for line in done.stdout.splitlines() if re.match(rf"^  \S+(\s+\S+)?\s+{re.escape(part)}\s", line)]
    return line


def doc_part_ids() -> list[str]:
    text = DOC.read_text(encoding="utf-8")
    return re.findall(r"^\| \[`([a-z0-9-]+)`\]\(#", text, re.MULTILINE)


def every_part_but_the_ones_on_hold() -> str:
    """`--only` list of every part except the two on hold: the old default run, now an explicit choice."""
    return ",".join(part for part in doc_part_ids() if part not in PARTS_ON_HOLD)


PARTS_ON_HOLD = ("episode-merge-gap-3", "vad-extra-episode")

# Every mode the script names a file after, by part, as docs/benchmarks/open-measurements.md describes the runs.
DEFAULT_FILES = {
    "separation-clips": ["bench_separation_"],
    "separation-clips-bandit-v2": ["bench_separation-bandit-v2_"],
    "separation-episode-bandit-v2": ["bench_separation-episode-bandit-v2_"],
    "regression-baseline": ["bench_fast_best_"],
    "vad-on-off-gpu": ["bench_vad-on_", "bench_vad-off_"],
    "vad-merge-gap-gpu": ["bench_vad-merge-gap-0_", "bench_vad-merge-gap-1_", "bench_vad-merge-gap-30_"],
    "vad-pad-gpu": ["bench_vad-pad-30-run1_", "bench_vad-pad-200-run1_", "bench_vad-pad-30-run2_", "bench_vad-pad-200-run2_"],
    "translation-vram-gpu": ["bench_translate-translategemma-12b_", "bench_translate-qwen3-8b_"],
    "translation-12b-quants": ["bench_translate-12b-i1-IQ4_XS_", "bench_translate-12b-i1-Q3_K_M_"],
    "translation-context-gpu": ["bench_context-3-best_", "bench_context-0-best_", "bench_context-3-fast_", "bench_context-0-fast_"],
    "translation-swap": ["bench_swap-best-4b_", "bench_swap-fast-9b_"],
    "asr-beams-batch1": ["bench_beams5-batch1_"],
    "batch-spread": ["bench_fast_best-batch2_"],
    "asr-split-gaps-gpu": ["bench_split-off-run1_", "bench_split-on-run1_", "bench_split-off-run2_", "bench_split-on-run2_"],
    "vad-rescue-gpu": ["bench_vad-rescue-off_", "bench_vad-rescue-on_"],
    "vad-extra-firered-gpu": ["bench_vad-extra-off_", "bench_vad-extra-on_"],
    "cue-events-dbz": ["bench_cue-events-dbz_"],
    "dub-timing-episode": ["bench_dub-timing-episode_"],
}


def test_the_part_ids_of_the_script_are_those_of_the_open_measurements_page(tmp_path):
    done = run_script(tmp_path, "--list")

    assert done.returncode == 0, done.stderr
    listed = [line.split("\t")[0] for line in done.stdout.splitlines()]
    assert sorted(listed) == sorted(doc_part_ids())
    assert len(listed) == len(set(listed))
    assert calls_of(tmp_path, "uv") == []  # --list changes and runs nothing


def test_all_parts_run_and_every_block_is_saved_under_its_name(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", "--only", every_part_but_the_ones_on_hold())

    assert done.returncode == 0, done.stderr
    names = kept(tmp_path)
    for part, prefixes in DEFAULT_FILES.items():
        assert re.search(rf"^  ok\s+{re.escape(part)}\s", done.stdout, re.MULTILINE), (part, done.stdout)
        for prefix in prefixes:
            assert f"{prefix}{DATE}.md" in names, (prefix, names)
    assert not any(name.endswith(".json") and "separation" not in name and "episode" not in name for name in names)  # JSON only for episode runs
    # separation-episode is its own invocation of scripts/bench-separation.sh, after the clip one, with its own files
    assert re.search(r"^  ok\s+separation-episode\s", done.stdout, re.MULTILINE)
    assert calls_of(tmp_path, "separation") == [
        "separation",
        BANDIT_V2_CALL,
        "separation --episode-only --episode episode.mkv",
        EPISODE_V2_CALL,
    ]
    assert f"bench_separation-episode_{DATE}.md" in names and f"bench_separation-episode_{DATE}.json" in names
    assert f"bench_separation_{DATE}.json" not in names and f"bench_separation-bandit-v2_{DATE}.json" not in names
    # the part on hold is not run by default
    assert not any("episode-merge-gap-3" in call for call in calls_of(tmp_path, "bench"))
    assert "episode-merge-gap-3" in done.stdout and "not run" in summary_line(done, "episode-merge-gap-3")


def test_the_commands_are_those_of_the_open_measurements_page(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", "--only", every_part_but_the_ones_on_hold())

    assert done.returncode == 0, done.stderr
    bench = calls_of(tmp_path, "bench")
    assert any("--preset fast best --output" in call and "--asr-batch-size" not in call for call in bench)
    assert any("--preset best --clips dbz-goku-vs-vegeta priest-of-darkness-fight-1936 --no-vad --output" in call for call in bench)
    assert sum("--asr-only --preset best --vad-merge-gap-s" in call for call in bench) == 3
    assert any("--translate-only --translation-model qwen3:8b" in call for call in bench)
    assert any("--preset best --asr-beams 5 --asr-batch-size 1" in call for call in bench)
    assert any("--preset fast best --asr-batch-size 2" in call for call in bench)
    assert sum("--asr-split-at-gaps" in call for call in bench) == 2
    ollama = calls_of(tmp_path, "ollama")
    for model in ("translategemma:12b", "qwen3:8b", "qwen3.5:9b", "translategemma:4b"):
        assert f"ollama pull {model}" in ollama
    assert any("fetch pewpew-syncro-fetch-clips --only priest-of-darkness-fight-1936" in call for call in calls_of(tmp_path, "fetch"))
    # the split-at-gaps risk is run last
    assert "--asr-split-at-gaps" in bench[-1] or "--asr-backend transformers" in bench[-1]


def test_setup_syncs_with_the_extras_of_bench_separation_and_fetches_before_the_parts(tmp_path):
    done = run_script(tmp_path, "--only", "batch-spread")

    assert done.returncode == 0, done.stderr
    lines = (tmp_path / "calls.log").read_text(encoding="utf-8").splitlines()
    assert lines[0] == "uv sync --extra separation-rocm [UV_PROJECT_ENVIRONMENT=.venv-separation]"
    assert lines[1] == "uv sync --extra rocm [UV_PROJECT_ENVIRONMENT=]"
    assert "fetch pewpew-syncro-fetch-clips " in " ".join(lines[2:4]) + " "
    assert any(line.startswith("fetch pewpew-syncro-fetch-models") for line in lines)
    assert lines[-1].startswith("bench ") and "--extra" not in lines[-1].split("--output")[0]
    assert "uv run --extra rocm pewpew-syncro-bench --preset fast best --asr-batch-size 2" in "\n".join(lines)


def test_the_cpu_extra_has_no_app_extra(tmp_path):
    done = run_script(tmp_path, "--only", "batch-spread", SEPARATION_EXTRA="cpu")

    assert done.returncode == 0, done.stderr
    lines = (tmp_path / "calls.log").read_text(encoding="utf-8").splitlines()
    assert lines[0].startswith("uv sync --extra separation-cpu")
    assert lines[1].startswith("uv sync [")  # no --extra for the app environment


def test_skip_setup_runs_only_the_parts(tmp_path):
    done = run_script(tmp_path, "--only", "batch-spread", SKIP_SETUP="1")

    assert done.returncode == 0, done.stderr
    lines = (tmp_path / "calls.log").read_text(encoding="utf-8").splitlines()
    assert not [line for line in lines if line.startswith(("uv sync", "fetch", "ollama"))]
    assert len(calls_of(tmp_path, "bench")) == 1


def test_one_failing_part_does_not_stop_the_others_and_the_summary_names_its_error(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", "--only", every_part_but_the_ones_on_hold(), FAKE_FAIL="--no-vad")

    assert done.returncode == 1
    assert re.search(r"^  failed\s+vad-on-off-gpu\s.*vad-off: RuntimeError: GPU went away", done.stdout, re.MULTILINE)
    assert "1 of 2 runs ok" in summary_line(done, "vad-on-off-gpu")
    for part in DEFAULT_FILES:
        if part != "vad-on-off-gpu":
            assert re.search(rf"^  ok\s+{re.escape(part)}\s", done.stdout, re.MULTILINE), part
    names = kept(tmp_path)
    assert f"bench_vad-on_{DATE}.md" in names
    assert f"bench_asr-split-on-run2_{DATE}.md" in names or f"bench_split-on-run2_{DATE}.md" in names  # the last part still ran
    # the failed run's block is kept too: it says CRASHED
    assert "status: CRASHED" in (tmp_path / "repo" / "docs" / "benchmarks" / f"bench_vad-off_{DATE}.md").read_text(encoding="utf-8")


def summary_file(tmp_path: Path, suffix: str = "") -> str:
    path = tmp_path / "repo" / "docs" / "benchmarks" / f"bench_run-summary_{DATE}{suffix}.md"
    return path.read_text(encoding="utf-8")


def summary_row(text: str, part: str) -> list[str]:
    (row,) = [line for line in text.splitlines() if line.startswith(f"| {part} |")]
    return [cell.strip() for cell in row.strip("|").split(" | ")]


def test_a_run_without_episode_prints_not_run_before_the_paste_block_and_the_summary_file_lists_it(tmp_path):
    done = run_script(tmp_path, "--only", every_part_but_the_ones_on_hold())

    assert done.returncode == 0, done.stderr
    lines = done.stdout.splitlines()
    (not_run,) = [line for line in lines if line.startswith("separation-episode NOT RUN:")]
    assert "--episode FILE" in not_run
    assert done.stdout.index(not_run) < done.stdout.index("Paste everything between")
    assert done.stdout.index(not_run) < done.stdout.index("----- bench_separation_")
    assert "FAILED" not in done.stdout
    row = summary_row(summary_file(tmp_path), "separation-episode")
    assert row[1] == "skipped" and row[2] == "-" and "--episode FILE" in row[3]
    assert summary_row(summary_file(tmp_path), "batch-spread")[1] == "ok"
    assert f"docs/benchmarks/bench_run-summary_{DATE}.md" in done.stdout[done.stdout.index("Files written"):]


def test_a_failed_part_shows_its_exit_code_and_last_error_line_in_the_output_and_the_summary_file(tmp_path):
    error = "CudaError: out of memory on device 0"
    done = run_script(
        tmp_path, "--episode", "episode.mkv", *OVERLORD_ARGS, "--only", every_part_but_the_ones_on_hold(),
        FAKE_FAIL="--no-vad", FAKE_FAIL_CODE="3", FAKE_FAIL_LINE=error,
    )

    assert done.returncode == 1
    line = f"vad-on-off-gpu FAILED (exit 3): {error}"
    assert line in done.stdout.splitlines()
    assert done.stdout.index(line) < done.stdout.index("Paste everything between")
    assert "NOT RUN" not in done.stdout
    text = summary_file(tmp_path)
    row = summary_row(text, "vad-on-off-gpu")
    assert row[1] == "failed" and row[2] == "3" and row[4] == error
    for part in DEFAULT_FILES:  # the other parts still ran
        if part != "vad-on-off-gpu":
            assert summary_row(text, part)[1] == "ok", part
    assert summary_row(text, "episode-merge-gap-3")[1] == "not run"


def test_the_summary_file_does_not_overwrite_an_earlier_one(tmp_path):
    first = run_script(tmp_path, "--only", "batch-spread")
    assert first.returncode == 0
    old = tmp_path / "repo" / "docs" / "benchmarks" / f"bench_run-summary_{DATE}.md"
    old.write_text("an earlier committed summary\n", encoding="utf-8")

    again = subprocess.run(
        [BASH, "scripts/founder-measure.sh", "--only", "batch-spread"], cwd=tmp_path / "repo", capture_output=True, text=True,
        check=False,
        env={"PATH": sanitized_path_again(tmp_path), "HOME": str(tmp_path / "home" / "alice"), "CALLS": str(tmp_path / "calls.log"),
             "SEPARATION_EXTRA": "rocm", "FOUNDER_MEASURE_DATE": DATE, "SKIP_SETUP": "1"},
    )

    assert again.returncode == 0, again.stderr
    assert old.read_text(encoding="utf-8") == "an earlier committed summary\n"
    assert summary_row(summary_file(tmp_path, "_2"), "batch-spread")[1] == "ok"
    assert f"bench_run-summary_{DATE}_2.md" in again.stdout


def test_every_part_can_fail_without_stopping_the_next(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", "--only", every_part_but_the_ones_on_hold(), FAKE_FAIL="--preset")

    assert done.returncode == 1
    # every run that is not a reuse was started, none was skipped after a failure: the 28 commands of the parts that run by
    # default, without the three that repeat an earlier command (vad-rescue-off and vad-extra-off repeat split-off-run1)
    assert len(calls_of(tmp_path, "bench")) == 28
    assert len(re.findall(r"^  failed\s", done.stdout, re.MULTILINE)) >= 8


def test_a_run_that_exits_zero_without_a_report_block_is_failed(tmp_path):
    done = run_script(tmp_path, "--only", "translation-swap", FAKE_NO_BLOCK="--preset fast")

    assert done.returncode == 1
    assert re.search(r"^  failed\s+translation-swap\s.*swap-fast-9b: no report block in the output", done.stdout, re.MULTILINE)


def test_a_failed_pull_fails_the_part_and_skips_only_its_own_runs(tmp_path):
    done = run_script(tmp_path, "--only", "translation-12b-quants,batch-spread", FAKE_PULL_FAIL="i1-Q3_K_M")

    assert done.returncode == 1
    assert re.search(r"^  failed\s+translation-12b-quants\s.*Error: pull model manifest", done.stdout, re.MULTILINE)
    assert re.search(r"^  ok\s+batch-spread\s", done.stdout, re.MULTILINE)
    assert not any("translategemma-12b-it-i1-GGUF" in call for call in calls_of(tmp_path, "bench"))  # no run without its model


BANDIT_V2_CALL = "separation --separation-model bandit-v2-multi --inference-batch-size 1"
EPISODE_V2_CALL = "separation --episode-only --episode episode.mkv --separation-model bandit-v2-multi --inference-batch-size 1"


def test_the_bandit_v2_part_alone_runs_the_clip_bench_with_the_model_and_saves_its_own_file(tmp_path):
    done = run_script(tmp_path, "--only", "separation-clips-bandit-v2")

    assert done.returncode == 0, done.stderr
    assert calls_of(tmp_path, "separation") == [BANDIT_V2_CALL]  # nothing else pending: only this bench, no --episode
    assert re.search(r"^  ok\s+separation-clips-bandit-v2\s", done.stdout, re.MULTILINE)
    assert re.search(r"^  not run\s+separation-clips\s", done.stdout, re.MULTILINE)
    names = kept(tmp_path)
    assert f"bench_separation-bandit-v2_{DATE}.md" in names
    assert f"bench_separation_{DATE}.md" not in names  # the BandIt Plus file is not written by this part
    block = (tmp_path / "repo" / "docs" / "benchmarks" / f"bench_separation-bandit-v2_{DATE}.md").read_text(encoding="utf-8")
    assert "separation args: --separation-model bandit-v2-multi --inference-batch-size 1" in block


def test_the_bandit_v2_weights_are_fetched_in_the_setup_only_when_its_part_is_selected(tmp_path):
    done = run_script(tmp_path, "--only", "separation-clips-bandit-v2")

    assert done.returncode == 0, done.stderr
    fetches = calls_of(tmp_path, "fetch")
    assert "fetch pewpew-syncro-fetch-models --separation-model bandit-v2-multi --only-separation" in fetches
    lines = (tmp_path / "calls.log").read_text(encoding="utf-8").splitlines()
    fetch_at = lines.index("fetch pewpew-syncro-fetch-models --separation-model bandit-v2-multi --only-separation")
    assert fetch_at < lines.index(BANDIT_V2_CALL)  # before the bench that needs the weights

    other = run_script(tmp_path / "other", "--only", "batch-spread")
    assert other.returncode == 0, other.stderr
    assert not [call for call in calls_of(tmp_path / "other", "fetch") if "bandit-v2" in call]

    skipped = run_script(tmp_path / "skipped", "--only", "separation-clips-bandit-v2", SKIP_SETUP="1")
    assert skipped.returncode == 0, skipped.stderr
    assert calls_of(tmp_path / "skipped", "fetch") == []


def test_a_failing_bandit_v2_part_has_its_own_status_and_does_not_stop_the_others(tmp_path):
    done = run_script(
        tmp_path, "--episode", "episode.mkv", "--only", "separation-clips,separation-clips-bandit-v2,separation-episode",
        FAKE_SEPARATION_EXIT="3", FAKE_SEPARATION_FAIL_ON="bandit-v2",
    )

    assert done.returncode == 1
    assert re.search(
        r"^  failed\s+separation-clips-bandit-v2\s.*Error: the bandit-v2 run exited with 1", done.stdout, re.MULTILINE
    )
    assert any(
        line.startswith("separation-clips-bandit-v2 FAILED (exit 3): Error: the bandit-v2 run exited with 1")
        for line in done.stdout.splitlines()
    )
    assert re.search(r"^  ok\s+separation-clips\s", done.stdout, re.MULTILINE)
    assert re.search(r"^  ok\s+separation-episode\s", done.stdout, re.MULTILINE)
    assert "separation-clips FAILED" not in done.stdout and "separation-episode FAILED" not in done.stdout
    text = summary_file(tmp_path)
    assert summary_row(text, "separation-clips-bandit-v2")[1] == "failed"
    assert summary_row(text, "separation-clips")[1] == "ok"
    assert summary_row(text, "separation-episode")[1] == "ok"
    assert f"bench_separation_{DATE}.md" in kept(tmp_path) and f"bench_separation-episode_{DATE}.md" in kept(tmp_path)


def test_a_failed_bandit_v2_fetch_is_a_setup_failure_and_the_other_parts_still_run(tmp_path):
    done = run_script(tmp_path, "--only", "separation-clips-bandit-v2,batch-spread", FAKE_FETCH_FAIL="bandit-v2-multi")

    assert re.search(r"^  ok\s+batch-spread\s", done.stdout, re.MULTILINE)
    assert calls_of(tmp_path, "separation") == [BANDIT_V2_CALL]  # the part ran all the same (the real bench says what is missing)
    assert "Setup steps that failed" in done.stdout and "fetch-bandit-v2: Error: the download of the weights failed" in done.stdout


def test_the_bandit_v2_part_needs_the_dbz_clip_and_is_skipped_without_it(tmp_path):
    done = run_script(tmp_path, "--only", "separation-clips-bandit-v2", dbz=False)

    assert done.returncode == 0, done.stderr
    assert "separation-clips-bandit-v2 NOT RUN: needs the dbz clip" in done.stdout
    assert "skipped" in summary_line(done, "separation-clips-bandit-v2")
    assert calls_of(tmp_path, "separation") == []
    assert not [name for name in kept(tmp_path) if "bandit-v2" in name]


def test_the_bandit_v2_part_runs_once_after_the_clip_part_when_both_are_chosen(tmp_path):
    done = run_script(tmp_path, "--only", "separation-clips,separation-clips-bandit-v2")

    assert done.returncode == 0, done.stderr
    calls = calls_of(tmp_path, "separation")
    assert calls.count(BANDIT_V2_CALL) == 1
    assert calls.index("separation") < calls.index(BANDIT_V2_CALL)


def test_missing_inputs_skip_the_parts_with_the_reason(tmp_path):
    done = run_script(tmp_path, "--only", every_part_but_the_ones_on_hold(), dbz=False)

    assert done.returncode == 0, done.stderr
    for part in ("regression-baseline", "vad-on-off-gpu", "vad-merge-gap-gpu", "vad-pad-gpu"):
        line = summary_line(done, part)
        assert "skipped" in line and "Vegeta-Vs-Goku.mp4" in line and "--dbz FILE" in line
    assert "needs the episode file" in summary_line(done, "separation-episode")
    assert "skipped" in summary_line(done, "separation-episode")
    assert re.search(r"^  ok\s+translation-swap\s", done.stdout, re.MULTILINE)  # parts that need nothing still run
    assert not any("--no-vad" in call for call in calls_of(tmp_path, "bench"))
    assert "--episode" not in calls_of(tmp_path, "separation")[0]
    assert not [name for name in kept(tmp_path) if "vad-on" in name or "fast_best_" in name]


def test_a_dbz_file_with_the_wrong_checksum_is_not_used(tmp_path):
    done = run_script(tmp_path, "--only", "regression-baseline", dbz_bytes=b"some other video")

    assert "skipped" in summary_line(done, "regression-baseline")
    assert "sha256" in summary_line(done, "regression-baseline")


def test_dbz_file_argument_is_copied_into_place_and_checked(tmp_path):
    source = tmp_path / "Vegeta-Vs-Goku.mp4"
    source.write_bytes(DBZ_BYTES)
    done = run_script(tmp_path, "--dbz", str(source), "--only", "regression-baseline", dbz=False)

    assert done.returncode == 0, done.stderr
    copied = tmp_path / "repo" / "benchmarks" / "clips" / "dbz-goku-vs-vegeta" / "Vegeta-Vs-Goku.mp4"
    assert copied.read_bytes() == DBZ_BYTES
    assert re.search(r"^  ok\s+regression-baseline\s", done.stdout, re.MULTILINE)


def test_the_episode_part_on_hold_runs_with_include_hold_and_keeps_its_json(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", "--only", "episode-merge-gap-3")

    assert done.returncode == 0, done.stderr
    assert f"bench_episode-merge-gap-3_{DATE}.md" in kept(tmp_path)
    saved = (tmp_path / "repo" / "docs" / "benchmarks" / f"bench_episode-merge-gap-3_{DATE}.json").read_text(encoding="utf-8")
    assert '"result": true' in saved
    (call,) = calls_of(tmp_path, "bench")
    assert "--episode episode.mkv --preset best --vad-merge-gap-s 3" in call
    again = run_script(tmp_path / "other", "--episode", "episode.mkv", "--include-hold", "--skip", "separation-clips,separation-episode")
    assert re.search(r"^  ok\s+episode-merge-gap-3\s", again.stdout, re.MULTILINE)


def test_only_the_episode_pending_runs_one_episode_only_call_and_no_clip_bench(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", "--only", "separation-episode")

    assert done.returncode == 0, done.stderr
    (call,) = calls_of(tmp_path, "separation")  # exactly one bench-separation call
    assert call == "separation --episode-only --episode episode.mkv"
    assert re.search(r"^  ok\s+separation-episode\s", done.stdout, re.MULTILINE)
    assert re.search(r"^  not run\s+separation-clips\s", done.stdout, re.MULTILINE)
    names = kept(tmp_path)
    assert f"bench_separation-episode_{DATE}.md" in names and f"bench_separation-episode_{DATE}.json" in names
    assert f"bench_separation_{DATE}.md" not in names  # no clip block
    block = (tmp_path / "repo" / "docs" / "benchmarks" / f"bench_separation-episode_{DATE}.md").read_text(encoding="utf-8")
    assert "separation args: --episode-only --episode episode.mkv" in block


def test_both_pending_run_the_clip_bench_once_and_the_episode_once(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", "--only", "separation-clips,separation-episode")

    assert done.returncode == 0, done.stderr
    clip_calls = [call for call in calls_of(tmp_path, "separation") if "--episode-only" not in call]
    episode_calls = [call for call in calls_of(tmp_path, "separation") if "--episode-only" in call]
    assert clip_calls == ["separation"]  # the clips run once, without --episode
    assert episode_calls == ["separation --episode-only --episode episode.mkv"]
    for part in ("separation-clips", "separation-episode"):
        assert re.search(rf"^  ok\s+{part}\s", done.stdout, re.MULTILINE), part
    names = kept(tmp_path)
    assert f"bench_separation_{DATE}.md" in names and f"bench_separation-episode_{DATE}.md" in names


def test_only_the_clips_pending_is_the_plain_clip_bench_even_when_the_episode_file_is_given(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", "--only", "separation-clips")

    assert done.returncode == 0, done.stderr
    (call,) = calls_of(tmp_path, "separation")
    assert call == "separation"
    assert re.search(r"^  ok\s+separation-clips\s", done.stdout, re.MULTILINE)
    assert re.search(r"^  not run\s+separation-episode\s", done.stdout, re.MULTILINE)
    assert f"bench_separation_{DATE}.md" in kept(tmp_path)
    assert not [name for name in kept(tmp_path) if name.endswith(".json")]


def test_a_failing_episode_part_does_not_mark_the_clips_failed(tmp_path):
    done = run_script(
        tmp_path, "--episode", "episode.mkv", "--only", "separation-clips,separation-episode",
        FAKE_SEPARATION_EXIT="3", FAKE_SEPARATION_FAIL_ON="episode",
    )

    assert done.returncode == 1
    assert re.search(r"^  ok\s+separation-clips\s", done.stdout, re.MULTILINE)
    assert re.search(r"^  failed\s+separation-episode\s.*Error: the episode run exited with 1", done.stdout, re.MULTILINE)
    assert any(line.startswith("separation-episode FAILED (exit 3): Error: the episode run exited with 1") for line in done.stdout.splitlines())
    assert "separation-clips FAILED" not in done.stdout
    text = summary_file(tmp_path)
    assert summary_row(text, "separation-clips")[1] == "ok"
    row = summary_row(text, "separation-episode")
    assert row[1] == "failed" and row[2] == "3"
    assert f"bench_separation_{DATE}.md" in kept(tmp_path)


def test_a_failing_clip_part_does_not_mark_the_episode_failed(tmp_path):
    done = run_script(
        tmp_path, "--episode", "episode.mkv", "--only", "separation-clips,separation-episode",
        FAKE_SEPARATION_EXIT="2", FAKE_SEPARATION_FAIL_ON="clips",
    )

    assert done.returncode == 1
    assert re.search(r"^  failed\s+separation-clips\s.*Error: the clips run exited with 1", done.stdout, re.MULTILINE)
    assert re.search(r"^  ok\s+separation-episode\s", done.stdout, re.MULTILINE)
    assert any(line.startswith("separation-clips FAILED (exit 2): Error: the clips run exited with 1") for line in done.stdout.splitlines())
    assert "separation-episode FAILED" not in done.stdout
    text = summary_file(tmp_path)
    assert summary_row(text, "separation-clips")[1] == "failed"
    assert summary_row(text, "separation-episode")[1] == "ok"
    assert f"bench_separation-episode_{DATE}.json" in kept(tmp_path)  # the episode ran and kept its files


def test_without_the_episode_file_the_episode_is_skipped_alone_and_the_clips_run(tmp_path):
    done = run_script(tmp_path, "--only", "separation-clips,separation-episode")

    assert done.returncode == 0, done.stderr
    assert calls_of(tmp_path, "separation") == ["separation"]
    assert "separation-episode NOT RUN: needs the episode file: run the script again with --episode FILE" in done.stdout.splitlines()
    assert summary_row(summary_file(tmp_path), "separation-episode")[1] == "skipped"
    assert summary_row(summary_file(tmp_path), "separation-clips")[1] == "ok"


def test_a_failing_separation_run_fails_each_part_with_its_own_error_line(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", "--only", "separation-clips,separation-episode", FAKE_SEPARATION_EXIT="1")

    assert done.returncode == 1
    assert re.search(r"^  failed\s+separation-clips\s.*Error: the clips run exited with 1", done.stdout, re.MULTILINE)
    assert re.search(r"^  failed\s+separation-episode\s.*Error: the episode run exited with 1", done.stdout, re.MULTILINE)


EPISODE_V2 = "separation-episode-bandit-v2"
WEIGHTS_FETCH = "fetch pewpew-syncro-fetch-models --separation-model bandit-v2-multi --only-separation"


def test_the_list_shows_the_episode_bandit_v2_part_open_in_the_separation_group_right_after_the_episode_part(tmp_path):
    done = run_script(tmp_path, "--list")

    assert done.returncode == 0, done.stderr
    lines = done.stdout.splitlines()
    at = lines.index("separation-episode\tgroup separation\tstatus open\tneeds episode")
    assert lines[at + 1] == f"{EPISODE_V2}\tgroup separation\tstatus open\tneeds episode"


def test_only_the_episode_bandit_v2_part_runs_exactly_its_command_with_the_weights_fetched_before_it(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", "--only", EPISODE_V2)

    assert done.returncode == 0, done.stderr
    assert calls_of(tmp_path, "separation") == [EPISODE_V2_CALL]  # no clip bench, no BandIt Plus episode run
    lines = (tmp_path / "calls.log").read_text(encoding="utf-8").splitlines()
    assert lines.count(WEIGHTS_FETCH) == 1 and lines.index(WEIGHTS_FETCH) < lines.index(EPISODE_V2_CALL)
    # what separation-episode needs in its setup is prepared too: the separation environment and the Ollama model of `best`
    assert lines[0] == "uv sync --extra separation-rocm [UV_PROJECT_ENVIRONMENT=.venv-separation]"
    assert calls_of(tmp_path, "ollama") == ["ollama pull qwen3.5:9b"]
    assert re.search(rf"^  ok\s+{EPISODE_V2}\s", done.stdout, re.MULTILINE)
    assert re.search(r"^  not run\s+separation-episode\s", done.stdout, re.MULTILINE)
    block = (tmp_path / "repo" / "docs" / "benchmarks" / f"bench_separation-episode-bandit-v2_{DATE}.md").read_text(encoding="utf-8")
    assert "separation args: --episode-only --episode episode.mkv --separation-model bandit-v2-multi --inference-batch-size 1" in block


def test_without_the_episode_file_the_episode_bandit_v2_part_is_not_run_with_the_reason_like_the_episode_part(tmp_path):
    done = run_script(tmp_path, "--only", f"separation-episode,{EPISODE_V2},batch-spread")

    assert done.returncode == 0, done.stderr
    reason = "needs the episode file: run the script again with --episode FILE"
    lines = done.stdout.splitlines()
    assert f"{EPISODE_V2} NOT RUN: {reason}" in lines and f"separation-episode NOT RUN: {reason}" in lines
    row = summary_row(summary_file(tmp_path), EPISODE_V2)
    assert row[1] == "skipped" and row[2] == "-" and reason in row[3]
    assert calls_of(tmp_path, "separation") == []
    assert WEIGHTS_FETCH not in (tmp_path / "calls.log").read_text(encoding="utf-8")  # nothing to run, no weights
    assert re.search(r"^  ok\s+batch-spread\s", done.stdout, re.MULTILINE)  # the rest runs
    assert not [name for name in kept(tmp_path) if "episode-bandit-v2" in name]


def test_the_two_episode_parts_keep_their_own_block_and_json_files_in_one_run(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", "--only", f"separation-episode,{EPISODE_V2}")

    assert done.returncode == 0, done.stderr
    names = kept(tmp_path)
    for mode in ("separation-episode", "separation-episode-bandit-v2"):
        assert f"bench_{mode}_{DATE}.md" in names and f"bench_{mode}_{DATE}.json" in names
    folder = tmp_path / "repo" / "docs" / "benchmarks"
    plus_block = (folder / f"bench_separation-episode_{DATE}.md").read_text(encoding="utf-8")
    v2_block = (folder / f"bench_separation-episode-bandit-v2_{DATE}.md").read_text(encoding="utf-8")
    assert "bandit-v2-multi" not in plus_block and "--separation-model bandit-v2-multi --inference-batch-size 1" in v2_block
    assert '"separation_model"' not in (folder / f"bench_separation-episode_{DATE}.json").read_text(encoding="utf-8")
    assert '"separation_model": "bandit-v2-multi"' in (folder / f"bench_separation-episode-bandit-v2_{DATE}.json").read_text(encoding="utf-8")
    assert calls_of(tmp_path, "separation") == ["separation --episode-only --episode episode.mkv", EPISODE_V2_CALL]
    assert f"docs/benchmarks/bench_separation-episode-bandit-v2_{DATE}.json" in done.stdout[done.stdout.index("Files written"):]


def test_an_existing_episode_bandit_v2_block_is_not_overwritten(tmp_path):
    def earlier(root: Path) -> None:
        (root / "docs" / "benchmarks" / f"bench_separation-episode-bandit-v2_{DATE}.md").write_text("kept", encoding="utf-8")

    done = run_script(tmp_path, "--episode", "episode.mkv", "--only", EPISODE_V2, before=earlier)

    assert done.returncode == 0, done.stderr
    folder = tmp_path / "repo" / "docs" / "benchmarks"
    assert (folder / f"bench_separation-episode-bandit-v2_{DATE}.md").read_text(encoding="utf-8") == "kept"
    assert f"bench_separation-episode-bandit-v2_{DATE}_2.md" in kept(tmp_path)
    assert f"bench_separation-episode-bandit-v2_{DATE}_2.json" in kept(tmp_path)


def test_the_weights_of_the_bandit_v2_parts_are_fetched_once_when_several_are_selected(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", "--only", f"separation-clips-bandit-v2,{EPISODE_V2}")

    assert done.returncode == 0, done.stderr
    assert (tmp_path / "calls.log").read_text(encoding="utf-8").splitlines().count(WEIGHTS_FETCH) == 1
    assert calls_of(tmp_path, "separation") == [BANDIT_V2_CALL, EPISODE_V2_CALL]
    skipped = run_script(tmp_path / "skipped", "--episode", "episode.mkv", "--only", EPISODE_V2, SKIP_SETUP="1")
    assert skipped.returncode == 0, skipped.stderr
    assert calls_of(tmp_path / "skipped", "fetch") == [] and calls_of(tmp_path / "skipped", "ollama") == []


def test_the_weights_are_still_fetched_once_when_a_selected_bandit_v2_part_has_no_input_of_its_own(tmp_path):
    # separation-clips-bandit-v2 needs the dbz clip (missing here) and overlord-separation the Overlord clips (not cut here):
    # both are skipped, and the episode part, which has its file, still gets its weights, once
    done = run_script(
        tmp_path, "--episode", "episode.mkv", "--only", f"separation-clips-bandit-v2,overlord-separation,{EPISODE_V2}", dbz=False,
    )

    assert done.returncode == 0, done.stderr
    assert (tmp_path / "calls.log").read_text(encoding="utf-8").splitlines().count(WEIGHTS_FETCH) == 1
    assert calls_of(tmp_path, "separation") == [EPISODE_V2_CALL]
    assert re.search(r"^  skipped\s+separation-clips-bandit-v2\s", done.stdout, re.MULTILINE)
    assert re.search(r"^  skipped\s+overlord-separation\s", done.stdout, re.MULTILINE)
    assert re.search(rf"^  ok\s+{EPISODE_V2}\s", done.stdout, re.MULTILINE)


def test_the_weights_are_still_fetched_for_the_clips_part_when_the_episode_bandit_v2_part_has_no_episode_file(tmp_path):
    done = run_script(tmp_path, "--only", f"separation-clips-bandit-v2,{EPISODE_V2}")

    assert done.returncode == 0, done.stderr
    assert (tmp_path / "calls.log").read_text(encoding="utf-8").splitlines().count(WEIGHTS_FETCH) == 1
    assert calls_of(tmp_path, "separation") == [BANDIT_V2_CALL]
    assert f"{EPISODE_V2} NOT RUN: needs the episode file: run the script again with --episode FILE" in done.stdout


def test_a_failing_episode_part_does_not_stop_the_episode_bandit_v2_part_and_each_keeps_its_exit_code(tmp_path):
    done = run_script(
        tmp_path, "--episode", "episode.mkv", "--only", f"separation-episode,{EPISODE_V2}",
        FAKE_SEPARATION_EXIT="3", FAKE_SEPARATION_FAIL_ON="episode",
    )

    assert done.returncode == 1
    assert calls_of(tmp_path, "separation") == ["separation --episode-only --episode episode.mkv", EPISODE_V2_CALL]
    assert any(line.startswith("separation-episode FAILED (exit 3): Error: the episode run exited with 1") for line in done.stdout.splitlines())
    assert f"{EPISODE_V2} FAILED" not in done.stdout
    text = summary_file(tmp_path)
    assert summary_row(text, "separation-episode")[1:3] == ["failed", "3"]
    assert summary_row(text, EPISODE_V2)[1:3] == ["ok", "-"]
    assert f"bench_separation-episode-bandit-v2_{DATE}.json" in kept(tmp_path)


def test_a_failing_episode_bandit_v2_part_does_not_stop_the_episode_part_or_the_parts_after_it(tmp_path):
    done = run_script(
        tmp_path, "--episode", "episode.mkv", "--only", f"separation-episode,{EPISODE_V2},overlord-separation,batch-spread",
        *OVERLORD_ARGS, FAKE_SEPARATION_EXIT="4", FAKE_SEPARATION_FAIL_ON="episode-bandit-v2",
    )

    assert done.returncode == 1
    assert any(
        line.startswith(f"{EPISODE_V2} FAILED (exit 4): Error: the episode-bandit-v2 run exited with 1") for line in done.stdout.splitlines()
    )
    assert "separation-episode FAILED" not in done.stdout
    text = summary_file(tmp_path)
    assert summary_row(text, EPISODE_V2)[1:3] == ["failed", "4"]
    assert summary_row(text, "separation-episode")[1:3] == ["ok", "-"]
    assert summary_row(text, "batch-spread")[1] == "ok"  # a part after it still ran
    assert f"bench_separation-episode-bandit-v2_{DATE}.md" in kept(tmp_path)  # its block is kept, marked as a failed run


def test_home_cache_and_repository_prefixes_are_replaced_in_the_saved_files(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", "--only", "batch-spread,separation-episode")

    assert done.returncode == 0, done.stderr
    home = str(tmp_path / "home" / "alice")
    for path in (tmp_path / "repo" / "docs" / "benchmarks").iterdir():
        text = path.read_text(encoding="utf-8")
        assert home not in text and "alice" not in text and str(tmp_path) not in text, path.name
        assert "/home/someoneelse" not in text
    block = (tmp_path / "repo" / "docs" / "benchmarks" / f"bench_fast_best-batch2_{DATE}.md").read_text(encoding="utf-8")
    assert "cache: <cache>/pewpew/model.bin" in block
    assert "repo: <repo>/benchmarks/media/clip.mkv" in block
    assert "other: <home>/work/file" in block
    assert block.startswith("===== PEWPEW BENCH REPORT =====\n") and block.endswith("===== END REPORT =====\n")
    assert "progress line before the block" not in block  # only the report block is kept
    separation = (tmp_path / "repo" / "docs" / "benchmarks" / f"bench_separation-episode_{DATE}.md").read_text(encoding="utf-8")
    assert "separation block, home <cache>/w" in separation
    # the note on the redaction is outside the files, in the output the founder sees
    assert "<home>" in done.stdout and "replaced by" in done.stdout and "path prefix redacted" in done.stdout
    assert home not in done.stdout and "alice" not in done.stdout


def test_the_combined_block_and_the_file_list_are_printed_after_the_runs_and_before_the_summary(tmp_path):
    done = run_script(tmp_path, "--only", "translation-swap")

    assert done.returncode == 0, done.stderr
    out = done.stdout
    assert out.index(f"----- bench_swap-best-4b_{DATE}.md -----") < out.index(f"----- bench_swap-fast-9b_{DATE}.md -----")
    assert out.count("===== PEWPEW BENCH REPORT =====") == 2
    assert out.index("===== END REPORT =====") < out.index("== Summary") < out.index("Files written")
    assert f"docs/benchmarks/bench_swap-best-4b_{DATE}.md" in out and f"docs/benchmarks/bench_swap-fast-9b_{DATE}.md" in out
    assert "Nothing was committed or pushed" in out


def test_an_existing_file_is_not_overwritten_and_gets_a_suffix(tmp_path):
    first = run_script(tmp_path / "a", "--only", "batch-spread")
    assert first.returncode == 0

    root = tmp_path / "a" / "repo"
    old = root / "docs" / "benchmarks" / f"bench_fast_best-batch2_{DATE}.md"
    old.write_text("an earlier committed block\n", encoding="utf-8")
    # a second run in the same repository (the fakes of tmp_path / "a" are reused)
    again = subprocess.run(
        [BASH, "scripts/founder-measure.sh", "--only", "batch-spread"], cwd=root, capture_output=True, text=True, check=False,
        env={
            "PATH": sanitized_path_again(tmp_path / "a"),
            "HOME": str(tmp_path / "a" / "home" / "alice"),
            "CALLS": str(tmp_path / "a" / "calls.log"),
            "SEPARATION_EXTRA": "rocm",
            "FOUNDER_MEASURE_DATE": DATE,
            "SKIP_SETUP": "1",
        },
    )

    assert again.returncode == 0, again.stderr
    assert old.read_text(encoding="utf-8") == "an earlier committed block\n"
    assert (root / "docs" / "benchmarks" / f"bench_fast_best-batch2_{DATE}_2.md").is_file()
    assert f"bench_fast_best-batch2_{DATE}_2.md" in again.stdout


def sanitized_path_again(directory: Path) -> str:
    return f"{directory / 'bin'}{os.pathsep}{directory / 'tools'}"


def test_the_script_commits_and_pushes_nothing(tmp_path):
    git = shutil.which("git")
    if git is None:
        pytest.skip("git is not installed")
    done = run_script(tmp_path, "--only", "batch-spread")  # its PATH has no git: a git call would fail the script
    assert done.returncode == 0, done.stderr
    root = tmp_path / "repo"
    env = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull, "PATH": os.environ["PATH"]}
    identity = ["-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    subprocess.run([git, "init", "-q"], cwd=root, env=env, check=True)
    subprocess.run([git, *identity, "commit", "-q", "--allow-empty", "-m", "base"], cwd=root, env=env, check=True)
    before = subprocess.run([git, "rev-parse", "HEAD"], cwd=root, env=env, capture_output=True, text=True, check=True).stdout

    run = subprocess.run(
        [BASH, "scripts/founder-measure.sh", "--only", "translation-swap"], cwd=root, capture_output=True, text=True, check=False,
        env={"PATH": sanitized_path_again(tmp_path), "HOME": str(tmp_path / "home" / "alice"), "CALLS": str(tmp_path / "calls.log"),
             "SEPARATION_EXTRA": "rocm", "FOUNDER_MEASURE_DATE": DATE, "SKIP_SETUP": "1"},
    )

    after = subprocess.run([git, "rev-parse", "HEAD"], cwd=root, env=env, capture_output=True, text=True, check=True).stdout
    assert run.returncode == 0 and before == after
    status = subprocess.run([git, "status", "--porcelain", "-uall"], cwd=root, env=env, capture_output=True, text=True, check=True).stdout
    assert f"bench_swap-best-4b_{DATE}.md" in status  # written, left untracked for the founder to commit
    assert "git commit" not in SCRIPT.read_text(encoding="utf-8") and "git push" not in SCRIPT.read_text(encoding="utf-8")
    assert not [line for line in (tmp_path / "calls.log").read_text(encoding="utf-8").splitlines() if line.startswith("git")]


def test_no_system_ffmpeg_ffprobe_or_git_is_called(tmp_path):
    text = SCRIPT.read_text(encoding="utf-8")
    code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))

    assert not re.search(r"\b(ffmpeg|ffprobe)\b", code)
    assert not re.search(r"(^|[;&|(`]|\$\()\s*git\s", code, re.MULTILINE)
    assert shutil.which("ffmpeg", path=sanitized_path(tmp_path)) is None


def test_usage_errors_are_refused_before_any_work(tmp_path):
    for args, message in (
        (("--episode", "no-such.mkv"), "--episode: file not found: no-such.mkv"),
        (("--episode",), "--episode needs a video file"),
        (("--only", "nope"), "unknown part id: nope"),
        (("--wat",), "unknown argument: --wat"),
        (("--dbz", "missing.mp4"), "--dbz: file not found: missing.mp4"),
        (("--overlord-ja",), "--overlord-ja needs a file: --overlord-ja FILE"),
        (("--overlord-de=",), "--overlord-de needs a file: --overlord-de FILE"),
    ):
        done = run_script(tmp_path / re.sub(r"\W", "_", " ".join(args)), *args)
        assert done.returncode == 2, args
        assert message in done.stderr
        assert (tmp_path / re.sub(r"\W", "_", " ".join(args)) / "calls.log").read_text(encoding="utf-8") == ""


def test_the_script_is_valid_bash_and_passes_shellcheck_when_it_is_installed():
    assert subprocess.run([BASH, "-n", str(SCRIPT)], check=False).returncode == 0
    shellcheck = shutil.which("shellcheck")
    if shellcheck is None:
        pytest.skip("shellcheck is not installed")
    done = subprocess.run([shellcheck, str(SCRIPT)], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stdout


def test_the_open_measurements_page_lists_the_bandit_v2_part_as_open_with_its_command_file_and_expectation():
    text = DOC.read_text(encoding="utf-8")
    start = text.index("### `separation-clips-bandit-v2`")
    section = text[start : text.index("\n### ", start + 1)]

    assert "scripts/bench-separation.sh --separation-model bandit-v2-multi" in section
    assert "bench_separation-bandit-v2_<date>.md" in section
    assert "needs dbz" in section and "Vegeta-Vs-Goku.mp4" in section
    assert "below 0.5" in section and "about 1 GiB" in section
    assert "- **Status.** open." in section


def doc_overview() -> dict[str, tuple[str, str]]:
    """part id -> (status word, group) from the Overview table of docs/benchmarks/open-measurements.md."""
    rows = re.findall(r"^\| \[`([a-z0-9-]+)`\]\(#[^|]*\|[^|]*\| (open|done)[^|]*\| ([^|]+) \|", DOC.read_text(encoding="utf-8"), re.MULTILINE)
    return {part: (status, group.strip().replace("on hold", "hold")) for part, status, group in rows}


def listed_parts(tmp_path: Path) -> dict[str, tuple[str, str]]:
    done = run_script(tmp_path, "--list")
    assert done.returncode == 0, done.stderr
    parts = {}
    for line in done.stdout.splitlines():
        part, group, status, _needs = line.split("\t")
        parts[part] = (status.removeprefix("status "), group.removeprefix("group "))
    return parts


def test_the_status_and_group_of_every_part_are_those_of_the_overview_table(tmp_path):
    overview = doc_overview()

    assert sorted(overview) == sorted(doc_part_ids())
    assert listed_parts(tmp_path) == overview
    assert overview["asr-split-gaps-gpu"] == ("open", "asr")  # an open part of the old backlog is current work again


def test_a_default_run_runs_only_the_open_current_parts_and_leaves_backlog_and_done_parts_out(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv")

    assert done.returncode == 0, done.stderr
    # the open current parts run: the Bandit v2 clips, the episode, the open backlog entry that moved to group asr
    assert calls_of(tmp_path, "separation") == [BANDIT_V2_CALL, "separation --episode-only --episode episode.mkv", EPISODE_V2_CALL]
    bench = calls_of(tmp_path, "bench")
    # 4 of asr-split-gaps-gpu, the rescue "on" and the extra pass "on": the "off" runs of vad-rescue-gpu and vad-extra-firered-gpu
    # are the command of split-off-run1 and run once; the whole-episode run of the extra pass is on hold
    assert len(bench) == 6 and all("--asr-only --preset best --asr-backend transformers" in call for call in bench)
    assert sum("--asr-split-at-gaps" in call for call in bench) == 2
    assert sum("--vad-rescue-threshold 0.3" in call for call in bench) == 1  # vad-rescue-gpu: the "on" run
    assert sum("--vad-extra firered" in call for call in bench) == 1  # vad-extra-firered-gpu: the "on" run, no episode run
    for part in (
        "separation-clips-bandit-v2", "separation-episode", "separation-episode-bandit-v2", "asr-split-gaps-gpu", "vad-rescue-gpu",
        "vad-extra-firered-gpu",
    ):
        assert re.search(rf"^  ok\s+{part}\s", done.stdout, re.MULTILINE), part
    # no backlog bench command, no done part, no part on hold
    for part in ("separation-clips", "regression-baseline", *PARTS_ON_HOLD, *[p for p, (_, g) in doc_overview().items() if g == "backlog"]):
        if part != "asr-split-gaps-gpu":
            assert not re.search(rf"^  ok\s+{part}\s", done.stdout, re.MULTILINE), part
    assert not [call for call in calls_of(tmp_path, "fetch") if "--only priest-of-darkness" in call]
    names = kept(tmp_path)
    assert f"bench_separation_{DATE}.md" not in names and f"bench_fast_best_{DATE}.md" not in names
    assert not any(name.startswith(("bench_vad-on", "bench_vad-off", "bench_vad-merge", "bench_vad-pad", "bench_translate", "bench_context", "bench_swap", "bench_beams")) for name in names)


def test_a_default_run_pulls_only_the_preset_models_of_the_selected_parts(tmp_path):
    with_episode = run_script(tmp_path / "with", "--episode", "episode.mkv")
    without_episode = run_script(tmp_path / "without")

    assert with_episode.returncode == 0 and without_episode.returncode == 0
    # the episode run is `--preset best`: its model and no other, none of the backlog's extra models
    assert calls_of(tmp_path / "with", "ollama") == ["ollama pull qwen3.5:9b"]
    # without the episode file the open parts translate nothing: ASR only and the clip bench need no Ollama
    assert calls_of(tmp_path / "without", "ollama") == []
    assert "no selected part translates" in without_episode.stderr


def test_a_default_run_names_what_it_left_out_and_how_to_run_it(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", *OVERLORD_ARGS)

    overview = doc_overview()
    backlog = [part for part, (_, group) in overview.items() if group == "backlog"]
    finished = [part for part, (status, group) in overview.items() if status == "done" and group != "backlog"]
    assert done.returncode == 0, done.stderr
    counts = f"backlog {len(backlog)}, done {len(finished)}, hold 2"
    assert f"Left out by default: {counts}" in done.stdout
    assert done.stdout.index("Left out by default") < done.stdout.index("Paste everything between")
    assert "NOT RUN" not in done.stdout
    summary = done.stdout[done.stdout.index("== Summary") :]
    (backlog_line,) = [line for line in summary.splitlines() if line.startswith("  not run  backlog (")]
    assert f"({len(backlog)})" in backlog_line and "pass --include-backlog" in backlog_line
    assert all(part in backlog_line for part in backlog)
    (done_line,) = [line for line in summary.splitlines() if line.startswith("  not run  done (")]
    assert "use --only ID to repeat" in done_line and all(part in done_line for part in finished)
    assert any(line.startswith("  not run  hold (2): episode-merge-gap-3") and "vad-extra-episode" in line for line in summary.splitlines())
    text = summary_file(tmp_path)
    assert summary_row(text, "vad-pad-gpu")[1:4] == ["not run", "-", "backlog: pass --include-backlog"]
    assert summary_row(text, "regression-baseline")[3] == "done: use --only ID to repeat"
    assert summary_row(text, "episode-merge-gap-3")[3] == "hold: pass --include-hold"
    assert summary_row(text, "vad-extra-episode")[3] == "hold: pass --include-hold"
    assert summary_row(text, "asr-split-gaps-gpu")[1] == "ok"


def test_include_backlog_brings_the_backlog_parts_and_their_models_back(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", "--include-backlog")

    assert done.returncode == 0, done.stderr
    bench = calls_of(tmp_path, "bench")
    assert any("--no-vad" in call for call in bench)
    assert sum("--asr-only --preset best --vad-merge-gap-s" in call for call in bench) == 3
    assert any("--translate-only --translation-model qwen3:8b" in call for call in bench)
    assert any("--preset best --asr-beams 5 --asr-batch-size 1" in call for call in bench)
    assert any("--preset fast best --asr-batch-size 2" in call for call in bench)
    assert sum("--asr-split-at-gaps" in call for call in bench) == 2  # the open part still runs once
    ollama = calls_of(tmp_path, "ollama")
    for model in ("qwen3.5:9b", "translategemma:4b", "translategemma:12b", "qwen3:8b"):
        assert f"ollama pull {model}" in ollama
    assert any("fetch pewpew-syncro-fetch-clips --only priest-of-darkness-fight-1936" in call for call in calls_of(tmp_path, "fetch"))
    for part in (p for p, (_, group) in doc_overview().items() if group == "backlog"):
        assert re.search(rf"^  ok\s+{part}\s", done.stdout, re.MULTILINE), part
    # a done part outside the backlog and the part on hold stay out
    assert calls_of(tmp_path, "separation") == [BANDIT_V2_CALL, "separation --episode-only --episode episode.mkv", EPISODE_V2_CALL]
    assert "Left out by default: done 2, hold 2" in done.stdout
    assert "not run  backlog" not in done.stdout


def test_include_backlog_with_skip_leaves_that_backlog_part_and_its_pull_out(tmp_path):
    done = run_script(tmp_path, "--include-backlog", "--skip", "translation-vram-gpu")

    assert done.returncode == 0, done.stderr
    assert "ollama pull translategemma:12b" not in calls_of(tmp_path, "ollama")
    assert not any("--translate-only --translation-model qwen3:8b" in call for call in calls_of(tmp_path, "bench"))
    assert any("--translate-only --translation-model hf.co" in call for call in calls_of(tmp_path, "bench"))


def test_only_runs_a_single_backlog_part_with_its_models_and_nothing_else(tmp_path):
    asr_only = run_script(tmp_path / "gap", "--only", "vad-merge-gap-gpu")
    swap = run_script(tmp_path / "swap", "--only", "translation-swap")

    assert asr_only.returncode == 0 and swap.returncode == 0
    assert len(calls_of(tmp_path / "gap", "bench")) == 3 and calls_of(tmp_path / "gap", "separation") == []
    assert calls_of(tmp_path / "gap", "ollama") == []  # --asr-only needs no Ollama
    assert len(calls_of(tmp_path / "swap", "bench")) == 2
    assert sorted(calls_of(tmp_path / "swap", "ollama")) == ["ollama pull qwen3.5:9b", "ollama pull translategemma:4b"]
    assert re.search(r"^  ok\s+translation-swap\s", swap.stdout, re.MULTILINE)


def test_only_repeats_a_done_part_that_a_default_run_leaves_out(tmp_path):
    baseline = run_script(tmp_path / "baseline", "--only", "regression-baseline")
    clips = run_script(tmp_path / "clips", "--only", "separation-clips")

    assert baseline.returncode == 0 and clips.returncode == 0
    (call,) = calls_of(tmp_path / "baseline", "bench")
    assert "--preset fast best --output" in call
    assert sorted(calls_of(tmp_path / "baseline", "ollama")) == ["ollama pull qwen3.5:9b", "ollama pull translategemma:4b"]
    assert calls_of(tmp_path / "clips", "separation") == ["separation"]
    assert calls_of(tmp_path / "clips", "ollama") == []  # the clip bench translates nothing
    assert f"bench_separation_{DATE}.md" in kept(tmp_path / "clips")


def test_the_help_names_the_backlog_flag(tmp_path):
    done = run_script(tmp_path, "--help")

    assert done.returncode == 0 and "--include-backlog" in done.stdout


SHEET = f"listening-sheet_{DATE}.md"
SHEET_PARTS = "separation-clips,separation-clips-bandit-v2,separation-episode"


def sheet_rows(tmp_path: Path) -> list[list[str]]:
    text = (tmp_path / "repo" / "docs" / "benchmarks" / SHEET).read_text(encoding="utf-8")
    table = [line for line in text.splitlines() if line.startswith("| ")][1:]  # without the header row
    return [[cell.strip() for cell in line.strip("|").split("|")] for line in table]


def test_a_separation_run_writes_the_listening_sheet_and_the_summary_names_it(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", "--only", SHEET_PARTS)

    assert done.returncode == 0, done.stderr
    assert SHEET in kept(tmp_path)
    assert f"listening sheet: docs/benchmarks/{SHEET} (5 rows)" in done.stdout
    summary = done.stdout[done.stdout.index("== Listening sheet"):]
    assert summary.index("== Listening sheet") < summary.index("Files written")
    assert f"docs/benchmarks/{SHEET} (listening sheet, not a report block)" in summary
    # two models of the clip: the mix and background excerpts of both side by side, then the episode's seam excerpt
    assert [(row[0], row[1], row[2]) for row in sheet_rows(tmp_path)] == [
        ("clip-a", "bandit-plus", "mix"),
        ("clip-a", "bandit-v2-multi", "mix"),
        ("clip-a", "bandit-plus", "background"),
        ("clip-a", "bandit-v2-multi", "background"),
        ("episode", "bandit-plus", "seam 1"),
    ]
    background = sheet_rows(tmp_path)[2]
    assert background[4:7] == ["0.100", "0.020", "-3.5"] and background[7:] == ["", "", ""]


def test_only_the_result_files_of_the_parts_that_ran_are_on_the_sheet(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", "--only", "separation-episode")

    assert done.returncode == 0, done.stderr
    assert [row[:3] for row in sheet_rows(tmp_path)] == [["episode", "bandit-plus", "seam 1"]]
    assert f"listening sheet: docs/benchmarks/{SHEET} (1 rows)" in done.stdout


def test_without_a_separation_part_no_sheet_is_written_and_the_summary_says_so(tmp_path):
    done = run_script(tmp_path, "--only", "batch-spread")

    assert done.returncode == 0, done.stderr
    assert "== Listening sheet\n  no separation part ran, no listening sheet" in done.stdout
    assert SHEET not in kept(tmp_path)
    assert not [call for call in calls_of(tmp_path, "uv") if "listening_sheet" in call]  # the helper is not even started


def test_a_failed_separation_run_still_lists_the_excerpts_of_the_result_file_it_wrote(tmp_path):
    done = run_script(tmp_path, "--only", "separation-clips", FAKE_SEPARATION_EXIT="1")

    assert done.returncode == 1  # the part failed; the sheet does not change that
    assert [row[:3] for row in sheet_rows(tmp_path)] == [["clip-a", "bandit-plus", "mix"], ["clip-a", "bandit-plus", "background"]]


def test_a_helper_error_is_reported_in_the_summary_and_does_not_fail_the_script(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", "--only", "separation-episode", PYTHONPATH=str(tmp_path / "nowhere"))

    assert done.returncode == 0, done.stderr
    assert re.search(r"^  listening sheet FAILED \(exit [1-9]\d*\): .*listening_sheet", done.stdout, re.MULTILINE)
    assert SHEET not in kept(tmp_path)
    assert re.search(r"^  ok\s+separation-episode\s", done.stdout, re.MULTILINE)


def test_the_listening_sheet_holds_no_home_or_repository_path(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", "--only", SHEET_PARTS)

    assert done.returncode == 0, done.stderr
    text = (tmp_path / "repo" / "docs" / "benchmarks" / SHEET).read_text(encoding="utf-8")
    assert "alice" not in text and str(tmp_path) not in text


def earlier_run(root: Path, stamp: str, model: str | None = None, leakage: float = 0.3) -> None:
    """An earlier clip run of `scripts/bench-separation.sh` in the repository's results folder (fixture JSON, no audio)."""
    folder = root / "benchmarks" / "results" / "separation" / stamp
    folder.mkdir(parents=True)
    settings = {"language": "ja", **({} if model is None else {"separation_model": model})}
    clip = {"voice_leakage": leakage, "excerpts": {"mix": "excerpts/clip-a.mix.wav", "background": "excerpts/clip-a.background.wav"}}
    (folder / "result.json").write_text(json.dumps({"mode": "separation", "settings": settings, "clips": {"clip-a": clip}}), encoding="utf-8")


def test_a_run_of_only_the_other_model_reuses_the_newest_earlier_default_run_in_the_sheet(tmp_path):
    def earlier(root: Path) -> None:
        earlier_run(root, "20261201T080000Z", leakage=0.31)
        earlier_run(root, "20261205T080000Z", leakage=0.35)  # the newest default-model run
        earlier_run(root, "20261206T080000Z", model="bandit-v2-multi", leakage=0.9)  # newer, but another model: never picked

    done = run_script(tmp_path, "--only", "separation-clips-bandit-v2", before=earlier)

    assert done.returncode == 0, done.stderr
    summary = done.stdout[done.stdout.index("== Listening sheet"):]
    reused = "  reused, not run again: benchmarks/results/separation/20261205T080000Z/result.json (newest earlier bandit-plus clip run"
    assert reused in summary
    assert summary.index(f"listening sheet: docs/benchmarks/{SHEET} (4 rows)") < summary.index(reused) < summary.index("Files written")
    rows = sheet_rows(tmp_path)
    assert [(row[0], row[1], row[2]) for row in rows] == [
        ("clip-a", "bandit-plus", "mix"),
        ("clip-a", "bandit-v2-multi", "mix"),
        ("clip-a", "bandit-plus", "background"),
        ("clip-a", "bandit-v2-multi", "background"),
    ]
    assert rows[2][4:7] == ["0.350", "absent", "absent"] and rows[3][4:7] == ["0.100", "0.020", "-3.5"]


def test_without_an_earlier_default_run_the_summary_has_a_note_and_the_script_does_not_fail(tmp_path):
    done = run_script(
        tmp_path, "--only", "separation-clips-bandit-v2",
        before=lambda root: earlier_run(root, "20261205T080000Z", model="bandit-v2-multi"),  # only another model's run
    )

    assert done.returncode == 0, done.stderr
    assert "  note: no earlier default-model clip run under benchmarks/results/separation, so the sheet has no bandit-plus clip rows" in done.stdout
    assert "reused, not run again" not in done.stdout
    assert [row[1] for row in sheet_rows(tmp_path)] == ["bandit-v2-multi", "bandit-v2-multi"]


def test_a_run_with_the_default_model_clips_needs_no_earlier_run_and_names_none(tmp_path):
    done = run_script(tmp_path, "--only", SHEET_PARTS, "--episode", "episode.mkv", before=lambda root: earlier_run(root, "20261205T080000Z"))

    assert done.returncode == 0, done.stderr
    assert "reused, not run again" not in done.stdout and "no earlier default-model" not in done.stdout
    assert f"listening sheet: docs/benchmarks/{SHEET} (5 rows)" in done.stdout


def test_the_reused_path_in_the_summary_and_the_sheet_holds_no_home_or_repository_path(tmp_path):
    done = run_script(
        tmp_path, "--only", "separation-clips-bandit-v2", before=lambda root: earlier_run(root, "20261205T080000Z"),
    )

    text = (tmp_path / "repo" / "docs" / "benchmarks" / SHEET).read_text(encoding="utf-8")
    assert done.returncode == 0, done.stderr
    assert "alice" not in done.stdout + text and str(tmp_path) not in done.stdout + text


def earlier_episode(
    root: Path, stamp: str, *, audio: float = 1422.1, name: str = "episode.mkv", seams: tuple[int, ...] = (1,), excerpts: bool = True,
    text: str | None = None,
) -> None:
    """An earlier BandIt Plus episode run in the results folder (fixture JSON and empty excerpt files, no audio)."""
    folder = root / "benchmarks" / "results" / "separation" / stamp
    (folder / "excerpts").mkdir(parents=True)
    section = {"audio_seconds": audio, "separation_quality": {"voice_leakage": 0.3, "leakage_floor": 0.05, "voice_rms_in_cues_db": -5.0}}
    report = {"mode": "episode", "episode": name, "settings": {"language": "ja"}, "clips": {Path(name).stem: section}}
    (folder / "episode.json").write_text(json.dumps(report) if text is None else text, encoding="utf-8")
    for number in seams if excerpts else ():
        (folder / "excerpts" / f"{Path(name).stem}.background_seam{number}.wav").write_bytes(b"")


def test_the_sheet_puts_both_models_of_the_same_episode_side_by_side_and_marks_the_seam_only_one_has(tmp_path):
    done = run_script(
        tmp_path, "--episode", "episode.mkv", "--only", f"separation-episode,{EPISODE_V2}", FAKE_SEAMS_PLUS="1", FAKE_SEAMS_V2="1 2",
    )

    assert done.returncode == 0, done.stderr
    assert f"listening sheet: docs/benchmarks/{SHEET} (3 rows)" in done.stdout  # the missing row is no excerpt
    rows = sheet_rows(tmp_path)
    assert [(row[0], row[1], row[2]) for row in rows] == [
        ("episode", "bandit-plus", "seam 1"),
        ("episode", "bandit-v2-multi", "seam 1"),
        ("episode", "bandit-plus", "seam 2"),
        ("episode", "bandit-v2-multi", "seam 2"),
    ]
    # the excerpts of the two runs are different files in different run folders: neither can overwrite the other
    assert "20261231T000000Z-episode/excerpts/episode.background_seam1.wav" in rows[0][3]
    assert "20261231T000000Z-episode-bandit-v2/excerpts/episode.background_seam1.wav" in rows[1][3]
    assert rows[2][3].startswith("missing: ") and rows[2][4:7] == ["absent", "absent", "absent"]
    assert "20261231T000000Z-episode-bandit-v2/excerpts/episode.background_seam2.wav" in rows[3][3]
    assert rows[0][4:7] == ["0.200", "0.040", "-4.0"] and rows[0][7:] == ["", "", ""]
    assert "reused, not run again" not in done.stdout  # both models ran: nothing is reused


def test_the_sheet_with_only_the_bandit_plus_episode_has_its_rows_and_no_missing_marker(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", "--only", "separation-episode", FAKE_SEAMS_PLUS="1 2")

    assert done.returncode == 0, done.stderr
    rows = sheet_rows(tmp_path)
    assert [(row[1], row[2]) for row in rows] == [("bandit-plus", "seam 1"), ("bandit-plus", "seam 2")]
    assert not any(row[3].startswith("missing") for row in rows)
    assert "reused" not in done.stdout and "note:" not in done.stdout


def test_the_sheet_with_only_the_bandit_v2_episode_has_its_rows_and_a_note_when_no_earlier_run_exists(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", "--only", EPISODE_V2, FAKE_SEAMS_V2="1 2")

    assert done.returncode == 0, done.stderr
    rows = sheet_rows(tmp_path)
    assert [(row[0], row[1], row[2]) for row in rows] == [("episode", "bandit-v2-multi", "seam 1"), ("episode", "bandit-v2-multi", "seam 2")]
    assert not any(row[3].startswith("missing") for row in rows)
    assert (
        "  note: no earlier default-model run of the same episode with excerpts under benchmarks/results/separation, "
        "so the sheet has no bandit-plus episode rows"
    ) in done.stdout


def test_results_of_different_episodes_are_never_paired_on_the_sheet(tmp_path):
    done = run_script(
        tmp_path, "--episode", "episode.mkv", "--only", f"separation-episode,{EPISODE_V2}",
        FAKE_EPISODE_AUDIO="1422.1", FAKE_EPISODE_AUDIO_V2="900.0", FAKE_SEAMS_PLUS="1", FAKE_SEAMS_V2="1 2",
    )

    assert done.returncode == 0, done.stderr
    rows = sheet_rows(tmp_path)
    assert [(row[1], row[2]) for row in rows] == [
        ("bandit-plus", "seam 1"), ("bandit-v2-multi", "seam 1"), ("bandit-v2-multi", "seam 2"),
    ]
    assert not any(row[3].startswith("missing") for row in rows)  # nothing is compared across the two lengths


def test_a_bandit_v2_episode_run_alone_reuses_the_newest_earlier_bandit_plus_run_of_the_same_episode(tmp_path):
    def earlier(root: Path) -> None:
        earlier_episode(root, "20261201T080000Z", seams=(1, 2))
        earlier_episode(root, "20261205T080000Z", seams=(1, 2))  # the newest of the same episode
        earlier_episode(root, "20261206T080000Z", audio=900.0)  # newer, but another episode: never picked

    done = run_script(tmp_path, "--episode", "episode.mkv", "--only", EPISODE_V2, before=earlier)

    assert done.returncode == 0, done.stderr
    summary = done.stdout[done.stdout.index("== Listening sheet"):]
    reused = "  reused, not run again: benchmarks/results/separation/20261205T080000Z/episode.json (newest earlier bandit-plus run of the same episode"
    assert reused in summary
    assert summary.index(f"listening sheet: docs/benchmarks/{SHEET} (3 rows)") < summary.index(reused) < summary.index("Files written")
    rows = sheet_rows(tmp_path)
    assert [(row[1], row[2]) for row in rows] == [
        ("bandit-plus", "seam 1"), ("bandit-v2-multi", "seam 1"), ("bandit-plus", "seam 2"), ("bandit-v2-multi", "seam 2"),
    ]
    assert rows[3][3].startswith("missing")  # the earlier run has seams 1 and 2, this v2 run only seam 1
    assert rows[0][4:7] == ["0.300", "0.050", "-5.0"]  # the metrics of the reused run's JSON


@pytest.mark.parametrize(
    "earlier",
    [
        pytest.param(lambda root: earlier_episode(root, "20261205T080000Z", audio=900.0), id="another-audio-length"),
        pytest.param(lambda root: earlier_episode(root, "20261205T080000Z", name="other.mkv"), id="another-episode-name"),
        pytest.param(lambda root: earlier_episode(root, "20261205T080000Z", excerpts=False), id="no-excerpt-files"),
        pytest.param(lambda root: earlier_episode(root, "20261205T080000Z", text='{"mode": "episode", "clips": '), id="broken-json"),
        pytest.param(lambda root: earlier_episode(root, "20261205T080000Z", text='{"mode": "episode"}'), id="partial-json"),
        pytest.param(lambda root: earlier_episode(root, "20261231T000001Z"), id="not-earlier-than-this-run"),
    ],
)
def test_an_earlier_episode_run_that_does_not_qualify_is_not_reused_and_nothing_fails(tmp_path, earlier):
    done = run_script(tmp_path, "--episode", "episode.mkv", "--only", EPISODE_V2, before=earlier)

    assert done.returncode == 0, done.stderr
    assert "reused, not run again" not in done.stdout
    assert "  note: no earlier default-model run of the same episode with excerpts under benchmarks/results/separation" in done.stdout
    assert [(row[1], row[2]) for row in sheet_rows(tmp_path)] == [("bandit-v2-multi", "seam 1")]
    assert re.search(rf"^  ok\s+{EPISODE_V2}\s", done.stdout, re.MULTILINE)


def test_a_broken_result_file_of_the_run_itself_does_not_abort_the_script_or_the_sheet(tmp_path):
    def broken(root: Path) -> None:
        # the BandIt Plus run is replaced by a fixture that wrote a truncated JSON; the v2 run is fine
        (root / "scripts" / "bench-separation.sh").write_text(
            FAKE_SEPARATION.replace(
                "echo \"The block is also saved",
                "[[ \" $* \" == *\" --separation-model \"* ]] || printf '{\"mode\": \"episode\", \"clips\": ' >\"$run_dir/episode.json\"\necho \"The block is also saved",
            ),
            encoding="utf-8",
        )

    done = run_script(tmp_path, "--episode", "episode.mkv", "--only", f"separation-episode,{EPISODE_V2}", before=broken)

    assert done.returncode == 0, done.stderr
    assert [(row[1], row[2]) for row in sheet_rows(tmp_path)] == [("bandit-v2-multi", "seam 1")]
    assert re.search(r"^  ok\s+separation-episode\s", done.stdout, re.MULTILINE)


EXTRA_PART = "vad-extra-firered-gpu"


def test_the_firered_extra_part_runs_the_clips_off_and_on_and_no_episode_run(tmp_path):
    done = run_script(tmp_path, "--only", EXTRA_PART, "--episode", "episode.mkv")

    assert done.returncode == 0, done.stderr
    assert re.search(rf"^  ok\s+{EXTRA_PART}\s", done.stdout, re.MULTILINE)
    off, on = calls_of(tmp_path, "bench")
    assert off.startswith("bench --asr-only --preset best --asr-backend transformers --output ") and "--vad-extra" not in off
    assert on.startswith("bench --asr-only --preset best --asr-backend transformers --vad-extra firered --output ")
    names = kept(tmp_path)
    for mode in ("off", "on"):
        assert f"bench_vad-extra-{mode}_{DATE}.md" in names
    assert not [name for name in names if "vad-extra-episode" in name or name.endswith(".json")]  # no episode run, no result JSON
    assert calls_of(tmp_path, "ollama") == []  # --asr-only: nothing translates


def test_the_firered_extra_part_fetches_its_weights_in_the_setup_only_when_it_runs(tmp_path):
    done = run_script(tmp_path, "--only", EXTRA_PART)
    other = run_script(tmp_path / "other", "--only", "batch-spread")
    no_dbz = run_script(tmp_path / "no-dbz", "--only", EXTRA_PART, dbz=False)
    skipped = run_script(tmp_path / "skipped", "--only", EXTRA_PART, SKIP_SETUP="1")

    fetch = "fetch pewpew-syncro-fetch-models --cue-events --only-cue-events"
    assert fetch in calls_of(tmp_path, "fetch")
    lines = (tmp_path / "calls.log").read_text(encoding="utf-8").splitlines()
    assert next(i for i, line in enumerate(lines) if line.startswith(fetch)) < next(i for i, line in enumerate(lines) if line.startswith("bench "))
    assert not [call for call in calls_of(tmp_path / "other", "fetch") if "--cue-events" in call]
    assert not [call for call in calls_of(tmp_path / "no-dbz", "fetch") if "--cue-events" in call]  # skipped part: nothing to fetch
    assert calls_of(tmp_path / "skipped", "fetch") == []
    assert done.returncode == 0 and other.returncode == 0 and no_dbz.returncode == 0 and skipped.returncode == 0


def test_the_firered_extra_part_needs_the_dbz_clip_but_not_the_episode_file(tmp_path):
    no_dbz = run_script(tmp_path / "no-dbz", "--only", EXTRA_PART, "--episode", "episode.mkv", dbz=False)
    no_episode = run_script(tmp_path / "no-episode", "--only", EXTRA_PART)

    assert no_dbz.returncode == 0 and no_episode.returncode == 0
    assert f"{EXTRA_PART} NOT RUN: needs the dbz clip" in no_dbz.stdout
    assert calls_of(tmp_path / "no-dbz", "bench") == [] and not [name for name in kept(tmp_path / "no-dbz") if "vad-extra" in name]
    assert len(calls_of(tmp_path / "no-episode", "bench")) == 2  # the episode run is the part vad-extra-episode now
    assert re.search(rf"^  ok\s+{EXTRA_PART}\s", no_episode.stdout, re.MULTILINE)
    assert calls_of(tmp_path / "no-dbz", "ollama") == []  # a skipped part pulls no model


def test_a_failing_firered_extra_run_fails_only_that_part(tmp_path):
    done = run_script(
        tmp_path, "--only", f"{EXTRA_PART},vad-rescue-gpu", FAKE_FAIL="--vad-extra", FAKE_FAIL_LINE="RuntimeError: GPU went away",
    )

    assert done.returncode == 1
    assert f"{EXTRA_PART} FAILED (exit 1): RuntimeError: GPU went away" in done.stdout.splitlines()
    assert re.search(rf"^  failed\s+{EXTRA_PART}\s.*\(1 of 2 runs ok\)", done.stdout, re.MULTILINE)
    assert re.search(r"^  ok\s+vad-rescue-gpu\s", done.stdout, re.MULTILINE)


def test_the_open_measurements_page_lists_the_firered_extra_part_with_its_command_inputs_and_docs():
    text = DOC.read_text(encoding="utf-8")
    section = text[text.index("### `vad-extra-firered-gpu`") :]
    section = section[: section.index("\n### ", 1)]

    assert "--vad-extra firered" in section and "(#vad-extra-episode)" in section  # the episode run is the part on hold
    assert "needs dbz" in section and "Vegeta-Vs-Goku.mp4" in section
    assert "- **Docs to update.**" in section and "- **Status.** open." in section
    assert "bench_vad-extra-off_<date>.md" in section and "bench_vad-extra-episode_<date>.md" not in section


EPISODE_PART = "vad-extra-episode"


def test_the_firered_episode_run_is_a_part_on_hold_that_needs_the_episode(tmp_path):
    assert listed_parts(tmp_path)[EPISODE_PART] == ("open", "hold")
    (line,) = [line for line in run_script(tmp_path / "listed", "--list").stdout.splitlines() if line.startswith(EPISODE_PART + "\t")]
    assert line.endswith("needs episode")

    default = run_script(tmp_path / "default", "--episode", "episode.mkv")
    assert default.returncode == 0, default.stderr
    assert not any("--vad-extra firered" in call and "--episode" in call for call in calls_of(tmp_path / "default", "bench"))
    assert not re.search(rf"^  ok\s+{EPISODE_PART}\s", default.stdout, re.MULTILINE)
    assert f"bench_{EPISODE_PART}_{DATE}.md" not in kept(tmp_path / "default")


def test_the_firered_episode_run_runs_with_its_option_and_keeps_its_json_when_asked_for(tmp_path):
    by_name = run_script(tmp_path / "only", "--only", EPISODE_PART, "--episode", "episode.mkv")
    by_flag = run_script(tmp_path / "flag", "--include-hold", "--skip", "separation-clips-bandit-v2,separation-episode", "--episode", "episode.mkv")

    assert by_name.returncode == 0, by_name.stderr
    (call,) = calls_of(tmp_path / "only", "bench")
    assert call.startswith("bench --episode episode.mkv --preset best --asr-backend transformers --vad-extra firered --output ")
    assert "--asr-only" not in call  # the episode runtime is the whole pipeline, as the 346.0 s of the alpha run
    assert f"bench_{EPISODE_PART}_{DATE}.md" in kept(tmp_path / "only") and f"bench_{EPISODE_PART}_{DATE}.json" in kept(tmp_path / "only")
    assert calls_of(tmp_path / "only", "ollama") == ["ollama pull qwen3.5:9b"]  # the episode run translates, with preset best
    assert "fetch pewpew-syncro-fetch-models --cue-events --only-cue-events" in calls_of(tmp_path / "only", "fetch")
    assert re.search(rf"^  ok\s+{EPISODE_PART}\s", by_flag.stdout, re.MULTILINE)


def test_a_failing_firered_episode_run_fails_only_that_part_and_without_the_file_it_is_skipped(tmp_path):
    failed = run_script(
        tmp_path / "failed", "--only", f"{EPISODE_PART},vad-rescue-gpu", "--episode", "episode.mkv", FAKE_FAIL="--episode",
        FAKE_FAIL_LINE="RuntimeError: GPU went away",
    )
    no_episode = run_script(tmp_path / "none", "--only", EPISODE_PART)

    assert failed.returncode == 1
    assert f"{EPISODE_PART} FAILED (exit 1): RuntimeError: GPU went away" in failed.stdout.splitlines()
    assert re.search(r"^  ok\s+vad-rescue-gpu\s", failed.stdout, re.MULTILINE)
    assert f"{EPISODE_PART} NOT RUN: needs the episode file: run the script again with --episode FILE" in no_episode.stdout
    assert calls_of(tmp_path / "none", "bench") == []


def test_the_open_measurements_page_holds_the_firered_episode_run_citing_the_cpu_verdict_with_a_real_anchor():
    text = DOC.read_text(encoding="utf-8")
    section = text[text.index("### `vad-extra-episode`") :]
    section = section[: section.index("\n### ", 1)]
    anchor = "vad-sweep.md#extra-speech-pass-fireredvad-experimental"

    assert "--vad-extra firered" in section and "--episode FILE" in section and "about 350 s" in section
    assert "on hold" in section and "not met" in section and anchor in section
    assert "bench_vad-extra-episode_<date>.md" in section and "- **Docs to update.**" in section and "- **Status.** open, **on hold**" in section
    assert re.search(r"^\| \[`vad-extra-episode`\]\(#vad-extra-episode\).*\| on hold \|", text, re.MULTILINE)
    sweep = (ROOT / "docs" / "benchmarks" / "vad-sweep.md").read_text(encoding="utf-8")
    heading = re.search(r"^## (Extra speech pass: FireRedVAD \(experimental\))$", sweep, re.MULTILINE)
    assert heading is not None  # the anchor is that heading in GitHub's form: lower case, no punctuation, dashes
    assert re.sub(r"[^a-z0-9 -]", "", heading.group(1).lower()).replace(" ", "-") == anchor.split("#")[1]
    verdict = sweep[heading.end() :]
    assert "**Verdict against the aim: not met, the default stays off.**" in verdict[: verdict.index("\n## ")]


SHARED_OFF = "vad-rescue-gpu,vad-extra-firered-gpu"  # the "off" run of both parts is the same command


def block_of(tmp_path: Path, mode: str) -> str:
    return (tmp_path / "repo" / "docs" / "benchmarks" / f"bench_{mode}_{DATE}.md").read_text(encoding="utf-8")


def test_two_parts_with_the_same_command_run_it_once_and_the_second_keeps_a_copy_of_the_block_and_the_status(tmp_path):
    done = run_script(tmp_path, "--only", SHARED_OFF)

    assert done.returncode == 0, done.stderr
    bench = calls_of(tmp_path, "bench")
    assert len(bench) == 3  # one "off" run, the rescue "on" run and the extra "on" run: the second "off" is not run again
    assert sum("--vad-rescue-threshold" not in call and "--vad-extra" not in call for call in bench) == 1
    names = kept(tmp_path)
    assert f"bench_vad-rescue-off_{DATE}.md" in names and f"bench_vad-extra-off_{DATE}.md" in names  # both parts keep their file
    # the copy is the block of the run that happened, under the name of the part that did not run it
    assert block_of(tmp_path, "vad-extra-off") == block_of(tmp_path, "vad-rescue-off")
    assert "vad-rescue-off.json" in block_of(tmp_path, "vad-extra-off") and "status: ok" in block_of(tmp_path, "vad-extra-off")
    assert re.search(r"^  ok\s+vad-rescue-gpu\s.*2 runs$", done.stdout, re.MULTILINE)
    assert "reused from" not in summary_line(done, "vad-rescue-gpu")  # the first part ran it
    assert "reused from vad-rescue-gpu (vad-rescue-off)" in summary_line(done, "vad-extra-firered-gpu")
    row = summary_row(summary_file(tmp_path), "vad-extra-firered-gpu")
    assert row[1] == "ok" and "reused from vad-rescue-gpu (vad-rescue-off)" in row[3]
    assert "vad-extra-off: the same command as vad-rescue-off of vad-rescue-gpu, not run again" in done.stderr


def test_a_copied_block_is_redacted_like_the_block_it_was_copied_from(tmp_path):
    done = run_script(tmp_path, "--only", SHARED_OFF)

    assert done.returncode == 0, done.stderr
    copy = block_of(tmp_path, "vad-extra-off")
    assert "cache: <cache>/pewpew/model.bin" in copy and "other: <home>/work/file" in copy
    assert "alice" not in copy and str(tmp_path) not in copy and "/home/someoneelse" not in copy
    assert f"bench_vad-extra-off_{DATE}.md (3 lines with a path prefix redacted)" in done.stdout  # counted for the copy too


def test_a_part_that_reuses_a_failed_command_is_failed_too_with_the_crash_block_and_the_error_line(tmp_path):
    done = run_script(tmp_path, "--only", SHARED_OFF, FAKE_FAIL="vad-rescue-off.json", FAKE_FAIL_LINE="RuntimeError: GPU went away")

    assert done.returncode == 1
    assert len(calls_of(tmp_path, "bench")) == 3  # a failed command is not run again either
    for part in ("vad-rescue-gpu", "vad-extra-firered-gpu"):
        assert f"{part} FAILED (exit 1): RuntimeError: GPU went away" in done.stdout.splitlines()
        assert re.search(rf"^  failed\s+{part}\s.*\(1 of 2 runs ok\)", done.stdout, re.MULTILINE)
    assert "reused from vad-rescue-gpu (vad-rescue-off)" in summary_line(done, "vad-extra-firered-gpu")
    assert "status: CRASHED" in block_of(tmp_path, "vad-extra-off")
    assert summary_row(summary_file(tmp_path), "vad-extra-firered-gpu")[1:3] == ["failed", "1"]


def test_a_part_alone_runs_its_own_command_and_a_command_shared_with_an_earlier_part_is_reused_in_default_order(tmp_path):
    alone = run_script(tmp_path / "alone", "--only", "vad-extra-firered-gpu")
    first = run_script(tmp_path / "first", "--only", "asr-split-gaps-gpu,vad-extra-firered-gpu")

    assert alone.returncode == 0 and first.returncode == 0
    assert len(calls_of(tmp_path / "alone", "bench")) == 2 and "reused from" not in alone.stdout
    # the extra pass "off" is the command of split-off-run1, which runs first: 4 split runs + the extra "on" run
    assert len(calls_of(tmp_path / "first", "bench")) == 5
    assert "reused from asr-split-gaps-gpu (split-off-run1)" in summary_line(first, "vad-extra-firered-gpu")


def test_a_run_marked_repeat_runs_its_command_again_and_says_nothing_of_a_reuse(tmp_path):
    done = run_script(tmp_path, "--only", "asr-split-gaps-gpu")

    assert done.returncode == 0, done.stderr
    bench = calls_of(tmp_path, "bench")
    assert len(bench) == 4  # run1 and run2 of each pass: the run2 commands are the same words but a deliberate repeat
    assert sum("--asr-split-at-gaps" not in call for call in bench) == 2 and sum("--asr-split-at-gaps" in call for call in bench) == 2
    assert "reused from" not in done.stdout and "not run again" not in done.stderr
    for mode in ("split-off-run1", "split-off-run2", "split-on-run1", "split-on-run2"):
        assert f"bench_{mode}_{DATE}.md" in kept(tmp_path)
    assert "split-off-run1.json" in block_of(tmp_path, "split-off-run1") and "split-off-run2.json" in block_of(tmp_path, "split-off-run2")


def test_a_later_part_reuses_the_first_run_and_not_the_repeat(tmp_path):
    done = run_script(tmp_path, "--only", "asr-split-gaps-gpu,vad-rescue-gpu")

    assert done.returncode == 0, done.stderr
    assert len(calls_of(tmp_path, "bench")) == 5  # 4 of the split part and the rescue "on"; the rescue "off" is reused
    assert "reused from asr-split-gaps-gpu (split-off-run1)" in summary_line(done, "vad-rescue-gpu")
    assert "split-off-run1.json" in block_of(tmp_path, "vad-rescue-off")  # not the block of split-off-run2


def table_rows() -> list[list[str]]:
    """The rows of PART_TABLE in the script: id, group, status, needs, save, mode, repeat, command."""
    return [line.strip().strip('"').split("|", 7) for line in SCRIPT.read_text(encoding="utf-8").splitlines() if re.match(r'^  "[a-z0-9-]+\|', line)]


def test_the_repeat_column_marks_the_run2_of_each_pair_and_only_the_deliberately_shared_commands_are_reused():
    rows = table_rows()
    assert all(len(row) == 8 and row[6] in ("-", "repeat") for row in rows)
    assert {row[5] for row in rows if row[6] == "repeat"} == {"split-off-run2", "split-on-run2", "vad-pad-30-run2", "vad-pad-200-run2"}
    first: dict[str, str] = {}
    reused = set()
    for _, _, _, _, save, mode, repeat, command in rows:
        if save == "none":
            continue  # a preparation step (pull, fetch), never reused
        if command in first and repeat != "repeat":
            reused.add(mode)
        first.setdefault(command, mode)
    # the same words without {OUT}: vad-rescue-off and vad-extra-off repeat split-off-run1 on purpose, nothing else does by accident
    assert reused == {"vad-rescue-off", "vad-extra-off"}
    for _, _, _, _, save, mode, repeat, command in rows:
        if repeat == "repeat":
            assert command in first and first[command] != mode, mode  # a repeat of a command that an earlier row has


def test_the_open_measurements_page_names_the_shared_command_and_the_deliberate_repeat():
    text = DOC.read_text(encoding="utf-8")

    assert "One command runs once." in text and "reused from <part> (<mode>)" in text
    assert "`split-off-run1`" in text and "`vad-rescue-off`" in text and "`vad-extra-off`" in text
    assert "Deliberate repeats." in text and "`split-off-run2`" in text and "`repeat` column" in text


CUE_PART = "cue-events-dbz"
STEM_DIR = "benchmarks/results/cue-events-stems"  # `cue_events --stems DIR` reads `<DIR>/<clip>.voice.wav`
STEM_FILE = "dbz-goku-vs-vegeta.voice.wav"


def test_the_cue_events_part_is_open_in_the_asr_group_and_needs_only_the_dbz_clip(tmp_path):
    assert listed_parts(tmp_path)[CUE_PART] == ("open", "asr")
    done = run_script(tmp_path / "listed", "--list")
    (line,) = [line for line in done.stdout.splitlines() if line.startswith(CUE_PART + "\t")]
    assert line.endswith("needs dbz")


def test_the_cue_events_part_runs_the_analysis_on_the_dbz_clip_only_on_the_cpu_and_keeps_its_table(tmp_path):
    done = run_script(tmp_path, "--only", CUE_PART)

    assert done.returncode == 0, done.stderr
    (call,) = calls_of(tmp_path, "cue")
    # no GPU is visible to it; the stem the part made for this clip is passed with --stems (see the stem tests below)
    assert call == f"cue --clips dbz-goku-vs-vegeta --stems {STEM_DIR} [CUDA_VISIBLE_DEVICES= HIP_VISIBLE_DEVICES=]"
    assert calls_of(tmp_path, "bench") == [] and calls_of(tmp_path, "ollama") == []  # no ASR, no translation
    assert "uv run --extra rocm pewpew-syncro-cue-events" in done.stderr  # in the app environment, whose extra lists fireredvad
    name = f"bench_cue-events-dbz_{DATE}.md"
    assert name in kept(tmp_path)
    text = (tmp_path / "repo" / "docs" / "benchmarks" / name).read_text(encoding="utf-8")
    assert text.startswith("# Cue events\n") and "| 3 | a line from <cache>/x | speech |" in text  # whole table, redacted
    assert "alice" not in text and "Note:" not in text  # the notes of stderr are not part of the table
    assert f"----- {name} -----" in done.stdout  # in the paste block
    assert re.search(rf"^  ok\s+{CUE_PART}\s.*the table is kept as {re.escape(name)}", done.stdout, re.MULTILINE)
    assert f"{name} (1 lines with a path prefix redacted)" in done.stdout


def test_the_cue_events_part_fetches_the_weights_once_with_the_other_firered_part(tmp_path):
    alone = run_script(tmp_path / "alone", "--only", CUE_PART)
    both = run_script(tmp_path / "both", "--only", f"{CUE_PART},{EXTRA_PART}", "--episode", "episode.mkv")
    other = run_script(tmp_path / "other", "--only", "batch-spread")

    fetch = "fetch pewpew-syncro-fetch-models --cue-events --only-cue-events"
    assert alone.returncode == 0 and both.returncode == 0 and other.returncode == 0
    assert calls_of(tmp_path / "alone", "fetch").count(fetch) == 1
    assert calls_of(tmp_path / "both", "fetch").count(fetch) == 1
    assert fetch not in calls_of(tmp_path / "other", "fetch")


def test_the_cue_events_part_adds_the_cue_events_extra_only_without_an_app_extra(tmp_path):
    cpu = run_script(tmp_path / "cpu", "--only", CUE_PART, SEPARATION_EXTRA="cpu")
    gpu = run_script(tmp_path / "gpu", "--only", CUE_PART)

    assert cpu.returncode == 0 and gpu.returncode == 0
    assert "uv sync --extra cue-events" in "\n".join(calls_of(tmp_path / "cpu", "uv"))
    assert "uv run --extra cue-events pewpew-syncro-cue-events" in cpu.stderr
    assert not [call for call in calls_of(tmp_path / "gpu", "uv") if "--extra cue-events" in call]  # rocm lists fireredvad itself


def test_the_cue_events_part_is_skipped_without_the_dbz_clip(tmp_path):
    done = run_script(tmp_path, "--only", CUE_PART, dbz=False)

    assert done.returncode == 0
    assert f"{CUE_PART} NOT RUN: needs the dbz clip" in done.stdout
    assert calls_of(tmp_path, "cue") == [] and calls_of(tmp_path, "fetch") == [fetch for fetch in calls_of(tmp_path, "fetch") if "--cue-events" not in fetch]
    assert not [name for name in kept(tmp_path) if "cue-events" in name]


def test_a_cue_events_run_without_a_table_fails_only_that_part(tmp_path):
    done = run_script(tmp_path, "--only", f"{CUE_PART},batch-spread", FAKE_CUE_FAIL="1")

    assert done.returncode == 1
    assert f"{CUE_PART} FAILED (exit 1): No clip was analysed: no report written." in done.stdout.splitlines()
    assert re.search(r"^  ok\s+batch-spread\s", done.stdout, re.MULTILINE)
    assert not [name for name in kept(tmp_path) if "cue-events" in name and "summary" not in name]


STEM_CALL = (
    "clipstem -m pewpew_syncro.benchmarks.clip_stem --clip dbz-goku-vs-vegeta --separation-model bandit-v2-multi "
    f"--separation-extra rocm --inference-batch-size 1 --out {STEM_DIR} [CUDA_VISIBLE_DEVICES=unset]"
)
BANDIT_V2_FETCH = "fetch pewpew-syncro-fetch-models --separation-model bandit-v2-multi --only-separation"


def keep_stem(model: str = "bandit-v2-multi", video_sha: str = DBZ_SHA, stem: bytes = b"kept stem audio", sidecar_stem: bytes | None = None):
    """A `before` hook: a kept stem of the dbz clip with its sidecar as `clip_stem` writes it (`sidecar_stem`: the bytes it hashed)."""

    def write(root: Path) -> None:
        folder = root / STEM_DIR
        folder.mkdir(parents=True)
        (folder / STEM_FILE).write_bytes(stem)
        recorded = hashlib.sha256(stem if sidecar_stem is None else sidecar_stem).hexdigest()
        record = {
            "clip": "dbz-goku-vs-vegeta", "separation_model": model, "stem_sha256": recorded, "video_sha256": video_sha,
            "inference_batch_size": 1,
        }
        (folder / "dbz-goku-vs-vegeta.voice.json").write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")

    return write


def cue_call(tmp_path: Path) -> str:
    (call,) = calls_of(tmp_path, "cue")
    return call


def test_a_kept_bandit_v2_stem_of_the_current_clip_is_reused_and_nothing_is_separated(tmp_path):
    done = run_script(tmp_path, "--only", CUE_PART, before=keep_stem())

    assert done.returncode == 0, done.stderr
    assert calls_of(tmp_path, "clipstem") == [] and calls_of(tmp_path, "separation") == []  # no separation call at all
    assert BANDIT_V2_FETCH not in calls_of(tmp_path, "fetch")  # its weights are not needed either
    assert cue_call(tmp_path).startswith(f"cue --clips dbz-goku-vs-vegeta --stems {STEM_DIR} ")
    assert (tmp_path / "repo" / STEM_DIR / STEM_FILE).read_bytes() == b"kept stem audio"
    assert re.search(rf"^  ok\s+{CUE_PART}\s.*voice stem reused \(bandit-v2-multi, ", done.stdout, re.MULTILINE)


@pytest.mark.parametrize(
    "stem_kept",
    [
        pytest.param(keep_stem(model="bandit-plus"), id="a BandIt Plus stem"),
        pytest.param(keep_stem(video_sha="0" * 64), id="a stem of other audio (another video)"),
        pytest.param(keep_stem(sidecar_stem=b"another stem"), id="a stem that changed since it was written"),
    ],
)
def test_a_kept_stem_of_another_model_or_other_audio_is_not_used_and_a_new_one_is_made(tmp_path, stem_kept):
    done = run_script(tmp_path, "--only", CUE_PART, before=stem_kept)

    assert done.returncode == 0, done.stderr
    assert calls_of(tmp_path, "clipstem") == [STEM_CALL]
    assert (tmp_path / "repo" / STEM_DIR / STEM_FILE).read_bytes() == b"voice stem audio"  # the made one replaced it
    assert cue_call(tmp_path).startswith(f"cue --clips dbz-goku-vs-vegeta --stems {STEM_DIR} ")


def test_without_a_kept_stem_only_the_dbz_clip_is_separated_once_with_bandit_v2_and_batch_size_1(tmp_path):
    done = run_script(tmp_path, "--only", CUE_PART)

    assert done.returncode == 0, done.stderr
    assert calls_of(tmp_path, "clipstem") == [STEM_CALL]  # one call, one clip, the model and the batch size of the brief
    assert calls_of(tmp_path, "separation") == [] and calls_of(tmp_path, "bench") == []  # not the clip series
    lines = (tmp_path / "calls.log").read_text(encoding="utf-8").splitlines()
    assert lines.index(BANDIT_V2_FETCH) < lines.index(STEM_CALL) < lines.index(cue_call(tmp_path))  # weights, stem, then the table
    assert cue_call(tmp_path).startswith(f"cue --clips dbz-goku-vs-vegeta --stems {STEM_DIR} ")
    assert (tmp_path / "repo" / STEM_DIR / STEM_FILE).is_file()
    assert re.search(rf"^  ok\s+{CUE_PART}\s.*voice stem made \(bandit-v2-multi, batch size 1, ", done.stdout, re.MULTILINE)
    assert "uv run --extra rocm python -m pewpew_syncro.benchmarks.clip_stem" in done.stderr


def test_the_stem_does_not_depend_on_the_bandit_v2_clip_part_and_fetches_the_weights_once(tmp_path):
    both = run_script(tmp_path, "--only", f"{CUE_PART},separation-clips-bandit-v2")

    assert both.returncode == 0, both.stderr
    assert calls_of(tmp_path, "fetch").count(BANDIT_V2_FETCH) == 1
    assert calls_of(tmp_path, "clipstem") == [STEM_CALL]
    assert calls_of(tmp_path, "separation") == [BANDIT_V2_CALL]  # the clip series ran by its own choice, not for the stem


def test_the_stem_folder_is_git_ignored_and_holds_the_layout_of_cue_events(tmp_path):
    git = shutil.which("git")
    if git is None:
        pytest.skip("git is not available")
    done = run_script(tmp_path, "--only", CUE_PART)
    assert done.returncode == 0, done.stderr
    stem_dir = cue_call(tmp_path).split("--stems ")[1].split(" ")[0]

    checked = subprocess.run([git, "check-ignore", "-v", f"{stem_dir}/{STEM_FILE}"], cwd=ROOT, capture_output=True, text=True, check=False)

    assert checked.returncode == 0, checked.stdout + checked.stderr  # git names the rule that ignores the stem
    assert (tmp_path / "repo" / stem_dir / STEM_FILE).is_file()  # `<stems dir>/<clip>.voice.wav`, as cue_events expects


def test_when_no_stem_can_be_made_the_part_runs_without_stems_with_n_a_and_the_reason_and_the_next_part_runs(tmp_path):
    done = run_script(tmp_path, "--only", f"{CUE_PART},batch-spread", FAKE_STEM_FAIL="1")

    assert done.returncode == 0, done.stderr
    assert cue_call(tmp_path) == "cue --clips dbz-goku-vs-vegeta [CUDA_VISIBLE_DEVICES= HIP_VISIBLE_DEVICES=]"  # as before: no --stems
    reason = "stem values n/a, no voice stem: Error: the voice separation failed: out of memory"
    assert re.search(rf"^  ok\s+{CUE_PART}\s.*the table is kept as bench_cue-events-dbz_{DATE}.md; {re.escape(reason)}", done.stdout, re.MULTILINE)
    assert re.search(r"^  ok\s+batch-spread\s", done.stdout, re.MULTILINE)  # the next part ran
    assert f"bench_cue-events-dbz_{DATE}.md" in kept(tmp_path)  # the mix values are kept all the same
    assert reason in summary_file(tmp_path)  # and the summary file names it
    assert "FAILED" not in done.stdout and "NOT RUN" not in done.stdout


def test_a_stem_step_that_writes_no_sidecar_is_no_stem_and_the_part_runs_without_stems(tmp_path):
    done = run_script(tmp_path, "--only", CUE_PART, FAKE_STEM_NO_SIDECAR="1")

    assert done.returncode == 0, done.stderr
    assert "--stems" not in cue_call(tmp_path)
    assert f"stem values n/a, no voice stem: the stem step wrote no valid stem and sidecar in {STEM_DIR}" in done.stdout


def test_no_stem_step_runs_without_the_dbz_clip_or_when_the_part_is_not_selected(tmp_path):
    without = run_script(tmp_path / "without", "--only", CUE_PART, dbz=False)
    other = run_script(tmp_path / "other", "--only", "batch-spread")

    assert without.returncode == 0 and other.returncode == 0
    assert calls_of(tmp_path / "without", "clipstem") == [] and calls_of(tmp_path / "other", "clipstem") == []
    assert BANDIT_V2_FETCH not in calls_of(tmp_path / "without", "fetch") + calls_of(tmp_path / "other", "fetch")


def test_the_list_shows_the_cue_events_part_open_with_the_reason_that_only_the_stem_values_are_open(tmp_path):
    done = run_script(tmp_path, "--list")

    assert done.returncode == 0, done.stderr
    (line,) = [line for line in done.stdout.splitlines() if line.startswith(CUE_PART + "\t")]
    assert line == f"{CUE_PART}\tgroup asr\tstatus open\tneeds dbz"
    assert f"{CUE_PART}: open only for the stem values" in done.stderr
    assert "no kept block has the lines `lost on the mix / recovered on the stem (speech|vocalization)`" in done.stderr
    assert "bandit-v2-multi voice stem of dbz-goku-vs-vegeta (batch size 1)" in done.stderr


# The script and the two Python commands it connects, run for real with fakes only at the process boundary: `uv`, the weights
# fetch and the two models (the separation step, Silero, FireRedVAD) and ffmpeg. The fake `python -m ...clip_stem` and the fake
# `pewpew-syncro-cue-events` run the real `clip_stem.main` and `cue_events.main` through this driver.
LINK_DRIVER = """
import dataclasses
import sys
from pathlib import Path

import numpy as np
import soundfile

from pewpew_syncro.benchmarks import clip_stem, cue_events

RATE = cue_events.SAMPLE_RATE
clip_stem.CLIPS_DIR = cue_events.CLIPS_DIR = Path("benchmarks/clips")
LOOKED_AT = Path("looked-at-stems.txt")


class Step:  # the separation step: writes a voice stem where the pipeline would
    def __init__(self, worker_args=()):
        self.worker_args = list(worker_args)

    def run(self, context):
        context.config.voice_path.write_bytes(b"voice stem")
        return dataclasses.replace(context, artifacts={"voice": context.config.voice_path})


def extract(ffmpeg, source, wav, language=None):  # ffmpeg: a mix gives ones, a stem twos; a stem that is not a file fails
    assert source.is_file(), f"no file {source}"
    if source.name.endswith(cue_events.STEM_SUFFIX):
        LOOKED_AT.write_text(source.as_posix() + "\\n", encoding="utf-8")
    wav.parent.mkdir(parents=True, exist_ok=True)
    soundfile.write(str(wav), np.full(10 * RATE, 2 if source.name.endswith(cue_events.STEM_SUFFIX) else 1, dtype=np.int16), RATE, subtype="PCM_16")


class Vad:  # the mix has one window (cue 5), the stem finds windows in cues 1, 3 and 4; a 0.9 chunk at 0.32 s on the stem
    def analyze(self, audio):
        if int(round(float(audio[0]) * 32768)) == 2:
            probabilities = [0.1] * 320
            probabilities[10] = 0.9
            return [(0.2, 0.8), (4.2, 4.8), (6.2, 6.8), (8.0, 9.0)], probabilities
        return [(8.0, 9.0)], [0.05] * 320


class Events:
    def label(self, samples):
        return {}


clip_stem.SeparateVoice = Step
cue_events.check_ffmpeg = lambda: "ffmpeg"
cue_events.extract_16k = extract
cue_events.SileroVad = Vad
cue_events.FireRedEvents = lambda weights: Events()
cue_events.ensure_weights = lambda: None
mode, words = sys.argv[1], sys.argv[2:]
sys.exit(clip_stem.main(words[2:]) if mode == "stem" else cue_events.main(words))  # words[:2] is `-m module`
"""

LINK_ANNOTATION = (
    "cue\tstart_s\tend_s\tkind\ttext\n"
    "1\t0.0\t1.0\tspeech\ta\n2\t2.0\t3.0\tspeech\tb\n3\t4.0\t5.0\tvocalization\tc\n"
    "4\t6.0\t7.0\tvocalization\td\n5\t8.0\t9.0\tspeech\te\n"
)


def local_clip_with_annotation(root: Path) -> None:
    folder = root / "benchmarks" / "clips" / "dbz-goku-vs-vegeta"
    source = {"file": "Vegeta-Vs-Goku.mp4", "sha256": DBZ_SHA}
    (folder / "metadata.json").write_text(json.dumps({"local_only": True, "source": source}), encoding="utf-8")
    (folder / "vocalizations.tsv").write_text(LINK_ANNOTATION, encoding="utf-8")


def run_linked(tmp_path: Path, **env: str):
    driver = tmp_path / "link_driver.py"
    driver.parent.mkdir(parents=True, exist_ok=True)
    driver.write_text(LINK_DRIVER, encoding="utf-8")
    return run_script(
        tmp_path, "--only", CUE_PART, before=local_clip_with_annotation, LINK_DRIVER=str(driver), LINK_PYTHON=sys.executable, **env
    )


def list_again(tmp_path: Path):
    """`--list` in the repository the run left behind, with the block that the run kept."""
    environment = {"PATH": str(tmp_path / "tools"), "HOME": str(tmp_path / "home" / "alice"), "FOUNDER_MEASURE_DATE": DATE}
    return subprocess.run(
        [BASH, "scripts/founder-measure.sh", "--list"], cwd=tmp_path / "repo", env=environment, capture_output=True, text=True,
        check=False,
    )


def test_the_stem_the_script_makes_is_the_one_cue_events_reads_and_its_recovered_lines_are_the_ones_list_looks_for(tmp_path):
    done = run_linked(tmp_path)

    assert done.returncode == 0, done.stderr
    assert calls_of(tmp_path, "clipstem") == [STEM_CALL]  # the stem was made by the real clip_stem, for this one clip
    root = tmp_path / "repo"
    assert (root / STEM_DIR / STEM_FILE).read_bytes() == b"voice stem"
    assert (root / "looked-at-stems.txt").read_text(encoding="utf-8").strip() == f"{STEM_DIR}/{STEM_FILE}"  # what cue_events opened
    block = (root / "docs" / "benchmarks" / f"bench_cue-events-dbz_{DATE}.md").read_text(encoding="utf-8")
    assert "| Silero max p (stem) | window found (stem) |" in block
    assert "| 1 | a | speech | none | none | 0.05 | 0.90 | yes |" in block  # cue 1: the 0.9 chunk and a window on the stem
    assert "| 2 | b | speech | none | none | 0.05 | 0.10 | no |" in block
    assert "\nlost on the mix / recovered on the stem (speech): 2 / 1\n" in block  # cues 1 and 2 lost on the mix, cue 1 found
    assert "\nlost on the mix / recovered on the stem (vocalization): 2 / 2\n" in block
    listed = list_again(tmp_path)
    assert listed.returncode == 0, listed.stderr
    assert f"{CUE_PART}: the stem values are kept in docs/benchmarks/bench_cue-events-dbz_{DATE}.md" in listed.stderr


def test_without_a_stem_the_real_cue_events_prints_no_recovered_lines_and_list_says_the_stem_values_are_open(tmp_path):
    done = run_linked(tmp_path, FAKE_STEM_FAIL="1")

    assert done.returncode == 0, done.stderr
    assert "--stems" not in cue_call(tmp_path)
    block = (tmp_path / "repo" / "docs" / "benchmarks" / f"bench_cue-events-dbz_{DATE}.md").read_text(encoding="utf-8")
    assert "recovered on the stem" not in block and "window found (stem)" not in block
    listed = list_again(tmp_path)
    assert f"{CUE_PART}: open only for the stem values" in listed.stderr


RECOVERED_LINES = (
    "lost on the mix / recovered on the stem (speech): 3 / 2\n"
    "lost on the mix / recovered on the stem (vocalization): 6 / 4\n"
)


def kept_block(text: str):
    def write(root: Path) -> None:
        (root / "docs" / "benchmarks" / "bench_cue-events-dbz_20261215.md").write_text("# Cue events\n\n" + text, encoding="utf-8")

    return write


@pytest.mark.parametrize(
    ("text", "answered"),
    [
        pytest.param("no stem lines here\n", False, id="the recorded mix-only block"),
        pytest.param(RECOVERED_LINES.replace("3 / 2", "3 / n/a"), False, id="a block whose recovery is n/a"),
        pytest.param(RECOVERED_LINES.split("\n")[0] + "\n", False, id="only one of the two lines"),
        pytest.param(RECOVERED_LINES, True, id="both recovered lines"),
    ],
)
def test_the_list_reason_follows_the_kept_block_and_the_status_column_stays_that_of_the_table(tmp_path, text, answered):
    done = run_script(tmp_path, "--list", before=kept_block(text))

    assert done.returncode == 0, done.stderr
    assert f"{CUE_PART}\tgroup asr\tstatus open\tneeds dbz" in done.stdout.splitlines()
    if answered:
        assert f"{CUE_PART}: the stem values are kept in docs/benchmarks/bench_cue-events-dbz_20261215.md" in done.stderr
    else:
        assert f"{CUE_PART}: open only for the stem values" in done.stderr


def test_the_open_measurements_page_lists_the_cue_events_part_with_its_command_inputs_and_docs():
    text = DOC.read_text(encoding="utf-8")
    section = text[text.index(f"### `{CUE_PART}`") :]
    section = section[: section.index("\n### ", 1)]

    assert "pewpew-syncro-cue-events --clips dbz-goku-vs-vegeta" in section and "CPU only" in section
    assert "needs dbz" in section.lower() and "Vegeta-Vs-Goku.mp4" in section
    assert "bench_cue-events-dbz_<date>.md" in section and "vocalizations.md" in section
    assert "- **Status.** open." in section and "- **Docs to update.**" in section


def test_the_vocalizations_page_says_the_dbz_number_comes_from_the_cue_events_part_and_names_its_kept_block():
    """The founder run of 2026-12-15 answered the part, so the page names the part and the kept block, not "stays open"."""
    text = (ROOT / "docs" / "benchmarks" / "vocalizations.md").read_text(encoding="utf-8")
    section = text[text.index("### `dbz-goku-vs-vegeta`") :]
    section = section[: section.index("\n### ", 1)]

    assert CUE_PART in section and "open-measurements.md#cue-events-dbz" in section
    assert "Answered by the founder run" in section and "bench_cue-events-dbz_20261215.md" in section
    assert "stays open until" not in section


DUB_PART = "dub-timing-episode"
EPISODE_DE_SRT = "benchmarks/results/separation/20261231T000000Z-episode/episode-best/episode.de.srt"


def dub_calls(tmp_path: Path) -> list[str]:
    return calls_of(tmp_path, "dubtiming")


def test_the_dub_timing_part_is_open_in_the_asr_group_and_needs_the_episode(tmp_path):
    assert listed_parts(tmp_path)[DUB_PART] == ("open", "asr")
    done = run_script(tmp_path / "listed", "--list")
    (line,) = [line for line in done.stdout.splitlines() if line.startswith(DUB_PART + "\t")]
    assert line.endswith("needs episode")


def test_the_dub_timing_part_runs_on_the_cpu_on_the_episode_de_srt_after_the_episode_part_and_keeps_a_redacted_block(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", "--only", f"separation-episode,{DUB_PART}")

    assert done.returncode == 0, done.stderr
    (call,) = dub_calls(tmp_path)
    match = re.fullmatch(
        rf"dubtiming -m pewpew_syncro\.benchmarks\.dub_timing {re.escape(EPISODE_DE_SRT)} --top 10 "
        r"--output (\S+dub-timing-episode\.md) --json (\S+dub-timing-episode\.json) "
        r"\[CUDA_VISIBLE_DEVICES= HIP_VISIBLE_DEVICES=\]",  # no GPU is visible to it
        call,
    )
    assert match, call
    assert "uv run --extra rocm python -m pewpew_syncro.benchmarks.dub_timing" in done.stderr  # in the app environment
    assert all("founder-measure" in path for path in match.groups())  # the raw files stay in the git-ignored results folder
    assert [call.split()[0] for call in (tmp_path / "calls.log").read_text(encoding="utf-8").splitlines() if call.split()[0] in ("separation", "dubtiming")] == ["separation", "dubtiming"]
    name = f"bench_dub-timing-episode_{DATE}.md"
    assert name in kept(tmp_path)
    text = (tmp_path / "repo" / "docs" / "benchmarks" / name).read_text(encoding="utf-8")
    assert text.startswith("# Dub timing\n") and "| episode.de.srt | 2 | 0.50 |" in text
    assert "Read from <cache>/pewpew/episode and <repo>/" in text  # home, cache and repository prefixes are placeholders
    assert "alice" not in text and "/home/" not in text
    assert f"----- {name} -----" in done.stdout
    assert re.search(rf"^  ok\s+{DUB_PART}\s.*{re.escape(EPISODE_DE_SRT)}.*kept as {re.escape(name)}", done.stdout, re.MULTILINE)
    assert f"{name} (1 lines with a path prefix redacted)" in done.stdout or f"{name} (2 lines with a path prefix redacted)" in done.stdout
    assert summary_row(summary_file(tmp_path), DUB_PART)[1] == "ok"
    assert calls_of(tmp_path, "bench") == []  # no GPU bench ran for it


def test_the_dub_timing_part_is_skipped_with_its_reason_when_the_episode_run_left_no_de_srt(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", "--only", f"separation-episode,{DUB_PART},batch-spread", FAKE_NO_DE_SRT="1")

    assert done.returncode == 0, done.stderr  # a missing de.srt never fails the script
    assert dub_calls(tmp_path) == []
    (not_run,) = [line for line in done.stdout.splitlines() if line.startswith(f"{DUB_PART} NOT RUN:")]
    assert "no episode.de.srt in" in not_run and "episode-best/" in not_run
    assert "/home/" not in not_run and "alice" not in not_run
    row = summary_row(summary_file(tmp_path), DUB_PART)
    assert row[1] == "skipped" and row[2] == "-" and "no episode.de.srt" in row[3]
    assert re.search(r"^  ok\s+separation-episode\s", done.stdout, re.MULTILINE)
    assert re.search(r"^  ok\s+batch-spread\s", done.stdout, re.MULTILINE)
    assert not [name for name in kept(tmp_path) if "dub-timing" in name]


def test_the_dub_timing_part_is_skipped_when_the_episode_part_failed(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", "--only", f"separation-episode,{DUB_PART}", FAKE_SEPARATION_EXIT="1")

    assert done.returncode == 1  # the episode part failed, the dub-timing part did not
    assert dub_calls(tmp_path) == []
    assert f"{DUB_PART} NOT RUN: no episode part of this run succeeded" in done.stdout
    assert not [line for line in done.stdout.splitlines() if line.startswith(f"{DUB_PART} FAILED")]
    assert summary_row(summary_file(tmp_path), DUB_PART)[1] == "skipped"


def test_the_dub_timing_part_alone_or_without_the_episode_file_is_skipped_and_the_rest_runs(tmp_path):
    alone = run_script(tmp_path / "alone", "--episode", "episode.mkv", "--only", f"{DUB_PART},batch-spread")
    no_file = run_script(tmp_path / "nofile", "--only", f"{DUB_PART},batch-spread")

    for done, directory in ((alone, "alone"), (no_file, "nofile")):
        assert done.returncode == 0, done.stderr
        assert dub_calls(tmp_path / directory) == []
        assert re.search(r"^  ok\s+batch-spread\s", done.stdout, re.MULTILINE)
    assert f"{DUB_PART} NOT RUN: no episode part of this run succeeded" in alone.stdout
    assert f"{DUB_PART} NOT RUN: needs the episode file: run the script again with --episode FILE" in no_file.stdout


def test_a_default_run_with_the_episode_runs_the_dub_timing_hook_last_and_pulls_no_model_for_it(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv")

    assert done.returncode == 0, done.stderr
    assert len(dub_calls(tmp_path)) == 1 and EPISODE_DE_SRT in dub_calls(tmp_path)[0]
    assert re.search(rf"^  ok\s+{DUB_PART}\s", done.stdout, re.MULTILINE)
    assert calls_of(tmp_path, "ollama") == ["ollama pull qwen3.5:9b"]  # the hook needs no Ollama model


def test_the_open_measurements_page_lists_the_dub_timing_part_with_its_command_inputs_and_docs():
    text = DOC.read_text(encoding="utf-8")
    section = text[text.index(f"### `{DUB_PART}`") :]
    section = section[: section.index("\n## ", 1)]

    assert "pewpew_syncro.benchmarks.dub_timing <de.srt> --top 10 --output" in section and "--json" in section
    assert "CPU only" in section and "Needs the episode file" in section and "separation-episode" in section
    assert "bench_dub-timing-episode_<date>.md" in section and "docs/benchmarks/dub-timing.md" in section
    assert "skipped with the reason" in section and "- **Status.** open." in section and "- **Docs to update.**" in section


OVERLORD_PART = "overlord-human-reference"
OVERLORD_HINT = "run the script again with"
PREPARE_CALL = "prepare -m pewpew_syncro.benchmarks.overlord_prepare overlord-episode.mkv ja.srt de.srt"
OFFSET_LINES = [
    "overlord-dialogue: applied offset +0.00 s, best +0.02 s, overlap at applied 80%, at best 82%: ok (within 0.3 s); offset +0.00 s written to overlord-ranges.json",
    "overlord-fight: applied offset +0.00 s, best +0.00 s, overlap at applied 40%, at best 41%: WEAK estimate (low or flat overlap, the VAD is less reliable here), not applied; check by ear; offset +0.00 s written to overlord-ranges.json",
    "overlord-quiet: applied offset +0.00 s, best -1.20 s, overlap at applied 10%, at best 75%: WARNING shift beyond 0.3 s, not applied; rerun with --offset overlord-quiet -1.20; offset left unset",
    "overlord-music: applied offset +0.00 s, best +0.00 s, overlap at applied 50%, at best 50%: WEAK estimate (low or flat overlap, the VAD is less reliable here), not applied; check by ear; offset +0.00 s written to overlord-ranges.json",
]
BLOCK_NAME = f"bench_overlord-human_{DATE}.md"
BASELINE_NAME = f"bench_human-reference-baseline_{DATE}.md"


def kept_text(tmp_path: Path, name: str) -> str:
    return (tmp_path / "repo" / "docs" / "benchmarks" / name).read_text(encoding="utf-8")


def test_the_overlord_part_is_open_in_the_asr_group_and_needs_the_overlord_inputs(tmp_path):
    assert listed_parts(tmp_path)[OVERLORD_PART] == ("open", "asr")
    done = run_script(tmp_path / "listed", "--list")
    (line,) = [line for line in done.stdout.splitlines() if line.startswith(OVERLORD_PART + "\t")]
    assert line == f"{OVERLORD_PART}\tgroup asr\tstatus open\tneeds overlord"


def test_the_overlord_part_runs_the_prepare_command_and_then_the_bench_with_the_default_preset(tmp_path):
    done = run_script(tmp_path, "--only", OVERLORD_PART, *OVERLORD_ARGS)

    assert done.returncode == 0, done.stderr
    assert calls_of(tmp_path, "prepare") == [PREPARE_CALL]
    (bench,) = calls_of(tmp_path, "bench")
    assert re.fullmatch(
        r"bench --clips overlord-dialogue overlord-fight overlord-quiet overlord-music "
        r"--output \S+/founder-measure/\S+/overlord-human\.json",
        bench,
    ), bench  # no --preset: the default preset
    assert "--preset" not in bench
    assert "uv run --extra rocm python -m pewpew_syncro.benchmarks.overlord_prepare overlord-episode.mkv ja.srt de.srt" in done.stderr
    assert [line.split()[0] for line in (tmp_path / "calls.log").read_text(encoding="utf-8").splitlines() if line.split()[0] in ("prepare", "bench")] == ["prepare", "bench"]
    assert calls_of(tmp_path, "ollama") == ["ollama pull qwen3.5:9b"]  # the default preset's model, nothing else
    assert re.search(
        rf"^  ok\s+{OVERLORD_PART}\s.*the block is kept as {re.escape(BLOCK_NAME)}, the baseline as {re.escape(BASELINE_NAME)}",
        done.stdout, re.MULTILINE,
    )


def test_the_overlord_block_has_the_offset_lines_in_front_and_is_printed_and_redacted(tmp_path):
    done = run_script(tmp_path, "--only", OVERLORD_PART, *OVERLORD_ARGS)

    assert done.returncode == 0, done.stderr
    text = kept_text(tmp_path, BLOCK_NAME)
    head, block = text.split("\n\n", 1)
    assert head.splitlines()[1:5] == OFFSET_LINES  # one line per clip, in front of the verbatim block
    assert head.splitlines()[0].startswith("Subtitle offset per clip")
    assert head.splitlines()[5] == "cut into <repo>/benchmarks/clips"  # the repository prefix is a placeholder
    assert block.startswith("===== PEWPEW BENCH REPORT =====\n") and block.rstrip().endswith("===== END REPORT =====")
    assert "cache: <cache>/pewpew/model.bin" in block and "/home/" not in text and "alice" not in text
    printed = done.stdout[done.stdout.index("Paste everything between") :]
    assert f"----- {BLOCK_NAME} -----" in printed and all(line in printed for line in OFFSET_LINES)
    assert printed.count("human reference clips (CER") == 1  # the baseline file is listed, not pasted a second time
    assert f"docs/benchmarks/{BLOCK_NAME}" in done.stdout[done.stdout.index("Files written") :]


def test_the_overlord_baseline_file_holds_the_offsets_and_the_human_reference_section(tmp_path):
    done = run_script(tmp_path, "--only", OVERLORD_PART, *OVERLORD_ARGS)

    assert done.returncode == 0, done.stderr
    text = kept_text(tmp_path, BASELINE_NAME)
    assert text.startswith(f"# Human-reference baseline {DATE}\n")
    assert all(f"- {line}" in text for line in OFFSET_LINES)
    assert "| overlord-dialogue | dialogue | 0.100 | 50.0 | 10.0 |" in text and "| HUMAN TOTAL |  | 0.100 | 50.0 | 10.0 |" in text
    assert BLOCK_NAME in text and "benchmarks/clips/overlord-ranges.json" in text
    assert "===== PEWPEW BENCH REPORT" not in text and "END REPORT" not in text  # only the human section of the block
    assert "alice" not in text and "/home/" not in text and "cut into <repo>" in text
    assert f"{BASELINE_NAME} (1 lines with a path prefix redacted)" in done.stdout
    assert summary_row(summary_file(tmp_path), OVERLORD_PART)[1] == "ok"


def test_the_overlord_part_reads_a_compact_ranges_file_and_the_option_forms_with_equals(tmp_path):
    def compact(root: Path) -> None:
        (root / OVERLORD_RANGES).write_text(json.dumps(overlord_ranges()), encoding="utf-8")

    done = run_script(
        tmp_path, "--only", OVERLORD_PART, "--overlord-episode=overlord-episode.mkv", "--overlord-ja=ja.srt",
        "--overlord-de=de.srt", before=compact,
    )

    assert done.returncode == 0, done.stderr
    assert calls_of(tmp_path, "prepare") == [PREPARE_CALL]


@pytest.mark.parametrize(
    ("args", "reason"),
    [
        (
            (),
            (
                "needs the Overlord inputs: no Overlord episode video: run the script again with --overlord-episode FILE; "
                "no Overlord JA subtitle file: run the script again with --overlord-ja FILE; "
                "no Overlord DE subtitle file: run the script again with --overlord-de FILE"
            ),
        ),
        (
            ("--overlord-ja", "ja.srt", "--overlord-de", "de.srt"),
            "needs the Overlord inputs: no Overlord episode video: run the script again with --overlord-episode FILE",
        ),
        (
            ("--overlord-episode", "overlord-episode.mkv", "--overlord-de", "de.srt"),
            "needs the Overlord inputs: no Overlord JA subtitle file: run the script again with --overlord-ja FILE",
        ),
        (
            ("--overlord-episode", "overlord-episode.mkv", "--overlord-ja", "ja.srt"),
            "needs the Overlord inputs: no Overlord DE subtitle file: run the script again with --overlord-de FILE",
        ),
        (
            ("--overlord-episode", "gone.mkv", "--overlord-ja", "gone-ja.srt", "--overlord-de", "de.srt"),
            (
                "needs the Overlord inputs: the Overlord episode video gone.mkv does not exist (--overlord-episode); "
                "the Overlord JA subtitle file gone-ja.srt does not exist (--overlord-ja)"
            ),
        ),
    ],
)
def test_the_overlord_part_is_skipped_with_the_exact_reason_for_each_missing_file_option(tmp_path, args, reason):
    done = run_script(tmp_path, "--only", f"{OVERLORD_PART},batch-spread", *args)

    assert done.returncode == 0, done.stderr  # a skip is not a failure
    assert f"{OVERLORD_PART} NOT RUN: {reason}" in done.stdout.splitlines()
    assert calls_of(tmp_path, "prepare") == []
    assert not any("overlord" in call for call in calls_of(tmp_path, "bench"))
    assert re.search(r"^  ok\s+batch-spread\s", done.stdout, re.MULTILINE)  # the rest of the script runs
    row = summary_row(summary_file(tmp_path), OVERLORD_PART)
    assert row[1] == "skipped" and row[2] == "-" and row[3] == reason
    assert not [name for name in kept(tmp_path) if "overlord" in name or "human-reference" in name]


RANGES_PROBLEM = "in benchmarks/clips/overlord-ranges.json: enter the times there"


@pytest.mark.parametrize(
    ("ranges", "reason"),
    [
        (overlord_ranges(overlord_fight="start"), f"the range of overlord-fight has no start {RANGES_PROBLEM}"),
        (overlord_ranges(overlord_music="end"), f"the range of overlord-music has no end {RANGES_PROBLEM}"),
        (
            {**overlord_ranges(), "clips": {name: {"start": None, "end": None, "offset": None} for name in OVERLORD_CLIPS}},
            "; ".join(f"the range of {name} has no start and end {RANGES_PROBLEM}" for name in OVERLORD_CLIPS),
        ),
        (
            {**overlord_ranges(), "clips": {k: v for k, v in overlord_ranges()["clips"].items() if k != "overlord-quiet"}},
            f"the range of overlord-quiet has no start and end {RANGES_PROBLEM}",
        ),
        (
            overlord_ranges(release=None),
            "the release name is not set in benchmarks/clips/overlord-ranges.json: enter it there",
        ),
    ],
)
def test_the_overlord_part_is_skipped_with_the_exact_reason_while_a_range_is_null(tmp_path, ranges, reason):
    done = run_script(
        tmp_path, "--only", f"{OVERLORD_PART},batch-spread", *OVERLORD_ARGS, before=lambda root: write_overlord_inputs(root, ranges),
    )

    assert done.returncode == 0, done.stderr
    assert f"{OVERLORD_PART} NOT RUN: needs the Overlord inputs: {reason}" in done.stdout.splitlines()
    assert calls_of(tmp_path, "prepare") == [] and not any("overlord" in call for call in calls_of(tmp_path, "bench"))
    assert re.search(r"^  ok\s+batch-spread\s", done.stdout, re.MULTILINE)


def test_the_overlord_part_is_skipped_when_the_ranges_file_is_missing(tmp_path):
    done = run_script(
        tmp_path, "--only", OVERLORD_PART, *OVERLORD_ARGS, before=lambda root: (root / OVERLORD_RANGES).unlink(),
    )

    assert done.returncode == 0, done.stderr
    assert f"{OVERLORD_PART} NOT RUN: needs the Overlord inputs: benchmarks/clips/overlord-ranges.json is missing" in done.stdout.splitlines()
    assert calls_of(tmp_path, "prepare") == []


def test_a_failing_prepare_step_fails_only_this_part_and_no_bench_runs_for_it(tmp_path):
    done = run_script(tmp_path, "--only", f"{OVERLORD_PART},batch-spread", *OVERLORD_ARGS, FAKE_PREPARE_FAIL="1")

    assert done.returncode == 1
    error = "overlord-fight: the range ends at 00:25:00, after the end of the episode (1440.0 s)"
    assert f"{OVERLORD_PART} FAILED (exit 2): {error}" in done.stdout.splitlines()
    assert not any("overlord" in call for call in calls_of(tmp_path, "bench"))
    assert re.search(r"^  ok\s+batch-spread\s", done.stdout, re.MULTILINE)
    assert not [name for name in kept(tmp_path) if "overlord" in name or "human-reference" in name]


def test_a_report_without_a_human_section_fails_the_part_and_writes_no_baseline(tmp_path):
    done = run_script(tmp_path, "--only", f"{OVERLORD_PART},batch-spread", *OVERLORD_ARGS, FAKE_NO_HUMAN="1")

    assert done.returncode == 1
    reason = "no human-reference section in the report block (were all Overlord clips skipped?)"
    assert f"{OVERLORD_PART} FAILED (exit 1): {reason}" in done.stdout.splitlines()
    assert re.search(r"^  ok\s+batch-spread\s", done.stdout, re.MULTILINE)
    assert BASELINE_NAME not in kept(tmp_path)


def test_a_crashed_overlord_bench_fails_the_part_and_keeps_the_crash_block_without_a_baseline(tmp_path):
    done = run_script(tmp_path, "--only", OVERLORD_PART, *OVERLORD_ARGS, FAKE_FAIL="overlord-dialogue")

    assert done.returncode == 1
    assert f"{OVERLORD_PART} FAILED (exit 1): RuntimeError: GPU went away" in done.stdout.splitlines()
    assert "status: CRASHED" in kept_text(tmp_path, BLOCK_NAME)
    assert BASELINE_NAME not in kept(tmp_path)


def test_the_overlord_part_runs_in_a_default_run_and_changes_no_other_part(tmp_path):
    with_files = run_script(tmp_path / "with", "--episode", "episode.mkv", *OVERLORD_ARGS)
    without = run_script(tmp_path / "without", "--episode", "episode.mkv")

    assert with_files.returncode == 0, with_files.stderr
    assert without.returncode == 0, without.stderr
    assert re.search(rf"^  ok\s+{OVERLORD_PART}\s", with_files.stdout, re.MULTILINE)
    assert f"{OVERLORD_PART} NOT RUN: needs the Overlord inputs:" in without.stdout
    for part in ("separation-episode", "dub-timing-episode", "cue-events-dbz"):
        assert summary_row(summary_file(tmp_path / "with"), part)[1] == summary_row(summary_file(tmp_path / "without"), part)[1] == "ok"


def test_the_open_measurements_page_lists_the_overlord_part_as_open_with_its_inputs_command_and_files():
    text = DOC.read_text(encoding="utf-8")
    section = text[text.index(f"### `{OVERLORD_PART}`") :]
    section = section[: section.index("\n## ", 1)]
    row = [line for line in text.splitlines() if line.startswith(f"| [`{OVERLORD_PART}`](#{OVERLORD_PART}) |")]

    assert len(row) == 1 and " open " in row[0] and "| asr |" in row[0]
    assert "bench_overlord-human_<date>.md" in row[0] and "bench_human-reference-baseline_<date>.md" in row[0]
    assert "--overlord-episode EPISODE.mkv --overlord-ja JA.srt --overlord-de DE.srt" in section
    assert "pewpew_syncro.benchmarks.overlord_prepare" in section
    assert "pewpew-syncro-bench --clips overlord-dialogue overlord-fight overlord-quiet overlord-music" in section
    for needed in ("The Overlord episode video file", "The Japanese subtitle file", "The German subtitle file", "benchmarks/clips/overlord-ranges.json"):
        assert needed in section, needed
    assert "CER against the human Japanese subtitles" in section and "chrF against the human German subtitles" in section
    assert "checked subtitle offset" in section and "both open until this run" in section
    assert "bench_human-reference-baseline_<date>.md" in section and "skipped with the exact reason" in section
    assert "- **Status.** open." in section and "- **Docs to update.**" in section and "- **Inputs.**" in section


SEPARATION_OVERLORD = "overlord-separation"
FOUR_CLIPS = "--clips overlord-dialogue overlord-fight overlord-quiet overlord-music"
OVERLORD_PLUS_CALL = f"separation {FOUR_CLIPS}"
OVERLORD_V2_CALL = f"separation {FOUR_CLIPS} --separation-model bandit-v2-multi --inference-batch-size 1"
SUBTITLE_TEXT = "SECRET SUBTITLE LINE"


def cut_clips(root: Path, *, video: str = "clip.mkv", without: tuple[str, ...] = ()) -> None:
    """The four Overlord clips as the prepare step leaves them: a video and a ja.srt per clip (`without` drops a file)."""
    for name in OVERLORD_CLIPS:
        folder = root / "benchmarks" / "clips" / name
        folder.mkdir(parents=True, exist_ok=True)
        (folder / video).write_bytes(b"video")
        (folder / "ja.srt").write_text(f"1\n00:00:01,000 --> 00:00:02,000\n{SUBTITLE_TEXT}\n", encoding="utf-8")
        for dropped in without:
            clip, _, file = dropped.partition("/")
            if clip == name:
                (folder / file).unlink()


def test_the_overlord_separation_part_is_listed_open_in_the_separation_group_after_the_overlord_part(tmp_path):
    done = run_script(tmp_path, "--list")

    assert done.returncode == 0, done.stderr
    lines = done.stdout.splitlines()
    ids = [line.split("\t")[0] for line in lines]
    assert f"{SEPARATION_OVERLORD}\tgroup separation\tstatus open\tneeds overlord-clips" in lines
    assert ids.index(SEPARATION_OVERLORD) > ids.index(OVERLORD_PART)


def test_the_overlord_separation_part_runs_both_models_once_on_the_four_named_clips(tmp_path):
    done = run_script(tmp_path, "--only", SEPARATION_OVERLORD, before=cut_clips)

    assert done.returncode == 0, done.stderr
    assert calls_of(tmp_path, "separation") == [OVERLORD_PLUS_CALL, OVERLORD_V2_CALL]  # once each, the clips named
    assert "--inference-batch-size 1" not in OVERLORD_PLUS_CALL and "--separation-model" not in OVERLORD_PLUS_CALL
    assert calls_of(tmp_path, "bench") == [] and calls_of(tmp_path, "prepare") == []  # no other run, no cut
    fetch = [call for call in calls_of(tmp_path, "fetch") if "bandit-v2-multi" in call]
    assert len(fetch) == 1  # the weights of the second command, once
    names = kept(tmp_path)
    assert f"bench_separation-overlord_{DATE}.md" in names and f"bench_separation-overlord-bandit-v2_{DATE}.md" in names
    assert re.search(rf"^  ok\s+{SEPARATION_OVERLORD}\s.*2 runs", done.stdout, re.MULTILINE)
    assert calls_of(tmp_path, "ollama") == []  # no translation


def test_the_overlord_separation_part_finds_a_clip_video_of_any_kind(tmp_path):
    done = run_script(tmp_path, "--only", SEPARATION_OVERLORD, before=lambda root: cut_clips(root, video="episode-cut.mp4"))

    assert done.returncode == 0, done.stderr
    assert calls_of(tmp_path, "separation") == [OVERLORD_PLUS_CALL, OVERLORD_V2_CALL]


def test_the_overlord_separation_part_runs_after_the_overlord_part_cut_the_clips_and_repeats_no_command(tmp_path):
    done = run_script(tmp_path, "--only", f"{SEPARATION_OVERLORD},{OVERLORD_PART}", *OVERLORD_ARGS)  # the order is the table's

    assert done.returncode == 0, done.stderr
    calls = [line.split()[0] for line in (tmp_path / "calls.log").read_text(encoding="utf-8").splitlines()]
    bench_calls = [call for call in calls if call in ("prepare", "bench", "separation")]
    assert bench_calls == ["prepare", "bench", "separation", "separation"]  # the cut first, the two model runs last
    lines = (tmp_path / "calls.log").read_text(encoding="utf-8").splitlines()
    measuring = [re.sub(r"--output \S+", "--output OUT", line) for line in lines if line.split()[0] in ("prepare", "bench", "separation")]
    assert len(measuring) == len(set(measuring))  # no command twice
    assert len([line for line in lines if line.startswith("fetch") and "bandit-v2-multi" in line]) == 1
    assert all(re.search(rf"^  ok\s+{part}\s", done.stdout, re.MULTILINE) for part in (OVERLORD_PART, SEPARATION_OVERLORD))


def test_a_default_run_with_the_overlord_files_runs_the_two_model_commands_beside_the_other_separation_parts_without_a_repeat(tmp_path):
    done = run_script(tmp_path, "--episode", "episode.mkv", *OVERLORD_ARGS)

    assert done.returncode == 0, done.stderr
    assert calls_of(tmp_path, "separation") == [
        BANDIT_V2_CALL, "separation --episode-only --episode episode.mkv", EPISODE_V2_CALL, OVERLORD_PLUS_CALL, OVERLORD_V2_CALL,
    ]
    assert len(set(calls_of(tmp_path, "separation"))) == 5
    weights = [call for call in calls_of(tmp_path, "fetch") if "bandit-v2-multi --only-separation" in call]
    assert len(weights) == 1  # the weights of both Bandit v2 parts are fetched once


def test_the_overlord_separation_part_is_skipped_with_the_reason_when_the_clips_are_not_set_up_and_the_rest_runs(tmp_path):
    done = run_script(tmp_path, "--only", f"{SEPARATION_OVERLORD},batch-spread")

    assert done.returncode == 0, done.stderr  # a skip is not a failure
    folders = "; ".join(f"{name} has no video in benchmarks/clips/{name}" for name in OVERLORD_CLIPS)
    reason = (
        f"the Overlord clips are not set up ({folders}): the part overlord-human-reference cuts them "
        "(--overlord-episode FILE --overlord-ja FILE --overlord-de FILE)"
    )
    assert f"{SEPARATION_OVERLORD} NOT RUN: {reason}" in done.stdout.splitlines()
    assert calls_of(tmp_path, "separation") == []
    assert not [call for call in calls_of(tmp_path, "fetch") if "bandit-v2-multi" in call]  # nothing to run, no weights
    assert re.search(r"^  ok\s+batch-spread\s", done.stdout, re.MULTILINE)  # the rest of the script runs
    row = summary_row(summary_file(tmp_path), SEPARATION_OVERLORD)
    assert row[1] == "skipped" and row[2] == "-" and row[3] == reason
    assert not [name for name in kept(tmp_path) if "overlord" in name]


@pytest.mark.parametrize(
    ("without", "reason"),
    [
        (("overlord-fight/clip.mkv",), "overlord-fight has no video in benchmarks/clips/overlord-fight"),
        (("overlord-music/ja.srt",), "overlord-music has no ja.srt in benchmarks/clips/overlord-music"),
    ],
)
def test_one_clip_that_is_not_cut_skips_the_part_and_names_it(tmp_path, without, reason):
    done = run_script(tmp_path, "--only", f"{SEPARATION_OVERLORD},batch-spread", before=lambda root: cut_clips(root, without=without))

    assert done.returncode == 0, done.stderr
    (line,) = [line for line in done.stdout.splitlines() if line.startswith(f"{SEPARATION_OVERLORD} NOT RUN: ")]
    assert f"({reason})" in line
    assert calls_of(tmp_path, "separation") == []
    assert re.search(r"^  ok\s+batch-spread\s", done.stdout, re.MULTILINE)


def test_a_failed_cut_of_the_overlord_part_skips_the_two_model_runs_with_that_reason_and_the_script_goes_on(tmp_path):
    done = run_script(tmp_path, "--only", f"{OVERLORD_PART},{SEPARATION_OVERLORD},batch-spread", *OVERLORD_ARGS, before=cut_clips, FAKE_PREPARE_FAIL="1")

    assert done.returncode == 1  # the failed cut is the failure; the skip adds none
    error = "overlord-fight: the range ends at 00:25:00, after the end of the episode (1440.0 s)"
    assert f"{OVERLORD_PART} FAILED (exit 2): {error}" in done.stdout.splitlines()
    skip = f"{SEPARATION_OVERLORD} NOT RUN: the preparation step of overlord-human-reference failed in this run, so the clips may be incomplete: {error}"
    assert skip in done.stdout.splitlines()
    assert calls_of(tmp_path, "separation") == []
    assert re.search(r"^  ok\s+batch-spread\s", done.stdout, re.MULTILINE)


def test_a_failing_model_run_fails_only_its_own_command_of_the_overlord_separation_part(tmp_path):
    done = run_script(
        tmp_path, "--only", SEPARATION_OVERLORD, before=cut_clips, FAKE_SEPARATION_EXIT="1", FAKE_SEPARATION_FAIL_ON="bandit-v2",
    )

    assert done.returncode == 1
    assert calls_of(tmp_path, "separation") == [OVERLORD_PLUS_CALL, OVERLORD_V2_CALL]  # the second ran although the first is ok
    assert f"bench_separation-overlord_{DATE}.md" in kept(tmp_path)
    assert re.search(rf"^  failed\s+{SEPARATION_OVERLORD}\s.*1 of 2 runs ok", done.stdout, re.MULTILINE)


def test_the_overlord_separation_output_has_no_home_path_and_no_subtitle_text(tmp_path):
    done = run_script(tmp_path, "--only", SEPARATION_OVERLORD, before=cut_clips)

    assert done.returncode == 0, done.stderr
    printed = done.stdout[done.stdout.index("Paste everything between") :]
    assert "separation block, home <cache>/w" in printed and "alice" not in printed and "/home/" not in printed
    for name in kept(tmp_path):
        text = kept_text(tmp_path, name)
        assert "alice" not in text and "/home/" not in text, name
        assert SUBTITLE_TEXT not in text, name
    assert SUBTITLE_TEXT not in done.stdout + done.stderr
    # the clips and results stay where git ignores them; the script writes only into docs/benchmarks and benchmarks/results
    written = {path.relative_to(tmp_path / "repo").parts[:2] for path in (tmp_path / "repo").rglob("*") if path.is_file()}
    assert ("benchmarks", "results") in written and ("docs", "benchmarks") in written
    assert not any(parts[0] == "docs" and parts[1] != "benchmarks" for parts in written)


# --- the error cell of a failed part: the cause of a crashed report, never a progress line ---------------------------------

REPORT_START = "===== PEWPEW BENCH REPORT ====="
REPORT_END = "===== END REPORT ====="
CRASH_TEXT = "CRASH in preset best, clip built-inakura-terraces, step transcribe"
PROGRESS = "== Part separation-episode\nbuilt-inakura-terraces: peak RSS after transcribe 840.2 MiB"


def crashed_report(*trace: str, crash: str | None = CRASH_TEXT + "; results above are partial.", status: str = "CRASHED") -> str:
    """A bench report as the bench prints it when it crashes: the CRASH line, then the trace, then the result JSON."""
    lines = [REPORT_START, f"status: {status}", "commit: abc1234", ""]
    if crash is not None:
        lines.append(crash)
    lines += trace
    lines += ["", "result JSON (one line per preset):", '{"crash":{"step":"transcribe"}}', REPORT_END]
    return "\n".join(lines)


def failed_row(tmp_path: Path, out: str | None, err: str | None, code: str = "1"):
    """Run the part vad-on-off-gpu with a fake bench whose second run fails with this stdout and stderr; return (done, row)."""
    env = {"FAKE_FAIL": "--no-vad", "FAKE_FAIL_CODE": code}
    if out is not None:
        env["FAKE_FAIL_OUT"] = out
    if err is not None:
        env["FAKE_FAIL_ERR"] = err
    done = run_script(tmp_path, "--only", "vad-on-off-gpu", **env)
    assert done.returncode == 1
    return done, summary_row(summary_file(tmp_path), "vad-on-off-gpu")


CHAINED = (
    "Traceback (most recent call last):",
    '  File "torch/_dynamo/utils.py", line 3047, in <module>',
    "AttributeError: module 'triton' has no attribute 'language'",
    "",
    "The above exception was the direct cause of the following exception:",
    "",
    "Traceback (most recent call last):",
    '  File "src/pewpew_syncro/steps/asr.py", line 487, in _load_asr',
    "ModuleNotFoundError: Could not import module 'AutoProcessor'. Are this object's requirements defined correctly?",
)


def test_a_crashed_report_gives_the_crash_text_and_the_last_exception_of_a_chained_trace_not_the_progress(tmp_path):
    done, row = failed_row(tmp_path, crashed_report(*CHAINED), PROGRESS)

    cell = (
        "CRASH in preset best, clip built-inakura-terraces, step transcribe: "
        "ModuleNotFoundError: Could not import module 'AutoProcessor'. Are this object's requirements defined correctly?"
    )
    assert row[1] == "failed" and row[2] == "1" and row[4] == cell
    assert f"vad-on-off-gpu FAILED (exit 1): {cell}" in done.stdout.splitlines()
    assert "peak RSS" not in summary_file(tmp_path) and "peak RSS" not in "\n".join(
        line for line in done.stdout.splitlines() if "FAILED" in line
    )


def test_a_dotted_exception_name_is_the_exception_of_the_crash(tmp_path):
    trace = ("Traceback (most recent call last):", '  File "x.py", line 3, in run', "torch.cuda.OutOfMemoryError: HIP out of memory.")
    _, row = failed_row(tmp_path, crashed_report(*trace), PROGRESS)

    assert row[4] == f"{CRASH_TEXT}: torch.cuda.OutOfMemoryError: HIP out of memory."


def test_the_plain_name_exception_is_found_as_the_last_exception_of_a_crash(tmp_path):
    trace = ("Traceback (most recent call last):", "KeyError: 'a'", "", "During handling of the above exception, another exception occurred:", "", "Exception: boom")
    _, row = failed_row(tmp_path, crashed_report(*trace), "")

    assert row[4] == f"{CRASH_TEXT}: Exception: boom"


def test_a_name_with_digits_and_a_bare_name_without_a_message_are_exceptions(tmp_path):
    _, row = failed_row(tmp_path, crashed_report("Traceback (most recent call last):", "pkg.Error2: first", "AssertionError"), None)
    assert row[4] == f"{CRASH_TEXT}: AssertionError"


def test_a_crashed_report_wins_over_an_error_line_on_stderr(tmp_path):
    trace = ("Traceback (most recent call last):", "ValueError: the real cause")
    _, row = failed_row(tmp_path, crashed_report(*trace), "Error: the run exited with 1\nRuntimeError: later noise")

    assert row[4] == f"{CRASH_TEXT}: ValueError: the real cause"


def test_a_crashed_report_without_an_exception_line_gives_the_crash_text_alone(tmp_path):
    _, row = failed_row(tmp_path, crashed_report("Traceback (most recent call last):", '  File "x.py", line 3, in run'), PROGRESS)

    assert row[4] == CRASH_TEXT


def test_the_first_crashed_report_counts_and_text_outside_it_is_ignored(tmp_path):
    first = crashed_report("Traceback (most recent call last):", "ValueError: first cause")
    second = crashed_report(
        "Traceback (most recent call last):", "ImportError: second cause", crash="CRASH in preset fast, clip other, step vad; results above are partial."
    )
    ok = crashed_report("Traceback (most recent call last):", "OkError: not crashed", status="ok")
    out = f"RuntimeError: before the block\n{ok}\n{first}\nOtherError: after the block\n{second}"
    _, row = failed_row(tmp_path, out, None)

    assert row[4] == f"{CRASH_TEXT}: ValueError: first cause"


def test_a_crash_of_the_report_without_its_own_crash_line_does_not_borrow_the_exception_of_an_earlier_report(tmp_path):
    ok = crashed_report("Traceback (most recent call last):", "OkError: not crashed", status="ok")
    crashed = crashed_report("Traceback (most recent call last):", "ValueError: the cause", crash=None)
    _, row = failed_row(tmp_path, f"{ok}\n{crashed}", None)

    assert row[4] == "ValueError: the cause"


def test_only_progress_lines_give_the_plain_none_found_text_and_the_exit_code_stays_visible(tmp_path):
    done, row = failed_row(tmp_path, "", PROGRESS + "\nbuilt-inakura-terraces: peak RSS after vad 512.0 MiB", code="3")

    assert row[1] == "failed" and row[2] == "3" and row[4] == "no error line found"
    assert "vad-on-off-gpu FAILED (exit 3): no error line found" in done.stdout.splitlines()


def test_progress_after_a_real_error_line_is_not_the_error(tmp_path):
    err = "Traceback (most recent call last):\nValueError: bad value\nbuilt-inakura-terraces: peak RSS after transcribe 840.2 MiB\n== vad done"
    _, row = failed_row(tmp_path, "", err)

    assert row[4] == "ValueError: bad value"


def test_progress_is_not_the_fallback_line_either(tmp_path):
    err = "something odd happened\n== vad done\nclip: peak RSS after vad 1.0 MiB"
    _, row = failed_row(tmp_path, "", err)

    assert row[4] == "something odd happened"


def test_an_ordinary_failure_without_a_crash_keeps_the_error_line_as_before(tmp_path):
    _, row = failed_row(tmp_path, "nothing to report", "RuntimeError: GPU went away\nclean up")

    assert row[1] == "failed" and row[4] == "RuntimeError: GPU went away"


def test_a_plain_error_line_is_found_by_the_first_search_before_a_later_line_that_only_mentions_not_found(tmp_path):
    _, row = failed_row(tmp_path, "", "Error: the download failed\ncleanup: temp folder not found")

    assert row[4] == "Error: the download failed"


def test_the_last_exception_line_wins_over_an_earlier_one_when_the_last_is_a_plain_error(tmp_path):
    _, row = failed_row(tmp_path, "", "ValueError: x\nError: the run exited with 1")

    assert row[4] == "Error: the run exited with 1"


def test_a_failure_without_any_output_names_its_exit_status(tmp_path):
    _, row = failed_row(tmp_path, "", "", code="4")

    assert row[2] == "4" and row[4] == "exit status 4"


def test_the_crash_cell_stays_one_table_cell_with_the_home_prefix_replaced_and_the_exception_name_kept_when_cut(tmp_path):
    home = tmp_path / "home" / "alice"
    pipe = crashed_report("Traceback (most recent call last):", f"OSError: no space left on {home}/models/a | b")
    _, row = failed_row(tmp_path, pipe, None)
    text = summary_file(tmp_path)
    assert "alice" not in text
    assert f"{CRASH_TEXT}: OSError: no space left on <home>/models/a \\| b" in text
    assert len(row) == 5  # the | did not add a column

    long_message = "x" * 400
    _, long_row = failed_row(tmp_path / "again", crashed_report("RuntimeError: " + long_message), None)
    assert long_row[4] == (CRASH_TEXT + ": RuntimeError: " + long_message)[:300]
    assert "RuntimeError: " in long_row[4]


def test_the_two_copies_of_the_crash_cause_function_are_identical():
    def function_text(script: Path) -> str:
        text = script.read_text(encoding="utf-8")
        start = text.index("crash_cause() {")
        return text[start : text.index("\n}\n", start) + 3]

    assert function_text(SCRIPT) == function_text(ROOT / "scripts" / "bench-separation.sh")


def test_a_crashed_episode_run_of_bench_separation_shows_its_cause_in_the_cell_of_the_episode_part(tmp_path):
    cause = "CRASH in preset best, clip episode, step separate_voice: ModuleNotFoundError: No module named 'torch'"
    crashed = crashed_report(
        "Traceback (most recent call last):", "KeyError: 'a'", "", "The above exception was the direct cause of the following exception:",
        "", "ModuleNotFoundError: No module named 'torch'", crash="CRASH in preset best, clip episode, step separate_voice; results above are partial.",
    )
    done = run_script(
        tmp_path, "--episode", "episode.mkv", "--only", "separation-clips,separation-episode",
        FAKE_SEPARATION_EXIT="3", FAKE_SEPARATION_FAIL_ON="episode", FAKE_SEPARATION_CRASHED=crashed,
        FAKE_SEPARATION_CAUSE=cause,
    )

    assert done.returncode == 1
    row = summary_row(summary_file(tmp_path), "separation-episode")
    assert row[1] == "failed" and row[2] == "3" and row[4] == cause
    assert f"separation-episode FAILED (exit 3): {cause}" in done.stdout.splitlines()
    assert summary_row(summary_file(tmp_path), "separation-clips")[1] == "ok"
