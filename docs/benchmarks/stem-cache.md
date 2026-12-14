# Stem cache for the separation checks (planned)

Status: **location decision only, nothing is built.** No stem cache exists in the code yet. This page records the question, what was found out about the folders, and the proposed location; the later tasks fill in the sections at the end.

## The question

A separation check on the CPU takes a quarter of an hour even on the [mini set](separation-mini-set.md), and most of it is the model separating the same 90 s of audio again. If the three stems of a window (speech, music, effects) were kept, a check that only changes the scoring (the Silero judge, the metrics, the report) could read them instead of separating again. That works only if the kept stems are still there in the next task, so the first question is which folder survives between two worker tasks.

## What the code does today

- `stem_window` cuts the window to `window.wav`, runs the worker with `--cpu --stems-dir` and reads `speech.wav`, `stems/music.wav` and `stems/effects.wav` back from `<out>/<clip>/` ([stem_window.py](../../src/pewpew_syncro/benchmarks/stem_window.py), `run_clip` and `worker_command`). The worker writes the stems into a temporary folder and moves them to the target only when they are complete ([separation_worker.py](../../src/pewpew_syncro/separation_worker.py), `separate`).
- The separation bench does the same through the step: the worker's raw `music.wav` and `effects.wav` go to `<run>/stems/<clip>/` ([separation_bench.py](../../src/pewpew_syncro/benchmarks/separation_bench.py), `separate_clip`), and `clear_raw_stems` removes them before the next run so that an old file is never read as a new result.
- Nothing looks a stem up before it separates: every run separates again. The only cache the project has for models is the weights folder in the user cache, `pewpew-syncro/<model>/` ([separation.py](../../src/pewpew_syncro/separation.py), `model_dir`), and the downloaded clip sources.
- The timings the checks report come from the worker's stats line (`wall_seconds`, `extract_seconds`, `model_seconds`, `mix_seconds`, peak RAM). A cache hit has no such line, so a hit must be reported as a hit and never as a separation time.

What would have to be in a stem's key: the model weights (file names and the pinned SHA-256 values of checkpoint and config), the model name, the config values that change the stems (`inference.batch_size` only up to rounding, `chunk_size`, `num_overlap`, `sample_rate` of the config file), the worker's `--part-seconds` and `--overlap-seconds`, the device (CPU or GPU, which changes the numbers in the last digits), the input audio (the cut window, not the clip name) and the worker's code version. The exact key is for a later task.

## Which folder survives between two worker tasks

Checked in the task that wrote this page. "Survives" is *yes by evidence* where files of earlier tasks were found, and *to be confirmed* until the next task finds the marker. Paths are written relative to an environment variable or the worktree root; no home or account prefix is kept.

| Location | Same path as before? | Files of earlier tasks found | Survives |
| --- | --- | --- | --- |
| `benchmarks/results/` in the worktree (git-ignored) | Yes: the same worktree as the earlier tasks of this goal, `benchmarks/media/` (3.5 GB) and `.venv`, `.venv-separation` are still there | Yes: the mini set run folders `benchmarks/results/separation/20261214T193511Z/` and `benchmarks/results/separation-mini/20261214T193511Z/` (with `stem-window/sisters-gion-1936/`), fetch logs and `fresh-fetch/`, `final-check/` of 2026-12-14 | **Yes by evidence; the marker confirms it** |
| `$XDG_CACHE_HOME` (the shared cache, where the fetched models lie) | Yes: the same folder, because the weights found there are the ones the tools look up through it | Yes: `pewpew-syncro/bandit-plus/` (weights of 2026-12-06), `pewpew-syncro/bandit-v2-multi/` (2026-12-13 and 2026-12-14), `pewpew-syncro/clip-sources/` (films of 2026-12-09, built-clip sources of 2026-12-14), `pewpew-syncro/fireredvad-aed/` (2026-12-07), `huggingface/`, `uv-cache/` | **Yes by evidence; the marker confirms it.** But the project rule refuses outputs there, see below |
| `$TMPDIR` | A runtime folder in RAM (tmpfs, 6.3 GiB) whose name carries a per-session part | No: at the start of the task it held only the folders of this session | **No by evidence; the marker confirms it** |

The markers, written by the task `cd66eb27` on 2026-12-14 at 20:55 UTC and not committed, are at the fixed relative name `stem-cache-probe/marker.txt` under each of the three bases:

- `benchmarks/results/stem-cache-probe/marker.txt` (from the worktree root)
- `$XDG_CACHE_HOME/stem-cache-probe/marker.txt`
- `$TMPDIR/stem-cache-probe/marker.txt`

Each holds two lines: `task cd66eb27` and the UTC time. The next task checks them with `cat` and records which of the three are still there (the section "Marker check" below).

## Proposed location

**Default: `benchmarks/results/stem-cache/` in the worktree**, with an option to point it elsewhere (a `--stem-cache DIR` argument of the checks, and the environment variable `PEWPEW_STEM_CACHE` for scripts; the argument wins) and an option to switch it off.

Why:

- The project rule is that benchmark outputs belong in the git-ignored worktree under `benchmarks/results/`, and the tools refuse outputs in the cache directory. The stems are benchmark outputs, so they go with the other results.
- The folder survived the earlier tasks of this goal (table above), so it is the smallest sound choice that also works across tasks.
- A founder run uses its own checkout, where the same relative folder is git-ignored too, so the cache needs no setup there.
- `$TMPDIR` is the one folder that does not survive, so it is no candidate.

If the next task's marker check shows that `benchmarks/results/` does **not** survive and only the shared cache directory does, the cache could be placed there only by the option (`PEWPEW_STEM_CACHE=$XDG_CACHE_HOME/pewpew-syncro/stems`), as the explicit choice of whoever runs it, not as the default, because the rule refuses cache-directory outputs. If no folder survives at all, the cache serves only inside one task and in the founder run (one script run reads what the first part of that run wrote), and it is kept small: the mini set only (about 90 s of audio, an estimate of 95 MB as 32-bit float stereo WAV at 44.1 kHz for three stems, to be measured), never whole episodes.

## To fill in by the later tasks

Each heading below is a stub; the task that builds or measures the thing writes the section.

### Key

Which values go into the key, how it is written (folder name or index file), and the test that a changed value gives a different key. See the list under "What the code does today".

### Size

Measured size per window and per mini set, and the limit (a total cap, and what happens above it).

### Clearing

How the cache is emptied (a command, never automatic deletion outside the cache folder), and how a damaged or half-written entry is detected.

### Switching off

The option that turns the cache off for one run, and the check that a run with the cache off does exactly what runs do today.

### Measured times

Wall time of a mini set run without the cache, with a cold cache and with a warm cache, taken from the checks' own timing lines, with a cache hit named as such and never counted as a separation time.

### Marker check

Result of the next task's look at the three markers above: which of them were still present, with the dates.
