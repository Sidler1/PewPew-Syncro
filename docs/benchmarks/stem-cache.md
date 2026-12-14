# Stem cache for the separation checks

Status: **built for `stem_window` only, and measured on the mini set.** The cache is `src/pewpew_syncro/benchmarks/stem_cache.py`, used by `python -m pewpew_syncro.benchmarks.stem_window`; nothing else reads or writes it. This page records the question, which folders survive, the location and options, the key, the rules, the size and the times of a cold and a cached run ([measured](#measured-cold-and-cached-run-on-the-mini-set-cpu-bandit-plus)): the cold run took 727 s, the cached one 9 s.

In short: `stem_window` keeps the three stems of a window under a key of the audio, the model weights and the separation settings. The same window again reads them back instead of separating. `--no-stem-cache` switches it off, `--stem-cache DIR` or `PEWPEW_STEM_CACHE` moves it, `rm -r benchmarks/results/stem-cache` clears it. Runtime and memory measurements never use it, and a cache hit reports no separation time.

## The question

A separation check on the CPU takes a quarter of an hour even on the [mini set](separation-mini-set.md), and most of it is the model separating the same 90 s of audio again. If the three stems of a window (speech, music, effects) were kept, a check that only changes the scoring (the Silero judge, the metrics, the report) could read them instead of separating again. That works only if the kept stems are still there in the next task, so the first question is which folder survives between two worker tasks.

## What the code did before the cache

- `stem_window` cuts the window to `window.wav`, runs the worker with `--cpu --stems-dir` and reads `speech.wav`, `stems/music.wav` and `stems/effects.wav` back from `<out>/<clip>/` ([stem_window.py](../../src/pewpew_syncro/benchmarks/stem_window.py), `run_clip` and `worker_command`). The worker writes the stems into a temporary folder and moves them to the target only when they are complete ([separation_worker.py](../../src/pewpew_syncro/separation_worker.py), `separate`).
- The separation bench does the same through the step: the worker's raw `music.wav` and `effects.wav` go to `<run>/stems/<clip>/` ([separation_bench.py](../../src/pewpew_syncro/benchmarks/separation_bench.py), `separate_clip`), and `clear_raw_stems` removes them before the next run so that an old file is never read as a new result.
- Before the cache nothing looked a stem up before it separated: every run separated again. The only cache the project has for models is the weights folder in the user cache, `pewpew-syncro/<model>/` ([separation.py](../../src/pewpew_syncro/separation.py), `model_dir`), and the downloaded clip sources.
- The timings the checks report come from the worker's stats line (`wall_seconds`, `extract_seconds`, `model_seconds`, `mix_seconds`, peak RAM). A cache hit has no such line, so a hit must be reported as a hit and never as a separation time.

What has to be in a stem's key (the key is built in the section [Key](#key)): the model weights (file names and the pinned SHA-256 values of checkpoint and config), the model name, the config values that change the stems (`inference.batch_size` only up to rounding, `chunk_size`, `num_overlap`, `sample_rate` of the config file), the worker's `--part-seconds` and `--overlap-seconds`, the device (CPU or GPU, which changes the numbers in the last digits), the input audio (the cut window, not the clip name) and the worker's code version. The key that was built from this is in the section [Key](#key).

## Which folder survives between two worker tasks

Checked twice: the first task wrote a marker file into each candidate and listed the files of earlier tasks; the second task, the next one, looked for the markers. Paths are relative to an environment variable or the worktree root; no home or account prefix is kept.

| Location | Files of earlier tasks | Marker of the first task found by the next task | Survives |
| --- | --- | --- | --- |
| `benchmarks/results/` in the worktree (git-ignored) | Yes: the mini set run folders `separation/20261214T193511Z/` and `separation-mini/20261214T193511Z/`, fetch logs, `fresh-fetch/`, `final-check/` of 2026-12-14; `benchmarks/media/` (3.5 GB), `.venv`, `.venv-separation` | Yes: `benchmarks/results/stem-cache-probe/marker.txt`, content `task cd66eb27` and `written 2026-12-14T20:55:07Z UTC` | **Yes (confirmed)** |
| `$XDG_CACHE_HOME` (the shared cache, where the fetched models lie) | Yes: `pewpew-syncro/bandit-plus/` (2026-12-06), `bandit-v2-multi/` (2026-12-13 and 2026-12-14), `clip-sources/`, `fireredvad-aed/`, `huggingface/`, `uv-cache/` | Yes: `$XDG_CACHE_HOME/stem-cache-probe/marker.txt`, same content | **Yes (confirmed)**, but the project rule refuses outputs there |
| `$TMPDIR` | No: a tmpfs under the runtime folder with a per-session name | No: `$TMPDIR/stem-cache-probe/marker.txt` was gone (the folder of the session that wrote it no longer exists) | **No (confirmed)** |

The markers stay where they are; they are not committed. The task that measured the cache ([below](#measured-cold-and-cached-run-on-the-mini-set-cpu-bandit-plus)) found the worktree marker (`benchmarks/results/stem-cache-probe/marker.txt`) and the shared-cache marker again at its start, in its own worktree: the answer is the same for a third task.

**What it means for workers.** The stems of a task stay in `benchmarks/results/stem-cache/` of the worktree, so a later task that runs `stem_window` on the same window with the same model and settings reads them instead of separating. That helps a task that changes only the scoring (the Silero judge, the metrics, the report). It does not help the first run in a worktree: an empty cache is a cold run, which costs the full separation (727 s for the mini set, below). Nothing else of the worktree is kept alive by this; a new worktree starts with an empty cache. The cache never serves a task that measures runtime or memory ([below](#switching-off-and-why-timing-paths-do-not-use-it)), and the [mini set](separation-mini-set.md) stays the default check, with its own timed runs.

## Location

**Default: `benchmarks/results/stem-cache/`** (relative to the directory the check runs in, the repository root), with `--stem-cache DIR` or the environment variable `PEWPEW_STEM_CACHE` to point it elsewhere (the option wins) and `--no-stem-cache` to switch it off. The option and the switch exclude each other.

Why:

- The project rule is that benchmark outputs belong in the git-ignored worktree under `benchmarks/results/`, and the tools refuse outputs in the cache directory. The stems are benchmark outputs, so they go with the other results.
- The folder survives between worker tasks (confirmed above), so a later task finds the stems of an earlier one in the same worktree.
- A founder run uses its own checkout, where the same relative folder is git-ignored too, so the cache needs no setup there.
- `$TMPDIR` does not survive, so it is no candidate. The shared cache directory survives too, but it is not the default because of the rule; whoever wants it can name it with the option.

The cache stays small by what goes in: one entry per window (three stems), and the mini set has the two windows below ([size](#size)). Nothing is evicted by the code. If the worktree folder stops surviving, the cache still serves one task and the founder run, and costs nothing else.

## Options

Options of `python -m pewpew_syncro.benchmarks.stem_window` that belong to the cache (the other options are described in [separation-parts-eval.md](separation-parts-eval.md#6-per-stem-check-on-30-s-windows-cpu) and the module's `--help`):

| Option | Effect |
| --- | --- |
| (none) | The cache is on, in `benchmarks/results/stem-cache/` or in the folder of `PEWPEW_STEM_CACHE` |
| `--stem-cache DIR` | Use the folder `DIR`; it wins over `PEWPEW_STEM_CACHE` |
| `PEWPEW_STEM_CACHE=DIR` | The folder when the option is not given |
| `--no-stem-cache` | Separate every window, never read or write the cache; excludes `--stem-cache` (exit 2) |

Per window the output says where the stems came from: `stems of <clip>: separated (stored in the cache)`, `separated (off)`, `separated (not stored in the cache: <reason>)` or `from the cache (from cache, not measured: no separation time, no memory figure)`. The result JSON has `"stems_from"` (`separated` or `cache`) and `"cache"` (`hit`, `stored in the cache`, `off` or the reason) per clip.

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

One command, from the repository root:

```bash
rm -r benchmarks/results/stem-cache
```

Nothing else refers to the folder. A single entry can be deleted on its own (its folder is named by the key's SHA-256; `manifest.json` in it says which window it is). With `--stem-cache DIR` or `PEWPEW_STEM_CACHE`, delete that folder instead. Clear the cache when the worker's output changes and `FORMAT_VERSION` was not raised.

## Size

Measured after the cold run of the mini set below: **8 files in 2 entries, 95,258,696 bytes (`du -sh`: 91 MB)**.

| Entry (window) | Audio | Files | Size |
| --- | --- | --- | --- |
| `built-inakura-terraces`, 0 to 60 s | 60 s | `speech.wav`, `music.wav`, `effects.wav` of 21,168,088 bytes each, `manifest.json` of 1,086 bytes | 63,505,350 bytes |
| `sisters-gion-1936`, 44.2 to 74.2 s | 30 s | three stems of 10,584,088 bytes each, `manifest.json` of 1,082 bytes | 31,753,346 bytes |

The stems are 32-bit float stereo WAV at 44.1 kHz, which is 352,800 bytes per second and stem. So the plain estimate is **about 32 MB per 30 s window** (three stems of 10.6 MB; 31.8 MB measured) and **about 159 MB (0.16 GB) for five 30 s windows of one model**, about 0.32 GB for the two models. The manifest is 1 KB. The `--out` folder of a run holds its own copies of the stems, so a run that fills the cache needs the same space twice (the copy in `--out`, and the entry).

## Measured: cold and cached run on the mini set (CPU, BandIt Plus)

One cold run and one cached run, 2026-12-14, one after the other in the foreground, nothing else of mine running, CPU only, BandIt Plus only, one run each, no spread. Code of commit `ae801b7` (the cache), host as in the [mini set](separation-mini-set.md#measured-on-the-cpu-bandit-plus) (Intel i5-14600KF, 62.3 GiB RAM, torch 2.11.0+cpu in `.venv-separation` for the worker, shared host, load average about 1.2 at the start). The two windows are those of the mini set, but both go through `stem_window`: it takes the built clip (`find_clips` with `asr_only` needs only `metadata.json`, `ja.srt` and the video, which the built clip has; [bench.py](../../src/pewpew_syncro/benchmarks/bench.py), `find_clips`), with `--window-seconds 60` so that the window is the whole clip. It scores the three stems with the Silero judge only; the reference-based values of the built clip (SI-SDR) belong to the separation bench and are not part of this check. The whole output is kept unchanged in [bench_stem-cache-mini-cpu_20261214.md](bench_stem-cache-mini-cpu_20261214.md) (only the repository prefix of the torch warning line is replaced by `<repo>`; the wall seconds and exit codes are in its `==` header lines, taken with `date` around each call).

Commands (repository root; `.venv/bin/python` is what `uv run python` runs; `uv` was not on the path of this host):

```bash
# run A (cold, empty cache) and run B (the same two commands again); B has --out .../B/...
python -m pewpew_syncro.benchmarks.stem_window --clips built-inakura-terraces --window-seconds 60 \
  --separation-model bandit-plus --out benchmarks/results/stem-cache-mini/A/stem-window-built
python -m pewpew_syncro.benchmarks.stem_window --clips sisters-gion-1936 \
  --separation-model bandit-plus --out benchmarks/results/stem-cache-mini/A/stem-window-film
```

| Run | Window | Stems | Wall time of the call | Worker wall / model time |
| --- | --- | --- | --- | --- |
| A (cold) | built clip, 60 s | separated (stored in the cache) | 461 s | 455.4 s / 455.18 s, peak RAM 1.89 GiB |
| A (cold) | film window, 30 s | separated (stored in the cache) | 266 s | 261.35 s / 261.16 s, peak RAM 1.79 GiB |
| **A total** | 90 s | | **727 s (12 min 7 s)** | |
| B (cached) | built clip, 60 s | from the cache | 5 s | not measured |
| B (cached) | film window, 30 s | from the cache | 4 s | not measured |
| **B total** | 90 s | | **9 s** | |

- **Run A** is inside the budget of about 15 minutes (900 s), with 173 s to spare. It separated both windows and stored two entries ([size](#size)). Its seconds are of one run on a shared host: the worker seconds are 5 % below and 1 % above the earlier runs of the same windows ([mini set](separation-mini-set.md#measured-on-the-cpu-bandit-plus): 480.6 s in the bench, 258.5 s in `stem_window`), which is inside what that page calls indicative.
- **Run B** separated nothing: both rows say `from the cache`, have `"worker": null` and `"timing": "from cache, not measured"`, and no `worker.log` was written. Its 9 s are not a separation time. They are what remains: start of Python, the SHA-256 of the model's weights and config (once per run), the ffmpeg extraction of the track, cutting the window, the hash of its samples, copying the stems out of the entry with their checksums, and the Silero scoring.
- **Metrics identical.** The metric JSON of A and B (RMS in the cues, Silero shares, the mix share, window bounds and cue counts) without the fields that say where the stems came from or how long they took (`stems_from`, `cache`, `worker`, `timing`, `outputs`):

  ```bash
  diff <(python3 norm.py A-built.txt) <(python3 norm.py B-built.txt)   # no output
  diff <(python3 norm.py A-film.txt)  <(python3 norm.py B-film.txt)    # no output
  ```

  `norm.py` loads the JSON line of the output, deletes those five keys and prints the rest sorted. Both diffs print nothing; the file `norm.py` is a ten-line helper in the git-ignored `benchmarks/results/stem-cache-mini/` and is not committed. The `speech.wav`, `stems/music.wav` and `stems/effects.wav` of the film window are byte-identical in A and B (`cmp`).
- **The values** are those of the earlier runs: film window Silero share 0.312 in `speech`, 0.574 in `music`, 0.716 in `effects`, against 0.953 in the mix; built clip 0.911, 0.033 and 0.000 against 0.904.

What the saving is: for the mini set a cached check takes 9 s instead of 727 s, so a task that only changes the scoring does not wait twelve minutes for the same stems. It is valid only for an unchanged key; the first run in an empty cache costs the full 727 s.
