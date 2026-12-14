# Mini set of the voice separation (CPU)

The mini set is the short check of the voice separation that a worker runs on the CPU: two runs, about 90 s of audio, one model, one command. It tells in about a quarter of an hour whether the speech lands in the right stem. It is not a benchmark of runtime, memory or quality over all clips.

## What it is

| Part | Clip | Audio | Why |
| --- | --- | --- | --- |
| 1. Built clip | `built-inakura-terraces` | 60 s, the whole clip | The only clip with true stems ([clips.md](clips.md#built-clip-with-true-stems)), so it is the only one with the reference-based values (SI-SDR, speech left in the background) |
| 2. Film window | `sisters-gion-1936`, 44.2 to 74.2 s | 30 s, 12 cues, 23.8 cue seconds | A film window where the stems show the direction (see below) |

Together that is 90 s of audio. The files are `benchmarks/media/<clip>/clip.mkv` of both clips; the script stops with the command that fetches a missing one.

**Why this film window.** On the 30 s windows of the five public clips ([separation-parts-eval.md, section 6](separation-parts-eval.md#6-per-stem-check-on-30-s-windows-cpu)) BandIt Plus does not put the speech into the `speech` stem on four of them. `sisters-gion-1936` is the one where the two models differ most clearly, and the speech in its mix is the densest:

- The Silero judge finds speech in 0.953 of the cue time of the mix (the highest of the five windows, 12 cues).
- BandIt Plus has 0.312 of it in `speech` (33 % of the mix share), 0.574 in `music` and 0.716 in `effects`.
- Bandit v2 multi has 0.747 in `speech` (78 %), 0.300 in `music` and 0.050 in `effects` ([section 8](separation-parts-eval.md#8-bandit-v2-multi-per-stem-on-30-s-windows-cpu)). It is the only one of the four failing windows where Bandit v2 moves the speech into `speech` clearly; on `humanity-balloons-1937` it does so partly (0.556 of 0.827), on `sisters-gion-quiet-1936` and `priest-of-darkness-fight-1936` not.
- `mr-thank-you-1936` works with both models (0.786 and 0.795 of 0.822), so it would show no direction.

So a change of model, or of anything in the separation, that moves the speech shows on this window as a change of the three Silero shares.

## The command

From the repository root, in the foreground:

```bash
scripts/separation-mini.sh                                  # BandIt Plus, the default
scripts/separation-mini.sh --separation-model bandit-v2-multi --inference-batch-size 1   # the opt-in model
```

Options: `--separation-model bandit-plus|bandit-v2-multi` (default `bandit-plus`) and `--inference-batch-size N` (passed on to both runs; 1 lowers the RAM peak of Bandit v2, see [memory peak](separation-parts-eval.md#memory-peak-of-bandit-v2-multi-ram-on-the-cpu)). The script does not fetch the weights of `bandit-v2-multi`; its first run stops with the command to run. Before it starts it checks `uv`, `.venv-separation` and both clips and stops with exit 2 and the command that fixes a missing piece (`UV_PROJECT_ENVIRONMENT=.venv-separation uv sync --extra separation-cpu`, `uv run pewpew-syncro-fetch-clips --only <clip>`). The mini set is one model per call: do not run both models one after the other in one session, and do not add the five-window check.

**The two runs go strictly one after the other, in the foreground.** The script starts no background job and no second process in parallel, takes a lock (`benchmarks/results/separation-mini.lock`) and refuses to start while another mini set or a `pewpew_syncro.separation_worker` runs. Do not start anything else of your own while it runs: the CPU is shared with the model, and a second job makes the seconds slower and the figures useless. A failed first run stops the script (exit code of that run), and the second does not start.

What each run calls:

1. `SEPARATION_EXTRA=cpu SEAM_PART_SECONDS=0 SKIP_FETCH=1 scripts/bench-separation.sh --clips built-inakura-terraces --separation-model MODEL` (parts of 300 s, so one part, and no seam run, as in [bench_separation-built-cpu_20261213.md](bench_separation-built-cpu_20261213.md); see [Separation script](bench.md#separation-script)).
2. `uv run python -m pewpew_syncro.benchmarks.stem_window --clips sisters-gion-1936 --separation-model MODEL --out benchmarks/results/separation-mini/<UTC time>/stem-window --no-stem-cache` (the per-stem check of [section 6](separation-parts-eval.md#6-per-stem-check-on-30-s-windows-cpu)); the timed run never uses the [stem cache](stem-cache.md).

## What it prints and where the outputs land

It prints, for each run, the output of the run itself, then a `== <run>: <seconds> s (exit <code>)` line:

- Run 1: the setup lines of `bench-separation.sh`, then the whole [bench report block](bench.md#separation-quality) of the built clip (the table with leakage, RMS in cues, loss out of cues, `voice_dB`, SI-SDR of voice and background, speech left in the background, the per-stem table and the result JSON line).
- Run 2: the table of the three stems (`speech`, `music`, `effects`) with RMS in the cues relative to the mix and the Silero share of the cue time, next to the Silero share of the mix, and the result JSON line with the worker's seconds and peak RAM.
- At the end: the wall time per run and the total.

Outputs (all under the git-ignored `benchmarks/results/`, relative paths):

| Path | What |
| --- | --- |
| `benchmarks/results/separation-mini/<UTC time>/built-clip.txt` | The printed output of run 1 |
| `benchmarks/results/separation-mini/<UTC time>/stem-window.md` | The printed output of run 2 |
| `benchmarks/results/separation-mini/<UTC time>/stem-window/sisters-gion-1936/` | `window.wav`, `speech.wav`, `background.wav`, `stems/music.wav`, `stems/effects.wav`, `worker.log` |
| `benchmarks/results/separation/<UTC time>/` | The bench's own folder of run 1: `report-block.txt`, `result.json`, the listening excerpts and the stems |

**Stem cache.** The mini set itself never uses the [stem cache](stem-cache.md) (its seconds are measured). A task that only changes the scoring of the same two windows can run `stem_window` with the cache on: 727 s cold, 9 s cached ([measured](stem-cache.md#measured-cold-and-cached-run-on-the-mini-set-cpu-bandit-plus)); `--no-stem-cache` switches it off.

## Measured on the CPU (BandIt Plus)

One mini set, run alone and in the foreground, 2026-12-14, commit `c9d80e2`, Intel i5-14600KF (14 cores, 20 threads), 62.3 GiB RAM, torch 2.11.0+cpu in `.venv-separation`, BandIt Plus with weights already in the model cache. The whole output is kept unchanged in [bench_separation-mini-cpu_20261214.md](bench_separation-mini-cpu_20261214.md) (only the home prefix of two warning lines is replaced by `<repo>`; the last line, `exit 0`, is the exit status of the script, added by the caller).

| Run | Audio | Wall time of the run (script) | Worker / model time | Peak RAM (GiB) | Earlier run of the same |
| --- | --- | --- | --- | --- | --- |
| 1. Built clip `built-inakura-terraces` | 60 s | 507 s | 500.2 s | 1.77 | 480.6 s ([bench_separation-built-cpu_20261213.md](bench_separation-built-cpu_20261213.md)) |
| 2. Film window `sisters-gion-1936` | 30 s | 289 s | 284.5 s (model 284.3 s) | 1.78 | 258.5 s ([bench_stem-window-plus_20261214.md](bench_stem-window-plus_20261214.md)) |
| Total | 90 s | **796 s (13 min 16 s)** | | | 739 s |

The wall time of the script is the worker time plus the start of the bench or of `uv` and the scoring with Silero. The seconds come from one run on a shared host (load average about 3.7 at the start; nothing of mine ran beside it): the two runs are 4 % and 10 % slower than the earlier ones, and an earlier check on a busier host took 322 s for a window that otherwise took 259 s ([section 6](separation-parts-eval.md#6-per-stem-check-on-30-s-windows-cpu)). Read them as indicative, not as a spread.

The values of the run, for comparison with a later one (they are the same as in the earlier runs):

| Run | Values |
| --- | --- |
| Built clip | leakage 0.000, SI-SDR of the voice 24.0 dB and of the background 18.3 dB, speech left in the background -47.1 dB, loss out of the cues -39.5 dB |
| Film window | Silero share of the cue time in `speech` 0.312, in `music` 0.574, in `effects` 0.716, against 0.953 in the mix |

**Against the target.** The target is about 15 minutes (900 s) for one model. The measured total of 796 s meets it, with 104 s (12 %) to spare. The margin is small: on a host that is 13 % slower the total passes 900 s. No change is needed now. If the target is missed on a busy host, the smallest change is a shorter built-clip run (for example the first 30 s of the clip, roughly 250 s less), which would have to be built first; it is not part of this set today.

First-time setup is not part of these seconds: uv, the `.venv-separation` environment (13 s here with the packages cached) and the two clips (about 1.5 min here, mainly waiting for the download of one source of the built clip, which Wikimedia limited once). Later runs start at once.

## How to read it

On the CPU the mini set answers one question, the direction: **does the speech land in the right stem?**

- Film window: in which of `speech`, `music` and `effects` is the speech? `speech` should have the largest Silero share, close to the mix's 0.953. BandIt Plus gives 0.312 there and puts most of it in `effects`; a model or change that raises `speech` and lowers the other two moves in the right direction.
- Built clip: the same direction with the true stems as reference. `speech in bg` (about 0 dB = the speech is still in the background, very low = none), the SI-SDR of voice and background and the leakage say how much of the true speech reached the voice stem.

It does not answer:

- **Runtime.** The seconds are of one shared CPU, with the model on the CPU; the GPU time is another matter.
- **Memory.** Peak RAM on the CPU is not the peak VRAM of the GPU.
- **Quality on all clips.** Two short pieces are no sample of the five clips, the 1930s films or a whole episode; the Silero judge may fire on film noise, and nobody listened to the stems.
- **Modern anime.** Neither piece is modern anime. The four local-only Overlord clips are taken by the separation bench only when named and reported apart ([Human-reference clips in the separation bench](bench.md#human-reference-clips-in-the-separation-bench)); they are not part of the mini set and no worker runs them. Their numbers are the open part [`overlord-separation`](open-measurements.md#overlord-separation).

The numbers to compare with a GPU run come from the founder's measurement script ([open-measurements.md](open-measurements.md)), not from this set.

## Rules for worker runs on the CPU

These rules apply to every worker task that runs the voice separation on the CPU.

1. **The mini set is the default.** A task that needs a separation run on the CPU runs `scripts/separation-mini.sh` ([the command](#the-command)), one model per call. It took 796 s (13 min 16 s) for BandIt Plus, against a target of about 15 minutes ([measured](#measured-on-the-cpu-bandit-plus)).
2. **All five 30 s windows only on an explicit request.** Run them only when the task asks for it and gives a reason. The known cost on the CPU: 1290.8 s for BandIt Plus and 1728.7 s for Bandit v2 multi ([section 6](separation-parts-eval.md#6-per-stem-check-on-30-s-windows-cpu), [section 8](separation-parts-eval.md#8-bandit-v2-multi-per-stem-on-30-s-windows-cpu)).
3. **On the CPU check only the direction.** Does the speech land in the right stem, and for the built clip the reference-based values ([how to read it](#how-to-read-it)). Do not measure runtime, memory or quality over all clips on the CPU.
4. **Runtime, memory and all-clip quality go to the founder's GPU run, as a line.** Add the measurement as a part: an entry in [open-measurements.md](open-measurements.md#for-future-goals) and a line in `scripts/founder-measure.sh`, collected in the founder's one run. Never ask for a separate run, and no task waits for it.
5. **CPU runs go strictly one after the other, in the foreground.** Never in parallel, never as overlapping background runs; one variant at a time, and do not run the same window again in another variant unless the task asks for it. Why: overlapping runs slowed each other, and single runs then took up to 88 minutes, while a GPU separates a whole clip of up to 195 s in 52 to 64 s ([section 1](separation-parts-eval.md#1-stability-runtime-peak-vram-peak-ram)).
