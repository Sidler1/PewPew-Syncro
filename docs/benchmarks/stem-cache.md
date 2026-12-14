# Stem cache for the separation checks

Status: **built for `stem_window` only.** The cache is `src/pewpew_syncro/benchmarks/stem_cache.py`, used by `python -m pewpew_syncro.benchmarks.stem_window`; nothing else reads or writes it. This page records the question, which folders survive, the location, the key and the rules. Sizes and times of a real run are not measured yet (no separation was run to build it).

## The question

A separation check on the CPU takes a quarter of an hour even on the [mini set](separation-mini-set.md), and most of it is the model separating the same 90 s of audio again. If the three stems of a window (speech, music, effects) were kept, a check that only changes the scoring (the Silero judge, the metrics, the report) could read them instead of separating again. That works only if the kept stems are still there in the next task, so the first question is which folder survives between two worker tasks.

## What the code did before the cache

- `stem_window` cuts the window to `window.wav`, runs the worker with `--cpu --stems-dir` and reads `speech.wav`, `stems/music.wav` and `stems/effects.wav` back from `<out>/<clip>/` ([stem_window.py](../../src/pewpew_syncro/benchmarks/stem_window.py), `run_clip` and `worker_command`). The worker writes the stems into a temporary folder and moves them to the target only when they are complete ([separation_worker.py](../../src/pewpew_syncro/separation_worker.py), `separate`).
- The separation bench does the same through the step: the worker's raw `music.wav` and `effects.wav` go to `<run>/stems/<clip>/` ([separation_bench.py](../../src/pewpew_syncro/benchmarks/separation_bench.py), `separate_clip`), and `clear_raw_stems` removes them before the next run so that an old file is never read as a new result.
- Before the cache nothing looked a stem up before it separated: every run separated again. The only cache the project has for models is the weights folder in the user cache, `pewpew-syncro/<model>/` ([separation.py](../../src/pewpew_syncro/separation.py), `model_dir`), and the downloaded clip sources.
- The timings the checks report come from the worker's stats line (`wall_seconds`, `extract_seconds`, `model_seconds`, `mix_seconds`, peak RAM). A cache hit has no such line, so a hit must be reported as a hit and never as a separation time.

What has to be in a stem's key (the key is built in the section [Key](#key)): the model weights (file names and the pinned SHA-256 values of checkpoint and config), the model name, the config values that change the stems (`inference.batch_size` only up to rounding, `chunk_size`, `num_overlap`, `sample_rate` of the config file), the worker's `--part-seconds` and `--overlap-seconds`, the device (CPU or GPU, which changes the numbers in the last digits), the input audio (the cut window, not the clip name) and the worker's code version. The exact key is for a later task.

## Which folder survives between two worker tasks

Checked twice: the first task wrote a marker file into each candidate and listed the files of earlier tasks; the second task, the next one, looked for the markers. Paths are relative to an environment variable or the worktree root; no home or account prefix is kept.

| Location | Files of earlier tasks | Marker of the first task found by the next task | Survives |
| --- | --- | --- | --- |
| `benchmarks/results/` in the worktree (git-ignored) | Yes: the mini set run folders `separation/20261214T193511Z/` and `separation-mini/20261214T193511Z/`, fetch logs, `fresh-fetch/`, `final-check/` of 2026-12-14; `benchmarks/media/` (3.5 GB), `.venv`, `.venv-separation` | Yes: `benchmarks/results/stem-cache-probe/marker.txt`, content `task cd66eb27` and `written 2026-12-14T20:55:07Z UTC` | **Yes (confirmed)** |
| `$XDG_CACHE_HOME` (the shared cache, where the fetched models lie) | Yes: `pewpew-syncro/bandit-plus/` (2026-12-06), `bandit-v2-multi/` (2026-12-13 and 2026-12-14), `clip-sources/`, `fireredvad-aed/`, `huggingface/`, `uv-cache/` | Yes: `$XDG_CACHE_HOME/stem-cache-probe/marker.txt`, same content | **Yes (confirmed)**, but the project rule refuses outputs there |
| `$TMPDIR` | No: a tmpfs under the runtime folder with a per-session name | No: `$TMPDIR/stem-cache-probe/marker.txt` was gone (the folder of the session that wrote it no longer exists) | **No (confirmed)** |

The markers stay where they are; they are not committed. A later task may look at them again to see how long the two surviving folders last.

