# Evaluation: part-wise voice separation on the RX 9070

What the founder's run of `scripts/founder-measure.sh` (2026-12-07, commit 31c6130) says about the part-wise voice separation (BandIt Plus, parts of 300 s with 5 s overlap, [usage.md](../usage.md#voice-separation)). Only the committed result files were used; nothing was measured, estimated or edited. A value that the files do not hold is marked **absent**.

Sources, all unchanged copies of the report blocks ([kept blocks](bench.md#kept-report-blocks)):

- **Clip block:** [bench_separation_20261207.md](bench_separation_20261207.md) (`separation-clips`; result JSON line inside it, `Results: benchmarks/results/separation/20261207T143326Z/result.json`).
- **Other blocks of the same run:** the `bench_*_20261207.md` files next to it, read only for their `status:` line (section 4).
- **Script and part list:** [founder-measure.sh](../../scripts/founder-measure.sh), [open-measurements.md](open-measurements.md).

## Summary

| Question | Answer |
| --- | --- |
| Whole episode in parts within 8 GB? | **Not answered.** The committed files hold no episode run (section 1). Every clip fits in one part (at most 195.3 s), so no clip ran with 300 s parts and a seam |
| Quality per clip | Measured on 6 clips: leakage 0.008 to 0.920, RMS in the cues -0.0 to -2.4 dB, loss out of the cues -22.4 to -36.7 dB. On the five public clips the leakage is 0.96 to 1.00 of `mix_speech_in_cues`, i.e. almost none of the speech Silero hears in the mix was removed; the dbz value is open (section 2) |
| Seams | Measured with parts of 45 s and 5 s overlap, not 300 s: 19 seams, largest sample difference 0.3497, metrics unchanged within 0.8 dB. 300 s with 5 s overlap is **neither confirmed nor refuted**; the numbers do not point to a longer overlap, and the one large value needs listening (section 3) |
| Failures | Separation: the episode part is missing; the cause is not in the files. Same run, outside separation: `split-on-run1` and `split-on-run2` crashed (section 4; fixed since commit `9d6884e`) |
| Listening verdict | **Pending** (section 5) |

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
| dbz-goku-vs-vegeta | 24 | 0.008 | **open** | open | -2.0 | -26.1 |
| humanity-balloons-1937 | 27 | 0.755 | 0.767 | 0.98 | -1.2 | -30.2 |
| mr-thank-you-1936 | 24 | 0.758 | 0.776 | 0.98 | -2.4 | -22.4 |
| priest-of-darkness-fight-1936 | 12 | 0.153 | 0.159 | 0.96 | -0.4 | -26.3 |
| sisters-gion-1936 | 57 | 0.920 | 0.920 | 1.00 | -0.4 | -29.1 |
| sisters-gion-quiet-1936 | 18 | 0.789 | 0.789 | 1.00 | -0.0 | -36.7 |
| TOTAL (means) | 162 | 0.564 | open (five clips: 0.682) | open | -1.1 | -28.5 |

- **Voice leakage** (share of cue time with speech in the background stem, 0 = none): two clips are low (`dbz-goku-vs-vegeta` 0.008, `priest-of-darkness-fight-1936` 0.153) and four are high (0.755 to 0.920). The judge is Silero, which may also flag noise and music in the narrow-band 1930s clips ([bench.md](bench.md#separation-quality)), so a high value is not proof of audible speech. `humanity-balloons-1937` has 0.755 here and had 0.755 in the earlier CPU check ([open-measurements.md](open-measurements.md#separation-clips)), so the GPU run reproduces it; the runtime fell from 1064.9 s on the CPU to 56.6 s.
- **`mix_speech_in_cues` and what the separation removed.** `mix_speech_in_cues` is the same Silero judge run on the original mix instead of the background stem ([bench.md](bench.md#separation-quality)): the most speech the judge can find in the cues before any separation. `Leakage / mix_speech` is therefore the share of the speech Silero hears in the mix that is **not removed** from the background (1.00 = nothing removed, 0 = everything removed). The five public clips have 0.96 to 1.00: the background keeps 98 % (`humanity-balloons-1937`), 98 % (`mr-thank-you-1936`), 96 % (`priest-of-darkness-fight-1936`) and all (`sisters-gion-1936`, `sisters-gion-quiet-1936`, values equal to the last digit) of what the judge hears in the mix. So the high leakage of those four clips is not the model adding speech: the judge hears that much in the mix already, and the model removed almost none of it **by this metric**. Whether that speech is audible or the judge fires on 1930s noise cannot be told from this value ([leak_floor](bench.md#separation-quality) was not in the committed block of the run), and the separation may still have lowered the level of the voice without dropping it below Silero's threshold (the RMS in the cues falls by 0.0 to 2.4 dB only). `priest-of-darkness-fight-1936` is the only public clip where the judge hears little speech in the mix (0.159), and its leakage is just as low. The values of the public clips were computed on the CPU, with no separation model, from the fetched clips and their `ja.srt` cues (the same 27, 24, 12, 57 and 18 cues and cue seconds as in the GPU run); the command is in [bench.md](bench.md#separation-quality). The mean of 0.682 is over these five clips only and is not the TOTAL of six.
- **`dbz-goku-vs-vegeta`: open.** Its `mix_speech_in_cues` is not computed: the video is local-only and not in this worktree. It comes with the next collected run of `scripts/founder-measure.sh` (part `separation-clips-bandit-v2`, which is open and runs the bench with the metric on all six clips; `separation-clips` is done and not repeated by default, [open-measurements.md](open-measurements.md#separation-clips-bandit-v2)); no separate run is asked for. Until then the leakage of 0.008 has no mix value to compare with.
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

**Verdict: pending.** Nobody has listened to the stems or the seams; the metrics above are not a rating ([voice-separation-trial.md](../research/voice-separation-trial.md#founder-listening-rating)). The WAV files are not in the repository: they were written to the founder's machine under the git-ignored `benchmarks/results/`, in the folder of the result JSON line of [bench_separation_20261207.md](bench_separation_20261207.md). I could not open them from here, so their presence is not verified.

**Seam excerpts** (20 s of the parted background, 45 s parts, centred on the first seam at 42.5 s; the excerpt starts at 32.5 s in every clip, JSON `seam.excerpt_start_s`), relative to the repository root on the founder's machine:

- `benchmarks/results/separation/20261207T143326Z/excerpts/dbz-goku-vs-vegeta.background_seam1.wav`
- `benchmarks/results/separation/20261207T143326Z/excerpts/humanity-balloons-1937.background_seam1.wav`
- `benchmarks/results/separation/20261207T143326Z/excerpts/mr-thank-you-1936.background_seam1.wav`
- `benchmarks/results/separation/20261207T143326Z/excerpts/priest-of-darkness-fight-1936.background_seam1.wav`
- `benchmarks/results/separation/20261207T143326Z/excerpts/sisters-gion-1936.background_seam1.wav`
- `benchmarks/results/separation/20261207T143326Z/excerpts/sisters-gion-quiet-1936.background_seam1.wav`

**Gap:** the excerpts cover the **first** seam only. The two largest differences (0.3497 and 0.0912) are at the **second** seam, 82.5 s, of `dbz-goku-vs-vegeta` and `mr-thank-you-1936`, which no excerpt contains; the first seam of `dbz-goku-vs-vegeta` has 0.0354. Listening to the 82.5 s seams needs an excerpt that the script does not cut yet (ticket 2 of the report).

**Mix and background excerpts** (same offset in both, `excerpt_start_s` in the JSON: 2.4, 1.0, 1.39, 4.03, 0.11 and 17.29 s for the clips in table order): `benchmarks/results/separation/20261207T143326Z/excerpts/<clip>.mix.wav` and `<clip>.background.wav`.

**Background track of the episode `.mkv`:** **no path exists**, because there was no episode run (section 1). Nothing in the committed files names an episode stem or a `.mkv`. After an episode run the stem would be `benchmarks/results/separation/<UTC time>/episode-best/*.background.wav` with the seam excerpts `excerpts/<episode name>.background_seam1.wav` and `..._seam2.wav` ([bench-separation.sh](../../scripts/bench-separation.sh)); the background audio track inside the muxed `.mkv` is described in [usage.md](../usage.md#background-track).

| Point | Rating |
| --- | --- |
| Seam audible in the six seam excerpts | pending |
| Seam audible at 82.5 s of `dbz-goku-vs-vegeta` and `mr-thank-you-1936` | pending, excerpt missing |
| Voice removed, music and effects kept (background excerpts) | pending |
| Background track of an episode | pending, no episode run |
