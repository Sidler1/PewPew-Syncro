# Evaluation: part-wise voice separation on the RX 9070

What the founder's run of `scripts/founder-measure.sh` (2026-12-07, commit 31c6130) says about the part-wise voice separation (BandIt Plus, parts of 300 s with 5 s overlap, [usage.md](../usage.md#voice-separation)). Sections 1 to 5 use only the committed result files; nothing in them was measured, estimated or edited, and a value that the files do not hold is marked **absent**. Sections 6 and 8 are the exception: CPU measurements made for this page (BandIt Plus in section 6, Bandit v2 `multi` in section 8). Section 9 reads the founder's second GPU run (2026-12-15) the same way as sections 1 to 5, from its kept blocks only; the figures of sections 1 to 8 stay as the history of their own runs.

Sources, all unchanged copies of the report blocks ([kept blocks](bench.md#kept-report-blocks)):

- **Clip block:** [bench_separation_20261207.md](bench_separation_20261207.md) (`separation-clips`; result JSON line inside it, `Results: benchmarks/results/separation/20261207T143326Z/result.json`).
- **Other blocks of the same run:** the `bench_*_20261207.md` files next to it, read only for their `status:` line (section 4).
- **Script and part list:** [founder-measure.sh](../../scripts/founder-measure.sh), [open-measurements.md](open-measurements.md).

## Summary

| Question | Answer |
| --- | --- |
| Whole episode in parts within 8 GB? | **Not answered.** The committed files hold no episode result (section 1); the episode part of the run of 2026-12-15 crashed in the ASR step ([section 9.5](#95-parts-of-the-run-without-values-and-what-stays-open)). Every clip fits in one part (at most 195.3 s), so no clip ran with 300 s parts and a seam |
| Quality per clip | Measured on 6 clips: leakage 0.008 to 0.920, RMS in the cues -0.0 to -2.4 dB, loss out of the cues -22.4 to -36.7 dB. On the five public clips the leakage is 0.96 to 1.00 of `mix_speech_in_cues`, i.e. almost none of the speech Silero hears in the mix was removed; the dbz `mix_speech_in_cues` is 0.434 since the run of 2026-12-15 ([section 9.3](#93-dbz-goku-vs-vegeta-local-only-bandit-v2)) |
| Seams | Measured with parts of 45 s and 5 s overlap, not 300 s: 19 seams, largest sample difference 0.3497, metrics unchanged within 0.8 dB. 300 s with 5 s overlap is **neither confirmed nor refuted**; the numbers do not point to a longer overlap, and the one large value needs listening (section 3) |
| Failures | Separation: the episode part is missing; the cause is not in the files. Same run, outside separation: `split-on-run1` and `split-on-run2` crashed (section 4; fixed since commit `9d6884e`) |
| Listening verdict | **Pending** (section 5); the sheet of the run of 2026-12-15 is still empty |
| Which stem holds the speech (CPU, 30 s windows, 5 public clips) | On 4 of 5 clips the `effects` stem, not `speech`, holds most of the speech the Silero judge hears in the cues; only `mr-thank-you-1936` has it in `speech` ([section 6](#6-per-stem-check-on-30-s-windows-cpu)). The stem names are not swapped, so this is the model's behaviour on 1930s audio and the starting point for the Bandit v2 comparison ([section 7](#7-finding-speech-is-not-separated-on-1930s-audio)) |
| Bandit v2 `multi` per stem (CPU, same 30 s windows) | Silero judge, one window per clip: v2 moves the speech into `speech` clearly on `sisters-gion-1936` (0.747 against 0.312 of BandIt Plus) and partly on `humanity-balloons-1937` (0.556 against 0.467); not on `sisters-gion-quiet-1936` (0.081) and `priest-of-darkness-fight-1936` (0.030, unchanged). 339 to 355 s per window, 9.7 to 11.2 GiB peak RAM on the CPU ([section 8](#8-bandit-v2-multi-per-stem-on-30-s-windows-cpu)). The RAM peak comes from inference (8 chunks per forward pass in the pinned config), not from the load; the opt-in `--inference-batch-size` lowers it to 6.1 GiB (4) and 2.2 GiB (1) with the same stems up to rounding ([memory peak](#memory-peak-of-bandit-v2-multi-ram-on-the-cpu)). Nobody listened; this row has no GPU value, the GPU run is the next row |
| Bandit v2 `multi` on the GPU (run of 2026-12-15, 1 chunk) | Silero judge, one run: leakage 0.231, 0.125, 0.264 and 0.602 on the four 1936 clips where BandIt Plus had 0.755, 0.758, 0.920 and 0.789 (below 0.5 on three of the four; `sisters-gion-quiet-1936` stays above), 0.000 on `dbz-goku-vs-vegeta`, 0.000 to 0.189 on the four Overlord clips against 0.074 to 0.546 for BandIt Plus. Peak VRAM 1.30 GiB reserved, 0.98 GiB allocated. A larger loss out of the cues on every clip, nobody listened, the pinned 8 chunks and the whole episode not measured ([section 9](#9-founder-gpu-run-of-2026-12-15-bandit-v2-and-overlord)) |

## 1. Stability: runtime, peak VRAM, peak RAM

**Whole episode, 300 s parts: absent.** [bench_separation_20261207.md](bench_separation_20261207.md) has no `Episode run:` section and no episode result JSON, and no file of the run names one. So the runtime, peak VRAM and peak RAM of the 5 parts of a 24-minute episode were not measured, and "within 8 GB for the whole episode" is not shown. The only whole-episode figures in the repository are from the old whole-file trial, before the step separated in parts: 394.62 s, 0.97 GiB VRAM reserved, 10.26 GiB RSS ([bench_separation-episode_20261206.md](bench_separation-episode_20261206.md)). They are history and do not describe the pipeline step.

**What the run does show** (one part per clip, all six clips ran, `"skipped":{}`, `"failed":{}`, `status: ok`; [bench_separation_20261207.md](bench_separation_20261207.md), clip table and result JSON):

| Value | Result | Where |
| --- | --- | --- |
| Peak VRAM reserved | 0.97 GiB on every clip (allocated 0.71 GiB), far below the 8 GiB limit | `peak VRAM GiB`; JSON `peak_vram_allocated_gib` |
| Peak RAM (RSS) | 2.79 to 2.88 GiB; the maximum, 2.88 GiB, is the 195.3 s clip | `peak RSS GiB` |
| Runtime, normal run | 52.3 to 63.7 s per clip; 345.1 s for the 945.4 s of audio of the six clips (the sum of six runs, not an episode) | `wall s`, `TOTAL` |
| Model time | 50.9 to 61.75 s per clip, the largest part of the wall time | JSON `model_seconds` |
| Runtime, parted run (45 s parts) | 66.2 to 87.4 s per clip, 1.13 to 1.56 times the normal run (derived from the two `wall_seconds`) | JSON `seam.parted.wall_seconds` |
| Peak VRAM and RAM of the parted run | **Absent**: the block records only its wall time | JSON `seam.parted` |

These values hold for one part of up to 195 s on the RX 9070. How the peak RAM grows over 5 parts is not in the files of this run. The CPU run with synthetic tracks rose from 2.79 GiB (one part) to 3.18 GiB (3 parts) ([voice-separation-trial.md](../research/voice-separation-trial.md#peak-ram-with-parts-cpu)); it is another device and no substitute.

## 2. Quality per clip

Source: clip table of [bench_separation_20261207.md](bench_separation_20261207.md) (normal run, one part). Definitions: [bench.md](bench.md#separation-quality).

| Clip | Cues | Leakage | mix_speech_in_cues | Leakage / mix_speech | RMS in cues (dB) | Loss out of cues (dB) |
| --- | --- | --- | --- | --- | --- | --- |
| dbz-goku-vs-vegeta | 24 | 0.008 | 0.434 (block of 2026-12-15, [section 9.3](#93-dbz-goku-vs-vegeta-local-only-bandit-v2)) | not formed here: the two values are from two runs | -2.0 | -26.1 |
| humanity-balloons-1937 | 27 | 0.755 | 0.767 | 0.98 | -1.2 | -30.2 |
| mr-thank-you-1936 | 24 | 0.758 | 0.776 | 0.98 | -2.4 | -22.4 |
| priest-of-darkness-fight-1936 | 12 | 0.153 | 0.159 | 0.96 | -0.4 | -26.3 |
| sisters-gion-1936 | 57 | 0.920 | 0.920 | 1.00 | -0.4 | -29.1 |
| sisters-gion-quiet-1936 | 18 | 0.789 | 0.789 | 1.00 | -0.0 | -36.7 |
| TOTAL (means) | 162 | 0.564 | open (five clips: 0.682) | open | -1.1 | -28.5 |

- **Voice leakage** (share of cue time with speech in the background stem, 0 = none): two clips are low (`dbz-goku-vs-vegeta` 0.008, `priest-of-darkness-fight-1936` 0.153) and four are high (0.755 to 0.920). The judge is Silero, which may also flag noise and music in the narrow-band 1930s clips ([bench.md](bench.md#separation-quality)), so a high value is not proof of audible speech. `humanity-balloons-1937` has 0.755 here and had 0.755 in the earlier CPU check ([open-measurements.md](open-measurements.md#separation-clips)), so the GPU run reproduces it; the runtime fell from 1064.9 s on the CPU to 56.6 s.
- **`mix_speech_in_cues` and what the separation removed.** `mix_speech_in_cues` is the same Silero judge run on the original mix instead of the background stem ([bench.md](bench.md#separation-quality)): the most speech the judge can find in the cues before any separation. `Leakage / mix_speech` is therefore the share of the speech Silero hears in the mix that is **not removed** from the background (1.00 = nothing removed, 0 = everything removed). The five public clips have 0.96 to 1.00: the background keeps 98 % (`humanity-balloons-1937`), 98 % (`mr-thank-you-1936`), 96 % (`priest-of-darkness-fight-1936`) and all (`sisters-gion-1936`, `sisters-gion-quiet-1936`, values equal to the last digit) of what the judge hears in the mix. So the high leakage of those four clips is not the model adding speech: the judge hears that much in the mix already, and the model removed almost none of it **by this metric**. Whether that speech is audible or the judge fires on 1930s noise cannot be told from this value ([leak_floor](bench.md#separation-quality) was not in the committed block of the run), and the separation may still have lowered the level of the voice without dropping it below Silero's threshold (the RMS in the cues falls by 0.0 to 2.4 dB only). `priest-of-darkness-fight-1936` is the only public clip where the judge hears little speech in the mix (0.159), and its leakage is just as low. The values of the public clips were computed on the CPU, with no separation model, from the fetched clips and their `ja.srt` cues (the same 27, 24, 12, 57 and 18 cues and cue seconds as in the GPU run); the command is in [bench.md](bench.md#separation-quality). The mean of 0.682 is over these five clips only and is not the TOTAL of six.
- **`dbz-goku-vs-vegeta`: answered by the run of 2026-12-15.** Its `mix_speech_in_cues` is **0.434** ([bench_separation-bandit-v2_20261215.md](bench_separation-bandit-v2_20261215.md); the value does not depend on the model). The text of this page before that run said it was open because the video is local-only; the leakage of 0.008 above is from the older run and the 0.434 from the newer one, so no ratio is formed here. The TOTAL row keeps `open` for the same reason: the six-clip mean was never computed with this value.
- **RMS in the cues:** -0.0 to -2.4 dB. The background is nearly as loud as the mix inside the cues, so little energy was removed there. This agrees with the high leakage on four clips; the file gives no threshold, because [there was no measured range before this run](bench.md#separation-quality).
- **Music and effects loss outside the cues:** -22.4 to -36.7 dB (-120 = nothing lost, 0 = all lost). The largest loss is `mr-thank-you-1936` at -22.4 dB; the smallest `sisters-gion-quiet-1936` at -36.7 dB. Whether -22 dB is audible is a listening question.
- **Not shown by these values:** how the stems sound ([section 5](#5-listening-verdict)). The listening rating of the separation is still open ([voice-separation-trial.md](../research/voice-separation-trial.md#founder-listening-rating)).

## 3. Seams: parted run against the one-part run

The seam comparison separates each clip again in **parts of 45 s with 5 s overlap** and compares it with the normal run, which is one part for every clip here (`1p`). The parts of 45 s, not 300 s, are what produced seams: no clip is longer than 300 s, so a seam of the production size (300 s) was **not exercised**. Source: seam table and seam lines of [bench_separation_20261207.md](bench_separation_20261207.md); the largest difference is the largest absolute sample difference of the two background stems within 2.5 s either side of a seam (full scale 1.0).

| Clip | Seams | Leakage delta | RMS delta (dB) | Loss delta (dB) | Largest seam difference (position) |
| --- | --- | --- | --- | --- | --- |
| dbz-goku-vs-vegeta | 4 | -0.008 | +0.0 | +0.3 | **0.3497** (82.5 s); others 0.0354, 0.0136, 0.0328 |
| humanity-balloons-1937 | 3 | +0.000 | +0.1 | -0.3 | 0.0066 (82.5 s) |
| mr-thank-you-1936 | 3 | +0.002 | -0.3 | +0.8 | 0.0912 (82.5 s); others 0.0201, 0.0078 |
| priest-of-darkness-fight-1936 | 3 | +0.000 | +0.0 | -0.0 | 0.0013 (42.5 s) |
| sisters-gion-1936 | 3 | +0.001 | -0.3 | +0.2 | 0.0128 (82.5 s) |
| sisters-gion-quiet-1936 | 3 | +0.000 | -0.0 | -0.6 | 0.0046 (42.5 s) |

**What the numbers say**

- **The clip metrics do not move.** Over the 19 seams of six clips the three metrics change by at most 0.008 (leakage), 0.3 dB (RMS) and 0.8 dB (loss). Parting does not change the picture of section 2.
- **Most seams are close to identical.** 13 of 19 seams have a largest difference of 0.0128 or less, 12 of them below 0.01; five are 0.02 or more (0.0201, 0.0328, 0.0354, 0.0912, 0.3497).
- **One value is large:** 0.3497 on `dbz-goku-vs-vegeta` at 82.5 s (an action clip), then 0.0912 on `mr-thank-you-1936` at 82.5 s. Both are the second seam of their clip. The files cannot say whether these are a crossfade defect or the model separating a loud transient differently with different context: the metric compares two separate model runs, and the files hold no difference away from a seam to compare with.

**Overlap conclusion.** 300 s parts with 5 s overlap are **not confirmed** by this run, because no seam of that size was measured. The 5 s overlap itself did not fail on 45 s parts: the metrics are unchanged and 18 of 19 seams differ by 0.0912 or less. A longer overlap is **not indicated by the numbers**: no metric changes with the seams, and the one large value (0.3497) is a single seam of one clip, which a longer overlap is not shown to fix. The decision on it rests on listening to that seam ([section 5](#5-listening-verdict)); if it is audible, a longer overlap can be tested on the same clip with `SEAM_OVERLAP_SECONDS`, which would be a new measurement and is not asked for here.

## 4. Failures

**Separation part, missing: `separation-episode`.** No committed file holds an episode block, an episode JSON or an episode stem (section 1). The cause is **not stated in any committed file**: the logs, the exit codes and the summary of the script are written to `benchmarks/results/founder-measure/20261207T143321Z/` (the folder named in the `Results:` line of [bench_split-on-run1_20261207.md](bench_split-on-run1_20261207.md)), which is git-ignored and was not committed. What the script does without the input: with no `--episode FILE` it marks the part `skipped` with "needs the episode file: run the script again with --episode FILE" ([founder-measure.sh](../../scripts/founder-measure.sh), `run_part` and the `separation-episode` branch), and the clip block is written all the same. That fits the files but is not confirmed by them.

**Separation part, clips: no failure.** `status: ok`, six clips, `"skipped":{}`, `"failed":{}` ([bench_separation_20261207.md](bench_separation_20261207.md)). The exit code is not in the block.

**Other parts of the same run, crashed (outside the separation, listed because the run was asked for failures):**

| Part (files) | Cause from the file | Exit code |
| --- | --- | --- |
| `asr-split-gaps-gpu`, `split-on-run1` and `split-on-run2` ([run1](bench_split-on-run1_20261207.md), [run2](bench_split-on-run2_20261207.md)) | `status: CRASHED`: "CRASH in preset best, clip humanity-balloons-1937, step transcribe; results above are partial." The traceback ends in `transformers/models/whisper/generation_whisper.py`, line 355, `_extract_token_timestamps`: `IndexError: index 0 is out of bounds for dimension 0 with size 0`, reached from `steps/asr.py` `generate_ids` (line 454) with `asr_split_at_gaps: true`. It happens in both runs, on the same clip. **Fixed since commit `9d6884e`** (regression test in `tests/test_asr.py`; a GPU out-of-memory in that step reaches the batch-size fallback since commit `b28a1ac`); this table is the record of the run, and the `on` half is open until the next run checks the fix on the GPU ([open-measurements.md](open-measurements.md#asr-split-gaps-gpu)). Before it, `dbz-goku-vs-vegeta` needed the batch lowered 4 -> 2 "after GPU out of memory", and the block warns "a step used more than 8 GiB of VRAM" (peak VRAM ASR 15.89 GiB in run1, 15.12 GiB in run2). The two runs without the setting finished with 6.34 GiB (`split-off-run1`) | Absent from the files |

The other 25 blocks of the run, the separation block among them, have `status: ok` (checked by their first `status:` line). `episode-merge-gap-3` is on hold in the script and was not meant to run.

## 5. Listening verdict

**Verdict: pending.** Nobody has listened to the stems or the seams (the listening sheet the run of 2026-12-15 prepared, [listening-sheet_20261215.md](listening-sheet_20261215.md), is empty); the metrics above are not a rating ([voice-separation-trial.md](../research/voice-separation-trial.md#founder-listening-rating)). The WAV files are not in the repository: they were written to the founder's machine under the git-ignored `benchmarks/results/`, in the folder of the result JSON line of [bench_separation_20261207.md](bench_separation_20261207.md). I could not open them from here, so their presence is not verified.

**Seam excerpts** (20 s of the parted background, 45 s parts, centred on the first seam at 42.5 s; the excerpt starts at 32.5 s in every clip, JSON `seam.excerpt_start_s`), relative to the repository root on the founder's machine:

- `benchmarks/results/separation/20261207T143326Z/excerpts/dbz-goku-vs-vegeta.background_seam1.wav`
- `benchmarks/results/separation/20261207T143326Z/excerpts/humanity-balloons-1937.background_seam1.wav`
- `benchmarks/results/separation/20261207T143326Z/excerpts/mr-thank-you-1936.background_seam1.wav`
- `benchmarks/results/separation/20261207T143326Z/excerpts/priest-of-darkness-fight-1936.background_seam1.wav`
- `benchmarks/results/separation/20261207T143326Z/excerpts/sisters-gion-1936.background_seam1.wav`
- `benchmarks/results/separation/20261207T143326Z/excerpts/sisters-gion-quiet-1936.background_seam1.wav`

**Gap:** the excerpts cover the **first** seam only. The two largest differences (0.3497 and 0.0912) are at the **second** seam, 82.5 s, of `dbz-goku-vs-vegeta` and `mr-thank-you-1936`, which no excerpt contains; the first seam of `dbz-goku-vs-vegeta` has 0.0354. Listening to the 82.5 s seams needed an excerpt that the script did not cut then (ticket 2 of the report). The run of 2026-12-15 names such excerpts (`background_seam_max.wav` from 72.5 s for `dbz-goku-vs-vegeta`, `priest-of-darkness-fight-1936` and `sisters-gion-1936`, [block](bench_separation-bandit-v2_20261215.md)); they are on the founder's machine, not in the repository, and unlistened.

**Mix and background excerpts** (same offset in both, `excerpt_start_s` in the JSON: 2.4, 1.0, 1.39, 4.03, 0.11 and 17.29 s for the clips in table order): `benchmarks/results/separation/20261207T143326Z/excerpts/<clip>.mix.wav` and `<clip>.background.wav`.

**Background track of the episode `.mkv`:** **no path exists**, because there was no episode run (section 1). Nothing in the committed files names an episode stem or a `.mkv`. After an episode run the stem would be `benchmarks/results/separation/<UTC time>/episode-best/*.background.wav` with the seam excerpts `excerpts/<episode name>.background_seam1.wav` and `..._seam2.wav` ([bench-separation.sh](../../scripts/bench-separation.sh)); the background audio track inside the muxed `.mkv` is described in [usage.md](../usage.md#background-track).

| Point | Rating |
| --- | --- |
| Seam audible in the six seam excerpts | pending |
| Seam audible at 82.5 s of `dbz-goku-vs-vegeta` and `mr-thank-you-1936` | pending, excerpt missing for the run of 2026-12-07; the run of 2026-12-15 has one for `dbz-goku-vs-vegeta` (unlistened) |
| Voice removed, music and effects kept (background excerpts) | pending |
| Background track of an episode | pending, no episode run (the run of 2026-12-15 crashed) |

## 6. Per-stem check on 30 s windows (CPU)

Question: the background stem is `music` plus `effects` ([usage.md](../usage.md#voice-separation)); the clip table of section 2 shows that it keeps the speech the judge hears in the mix. Which of the three BandIt Plus stems holds that speech? This is measured on the CPU on a short window of each of the five public clips, with the stems written one by one (`--stems-dir` of the separation worker). It is not a GPU run, no founder run was needed, and nothing in the pipeline or its defaults changed. `dbz-goku-vs-vegeta` is local-only and not part of it.

**Ran on:** commit `16c176b` (the analysis module `src/pewpew_syncro/benchmarks/stem_window.py`; the commit that adds this section changes no code). BandIt Plus weights `model_bandit_plus_dnr_sdr_11.47.chpt` from the model cache (`<cache>/pewpew-syncro/bandit-plus`; no download was needed), separation environment `.venv-separation` with torch 2.11.0+cpu, `--cpu`, parts of 300 s (so every 30 s window is one part, no seam).

**Window rule.** The window is 30 s long and lies inside the clip. It is the one with the most cue time: the cues of the clip's `ja.srt` are merged (overlaps count once), and the window start is tried at every cue start, at every cue end minus 30 s and at both clip edges; the window with the largest cue time wins, the earliest one on a tie (`densest_window`, checked against a 0.02 s grid search on the five clips, which found nothing larger). The window is cut from the same 44.1 kHz stereo track the separation step extracts (`extract_track`, Japanese track, aligned with the video), written as 16-bit WAV and separated; the cues are clipped to the window and moved to start at 0.

**Metrics** (the helpers of the separation bench, [bench.md](bench.md#separation-quality); nothing new in the definitions): *RMS in cues* is the RMS of the stem inside the window's cues relative to the RMS of the mix there, in dB (0 dB = as loud as the mix; -100 dB and lower = silent). *Silero share* is the share of the cue time in which the Silero judge, with the settings of `voice_leakage`, finds speech in that stem; the *mix* column is the same judge on the window's mix (`mix_speech_in_cues` of the window). The shares of the three stems are separate judge runs on separate signals: they do not add up to the mix share, and a stem can have speech at the same time as another.

**Before you run this again:** a worker on the CPU runs the [mini set](separation-mini-set.md) by default and these five windows only on an explicit request ([Rules for worker runs on the CPU](separation-mini-set.md#rules-for-worker-runs-on-the-cpu)).

**Stem cache.** `stem_window` reuses the stems of an unchanged window from the [stem cache](stem-cache.md) unless `--no-stem-cache` is given; a hit has no worker seconds and no memory figure. The seconds and RAM in the tables below are of separated windows, so a run that measures them passes `--no-stem-cache`.

**Commands** (repository root; `uv run` is the project's way and does the same as the environment's own Python that was used here, because `uv` was not on this machine's path; the home and cache prefixes are left out):

```bash
uv run pewpew-syncro-fetch-clips --only humanity-balloons-1937 mr-thank-you-1936 priest-of-darkness-fight-1936 sisters-gion-1936 sisters-gion-quiet-1936
for clip in humanity-balloons-1937 mr-thank-you-1936 priest-of-darkness-fight-1936 sisters-gion-1936 sisters-gion-quiet-1936; do
  uv run python -m pewpew_syncro.benchmarks.stem_window --clips "$clip" --out benchmarks/results/stem-window
done
```

Each call runs the worker as `python -m pewpew_syncro.separation_worker <window.wav> --language ja --ffmpeg ffmpeg --model-dir <cache>/pewpew-syncro/bandit-plus --voice-out <out>/<clip>/speech.wav --background-out <out>/<clip>/background.wav --cpu --stems-dir <out>/<clip>/stems`, then scores `speech.wav`, `stems/music.wav` and `stems/effects.wav`. The windows, stems, worker logs and the result JSON line are in the git-ignored `benchmarks/results/` and are not committed.

**Windows and runtime** (CPU, the five clips one after the other with nothing else of mine running; the host is shared and its load average was about 14 at the start, so the seconds are indicative):

| Clip | Window (s) | Cues | Cue seconds | Worker wall (s) | Model (s) | Peak RAM (GiB) |
| --- | --- | --- | --- | --- | --- | --- |
| humanity-balloons-1937 | 0.000 to 30.000 | 10 | 22.50 | 259.4 | 259.2 | 1.77 |
| mr-thank-you-1936 | 0.000 to 30.000 | 9 | 19.69 | 258.4 | 258.3 | 1.80 |
| priest-of-darkness-fight-1936 | 116.920 to 146.920 | 3 | 13.16 | 255.9 | 255.7 | 1.77 |
| sisters-gion-1936 | 44.200 to 74.200 | 12 | 23.80 | 259.8 | 259.6 | 1.76 |
| sisters-gion-quiet-1936 | 27.200 to 57.200 | 8 | 19.65 | 257.3 | 257.1 | 1.79 |

The CPU separates 30 s of audio in 256 to 260 s (about 8.6 times slower than real time; 1290.8 s for the five windows); a 24-minute episode would take about 3.4 hours by simple scaling (not measured). The figures above are from runs with nothing else of mine running. A first run of `humanity-balloons-1937` made while the host was busier took 322 s with the same metrics, and runs that overlapped each other were slower still, so a runtime of this kind depends on the load of the machine.

**Per-stem table** (RMS in cues relative to the mix, in dB, and Silero share of the cue time; the metrics were the same in every run of a clip):

| Clip | Stem | RMS in cues rel. mix (dB) | Silero share in cues | Mix Silero share (same window) |
| --- | --- | --- | --- | --- |
| humanity-balloons-1937 | speech | -4.1 | 0.467 | 0.827 |
| | music | -7.8 | 0.384 | |
| | effects | -6.1 | 0.676 | |
| mr-thank-you-1936 | speech | -1.7 | 0.786 | 0.822 |
| | music | -7.1 | 0.050 | |
| | effects | -13.7 | 0.000 | |
| priest-of-darkness-fight-1936 | speech | -48.0 | 0.030 | 0.122 |
| | music | -101.6 | 0.000 | |
| | effects | -0.0 | 0.114 | |
| sisters-gion-1936 | speech | -5.8 | 0.312 | 0.953 |
| | music | -5.5 | 0.574 | |
| | effects | -6.7 | 0.716 | |
| sisters-gion-quiet-1936 | speech | -103.1 | 0.000 | 0.839 |
| | music | -32.1 | 0.056 | |
| | effects | -0.1 | 0.839 | |

**Reading** (what the numbers show; whether the speech is audible is a listening question, and the judge may also fire on the noise of 1930s films, [section 2](#2-quality-per-clip)):

- **Yes: a stem other than `speech` holds most of the speech on 4 of 5 clips, and it is `effects`.** Its Silero share is 0.68 against 0.83 of the mix on `humanity-balloons-1937` (82 % of what the mix has), 0.11 against 0.12 on `priest-of-darkness-fight-1936` (94 %), 0.72 against 0.95 on `sisters-gion-1936` (75 %) and 0.84 against 0.84 on `sisters-gion-quiet-1936` (all of it). In both of the last two the `speech` stem has less: 0.31 (33 % of the mix share) on `sisters-gion-1936` and 0.00 on the quiet one.
- **Two clips show the extreme.** On `sisters-gion-quiet-1936` the `speech` stem is silent in the cues (-103 dB) and the `effects` stem is as loud as the mix (-0.1 dB). On `priest-of-darkness-fight-1936` the `speech` stem is 48 dB below the mix and `effects` is at -0.0 dB, while `music` is silent (-102 dB). The stem called `effects` carries the whole signal here.
- **`music` is second on `sisters-gion-1936`** (0.574, 60 % of the mix share, against 0.312 for `speech`). On `humanity-balloons-1937` it has 0.384; elsewhere it has next to none (0.000 to 0.056).
- **`mr-thank-you-1936` is the exception:** `speech` has 0.786 (96 % of the mix's 0.822) at -1.7 dB, `music` 0.050 and `effects` 0.000. There the voice is in the stem that is called speech.
- **`humanity-balloons-1937` is mixed:** `speech` has 0.467 (56 % of the mix share), `effects` has more (0.676), and the two overlap, so the same cue time is counted in both.
- **Fits section 2.** The GPU run found that the background (music plus effects) keeps 96 to 100 % of the mix's speech share on the five clips; here the stem that carries it in most clips is `effects`. The stem names are not swapped in the worker: `STEM_NAMES` matches the stem order of msst 0.1.0 for BandIt Plus (task 965a0894, verify-only), so what the table shows is where the model puts the sound, not a labelling error of the worker.
- **Limits.** One window of 30 s per clip (3 to 12 cues, 13 to 24 cue seconds), one model run each, one device. The shares are of Silero's judgement, not of audible speech. What follows from it for the stem mapping is decided in [section 7](#7-finding-speech-is-not-separated-on-1930s-audio).

## 7. Finding: speech is not separated on 1930s audio

**Finding.** With BandIt Plus (`bandit-plus`, the default) the speech of the 1930s public clips is **not separated into the `speech` stem**. The background (`music` plus `effects`) keeps 96 to 100 % of the speech the Silero judge hears in the mix on the five public clips ([section 2](#2-quality-per-clip), GPU run), and on 4 of 5 clips the `effects` stem holds most of it ([section 6](#6-per-stem-check-on-30-s-windows-cpu), CPU, one 30 s window per clip). Only `mr-thank-you-1936` has the speech in `speech` (0.786 of the mix's 0.822). Limits as in section 6: one window per clip, the judge is Silero, and whether the speech is audible is a listening question ([section 5](#5-listening-verdict)).

**Decision: the stem mapping stays as it is; no code change.** The stem order of the worker is correct, so there is no mislabel to fix, and the leakage numbers of section 2 were not computed from a wrong mapping.

- **Evidence that `STEM_NAMES` matches the model** (task 965a0894, verify-only, msst 0.1.0, configs downloaded from the pinned URLs of `src/pewpew_syncro/separation.py` and checked against `MODEL_SHA256` and `V2_SHA256`):
  - `STEM_NAMES` is `speech, music, effects` for BandIt Plus and `speech, music, sfx` for Bandit v2 (`src/pewpew_syncro/separation_worker.py:61`); `join_stems` sums `music` and `effects` as the background (`:202-214`).
  - Config of BandIt Plus (`config_dnr_bandit_bsrnn_multi_mus64.yaml`): `training.instruments` is `speech, music, effects` (lines 42-45), `target_instrument: null` (49), `model.stems` the same three (10). Config of Bandit v2 (`config_dnr_bandit_v2_mus64.yaml`): `training.instruments` is `speech, music, sfx` (41-44), `target_instrument: null` (48), `kwargs.stems` the same three (11).
  - Model output order: the mask heads are a `ModuleDict` over `model.stems` and the wrapper stacks them in that order (`msst/models/bandit/core/model/bsrnn/core.py:45-53, 88-138`; `.../bsrnn/wrapper.py:314-319`; Bandit v2: `msst/models/bandit_v2/bandit.py:216-223, 333-364`), all under `.venv-separation/lib/python3.12/site-packages/`.
  - msst pairs name and tensor with `zip(training.instruments, estimated_sources)` (`msst/utils/model_utils.py:312-318, 596-615`; `msst/_inference.py:369-385`), and the worker looks stems up by name, never by position (`separation_worker.py:208-213, 222-227`). The run of 2026-12-06 printed `Instruments: ['speech', 'music', 'effects']` ([bench_separation-episode_20261206.md](bench_separation-episode_20261206.md)).
- **Why a different mapping would not help.** Counting `effects` as the voice would hold most of the speech on 4 of the 5 clips but is wrong on `mr-thank-you-1936` (`speech` 0.786, `effects` 0.000), and `humanity-balloons-1937` and `sisters-gion-1936` split the speech over two or three stems (section 6), so `effects` alone is not a clean voice there either. No fixed permutation of the three stems gives a clean voice on all five clips; the model's behaviour differs from clip to clip. Summing `speech` and `effects` as the voice would also drop the effects of the film.
- **Caveat.** The checkpoint weights were not read, so that the head named `speech` is the one trained on speech rests on the name-based loading of msst and on the measurements (voice leakage 0.008 on `dbz-goku-vs-vegeta`, `speech` at 0.786 on `mr-thank-you-1936`).

**Starting point for the Bandit v2 comparison and the later model choice.** The comparison of the opt-in `bandit-v2-multi` ([open-measurements.md](open-measurements.md#separation-clips-bandit-v2), part `separation-clips-bandit-v2` of the collected run) should be read against these BandIt Plus values, per clip: leakage / `mix_speech_in_cues` of 0.96 to 1.00 and, from section 6, the Silero share of `speech` against the mix (0.47 / 0.83, 0.79 / 0.82, 0.03 / 0.12, 0.31 / 0.95 and 0.00 / 0.84 on the clips in table order). A model counts as better for this material only if it moves the speech out of the background on the clips where BandIt Plus fails (`sisters-gion-quiet-1936`, `priest-of-darkness-fight-1936`, `sisters-gion-1936`, `humanity-balloons-1937`), not on `mr-thank-you-1936`, where it already works. Bandit v2 has the stems `speech, music, sfx` (same order of the names), so `join_stems` needs no change for it. No default, VRAM use or pipeline step is changed by this finding.

## 8. Bandit v2 multi per stem on 30 s windows (CPU)

Question: does the opt-in `bandit-v2-multi` ([usage.md](../usage.md#voice-separation)) put the speech of the 1930s clips into its `speech` stem on the clips where BandIt Plus did not ([section 6](#6-per-stem-check-on-30-s-windows-cpu), [section 7](#7-finding-speech-is-not-separated-on-1930s-audio))? This is the same per-stem check as section 6 with the other model, on the CPU. It is not a GPU run, no founder run was needed, and nothing in the pipeline, its defaults or the model choice changed. `dbz-goku-vs-vegeta` and the built clip are not part of it. BandIt Plus was not run again: its values are those of section 6.

**Ran on:** commit `467c368` plus these docs (no code change). Bandit v2 `multi` weights fetched with `pewpew-syncro-fetch-models --separation-model bandit-v2-multi --only-separation` (no host was blocked; `zenodo.org` and `raw.githubusercontent.com`), separation environment `.venv-separation` with torch 2.11.0+cpu, `--cpu`, parts of 300 s (one part per window, no seam). Host: Intel i5-14600KF, 20 logical cores, 62 GiB RAM, shared; the load average was about 12 at the start, so the seconds are indicative.

**Before you run this again:** all five windows with this model only on an explicit request, the [mini set](separation-mini-set.md) otherwise ([Rules for worker runs on the CPU](separation-mini-set.md#rules-for-worker-runs-on-the-cpu)).

**Stem cache:** add `--no-stem-cache` for a run that measures seconds or RAM; a cache hit has neither ([stem-cache.md](stem-cache.md)).

**Command** (same options as section 6 except the model; the five clips in one call, the paths are relative to the repository):

```bash
pewpew-syncro-fetch-clips --only humanity-balloons-1937 mr-thank-you-1936 priest-of-darkness-fight-1936 sisters-gion-1936 sisters-gion-quiet-1936
python -m pewpew_syncro.benchmarks.stem_window --separation-model bandit-v2-multi \
  --clips humanity-balloons-1937 mr-thank-you-1936 priest-of-darkness-fight-1936 sisters-gion-1936 sisters-gion-quiet-1936 \
  --out benchmarks/results/stem-window-v2
```

**Kept output.** The whole standard output of the run (table, note and the result JSON line) is committed unchanged as [bench_stem-window-v2_20261213.md](bench_stem-window-v2_20261213.md); the JSON line alone is [bench_stem-window-v2_20261213.json](bench_stem-window-v2_20261213.json). It holds no local path (the `outputs` fields are relative). The standard error of the run was the progress lines `stem window: <clip>` for the five clips and one warning of torch, which is kept here with the repository prefix replaced by `<repo>` (the only change):

```text
stem window: humanity-balloons-1937
<repo>/.venv/lib/python3.12/site-packages/torch/jit/_serialization.py:176: FutureWarning: `torch.jit.load` is deprecated. Please switch to `torch.export`.
  warnings.warn(
stem window: mr-thank-you-1936
stem window: priest-of-darkness-fight-1936
stem window: sisters-gion-1936
stem window: sisters-gion-quiet-1936
```

The windows, stems and worker logs are in the git-ignored `benchmarks/results/` and are not committed.

**Windows (same as section 6).** The tool picks the densest 30 s window by the rule of section 6. Per clip, the start and end equal those of the section 6 table: `humanity-balloons-1937` 0.000 to 30.000 s, `mr-thank-you-1936` 0.000 to 30.000 s, `priest-of-darkness-fight-1936` 116.920 to 146.920 s, `sisters-gion-1936` 44.200 to 74.200 s, `sisters-gion-quiet-1936` 27.200 to 57.200 s, with the same cue counts (10, 9, 3, 12, 8) and cue seconds (22.50, 19.69, 13.16, 23.80, 19.65). The mix's Silero share is therefore the same as in section 6 (0.827, 0.822, 0.122, 0.953, 0.839).

**Per-stem table** (RMS in cues relative to the mix, in dB, and Silero share of the cue time; Bandit v2 stems are `speech`, `music`, `sfx`, which the tool reports under the name `effects`; the BandIt Plus values are copied from section 6):

| Clip | Stem | Bandit v2 RMS (dB) | Bandit v2 Silero | BandIt Plus RMS (dB) | BandIt Plus Silero | Mix Silero |
| --- | --- | --- | --- | --- | --- | --- |
| humanity-balloons-1937 | speech | -1.7 | 0.556 | -4.1 | 0.467 | 0.827 |
| | music | -22.0 | 0.000 | -7.8 | 0.384 | |
| | effects | -6.2 | 0.373 | -6.1 | 0.676 | |
| mr-thank-you-1936 | speech | -1.6 | 0.795 | -1.7 | 0.786 | 0.822 |
| | music | -5.6 | 0.000 | -7.1 | 0.050 | |
| | effects | -59.2 | 0.000 | -13.7 | 0.000 | |
| priest-of-darkness-fight-1936 | speech | -60.7 | 0.030 | -48.0 | 0.030 | 0.122 |
| | music | -42.3 | 0.000 | -101.6 | 0.000 | |
| | effects | 0.0 | 0.106 | -0.0 | 0.114 | |
| sisters-gion-1936 | speech | -1.9 | 0.747 | -5.8 | 0.312 | 0.953 |
| | music | -6.2 | 0.300 | -5.5 | 0.574 | |
| | effects | -17.8 | 0.050 | -6.7 | 0.716 | |
| sisters-gion-quiet-1936 | speech | -25.0 | 0.081 | -103.1 | 0.000 | 0.839 |
| | music | -42.6 | 0.000 | -32.1 | 0.056 | |
| | effects | -0.1 | 0.842 | -0.1 | 0.839 | |

**CPU runtime and peak RAM** (worker, per window; peak RAM is the `peak_rss_gib` the worker reports, the same figure as in section 6; `/usr/bin/time` is not installed on this machine, so there is no second measurement):

| Clip | Worker wall (s) | Model (s) | Peak RAM (GiB) | BandIt Plus wall (s) | BandIt Plus peak RAM (GiB) |
| --- | --- | --- | --- | --- | --- |
| humanity-balloons-1937 | 347.7 | 347.5 | 11.15 | 259.4 | 1.77 |
| mr-thank-you-1936 | 354.8 | 354.6 | 9.69 | 258.4 | 1.80 |
| priest-of-darkness-fight-1936 | 345.2 | 345.0 | 11.15 | 255.9 | 1.77 |
| sisters-gion-1936 | 342.5 | 342.3 | 9.78 | 259.8 | 1.76 |
| sisters-gion-quiet-1936 | 338.6 | 338.4 | 9.78 | 257.3 | 1.79 |

The five windows took 1728.7 s (BandIt Plus: 1290.8 s), about 1.3 times as long, 339 to 355 s per 30 s window (about 11.5 times slower than real time). The peak RAM is 9.7 to 11.2 GiB, about 5.4 to 6.3 times that of BandIt Plus. Where it comes from and how to lower it: [memory peak](#memory-peak-of-bandit-v2-multi-ram-on-the-cpu). The model load took about 8 s. A run on a busier or quieter host will differ.

**Verdict on the four clips where BandIt Plus fails.** Silero share of the `speech` stem against the mix share, Bandit v2 next to BandIt Plus:

| Clip | Bandit v2 `speech` / mix | BandIt Plus `speech` / mix | Does v2 move the speech into `speech`? |
| --- | --- | --- | --- |
| sisters-gion-1936 | 0.747 / 0.953 (78 %) | 0.312 / 0.953 (33 %) | **Yes, mostly.** `speech` is now the stem with the most, `music` has 0.300 and `effects` 0.050 (BandIt Plus: 0.574 and 0.716) |
| humanity-balloons-1937 | 0.556 / 0.827 (67 %) | 0.467 / 0.827 (56 %) | **Partly.** `speech` is the largest stem, but 0.373 stays in `effects` (BandIt Plus: 0.676) and the stems overlap, so the cue time can be counted in both; `music` is silent (0.000, BandIt Plus 0.384) |
| sisters-gion-quiet-1936 | 0.081 / 0.839 (10 %) | 0.000 / 0.839 (0 %) | **No.** `effects` is still as loud as the mix (-0.1 dB) with 0.842; the `speech` stem is no longer silent (-25.0 dB against -103.1 dB) but the judge finds little speech in it |
| priest-of-darkness-fight-1936 | 0.030 / 0.122 (25 %) | 0.030 / 0.122 (25 %) | **No.** Unchanged: `effects` carries the whole signal (0.0 dB, 0.106), `speech` is at -60.7 dB |

`mr-thank-you-1936`, where BandIt Plus already works, stays as it was: `speech` 0.795 (97 % of the mix's 0.822) against 0.786, and `music` and `effects` have none. So on these windows Bandit v2 moves the speech into `speech` on 1 of the 4 failing clips clearly (`sisters-gion-1936`) and on 1 partly (`humanity-balloons-1937`), and does not on the other two (`sisters-gion-quiet-1936`, `priest-of-darkness-fight-1936`).

**Limits.** Silero is the judge and may also fire on the noise of 1930s films; the shares are not audible speech and nobody listened to the stems. One 30 s window per clip (3 to 12 cues, 13 to 24 cue seconds; `priest-of-darkness-fight-1936` has 13.2 s of cues and a mix share of only 0.122, so 0.030 is about 0.4 s), one run each, on the CPU only; no GPU value, no full clip, no seam, no voice leakage of the joined background (`music` plus `sfx`) and no reference-based value is part of it. The runtime and RAM are of one shared CPU host. This section states these numbers only: it does not change the default model and proposes no switch. The values to compare with the GPU run of the part [`separation-clips-bandit-v2`](open-measurements.md#separation-clips-bandit-v2) are the voice leakage per clip and the peak VRAM; they are in [section 9](#9-founder-gpu-run-of-2026-12-15-bandit-v2-and-overlord).

### Memory peak of Bandit v2 multi (RAM on the CPU)

Every memory figure in this subsection is **RAM of the worker process on the CPU** (`peak_rss_gib`, the peak resident set; "current" is the resident set at that moment, read from `/proc/self/statm`). None of them is VRAM, and nothing here was run on the GPU. The question: the table above shows 9.7 to 11.2 GiB of RAM for Bandit v2 against 1.8 GiB for BandIt Plus; what drives it, and can it be lowered?

**Window and commands.** One window of section 8, `sisters-gion-1936`, 44.2 to 74.2 s (12 cues, 23.8 cue s), one part, `--cpu`, the worker of commits `8f91a7b` (reports the memory after the model load and after the first part) and `38a2b70` (the option below). The host is shared, so the seconds are indicative and one run each is no spread.

Memory and seconds are measured, so each of these commands takes `--no-stem-cache` ([stem-cache.md](stem-cache.md)); a cache hit has no memory figure.

```bash
python -m pewpew_syncro.benchmarks.stem_window --clips sisters-gion-1936 --separation-model bandit-v2-multi \
  --out benchmarks/results/<run>                              # the pinned config: 8 chunks per forward pass
python -m pewpew_syncro.benchmarks.stem_window --clips sisters-gion-1936 --separation-model bandit-v2-multi \
  --inference-batch-size 1 --out benchmarks/results/<run>    # or 4
python -m pewpew_syncro.benchmarks.stem_window --clips sisters-gion-1936 --out benchmarks/results/<run>   # BandIt Plus
```

**Kept output** (the whole standard output of each run, unchanged; it holds no local path, the standard error with the torch warning is not kept): [BandIt Plus](bench_stem-window-plus_20261214.md), [Bandit v2, pinned config](bench_stem-window-v2-batch8_20261214.md), [Bandit v2, pinned config, run that converted the checkpoint](bench_stem-window-v2-batch8-convert_20261214.md), [Bandit v2, batch 4](bench_stem-window-v2-batch4_20261214.md), [Bandit v2, batch 1](bench_stem-window-v2-batch1_20261214.md). The stems of these runs are in the git-ignored `benchmarks/results/` and are not committed, so the stem differences below can be recomputed only by running the commands again.

**Where the peak comes from: inference, not the load or the checkpoint conversion.**

| Run (RAM, CPU) | After the model load: peak / current (GiB) | After the first part: peak / current (GiB) | Final peak (GiB) | Wall (s) |
| --- | --- | --- | --- | --- |
| BandIt Plus | 0.78 / 0.75 | 1.75 / 1.01 | 1.75 | 258.5 |
| Bandit v2 multi, run that converts the training checkpoint (model-only file deleted first) | 0.76 / 0.75 | 11.10 / 0.89 | 11.10 | 292.7 |
| Bandit v2 multi, converted file already there | 0.77 / 0.72 | 9.76 / 0.93 | 9.76 | 273.8 |

- The load takes about 7 s and peaks at 0.76 to 0.78 GiB for all three runs, the conversion from the 446.7 MB training checkpoint included: it adds no measurable peak. The worker reads that file only to write the 148.9 MB model-only file and then loads the model-only file; nothing keeps the training checkpoint afterwards.
- The whole Bandit v2 peak appears while the first (only) part is separated, 9.76 to 11.10 GiB, and the resident set falls back to 0.89 to 0.93 GiB afterwards. It is transient activation memory, not memory the worker keeps.
- The two Bandit v2 runs differ by 1.3 GiB although only the conversion differs, and the converting run took 19 s longer; this is run-to-run spread, not an effect of the conversion.

**What the pinned configs set** (the cached config files that `pewpew-syncro-fetch-models` verifies by SHA-256, `config_dnr_bandit_v2_mus64.yaml` and `config_dnr_bandit_bsrnn_multi_mus64.yaml`):

| | Bandit v2 multi | BandIt Plus |
| --- | --- | --- |
| `inference.batch_size` | 8 chunks per forward pass | 1 chunk |
| `audio.chunk_size` | 384000 samples = 8 s at 48 kHz | 264600 samples = 6 s at 44.1 kHz |
| `inference.num_overlap` | 4, so the chunks start every `chunk_size / 4` = 96000 samples = 2 s | 4, every 66150 samples = 1.5 s |
| `inference.dim_t` | 256, not used by the generic path | 256, not used |
| Parameters | 62.95 M (fp32) | 37.03 M |
| Chunks for this 30 s window | 21, in 3 forward passes of up to 8 | about 26, in 26 forward passes |

How msst 0.1.0 uses them (`utils/model_utils.py` of the installed package, read in the project's own `.venv-separation`): it takes `chunk_size` from `audio`, the step is `chunk_size // num_overlap`, and the mix is reflect-padded by `chunk_size - step` on both sides. It collects `inference.batch_size` chunks of `chunk_size` samples (2 channels), stacks them and runs the model once per stack, adds the output into a result and a counter array of the whole part ((stems, 2, samples) float32, about 48 MB each for this window) and clears the stack. So at most `batch_size` chunks are inside the model at once, and the memory of a forward pass grows with `batch_size`. `load_separator` passes no batch or chunk setting, so the pinned values are used.

**The fix: an opt-in `--inference-batch-size N` (a positive whole number of chunks per forward pass).** It exists on the separation worker, on `python -m pewpew_syncro.benchmarks.stem_window`, on `pewpew-syncro-bench --separation` and, as a pass-through to the clip bench, on `scripts/bench-separation.sh`. When it is given, msst reads a temporary copy of the model's config whose `inference.batch_size` is N (the copy is deleted after the load); the pinned config file and msst are not edited. Unset, nothing changes: the same files and arguments as before, the default stays BandIt Plus, and `bandit-v2-multi` stays opt-in. The command line does not set it for the pipeline step, so a command-line run of `bandit-v2-multi` still uses the 8 chunks of the config; a web job with `bandit-v2-multi` passes 1 ([web.md](../web.md#separation-model)). There is no load fix, because the load is not the driver.

| Bandit v2 multi, same window (RAM, CPU) | After the load: peak (GiB) | After the first part = final peak (GiB) | Wall (s) | Largest sample difference to the 8-chunk stems (speech / music / effects) | SNR against them in dB (speech / music / effects) |
| --- | --- | --- | --- | --- | --- |
| 8 chunks, the pinned config | 0.76 to 0.77 | 9.76 to 11.10 | 273.8 to 292.7 | – | – |
| 4 chunks (half) | 0.77 | **6.09** | 259.5 | 1.8e-7 / 1.6e-7 / 9.7e-8 | 130.4 / 129.0 / 126.5 |
| 1 chunk | 0.77 | **2.20** | 309.5 | 1.2e-7 / 1.1e-7 / 4.5e-8 | 132.2 / 130.8 / 130.7 |

- **Peak RAM:** from 9.8 to 11.1 GiB down to 6.1 GiB with 4 chunks and 2.2 GiB with 1 chunk, which is about 1.4 GiB above the 0.77 GiB after the load.
- **Wall time:** 4 chunks took 259.5 s, inside the 274 to 293 s of the pinned run, so no slowdown can be read from it. 1 chunk took 309.5 s, about 6 to 13 % more. An earlier diagnostic with a hand-edited copy of the config (1 chunk, not kept) took 393 s on the same shared host at another time, so these seconds carry a spread of that size; treat them as indicative.
- **Stems:** the speech, music and effects stems are equal to the 8-chunk stems up to float32 rounding (largest sample difference 4.5e-8 to 1.8e-7, SNR 126 to 132 dB; different batch shapes round differently, so they are not bit-identical). The Silero shares and RMS of the three stems are the same as in the table above (0.747, 0.300, 0.050). The comparison is against the stems of the pinned run kept in the git-ignored results folder, not against committed files.
- **BandIt Plus** was not run again with the option. Its code path is unchanged when the option is unset (a test checks that msst gets the same arguments and the pinned config path), and its config already has 1 chunk, so 1.75 GiB stays what it is.

**Expected VRAM risk against the 8 GB bar (an expectation to check, not a result).** The only GPU memory figure is BandIt Plus: 0.97 GiB VRAM reserved (0.71 GiB allocated) on the RX 9070 ([section 1](#1-stability-runtime-peak-vram-peak-ram)), against 1.76 to 1.80 GiB RAM on the CPU, a ratio of about 0.55. Applied to Bandit v2 as a rough scale, its 9.7 to 11.2 GiB of RAM with 8 chunks would be about 5.3 to 6.2 GiB of VRAM, below 8 GB but with little room left on a card that also holds a display or other work, and with 1 chunk (2.2 GiB) about 1.2 GiB. The ratio need not hold: the 0.75 GiB of RAM after the load is mostly the Python process and the torch libraries, which is not VRAM, and that part is most of BandIt Plus's 1.75 GiB but a small part of Bandit v2's 10; the CPU's allocator and its transient buffers differ from the GPU's caching allocator, which reports the memory it reserved, not what a pass needs; and the GPU kernels may use other algorithms and workspaces than the CPU ones. The ratio of one model with a peak of 1.75 GiB therefore says little about one with a peak of 10 GiB. The peak VRAM with 8 chunks, and whether it fits in 8 GB, is **not measured** and stays open in [`separation-clips-bandit-v2`](open-measurements.md#separation-clips-bandit-v2), which runs the model with `--inference-batch-size 1`. That run of 2026-12-15 measured the 1-chunk figure: 1.30 GiB reserved and 0.98 GiB allocated on every clip ([section 9.1](#91-the-1936-films-public-clips-bandit-v2)); the rough scale above gave about 1.2 GiB for 1 chunk, so the scale was close for reserved memory. It says nothing about 8 chunks.

## 9. Founder GPU run of 2026-12-15 (Bandit v2 and Overlord)

What the founder's second run of `scripts/founder-measure.sh` (2026-12-15, commit `591ef9f`, worktree changed only in `benchmarks/clips/overlord-ranges.json`) gave for the voice separation. Every value below is copied from the kept block named next to its table and has the block's rounding; nothing was measured, estimated or edited for this section. A difference or a comparison with an older block is a reading of two printed values, not a new measurement. The clip groups are kept apart and no total over the groups is formed: the `TOTAL` row of the first block mixes the 1936 films, the built clip and `dbz-goku-vs-vegeta`, so it is not entered here.

**Blocks** (all `status: ok`, one run each; [run summary](bench_run-summary_20261215.md)):

- [bench_separation-bandit-v2_20261215.md](bench_separation-bandit-v2_20261215.md): `bandit-v2-multi` with `--inference-batch-size 1` on seven clips (part `separation-clips-bandit-v2`), with the seam comparison, the per-stem table and the per-cue-kind rows.
- [bench_separation-overlord_20261215.md](bench_separation-overlord_20261215.md) (BandIt Plus) and [bench_separation-overlord-bandit-v2_20261215.md](bench_separation-overlord-bandit-v2_20261215.md) (`bandit-v2-multi`, 1 chunk): the four Overlord clips (part `overlord-separation`).

**Setting of the run** (the `GPU:` and settings lines of the blocks): AMD Radeon RX 9070, VRAM 15.9 GiB, extra `rocm`, torch `2.15.0+rocm7.14`, parts of 300 s with 5 s overlap, language `ja`, Silero VAD on the CPU as the judge, one run per model and clip. The seam comparison uses parts of 45 s with 5 s overlap, not 300 s. The BandIt Plus values of the 1936 films and of `dbz-goku-vs-vegeta` quoted for comparison are those of the [block of 2026-12-07](bench_separation_20261207.md) (commit `31c6130`, another run, `bandit-plus`); the BandIt Plus value of the built clip is the [CPU run of 2026-12-13](bench_separation-built-cpu_20261213.md).

### 9.1 The 1936 films (public clips), Bandit v2

Source: clip table of [bench_separation-bandit-v2_20261215.md](bench_separation-bandit-v2_20261215.md), `bandit-v2-multi`, one part per clip of 150.0 s. The last column is the leakage of BandIt Plus from [bench_separation_20261207.md](bench_separation_20261207.md) (older run).

| Clip | Cues | Leakage | mix_speech | RMS in cues (dB) | Loss out of cues (dB) | leak_floor | voice_dB | Wall (s) | Leakage, BandIt Plus (2026-12-07) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| humanity-balloons-1937 | 27 | 0.231 | 0.767 | -6.4 | -18.1 | 0.273 | -1.7 | 53.8 | 0.755 |
| mr-thank-you-1936 | 24 | 0.125 | 0.776 | -5.1 | -13.7 | 0.015 | -1.9 | 55.0 | 0.758 |
| priest-of-darkness-fight-1936 | 12 | 0.072 | 0.159 | -0.5 | -21.9 | 0.017 | -10.9 | 104.6 | 0.153 |
| sisters-gion-1936 | 57 | 0.264 | 0.920 | -6.5 | -5.5 | 0.062 | -1.7 | 54.1 | 0.920 |
| sisters-gion-quiet-1936 | 18 | 0.602 | 0.789 | -1.3 | -12.6 | 0.123 | -7.0 | 53.8 | 0.789 |

RMS in the cues and loss out of the cues of BandIt Plus on the same clips, from the older block, for the direction: -1.2 and -30.2 (`humanity-balloons-1937`), -2.4 and -22.4 (`mr-thank-you-1936`), -0.4 and -26.3 (`priest-of-darkness-fight-1936`), -0.4 and -29.1 (`sisters-gion-1936`), -0.0 and -36.7 (`sisters-gion-quiet-1936`).

Per stem (RMS in cues dB, leakage; same block): `humanity-balloons-1937` music -16.3, 0.014 and effects -7.6, 0.238; `mr-thank-you-1936` music -9.3, 0.000 and effects -7.3, 0.124; `priest-of-darkness-fight-1936` music -91.9, 0.000 and effects -0.5, 0.072; `sisters-gion-1936` music -13.2, 0.029 and effects -8.2, 0.254; `sisters-gion-quiet-1936` music -78.5, 0.000 and effects -1.3, 0.602.

Per cue kind (same block, `priest-of-darkness-fight-1936`; speech and vocalization are the labels of its unchecked `vocalizations.tsv`):

| Cue kind | Cues | RMS in cues (dB) | voice_dB | Leakage |
| --- | --- | --- | --- | --- |
| speech | 6 | -1.0 | -8.2 | 0.074 |
| vocalization | 6 | 0.0 | -38.3 | 0.069 |

Seam comparison (parts of 45 s against one part, same block): leakage delta +0.000 on all five clips; largest sample difference between the two backgrounds near a seam 0.0038 (`humanity-balloons-1937`, 42.5 s), 0.0015 (`mr-thank-you-1936`, 42.5 s), 0.0089 (`priest-of-darkness-fight-1936`, 82.5 s), 0.0127 (`sisters-gion-1936`, 82.5 s) and 0.0016 (`sisters-gion-quiet-1936`, 42.5 s); each clip has 3 seams.

**Expectation of `open-measurements.md` (the four clips that BandIt Plus left high fall below 0.5 with `bandit-v2-multi`; peak VRAM about 1 GiB):**

- **Leakage below 0.5: met on three of the four, not met on one.** `humanity-balloons-1937` 0.231, `mr-thank-you-1936` 0.125 and `sisters-gion-1936` 0.264 are below 0.5; `sisters-gion-quiet-1936` is 0.602 and stays above it. This is the clip that the CPU check in [section 8](#8-bandit-v2-multi-per-stem-on-30-s-windows-cpu) named as not moved (its `effects` stem as loud as the mix): here too the `effects` stem has 0.602 and RMS -1.3 dB, the same as the background. The CPU check also said the expectation was not supported for `priest-of-darkness-fight-1936`; its leakage is 0.072, but its mix holds little speech for the judge (`mix_speech` 0.159, BandIt Plus 0.153) and its background is as loud as the mix in the cues (-0.5 dB), so the low value is not evidence that the voice was taken out.
- **Peak VRAM about 1 GiB: 1.30 GiB reserved and 0.98 GiB allocated** (`peak VRAM GiB` of the block table and `peak_vram_allocated_gib` in its JSON line), the same on every clip, with 1 chunk per forward pass. BandIt Plus had 0.97 GiB reserved and 0.71 GiB allocated ([section 1](#1-stability-runtime-peak-vram-peak-ram)). Read as allocated memory the expectation is met; read as reserved memory the model peaks at 1.30 GiB. Either way it is far below 8 GiB with 1 chunk. The peak with the pinned 8 chunks was **not run** by design and stays unmeasured.
- **Runtime:** 53.8 to 55.0 s per clip of 150.0 s on four clips, 104.6 s on `priest-of-darkness-fight-1936` (model seconds 102.28 in the JSON line against 52.18 to 53.39 on the others); BandIt Plus took 52.3 to 63.7 s per clip in the block of 2026-12-07. The block does not say why the priest clip took about twice as long. Peak RAM 2.90 GiB on all five (BandIt Plus 2.79 to 2.88 GiB).

**What the numbers show.** On these five clips and by this judge, `bandit-v2-multi` leaves less speech in the background than BandIt Plus did in the block of 2026-12-07 on every clip where that was high (0.755 to 0.231, 0.758 to 0.125, 0.920 to 0.264, 0.789 to 0.602). The same values show a cost: the RMS in the cues is lower (more is taken out of the background there) and the loss out of the cues is larger, that is more of the mix is missing from the background where there is no dialogue (for example `sisters-gion-1936` -5.5 dB against -29.1 dB, `sisters-gion-quiet-1936` -12.6 dB against -36.7 dB; -120 would be nothing lost). Whether that is removed music and effects or the voice stem carrying what is not speech is a listening question. On `humanity-balloons-1937` the leakage 0.231 is below its `leak_floor` 0.273 (the judge's false alarms outside the cues), so on that clip the judge cannot tell the remainder from noise. For the priest clip the `vocalization` rows show that the shouts stay in the background (RMS 0.0 dB) and the voice stem holds almost none of them (-38.3 dB); the leakage of those rows says nothing, because Silero does not hear shouts.

### 9.2 The built clip with true stems, Bandit v2

Source: [bench_separation-bandit-v2_20261215.md](bench_separation-bandit-v2_20261215.md), `built-inakura-terraces` (60.0 s, 8 cues), the one clip with reference-based values ([bench.md](bench.md#reference-based-values)). BandIt Plus is the CPU run of 2026-12-13 ([bench_separation-built-cpu_20261213.md](bench_separation-built-cpu_20261213.md)); the devices differ, so only the quality columns compare, not wall seconds or RAM.

| Model | SI-SDR voice (dB) | SI-SDR bg (dB) | speech in bg (dB) | Leakage | mix_speech | RMS in cues (dB) | Loss out of cues (dB) | voice_dB |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `bandit-v2-multi`, GPU, 2026-12-15 | 23.2 | 17.5 | -42.2 | 0.000 | 0.904 | -7.6 | -35.9 | -0.9 |
| `bandit-plus`, CPU, 2026-12-13 | 24.0 | 18.3 | -47.1 | 0.000 | 0.904 | -7.5 | -39.5 | -0.9 |

Bandit v2 on the GPU: leak_floor 0.000, wall 53.6 s, peak VRAM 1.30 GiB (0.98 GiB allocated), peak RSS 2.13 GiB. Per stem (RMS in cues dB, leakage): background -7.6, 0.000; music -8.5, 0.000; effects -17.7, 0.000. Seam comparison: one seam at 42.5 s, largest sample difference 0.0032, leakage delta +0.000. BandIt Plus per stem, CPU: background -7.5, 0.000; music -10.0, 0.033; effects -11.3, 0.000.

**What it shows.** On this one clip, Bandit v2 is a little lower than BandIt Plus on the two SI-SDR values (23.2 against 24.0 and 17.5 against 18.3 dB) and leaves more speech in the background (-42.2 against -47.1 dB; higher means more is left). Leakage is 0.000 for both, so the Silero judge does not separate them here, which is why the reference-based values matter. One synthetic clip of one speaker, one run each on different devices: this does not rank the models. A BandIt Plus run of the clip on the GPU is not in any block.

### 9.3 `dbz-goku-vs-vegeta` (local-only), Bandit v2

Source: [bench_separation-bandit-v2_20261215.md](bench_separation-bandit-v2_20261215.md), 195.3 s, 24 cues. BandIt Plus values are from [bench_separation_20261207.md](bench_separation_20261207.md).

| Value | Bandit v2 (2026-12-15) | BandIt Plus (2026-12-07) |
| --- | --- | --- |
| Leakage | 0.000 | 0.008 |
| mix_speech | 0.434 | open before this run |
| RMS in cues (dB) | -2.1 | -2.0 |
| Loss out of cues (dB) | -24.1 | -26.1 |
| leak_floor | 0.000 | not in that block |
| voice_dB | -4.7 | not in that block |
| Wall (s) | 67.0 | 63.7 |
| Peak VRAM reserved (GiB) | 1.30 | 0.97 |
| Peak RSS (GiB) | 3.17 | 2.88 |

Per stem (RMS in cues dB, leakage): background -2.1, 0.000; music -2.5, 0.029; effects -17.8, 0.005. Per cue kind:

| Cue kind | Cues | RMS in cues (dB) | voice_dB | Leakage |
| --- | --- | --- | --- | --- |
| speech | 16 | -4.6 | -2.4 | 0.000 |
| vocalization | 8 | -0.1 | -17.9 | 0.000 |

Seam comparison: 4 seams, leakage delta +0.000, largest sample difference 0.0522 at 82.5 s (the others 0.0056, 0.0157 and 0.0131); the block of 2026-12-07 (BandIt Plus) had 0.3497 at the same seam position ([section 3](#3-seams-parted-run-against-the-one-part-run)). The listening excerpt of the largest seam is named in the block (`excerpts/dbz-goku-vs-vegeta.background_seam_max.wav` from 72.5 s) and is unlistened.

**What it shows.** The open `mix_speech_in_cues` of `dbz-goku-vs-vegeta` ([section 2](#2-quality-per-clip)) is **0.434**: the judge hears speech in 43 % of the cue time of the mix, less than on four of the five films (0.767 to 0.920), and finds none in the Bandit v2 background (leakage 0.000), so there is little for the metric to separate. For the `speech` cues the voice stem holds nearly all of the mix (-2.4 dB) and the background is 4.6 dB below the mix; for the `vocalization` cues the background is as loud as the mix (-0.1 dB) and the voice stem is 17.9 dB below it: the shouts stay in the background by this reading, and the leakage 0.000 of those rows is not evidence either way because Silero does not hear shouts ([cue events of the clip](bench_cue-events-dbz_20261215.md): 9 of 24 annotated cues are lost to the first VAD pass). **Open, with the reason:** the same per-cue-kind rows for BandIt Plus, because the per-kind rows come only from a clip run on this commit and this run was Bandit v2 only; no run is asked for here.

### 9.4 Overlord clips with human-timed cues (local-only), both models

Source: the human-reference section of [bench_separation-overlord_20261215.md](bench_separation-overlord_20261215.md) (BandIt Plus) and [bench_separation-overlord-bandit-v2_20261215.md](bench_separation-overlord-bandit-v2_20261215.md) (`bandit-v2-multi`, 1 chunk). No seam comparison runs on these clips. `HUMAN TOTAL` is the block's total over these four clips only. The blocks hold figures only; no subtitle text is quoted anywhere.

| Clip (audio s, cues) | Model | Leakage | mix_speech | RMS in cues (dB) | Loss out of cues (dB) | leak_floor | voice_dB | Wall (s) | Peak VRAM (GiB) | Peak RSS (GiB) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| overlord-dialogue (33.0, 7) | BandIt Plus | 0.262 | 0.806 | -11.5 | -10.3 | 0.137 | -1.1 | 17.9 | 0.97 | 1.95 |
| | `bandit-v2-multi` | 0.000 | 0.806 | -14.1 | -7.0 | 0.054 | -0.2 | 18.8 | 1.30 | 1.96 |
| overlord-fight (30.0, 5) | BandIt Plus | 0.074 | 0.782 | -5.5 | -20.5 | 0.004 | -1.8 | 17.3 | 0.97 | 2.08 |
| | `bandit-v2-multi` | 0.000 | 0.782 | -5.7 | -19.1 | 0.000 | -1.7 | 18.1 | 1.30 | 2.11 |
| overlord-music (45.0, 11) | BandIt Plus | 0.546 | 0.546 | -0.0 | -39.5 | 0.184 | -47.9 | 21.2 | 0.97 | 2.16 |
| | `bandit-v2-multi` | 0.189 | 0.546 | -0.4 | -20.0 | 0.024 | -15.7 | 22.2 | 1.30 | 2.20 |
| overlord-quiet (32.0, 10) | BandIt Plus | 0.473 | 0.660 | -3.7 | -7.5 | 0.413 | -4.8 | 17.7 | 0.97 | 2.08 |
| | `bandit-v2-multi` | 0.000 | 0.660 | -10.5 | -5.4 | 0.058 | -0.9 | 18.8 | 1.30 | 2.12 |
| HUMAN TOTAL (140.0, 33) | BandIt Plus | 0.339 | 0.699 | -5.2 | -19.5 | 0.184 | -13.9 | 74.1 | 0.97 | 2.16 |
| | `bandit-v2-multi` | 0.047 | 0.699 | -7.6 | -12.9 | 0.034 | -4.6 | 77.9 | 1.30 | 2.20 |

Per stem, `HUMAN TOTAL` (RMS in cues dB, leakage): BandIt Plus background -5.2, 0.339; music -7.5, 0.290; effects -16.8, 0.032. `bandit-v2-multi` background -7.6, 0.047; music -8.4, 0.047; effects -31.7, 0.051. The per-stem rows of every clip are in the two blocks.

**What it shows.** On the four modern-anime clips, by the Silero judge, `bandit-v2-multi` has the lower leakage on every clip (0.000, 0.000, 0.189 and 0.000 against 0.262, 0.074, 0.546 and 0.473). On `overlord-music` BandIt Plus left all of the speech the judge hears in the mix (0.546 and 0.546) and its voice stem is near silent (-47.9 dB, below the -20 dB of the [voice-stem warning](../usage.md#voice-stem-warning)); Bandit v2 has 0.189 and -15.7 dB there. As on the films, the loss out of the cues is larger with Bandit v2 on all four clips (for example -20.0 against -39.5 dB on `overlord-music`). The `leak_floor` of BandIt Plus on `overlord-quiet` is 0.413, so its 0.473 is hardly above the judge's false alarms. Four short clips of one episode are a small sample; nobody listened; the cues are human-timed, so these values are not comparable with the machine-timed clips of 9.1 and 9.3.

### 9.5 Parts of the run without values, and what stays open

| Question of this page | State after the run | Reason |
| --- | --- | --- |
| Whole episode in parts of 300 s: runtime, peak VRAM, peak RAM, seams ([section 1](#1-stability-runtime-peak-vram-peak-ram)) | **Open.** `separation-episode` failed, exit code 1 | Block [bench_separation-episode_20261215.md](bench_separation-episode_20261215.md) is `CRASHED` in step `transcribe`: `ModuleNotFoundError: Could not import module 'AutoProcessor'`, no episode result in it |
| Peak VRAM of Bandit v2 with the pinned 8 chunks | **Open** | The part runs `--inference-batch-size 1` only, by design |
| Listening verdict ([section 5](#5-listening-verdict)) | **Pending** | [listening-sheet_20261215.md](listening-sheet_20261215.md) is empty |
| `split-on` fix of the earlier crash, `vad-rescue-gpu`, `vad-extra-firered-gpu` (named in [section 4](#4-failures)) | **Open**; the three ASR-only parts failed (0 of 4, 0 of 2 and 0 of 2 runs ok) | The same `ModuleNotFoundError` in the transcribe step, not a result of the measured setting ([open-measurements.md](open-measurements.md#asr-split-gaps-gpu)) |
| CER and chrF of the Overlord clips | **Open** | [bench_overlord-human_20261215.md](bench_overlord-human_20261215.md) is `CRASHED` with the same error; only the offset lines in front of it are a result ([clips.md](clips.md#overlord-clips-local-only-human-references)) |
| BandIt Plus per-cue-kind values on `dbz-goku-vs-vegeta`; BandIt Plus built clip on the GPU | **Open** | No block of a BandIt Plus clip run on this commit; no run is asked for here |

### 9.6 Conclusion of this page

- **What the numbers show.** One run on the RX 9070 with 1 chunk gives `bandit-v2-multi` a lower voice leakage than BandIt Plus on every film and Overlord clip where BandIt Plus had it high, with `sisters-gion-quiet-1936` (0.602) the one that stays above 0.5, at 1.30 GiB VRAM reserved (0.98 GiB allocated) and about the BandIt Plus runtime except on the priest clip. The lower leakage comes with a larger loss out of the cues on every clip that has both values. On the built clip the reference-based values are slightly below BandIt Plus (CPU run).
- **What they do not show.** Silero is the judge: it does not hear shouts, it fires on noise (`leak_floor`), and on `dbz-goku-vs-vegeta` it loses cues in the mix already. Nobody listened (the sheet is empty), so none of this says the stems sound better. One run per model and clip; a different commit and run for the BandIt Plus values of the films; CPU against GPU for the built clip; four Overlord clips of one episode; seams only with parts of 45 s. The whole episode, the 8-chunk VRAM and the ASR parts have no values.
- **Decision.** None of the numbers here changes the default model, a setting or the pipeline; `bandit-plus` stays the default and `bandit-v2-multi` stays opt-in. This section recommends no change.