## Location

**Default: `benchmarks/results/stem-cache/`** (relative to the directory the check runs in, the repository root), with `--stem-cache DIR` or the environment variable `PEWPEW_STEM_CACHE` to point it elsewhere (the option wins) and `--no-stem-cache` to switch it off. The option and the switch exclude each other.

Why:

- The project rule is that benchmark outputs belong in the git-ignored worktree under `benchmarks/results/`, and the tools refuse outputs in the cache directory. The stems are benchmark outputs, so they go with the other results.
- The folder survives between worker tasks (confirmed above), so a later task finds the stems of an earlier one in the same worktree.
- A founder run uses its own checkout, where the same relative folder is git-ignored too, so the cache needs no setup there.
- `$TMPDIR` does not survive, so it is no candidate. The shared cache directory survives too, but it is not the default because of the rule; whoever wants it can name it with the option.

The cache stays small by what goes in: one entry per window (three stems of 30 s), and the mini set has one film window. Nothing is evicted by the code. If the worktree folder stops surviving, the cache still serves one task and the founder run, and costs nothing else.

## Key

One entry per key, in the folder `<root>/<SHA-256 of the key as JSON>/`. The key holds, in clear text in `manifest.json`:

- the clip name, the window start and end in seconds;
- a SHA-256 of the window's float32 samples as the separator reads them (with their rate and shape), so another cut of the same range gives another key;
- the model name and a SHA-256 of each weights and config file of the model (`pewpew_syncro.separation.model_files`), computed from the file content once per run, never from name or modification time;
- the separation configuration: part length and overlap of the worker (`PART_SECONDS`, `OVERLAP_SECONDS`), the inference batch size (`null` when unset), the device (`cpu`, the only one `stem_window` uses), the sample rate and the channel count of the window;
- the cache format version (`FORMAT_VERSION`).

Not in the key: the versions of torch, msst and the worker's code. Raise `FORMAT_VERSION` in the same commit as a change of the worker that changes the stems, or clear the cache.

An entry holds `speech.wav`, `music.wav`, `effects.wav` and `manifest.json` with the key, and the file name, size and SHA-256 of each stem. It is written in a `.partial-*` folder next to the entries and renamed into place, so an interrupted run leaves at most a `.partial-*` folder, which nothing reads. An entry counts only when its manifest is complete and equals the key, the stem names are exactly the three, and each stem file has the recorded size and checksum (the copy that is returned is the one that is checked). Anything else is a miss: the window is separated again and the entry is replaced. A cache that cannot be written (disk full) is a note in the row, not a failure.

## Switching off, and why timing paths do not use it

`--no-stem-cache` separates every window and neither reads nor writes the cache; the row says `cache: off`. Every run that measures runtime or memory must not use the cache, and it holds by construction:

- the cache exists only in `stem_window.py`: no other module imports `stem_cache`, and a test fails if one does;
- the separation bench (`scripts/bench-separation.sh`, `separation_bench.py`) and the separation parts of `scripts/founder-measure.sh` never call `stem_window`, so they separate every time;
- `scripts/separation-mini.sh`, whose wall times are measured, passes `--no-stem-cache` to its `stem_window` command, and a test fails for any script command that runs `stem_window` without it.

A direct `stem_window` run that is meant to measure the memory peak or the runtime of the model (as in [separation-parts-eval.md](separation-parts-eval.md)) has to pass `--no-stem-cache` as well. Without it a repeated run is a hit, and a hit has no timing: its row has `"worker": null` and `"timing": "from cache, not measured"`, and the text output says `stems of <clip>: from the cache (from cache, not measured: no separation time, no memory figure)`. A separated window says `separated (stored in the cache)`, `separated (off)` or `separated (not stored in the cache: <reason>)`.

## Clearing

Delete the folder (`rm -r benchmarks/results/stem-cache`); nothing else refers to it. A single entry can be deleted on its own.

## Still to measure

- **Size.** A window of 30 s as 32-bit float stereo WAV at 44.1 kHz is about 10.6 MB per stem, so about 32 MB per entry (an estimate from the format, not measured). The mini set has one film window.
- **Measured times.** No run with the cache was made (the tests use fakes), so no time saved is claimed. A hit replaces the worker's separation of one window; the time of a first (separating) run and of a hit run go into this section when a task runs `stem_window` on the CPU, once, without the switch.
