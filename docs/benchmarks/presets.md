# Preset measurements

Quality and runtime of the [presets](../usage.md#presets) `best` and `fast` on the [benchmark clips](clips.md), measured with [`pewpew-syncro-bench`](bench.md). Read the [numbers](bench.md#reading-the-numbers) as relative: the references are machine-made.

**Status: measured on GPU, CPU pending.** The current reference is the [Baseline Stage 1](#baseline-stage-1) (2026-12-05). A run of both presets (2026-12-02) and a [batch size comparison](#batch-size-gpu) (2026-12-03), both on an AMD Radeon RX 9070, are checked below; the raw report of the first is [bench_result.md](bench_result.md) (kept unchanged). Every setting was run once on machine-made references, so read differences of a few points or seconds with care. Values that did not pass the check are marked and explained. Everything not measured says pending.

**Founder run of 2026-12-15: no preset number.** The run's ASR parts and the Overlord bench step (the `best` preset on `built-inakura-terraces` and on `overlord-dialogue`) crashed in step `transcribe` before any clip result: `split-off`, `split-on`, `vad-rescue` and `vad-extra` runs, all eight blocks `CRASHED` ([run summary](bench_run-summary_20261215.md), for example [split-off-run1](bench_split-off-run1_20261215.md) and [bench_overlord-human_20261215.md](bench_overlord-human_20261215.md)), each with `ModuleNotFoundError: Could not import module 'AutoProcessor'` from `transformers`. `regression-baseline` and the backlog parts were not part of that run. So every table below is still the run named at it (2026-12-02, 2026-12-03, 2026-12-05 and 2026-12-07), no value was added or replaced, and the open items of this page that need an ASR run stay open: the `--asr-split-at-gaps` fix on the GPU, the rescue pass and the extra pass. **Conclusion:** the run shows that the ASR step of the founder's environment at that commit did not start (an import error of the environment, not a result of any preset or setting); it shows nothing about CER, chrF, runtime or VRAM of `best` and `fast`, and nothing about whether code changed since 2026-12-07 moved them. No default, preset or setting changes, and no run is asked for here ([open-measurements.md](open-measurements.md#asr-split-gaps-gpu)).

| Preset | ASR model | Translation model |
| --- | --- | --- |
| `best` | `openai/whisper-large-v3` | `qwen3.5:9b` |
| `fast` | `openai/whisper-large-v3-turbo` | `translategemma:4b` |

Both presets use greedy decoding (1 beam). `best` decodes in batches of 4, `fast` in batches of 8 ([Batch size](#batch-size-gpu)). Otherwise they differ in the speech model and the translation model. Why these translation models: [translation-models.md](translation-models.md).

## Run on the GPU

Prerequisites and the full option list are in [bench.md](bench.md). Run both presets on the same clips and the same machine, one after the other, in one command:

```bash
uv run --extra rocm pewpew-syncro-fetch-clips      # once; --extra rocm-gfx110x or --extra cuda on other cards
ollama pull qwen3.5:9b && ollama pull translategemma:4b   # once
uv run --extra rocm pewpew-syncro-bench --preset fast best
```

The run ends with one [report block](bench.md#report-block) on stdout. The founder copies it 1:1 (everything from `===== PEWPEW BENCH REPORT =====` to `===== END REPORT =====`, also after a crash) and hands it over. An agent checks the numbers against the block and fills the tables below, together with the date, GPU, torch/ROCm version, CPU, RAM and Ollama version, all taken from the block. The bench never writes this page.

## Baseline Stage 1

Both presets on all six clips, with every value taken from the two report blocks [bench_best_20261205.md](bench_best_20261205.md) and [bench_fast_20261205.md](bench_fast_20261205.md). Both runs ended with `status: ok`; no clip was skipped or failed.

- Date: 2026-12-05 (report times 16:38:37 `best` and 16:35:31 `fast`, +01:00)
- Commit: `eea346d-dirty`. The founder confirmed that the only modified tracked files were the two report documents `docs/benchmarks/bench_best_20261205.md` and `docs/benchmarks/bench_fast_20261205.md`, so no code was changed and the code state is that of `eea346d`. These two reports do not list the files; bench reports now do so in a [`modified:` line](bench.md#report-block) when the commit is dirty.
- GPU: AMD Radeon RX 9070 (15.9 GiB VRAM), torch `2.15.0+rocm7.14` (HIP `7.14.60850`), Ollama 0.40.19
- Allocator: the run set `PYTORCH_ALLOC_CONF=expandable_segments:False` ([expandable segments](../usage.md#expandable-segments))
- Settings: models as the preset table above, 1 beam, batch 4 (`best`) and 8 (`fast`), transformers backend, VAD threshold 0.5, pad 30 ms, merge gap 1 s, min speech 250 ms, translation context 0, glossary off

| Preset | CER | chrF | ASR runtime (s) | Translation runtime (s) | Total runtime (s) | audio_s | rt_total | Peak VRAM ASR (GiB) | Peak VRAM translation (GiB) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `best` | 0.345 | 53.2 | 62.6 | 43.3 | 106.7 | 945.4 | 8.9 | 6.12 | 5.22 |
| `fast` | 0.354 | 48.6 | 37.8 | 30.7 | 69.3 | 945.4 | 13.6 | 3.68 | 2.68 |

The values are those of `TOTAL`. The CER leaves out the two [observation clips](#observation-clips). The runtimes, `audio_s`, `rt_total` and VRAM cover all six clips, and the chrF the four with a `de.srt` ([Tables](bench.md#tables)). The `TOTAL` chrF is above every per-clip chrF, so use it only against another `TOTAL`.

**Ollama offload: none.** No step of either run is flagged for offload, and the result JSON has `offload` false and `cpu_bytes` 0 for every step. No step is over the 8 GiB limit.

**Earlier totals are not comparable.** The `TOTAL` CER values of [Results (GPU)](#results-gpu) and [Batch size (GPU)](#batch-size-gpu), 0.476 to 0.583, cannot be compared with this baseline, because they still included the two clips that are not comparable on CER.

### No-regression check, 2026-12-07

Both presets again on all six clips, commit `31c6130` (the ASR step now decodes windows in length order), block [bench_fast_best_20261207.md](bench_fast_best_20261207.md), status `ok`. Settings as the baseline, but no allocator variable (`env: none`).

| Preset | CER | chrF | ASR runtime (s) | Translation runtime (s) | Total runtime (s) | Peak VRAM ASR (GiB) |
| --- | --- | --- | --- | --- | --- | --- |
| `best` | 0.345 (baseline 0.345) | 53.3 (53.2) | 80.0 (62.6) | 55.6 (43.3) | 137.0 (106.7) | 6.65 (6.12) |
| `fast` | 0.333 (baseline 0.354) | 49.4 (48.6) | 61.8 (37.8) | 42.1 (30.7) | 105.9 (69.3) | 3.55 (3.68) |

- **Quality: no regression.** CER and chrF are equal or better than the baseline in both presets.
- **Runtime of that block: a cold first run.** It is the first bench after the [voice separation run](bench_separation_20261207.md) (report times 15:47:40 and 15:51:46), so its ASR and translation times are slower than the warm blocks below. Do not read them as the steady speed.
- **Warm runs on the same commit.** The six-clip ASR-only blocks with the preset settings (`audio_s` 945.4) give the ASR runtime again:
  - `best`: 50.7 to 65.3 s against the baseline 62.6 s. [split-off-run1](bench_split-off-run1_20261207.md) 55.1, [split-off-run2](bench_split-off-run2_20261207.md) 50.7, [vad-merge-gap-1](bench_vad-merge-gap-1_20261207.md) 61.9, [vad-pad-30-run1](bench_vad-pad-30-run1_20261207.md) 60.3 and [vad-pad-30-run2](bench_vad-pad-30-run2_20261207.md) 65.3. Four of five are at or below the baseline; `vad-pad-30-run2` is 2.7 s above.
  - `fast`: 39.2 s ([vad-pad-30-run1](bench_vad-pad-30-run1_20261207.md)) and 44.3 s ([vad-pad-30-run2](bench_vad-pad-30-run2_20261207.md)) against the baseline 37.8 s. Both are above it, by 1.4 and 6.5 s; the spread between the two runs is 5.1 s. The slower `fast` ASR is not explained by any committed block.

Verdict: no CER or chrF regression. `best` is at the baseline runtime when warm; `fast` is 1.4 to 6.5 s above it on the warm blocks, which these blocks cannot attribute to the code change (the baseline run also had `PYTORCH_ALLOC_CONF=expandable_segments:False`, these runs none).

### Observation clips

Their own CER is measured and shown, but see [why it is not comparable](clips.md#not-comparable-on-cer).

- `priest-of-darkness-fight-1936`: unchecked machine reference, observation only, not in `TOTAL` CER. CER 1.403 (`best`) and 1.210 (`fast`); no chrF.
- `sisters-gion-quiet-1936`: unchecked machine reference, observation only, not in `TOTAL` CER. CER 0.869 (`best`) and 0.886 (`fast`). Its chrF, 38.1 and 37.0, is still part of the `TOTAL` chrF.

The measurement of lost speech lines is kept: the speech false-drop rate (source `asr`) is 0.227 (5 of 22 annotated speech lines) in both presets. It comes from the two clips with a [`vocalizations.tsv`](vocalizations.md): `priest-of-darkness-fight-1936` (2 of 6) and `dbz-goku-vs-vegeta` (3 of 16). `sisters-gion-quiet-1936` has no annotation and so no share in it.

## Alpha acceptance run

One [episode run](bench.md#episode-runs) of both presets on a whole 24-minute anime episode, for the [alpha acceptance](../alpha-acceptance.md). The values are taken from the founder's report block, [bench_episode_20261205.md](bench_episode_20261205.md). An episode run has no references, so the output is not scored.

- Date: 2026-12-05 (report time 19:41:25 +01:00)
- Commit: `7849865`
- GPU: AMD Radeon RX 9070 (15.9 GiB VRAM), torch `2.15.0+rocm7.14` (HIP `7.14.60850`), Ollama 0.40.21
- Allocator: no variable set (`env: none`), unlike the [Baseline Stage 1](#baseline-stage-1) run
- Episode: `episode.mkv`, `audio_s` 1422.1 (about 23.7 min)
- Settings: models as the preset table above, 1 beam, batch 4 (`best`) and 8 (`fast`), transformers backend, VAD threshold 0.5, pad 30 ms, merge gap 1 s, min speech 250 ms, translation context 0, glossary off

| Preset | audio_s | ASR runtime (s) | Translation runtime (s) | Total runtime (s) | rt_total | Peak VRAM ASR (GiB) | Peak VRAM translation (GiB) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `fast` | 1422.1 | 143.6 | 33.1 | 178.3 | 8.0 | 3.78 | 2.68 |
| `best` | 1422.1 | 286.8 | 57.2 | 346.0 | 4.1 | 6.68 | 5.22 |

**Status per preset:** the report status is `ok` and the exit status 0 for the one command that ran both. Neither preset failed and the output shows no error. Besides progress lines and the report it has a `uv` warning (ignored `VIRTUAL_ENV`), a `torch` `FutureWarning` and two `transformers` messages (a deprecation and an ignored tokenizer setting).

**Ollama offload: no** for both presets (`offload` false). No step of either preset is over the 8 GiB limit (`over_limit` false).

Against the [acceptance criteria](../alpha-acceptance.md):

- **Whole episode without errors:** yes, with both presets.
- **Runtime, `fast` under about 3 min:** 178.3 s, about 3.0 min. That is at the target, not clearly under it.
- **Runtime, `best` about 350 s or less:** 346.0 s, about 5.8 min. That is within the target, so this criterion is **met**. The target was about 300 s (about 5 min) and was relaxed to about 350 s by founder decision on 2026-12-06; against the earlier target the run was over.
- **Peak VRAM under 8 GiB, no Ollama offload:** at most 6.68 GiB (`best`, ASR) and no offload. This was measured on a 15.9 GiB card, not on an 8 GB card.

The report's own `minutes per 24-min episode` line, derived from this episode's realtime factor, says 3.0 (`fast`) and 5.8 (`best`). It was one run of one episode.

**VAD windows of this episode:** a later CPU-only [VAD sweep](bench.md#vad-sweep-of-an-episode) of the same episode (founder's report block, [bench_vad-episode_20261206.md](bench_vad-episode_20261206.md), commit `186dbd6`, 2026-12-06) found 136 windows of 556.5 s at the default merge gap of 1 s; the [ASR analysis](episode-asr-analysis.md#vad-windows-of-the-episode) uses them.

## Results (GPU)

Run of 2026-12-02 (report time 12:33 +01:00), checked against the code and the report's own sums. Six clips ran, none was skipped or failed, and nothing crashed. This block was recorded before the bench printed audio lengths and realtime factors, so it has none (see Speed below); later blocks carry them per clip and in `TOTAL` ([Realtime factor](bench.md#realtime-factor)).

- Commit: `e241891-dirty` (tracked files were modified, so the exact code state is not reproducible from the commit alone)
- GPU: AMD Radeon RX 9070 (gfx1201), 15.9 GiB VRAM
- torch `2.15.0+rocm7.14`, HIP `7.14.60850`, CUDA none. This block also says "ROCm 10.1.0", then without a label: that is the system install read from `/opt/rocm/.info/version`, not the ROCm torch ran on (HIP 7.14 from the torch wheel), so use the HIP version for the backend. The bench now prints it as `system ROCm` next to the HIP version
- Env variables: none (no `HSA_OVERRIDE_GFX_VERSION` needed on gfx1201)
- CPU: Intel Core i5-14600KF, 14 physical / 20 logical cores, RAM 62.3 GiB
- OS: Linux 7.3.3-1-cachyos, Ollama 0.40.19
- Settings: models as the preset table above, 1 beam, batch 2 (the preset batch size at that time), transformers backend, `device` cuda, glossary off, VRAM limit 8 GiB

| Preset | CER | chrF | ASR runtime (s) | Translation runtime (s) | Total runtime (s) | Peak VRAM ASR (GiB) | Peak VRAM translation (GiB) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `best` | 0.488 | 51.2 † | 91.6 | 50.1 | 142.4 | 4.95 | 5.22 |
| `fast` | 0.583 | 48.2 † | 56.2 | 32.9 | 89.9 | 3.01 | 2.68 |

Total runtime also holds 0.7 s of audio extraction (`extract_audio`). CER covers all six clips; chrF covers only the four with a `de.srt`.

† **TOTAL chrF is not comparable with the per-clip values.** It is above every clip (best 51.2 against a clip maximum of 47.9, fast 48.2 against 41.2) because it is computed over the concatenated texts and n-grams match across clips ([Output](bench.md#output)). Use it only against another TOTAL, and judge quality per clip.

Per clip (CER / chrF):

| Clip | `best` | `fast` |
| --- | --- | --- |
| humanity-balloons-1937 | 0.677 / 37.6 | 0.749 / 36.3 |
| mr-thank-you-1936 | 0.263 / 42.9 | 0.405 / 34.8 |
| sisters-gion-1936 | 0.327 / 47.9 | 0.411 / 41.2 |
| sisters-gion-quiet-1936 | 0.894 / 40.9 | 1.017 / 34.5 |
| priest-of-darkness-fight-1936 | 1.081 / n/a | 1.177 / n/a |
| dbz-goku-vs-vegeta | 0.374 / n/a | 0.455 / n/a |
| TOTAL | 0.488 / 51.2 † | 0.583 / 48.2 † |

`n/a`: the two fight clips have no `de.srt`, so there is no chrF.

### What was checked

- **Sums.** Per clip and per step the times add up to the totals (best 0.7 + 91.6 + 50.1 = 142.4 s, fast 0.7 + 56.2 + 32.9 = 89.9 s), the translation batch counts add up (best 18, fast 19), and the 16 unmatched cues equal the lines without ASR text (11 vocalizations + 5 speech lines). Rates in the vocalization table match their counts.
- **Presets.** Models, 1 beam and batch 2 in the block were exactly the `PRESETS` of `config.py` at that time; `settings.preset` is `fast` and `best`.
- **Speed.** The clips are 5 x 150 s and one of 195 s, about 945 s of audio ([clips.md](clips.md)); this block predates the measured `audio_seconds` and realtime factors, so the factors here are calculated from the clip lengths in `clips.md` and the step times of the block (945 s divided by the step seconds). New runs print them measured. ASR runs about 17x (`fast`) and 10x (`best`) faster than real time, the whole stage 1 about 10.5x and 6.6x. That is plausible for a 16 GiB RDNA4 card with batch 2 and model loading included for every clip.
- **VRAM.** Per step, the larger of reserved and device-used is reported ([bench.md](bench.md#peak-vram-and-the-limit)). `best`: allocated 3.89, reserved 4.33, device-used 4.95 GiB. `fast`: allocated 1.85, reserved 2.39, device-used 3.01 GiB. The device-used value is about 0.6 GiB above reserved in both, a constant that fits the HIP context plus other users of the card. The Ollama sizes (`size_vram`) are the same on every clip because the model is loaded once per step: 5.22 GiB for `qwen3.5:9b`, 2.68 GiB for `translategemma:4b`. All plausible for fp16 Whisper (large-v3 about 1.55 B parameters) and 4-bit Ollama models with a 4096 context.

### Problems and warnings in the report

There is no crash, traceback, skipped or failed clip, over-limit warning, half retry or line fallback (`status: ok`, `skipped` and `failed` empty). What the report does show:

- **High CER on three clips.** `priest-of-darkness-fight-1936` is above 1 (1.081 / 1.177), `sisters-gion-quiet-1936` is 0.894 / 1.017. A CER above 1 means the transcript is longer than the reference. Likely cause: the references leave out noisy or sparse passages (12 cues in 150 s for the fight clip, 18 cues for the quiet clip), and Whisper writes text there, which counts as errors ([Reference quality](bench.md#reference-quality)). Possible hallucinations in the noise are not ruled out; the transcripts of this run were not inspected (a later CPU run was, [finding 3](#findings-and-next-steps)). These CERs say little about recognition quality.
- **Lines without ASR text.** The 16 `unmatched` cues of both presets are the lines the ASR gave no text for, not wrong text. In the vocalization table this is 11 of 14 vocalizations and 5 of 22 speech lines, so the speech false-drop rate is 0.227 for both presets, while the rule alone drops no speech (`reference` 0.000). The numbers and the start/end deviations of these two clips are identical for `fast` and `best`, so the cause is upstream of the Whisper model: no Silero VAD span overlaps the line, or the shared hallucination guards in `steps/asr.py` (`no_speech_threshold`, `logprob_threshold`, `compression_ratio_threshold`) drop the text. The annotations of both clips are unchecked machine drafts (11 of 12 cues of the fight clip are ambiguous), so some of these lines may not exist in the audio. Read [vocalizations.md](vocalizations.md) before quoting them. This block predates the split of unmatched cues by cause ([Unmatched cues by cause](bench.md#unmatched-cues-by-cause)); the [runs of 2026-12-03](#batch-size-gpu) have the counts.
- **`fast` slower than `best` once.** On `priest-of-darkness-fight-1936` the ASR step took 7.5 s with `fast` and 6.8 s with `best`, on every other clip `best` needs 1.2 to 2.0 times as long. Likely cause: the clip has little speech, so loading and the length of the decoded text dominate, and `fast` probably wrote more text (CER 1.177 against 1.081). One run each, so this may be noise.
- **ROCm label.** The block's "ROCm" is the system install, the backend is HIP 7.14. Fixed in the bench: later blocks label it `system ROCm` next to the HIP version.
- **Dirty commit.** `e241891-dirty`: the run is not exactly reproducible from the commit.

### Does `best` fit 8 GB?

**Yes, as measured at its batch size 4, with 1.5 GiB to spare** (8 - 6.46). The largest value of `best` is 6.46 GiB in the ASR step ([batch 4](#batch-size-gpu), Whisper large-v3, device-used, which includes the HIP context and other users of the card); the translation step takes 5.22 GiB (`qwen3.5:9b` in Ollama). Batch 8 does not fit (8.89 GiB). The steps do not add up: the pipeline frees the Whisper model (`release_gpu_memory`) before the translation and unloads the Ollama model after it. Limits of this evidence: the card has 15.9 GiB, so a real 8 GB card was not measured, and the Ollama number depends on the context size it allocates. The 6.46 GiB is from the code of 2026-12-03; with the length-sorted windows `best` at batch 4 peaked at 6.34 to 6.66 GiB on the runs of 2026-12-07 (for example [bench_fast_best_20261207.md](bench_fast_best_20261207.md): 6.65 GiB), still under 8 GiB. The decoder cache grows with beams times batch size; 5 beams at batch 1 are measured [below](#more-beams-at-batch-1).

### More beams at batch 1

`best` with 5 beams and batch size 1, to see whether more beams fit the 8 GiB bar. GPU run of 2026-12-07 on commit `31c6130` (RX 9070, Ollama 0.40.21, all six clips, no allocator variable), one run, block [bench_beams5-batch1_20261207.md](bench_beams5-batch1_20261207.md), status `ok`, no half retry or line fallback.

```bash
uv run --extra rocm pewpew-syncro-bench --preset best --asr-beams 5 --asr-batch-size 1
```

| Preset | CER | chrF | ASR runtime (s) | Peak VRAM ASR (GiB) |
| --- | --- | --- | --- | --- |
| `best`, 5 beams, batch 1 | 0.340 | 53.3 | 106.3 | 6.21 |
| `best`, 1 beam, batch 4 (preset), [no-regression block](bench_fast_best_20261207.md) | 0.345 | 53.3 | 80.0 (cold run) | 6.65 |
| `best`, 1 beam, batch 4 (preset), warm ASR-only blocks | 0.345 | n/a | 50.7 to 65.3 | 6.34 to 6.66 |

The warm row is the five six-clip ASR-only blocks listed in the [no-regression check](#no-regression-check-2026-12-07); they have no translation, so no chrF.

- **VRAM: fits.** The peak of the ASR step is 6.21 GiB (on `humanity-balloons-1937`; the other clips 5.41 to 5.54 GiB), 1.79 GiB under the 8 GiB bar and below the greedy preset at batch 4. The decoder cache grows with beams times batch size, 5 here against 4 for the preset, and the measured peak is still lower than the preset's; the reason is not examined. The translation step is unchanged (5.22 GiB), no step is over the limit and nothing is offloaded.
- **Quality: no clear gain.** The `TOTAL` CER is 0.340 against 0.345 and the chrF 53.3 against 53.3. Per clip the CER moves both ways (`dbz-goku-vs-vegeta` 0.342 against 0.347, `humanity-balloons-1937` 0.550 against 0.556, `mr-thank-you-1936` 0.279 against 0.223, `sisters-gion-1936` 0.265 against 0.293). The unmatched cues (19) and the speech false-drop rate (0.227) are the same as at 1 beam.
- **Runtime: slower.** The ASR step took 106.3 s, 1.6 to 2.1 times the warm runs at 1 beam and batch 4 and 1.3 times the cold one. Together with translation the six clips took 148.0 s (rt_total 6.4).
- **Decision.** The default stays 1 beam at batch 4: there is VRAM room for 5 beams, but the CER and chrF gain is within the clip-to-clip changes (the CER of the same setting repeated on this commit did not vary) and it costs about twice the ASR time. `--asr-beams 5 --asr-batch-size 1` stays an opt-in for a card with room ([usage.md](../usage.md#vram-on-16-gb-cards)). Not measured: 5 beams on an 8 GB card, other beam counts, and 5 beams at a batch size above 1.

### Translation model swap

Each preset with the translation model of the other, to see whether the `best` over `fast` chrF gain comes from the ASR or from the translation. GPU run of 2026-12-07 on commit `31c6130` (RX 9070, Ollama 0.40.21, all six clips, translation context 0, no allocator variable), one run each; blocks [`best` with `translategemma:4b`](bench_swap-best-4b_20261207.md) and [`fast` with `qwen3.5:9b`](bench_swap-fast-9b_20261207.md), both `ok`, no half retry or line fallback. The two unswapped rows are the [no-regression block](bench_fast_best_20261207.md) of the same commit.

```bash
uv run --extra rocm pewpew-syncro-bench --preset best --translation-model translategemma:4b
uv run --extra rocm pewpew-syncro-bench --preset fast --translation-model qwen3.5:9b
```

| ASR | Translation | CER | chrF | Peak VRAM ASR (GiB) | Peak VRAM translation (GiB) |
| --- | --- | --- | --- | --- | --- |
| `best` (large-v3) | `qwen3.5:9b` (preset) | 0.345 | 53.3 | 6.65 | 5.22 |
| `best` (large-v3) | `translategemma:4b` | 0.345 | 50.4 | 6.61 | 2.68 |
| `fast` (large-v3-turbo) | `translategemma:4b` (preset) | 0.333 | 49.4 | 3.55 | 2.68 |
| `fast` (large-v3-turbo) | `qwen3.5:9b` | 0.333 | 51.9 | 3.55 | 5.22 |

chrF per clip (the CER is the preset's in both rows, so the ASR output is the same):

| Clip | Preset | Translation model | chrF |
| --- | --- | --- | --- |
| humanity-balloons-1937 | best | `qwen3.5:9b` | 42.7 |
| humanity-balloons-1937 | best | `translategemma:4b` | 39.8 |
| humanity-balloons-1937 | fast | `translategemma:4b` | 38.6 |
| humanity-balloons-1937 | fast | `qwen3.5:9b` | 40.8 |
| mr-thank-you-1936 | best | `qwen3.5:9b` | 46.3 |
| mr-thank-you-1936 | best | `translategemma:4b` | 35.3 |
| mr-thank-you-1936 | fast | `translategemma:4b` | 36.5 |
| mr-thank-you-1936 | fast | `qwen3.5:9b` | 41.5 |
| sisters-gion-1936 | best | `qwen3.5:9b` | 47.6 |
| sisters-gion-1936 | best | `translategemma:4b` | 44.9 |
| sisters-gion-1936 | fast | `translategemma:4b` | 45.1 |
| sisters-gion-1936 | fast | `qwen3.5:9b` | 48.1 |
| sisters-gion-quiet-1936 | best | `qwen3.5:9b` | 36.9 |
| sisters-gion-quiet-1936 | best | `translategemma:4b` | 41.8 |
| sisters-gion-quiet-1936 | fast | `translategemma:4b` | 37.4 |
| sisters-gion-quiet-1936 | fast | `qwen3.5:9b` | 40.2 |

- **Where the gap comes from.** The `TOTAL` chrF gap of `best` over `fast` is 3.9 (53.3 against 49.4). Changing only the translation model is worth +2.9 (with the `best` ASR) and +2.5 (with the `fast` ASR); changing only the ASR model is worth +1.0 (with `translategemma:4b`) and +1.4 (with `qwen3.5:9b`). So about two thirds of the gap (64 to 74%) are the translation model and a third the ASR.
- **Per clip it is not uniform.** The translation model gains +2.7 to +11.0 on three clips and loses 4.9 on `sisters-gion-quiet-1936` (with the `best` ASR); the ASR model moves a clip between -1.2 and +4.4 with `translategemma:4b`. In this run `best` is 0.5 below `fast` on `sisters-gion-quiet-1936` (the clip with the unreliable reference), where the earlier run had `best` ahead on all four clips.
- **Spread.** The two preset setups were measured twice on the same code line: `best` 53.2 (baseline) and 53.3, `fast` 48.6 and 49.4. The effects above (1.0 to 2.9) are larger than a spread of 0.1 to 0.8, but each swap is one run on 126 cues against a machine-made reference.
- **Runtimes are not compared.** The unswapped preset rows come from a cold run (see the [no-regression check](#no-regression-check-2026-12-07)), the swap blocks ran warm. Translation only, warm ([translation-models.md](translation-models.md#measured-on-gpu)): `qwen3.5:9b` 38.2 s and `translategemma:4b` 27.0 s over the six clips.
- **Decision.** No preset changes. `best` keeps `qwen3.5:9b` (the 4b costs it 2.9 chrF). `fast` keeps `translategemma:4b`, which is what makes it fast and small; `--translation-model qwen3.5:9b` with `--preset fast` buys +2.5 chrF for 2.54 GiB more translation VRAM (5.22 GiB, still under 8 GiB, as the ASR model is freed before) and about 1.4 times the translation time.

### Pending

**Frozen backlog.** The runs in this list are no longer a prerequisite for Stage 1; the [Baseline Stage 1](#baseline-stage-1) stands without them.

Anomaly noted in the baseline reports, cause not examined: on `humanity-balloons-1937` the [ASR filter](../usage.md#hallucination-filter) drops 10 segments with `fast` and none with `best` (each preset also shortens 1).

- Both presets on an 8 GB card: `uv run --extra rocm pewpew-syncro-bench --preset fast best` on that card. The bench now flags a translation model that Ollama runs partly on the CPU (`offload`, [Ollama CPU offload](bench.md#ollama-cpu-offload)); check that no step is flagged, because the `size_vram` of an offloaded model is below what it needs.
- More beams and batch 1 on `best` (VRAM headroom): **done, the default stays 1 beam at batch 4.** The GPU run of 2026-12-07 ([block](bench_beams5-batch1_20261207.md)) peaked at 6.21 GiB, under the 8 GiB bar, but gave no clear CER or chrF gain for about twice the ASR time ([figures](#more-beams-at-batch-1)).
- Translation model alone (ASR held fixed): **done.** The GPU run of 2026-12-07 ([`best` with `translategemma:4b`](bench_swap-best-4b_20261207.md), [`fast` with `qwen3.5:9b`](bench_swap-fast-9b_20261207.md)) is read in [Translation model swap](#translation-model-swap): about two thirds of the `best` over `fast` chrF gap come from the translation model; the presets do not change.
- Spread between runs, also to confirm the [batch size choice](#batch-size-gpu): **done, both preset batch sizes stay.** The GPU run of 2026-12-07 with `--asr-batch-size 2` ([block](bench_fast_best-batch2_20261207.md)) against the preset batch sizes of the [no-regression block](bench_fast_best_20261207.md) and the warm ASR-only blocks ([figures](#batch-size-2-against-the-preset-sizes-2026-12-07)).
- VAD padding of 200 ms against the default 30 ms: **done, the default stays 30.** The GPU run of 2026-12-07 (`transformers`, all six clips, two passes of each value; blocks [30 pass 1](bench_vad-pad-30-run1_20261207.md), [30 pass 2](bench_vad-pad-30-run2_20261207.md), [200 pass 1](bench_vad-pad-200-run1_20261207.md), [200 pass 2](bench_vad-pad-200-run2_20261207.md)) gave a bench `TOTAL` CER of 0.333 to 0.347 for `fast` (worse, with both mean deviations worse) and 0.345 to 0.313 for `best` (better); the [rule](vad-sweep.md#decision-the-default-stays-vad_pad_ms--30) is not met for the shared default ([figures](vad-sweep.md#gpu-confirmation-200-against-30)). The threshold is [decided](vad-sweep.md#decision-the-default-stays-vad_threshold--05) and needs no run.
- ctranslate2 backend on an NVIDIA GPU (transcribe time, CER against the span loop and peak VRAM against the 8 GiB bar; all pending). Batch 1 is the span loop; the preset batch size runs the batched path, which drops silence after the batch and applies the other guards only with `--asr-redecode` ([usage.md](../usage.md#batch-size-on-ctranslate2)):
  - `uv run --extra cuda pewpew-syncro-bench --preset best --asr-backend ctranslate2 --asr-batch-size 1 --output benchmarks/results/asr-ctranslate2-loop.json`
  - `uv run --extra cuda pewpew-syncro-bench --preset best --asr-backend ctranslate2 --output benchmarks/results/asr-ctranslate2-batched.json`

  The table to fill is in [install-cuda.md](../install-cuda.md#pending-cuda-measurements). Use `--preset fast` instead for the `fast` preset.
- Effect of the per-backend `compression_ratio_threshold` (`transformers` 1.35, `ctranslate2` 2.4) on CER and transcribe time: pending, needs an NVIDIA GPU. Run these two and compare `total.cer` and `total.steps.transcribe.seconds`:
  - `uv run --extra cuda pewpew-syncro-bench --asr-backend transformers --output benchmarks/results/asr-transformers.json`
  - `uv run --extra cuda pewpew-syncro-bench --asr-backend ctranslate2 --asr-batch-size 1 --output benchmarks/results/asr-ctranslate2-loop.json`
- CPU runs: pending, see below.

### Findings and next steps

In priority order, each with its evidence from [bench_result.md](bench_result.md):

1. **Find why speech lines get no ASR text.** Evidence: speech false-drop 0.227 (5 of 22 lines) and 11 of 14 vocalizations without text, identical for both presets; the rule alone drops no speech. In every [run of 2026-12-03](#batch-size-gpu) all 16 unmatched cues of the two annotated clips are `no_vad_span` ([Unmatched cues by cause](bench.md#unmatched-cues-by-cause)), so the VAD does not find them; the guards in `steps/asr.py` are not the cause. A lower VAD threshold is not the fix: `vad_threshold` [stays at 0.5](vad-sweep.md#decision-the-default-stays-vad_threshold--05), because in a CPU int8 run (`ctranslate2`, five clips without `dbz-goku-vs-vegeta`) 0.3 and 0.2 raised the total speech-only CER from 0.4227 to 0.4785 and 0.4708 in both passes and left 16 instead of 11 of 138 cues without a segment, although `no_vad_span` fell from 7 to 6 and 5. A shorter minimum speech duration is not the fix either: `vad_min_speech_ms` [stays at 250](vad-sweep.md#decision-the-default-stays-vad_min_speech_ms--250), because in a CPU int8 run on the same five clips 100 left 6 instead of 7 `no_vad_span` cues but raised the speech-only CER over all five from 0.4227 to 0.4442 in both passes, and the text it added to two speech lines does not match them (the bench `TOTAL`, without the two [clips not comparable on CER](clips.md#not-comparable-on-cer), fell from 0.3203 to 0.3164). More padding is not the fix either: `vad_pad_ms` [stays at 30](vad-sweep.md#decision-the-default-stays-vad_pad_ms--30), because in a CPU int8 run on the same five clips 200 and 400 left `no_vad_span` at 7 and left 18 and 19 instead of 11 of 138 cues without a segment; 200 lowered both CER totals slightly (bench `TOTAL` 0.3203 to 0.3063, all five clips 0.4227 to 0.4189) but its mean end deviation rose from 0.730 to 0.736 s, and 400 raised the speech-only CER over all five to 0.4309. A GPU run of 200 against 30 (2026-12-07, [figures](vad-sweep.md#gpu-confirmation-200-against-30)) did not change this: 200 lowered the `best` CER from 0.345 to 0.313 but raised the `fast` CER from 0.333 to 0.347, and the speech false-drop stayed 0.227 in both. The [GPU comparison of VAD on and off](bench.md#vad-on-and-off-gpu-comparison) (`best`, [VAD on](bench_vad-on_20261207.md), [VAD off](bench_vad-off_20261207.md), the two annotated clips) shows that the lines can be recovered without the VAD: the false-drop falls from 0.227 (5 of 22) to 0.091 (2 of 22) and the 16 `no_vad_span` cues disappear. But the `dbz-goku-vs-vegeta` CER rises from 0.347 to 0.531, the vocalization recall falls from 0.929 to 0.571 and the ASR decode takes 7.7 times as long (147.8 s against 19.1 s), so `--no-vad` is no fix and the default stays VAD on. What remains is a way to recover the missed lines without decoding everything, for example decoding only the stretches where the VAD found no speech but the audio is not silent; this is a proposal only and is not specified.
2. **Have a person listen to the two annotated clips.** Evidence: `annotation_status` is `unchecked`, 11 of 12 cues of the fight clip are ambiguous. The vocalization numbers above rest on these drafts.
3. **Inspect the transcripts of the high-CER clips (closed).** Evidence: CER 1.081 / 1.177 (fight clip) and 0.894 / 1.017 (quiet clip). The [analysis](high-cer-clips.md) compared one CPU int8 run of `fast` (`ctranslate2`) with `ja.srt` cue by cue. Nobody listened to the audio, and the GPU transcripts behind this page were not inspected.
   - **Cause:** no dominating hallucination pattern (8.4 % of the character errors of both clips are identified as hallucinations). On the quiet clip the reference side dominates (55.9 %), mainly text it probably lacks. On the fight clip no error class dominates, and its reference is an unchecked draft of 62 characters, so a few segments move the CER far (1.403, without three hallucinated segments 1.000).
   - **Action:** both clips are [not comparable on CER](clips.md#not-comparable-on-cer). The bench still measures and shows their CER, but leaves them out of the `TOTAL` CER. The hallucination filter is unchanged.
   - **New `TOTAL` CER:** over the other three fetched clips (`humanity-balloons-1937`, `mr-thank-you-1936`, `sisters-gion-1936`) **at most 0.323, derived and not measured** ([derivation](high-cer-clips.md#action-taken)), against 0.4227 measured over all five fetched clips (CPU int8, `fast`; neither includes `dbz-goku-vs-vegeta`). The fall comes from leaving clips out, not from better recognition.
   - **Not updated:** the `TOTAL` CER values of the earlier runs on this page still include both clips, so do not compare them with the `TOTAL` CER of newer runs. The measured GPU values without the two clips are in the [Baseline Stage 1](#baseline-stage-1).
4. **Measure on an 8 GB card (open) and with more beams (done).** Evidence: the verdict above rests on a 15.9 GiB card. The beams are measured: 5 beams at batch 1 peak at 6.21 GiB and do not change the preset ([More beams at batch 1](#more-beams-at-batch-1)). The 8 GB card needs other hardware ([open-measurements.md](open-measurements.md#not-on-the-rx-9070)).
5. **Separate ASR and translation in the `best` vs `fast` gap (done).** Evidence: the 2026-12-03 run had `best` ahead on all four clips (+1.3 to +8.1) with the better ASR and the better translation model at once. The [swap run](#translation-model-swap) of 2026-12-07 splits it: of the 3.9 chrF `TOTAL` gap, 2.5 to 2.9 come from the translation model and 1.0 to 1.4 from the ASR model. The preset-model setups were run twice (baseline and no-regression block): the spread is 0.1 chrF (`best`) and 0.8 (`fast`), below the effect.
6. **Make the report block easier to read (done).** Evidence: the block said "ROCm 10.1.0" next to HIP 7.14 and had no audio length, so no realtime factor. The bench now labels the system ROCm and prints `audio_s`, `rt_transcribe`, `rt_translate` and `rt_total` per clip and in `TOTAL`, plus a derived `minutes per 24-min episode` line per preset ([Realtime factor](bench.md#realtime-factor)). Nothing left to do except reading them in the next run.

## Batch size (GPU)

Both presets at ASR batch sizes 2, 4 and 8, run on 2026-12-03 (report times 16:20, 16:26 and 16:35 +01:00) on the machine of the run above: AMD Radeon RX 9070 (15.9 GiB VRAM), torch `2.15.0+rocm7.14` (HIP `7.14.60850`), Intel Core i5-14600KF, RAM 62.3 GiB, Linux 7.3.3-1-cachyos, Ollama 0.40.19. Commit `2cebf97`; transformers backend, 1 beam, VAD threshold 0.5 and pad 30 ms, translation context 0, glossary off. All six clips ran in every run, none failed or was skipped. Batch 2 is a fresh baseline: the transcript filtering changed after the run of 2026-12-02, so compare batch sizes only within this section. The numbers are taken from the founder's report blocks, which are not kept in the repository.

```bash
uv run --extra rocm pewpew-syncro-bench --preset fast best --asr-backend transformers --asr-batch-size 4   # and 2, 8
```

| Preset | Batch | CER | chrF | ASR runtime (s) | Translation runtime (s) | Total runtime (s) | Peak VRAM ASR (GiB) | Peak VRAM translation (GiB) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `fast` | 2 | 0.520 | 48.6 | 105.7 | 43.8 | 150.6 | 3.01 | 2.68 |
| `fast` | 4 | 0.539 | 48.3 | 85.3 | 41.8 | 128.2 | 3.40 | 2.68 |
| `fast` | 8 | 0.532 | 47.9 | 61.2 | 28.9 | 90.8 | 3.83 | 2.68 |
| `best` | 2 | 0.483 | 51.7 | 139.9 | 69.1 | 210.2 | 4.93 | 5.22 |
| `best` | 4 | 0.481 | 51.6 | 137.6 | 63.3 | 201.9 | 6.46 | 5.22 |
| `best` | 8 | 0.476 | 51.5 | 71.3 | 45.1 | 117.1 | 8.89 (over the 8 GiB limit) | 5.22 |

CER per clip, each cell at batch 2 / 4 / 8:

| Clip | `fast` | `best` |
| --- | --- | --- |
| humanity-balloons-1937 | 0.657 / 0.701 / 0.683 | 0.627 / 0.624 / 0.598 |
| mr-thank-you-1936 | 0.300 / 0.300 / 0.304 | 0.295 / 0.295 / 0.295 |
| sisters-gion-1936 | 0.394 / 0.404 / 0.400 | 0.327 / 0.322 / 0.324 |
| sisters-gion-quiet-1936 | 0.915 / 0.996 / 0.953 | 0.894 / 0.894 / 0.894 |
| priest-of-darkness-fight-1936 | 1.081 / 1.016 / 1.097 | 1.065 / 1.065 / 1.065 |
| dbz-goku-vs-vegeta | 0.392 / 0.392 / 0.392 | 0.374 / 0.374 / 0.374 |
| TOTAL | 0.520 / 0.539 / 0.532 | 0.483 / 0.481 / 0.476 |

chrF per clip, each cell at batch 2 / 4 / 8 (the two fight clips have no `de.srt`; the `TOTAL` caveat above applies):

| Clip | `fast` | `best` |
| --- | --- | --- |
| humanity-balloons-1937 | 37.9 / 38.2 / 36.1 | 38.2 / 38.6 / 38.9 |
| mr-thank-you-1936 | 33.1 / 34.9 / 33.8 | 40.5 / 40.5 / 40.5 |
| sisters-gion-1936 | 42.0 / 42.3 / 42.1 | 48.5 / 47.6 / 48.0 |
| sisters-gion-quiet-1936 | 37.2 / 34.8 / 34.4 | 39.9 / 40.5 / 39.9 |
| TOTAL | 48.6 / 48.3 / 47.9 | 51.7 / 51.6 / 51.5 |

Peak ASR VRAM in GiB as allocated / reserved / device-used, the largest value over the clips ([Peak VRAM and the limit](bench.md#peak-vram-and-the-limit)):

- `fast`: batch 2: 1.85 / 2.39 / 3.01; batch 4: 2.10 / 2.76 / 3.40; batch 8: 2.68 / 3.20 / 3.83.
- `best`: batch 2: 3.89 / 4.33 / 4.93; batch 4: 4.83 / 5.83 / 6.46; batch 8: 6.70 / 8.26 / 8.89.

### Chosen batch sizes

The rule: the largest batch size whose peak ASR VRAM stays below about 7 GiB with the CER unchanged within noise.

- **`best`: 4.** Batch 8 fails on VRAM (8.89 GiB, over the limit on all six clips). At 4 the peak is 6.46 GiB and the `TOTAL` CER 0.481 against 0.483: four clips are identical, two are lower by 0.003 and 0.005.
- **`fast`: 8, a closer call.** The peak is 3.83 GiB. The `TOTAL` CER is 0.532 against 0.520, which is judged noise: it does not follow the batch size (4 is worse than 8), and from 4 to 8 clips move both ways (the fight clip 1.016 to 1.097, the quiet clip 0.996 to 0.953). Most of the difference to batch 2 is on `humanity-balloons-1937` and `sisters-gion-quiet-1936` (CER 0.66 to 1.0); pooled over the three clips with a CER of at most 0.40 it is about 0.004. Against this: at 8 no clip is better than at 2 (one equal, five worse by 0.004 to 0.038), and the `TOTAL` chrF is 0.7 lower (two clips up, two down). No batch size was run twice then, so the noise itself was not measured; the [repeat of 2026-12-07](#batch-size-2-against-the-preset-sizes-2026-12-07) did. `--asr-batch-size 2` restores the earlier setting.

### Batch size 2 against the preset sizes, 2026-12-07

Both presets with `--asr-batch-size 2`, block [bench_fast_best-batch2_20261207.md](bench_fast_best-batch2_20261207.md), status `ok`, on commit `31c6130` (the code with length-sorted windows, so not comparable with the table of 2026-12-03 above). The preset sizes are the [no-regression block](bench_fast_best_20261207.md) of the same commit, six clips, and the warm ASR-only blocks named in the [no-regression check](#no-regression-check-2026-12-07).

```bash
uv run --extra rocm pewpew-syncro-bench --preset fast best --asr-batch-size 2
```

| Preset | Batch | CER | chrF | ASR runtime (s) | Peak VRAM ASR (GiB) |
| --- | --- | --- | --- | --- | --- |
| `fast` | 2 | 0.330 | 48.7 | 34.1 | 2.99 |
| `fast` | 8 (preset), no-regression block | 0.333 | 49.4 | 61.8 (cold run) | 3.55 |
| `fast` | 8 (preset), warm ASR-only blocks | 0.333 | n/a | 39.2 and 44.3 | 3.55 |
| `best` | 2 | 0.345 | 53.3 | 56.4 | 5.37 |
| `best` | 4 (preset), no-regression block | 0.345 | 53.3 | 80.0 (cold run) | 6.65 |
| `best` | 4 (preset), warm ASR-only blocks | 0.345 | n/a | 50.7 to 65.3 | 6.34 to 6.66 |

- **Spread between runs.** The CER of a setting does not vary between runs of the same commit: `fast` at batch 8 gave 0.333 in three blocks, `best` at batch 4 gave 0.345 in six. What varies is the ASR time: 39.2 and 44.3 s for `fast` at batch 8 (5.1 s apart) and 50.7 to 65.3 s for `best` at batch 4 (14.6 s apart). So a batch size changes the CER by its own effect on the batches, not by chance, and a runtime difference below those spreads is not a finding.
- **`best`: 4 stays.** CER and chrF are identical at 2 and 4 on every clip. The peak is 6.65 GiB at 4, under the 7 GiB of the rule, and 5.37 GiB at 2. Batch 8 was not run on this code; its 8.89 GiB is from the run of 2026-12-03.
- **`fast`: 8 stays.** The peak is 3.55 GiB. The `TOTAL` CER is 0.330 at 2 and 0.333 at 8, which the rule treats as unchanged. Per clip the difference moves both ways (CER `humanity-balloons-1937` 0.473 against 0.476, `sisters-gion-1936` 0.272 against 0.278, `priest-of-darkness-fight-1936` 1.177 against 1.129, `sisters-gion-quiet-1936` 0.886 against 0.898; the others equal), and the chrF is 0.7 higher at 8 (48.7 against 49.4), the other way round than on 2026-12-03 (0.7 lower at 8). The doubt of the [chosen batch sizes](#chosen-batch-sizes), that 8 is worse than 2, is not repeated.
- **Runtime: no speed gain of the larger batch seen.** The ASR step took 34.1 s at batch 2 for `fast`, below both warm runs at 8 (by 5.1 and 10.2 s), and 56.4 s at batch 2 for `best`, inside the warm range at 4. On 2026-12-03 batch 8 cut the ASR time by 42% (`fast`) against batch 2; with the length-sorted windows that is not seen on these six clips. One run at batch 2 only, and the rule of the chosen batch sizes does not look at speed, so no default changes.
- **Decision.** Both preset batch sizes stay (`best` 4, `fast` 8). The rule is the one of [Chosen batch sizes](#chosen-batch-sizes): the largest size below about 7 GiB with the CER unchanged within noise.

### Dropped for ROCm: `best` at batch 8 with expandable segments

**Dropped for ROCm:** with [expandable segments](../usage.md#expandable-segments) the transcribe step crashed on the RX 9070, so this run is not planned anymore.

At batch 8, `best` was rejected for 8.89 GiB device-used, while the allocated peak (6.70 GiB) was well below the reserved one (8.26 GiB). Whether expandable segments would lower that peak is not measured. **`best` stays at batch 4.**

### Reading the runtimes

The runtimes do not isolate the effect of the batch size. The translation does not use it, yet its time fell from 43.8 to 28.9 s (`fast`) and from 69.1 to 45.1 s (`best`) between the runs at batch 2 and 8, and the batch 2 ASR times (105.7 and 139.9 s) are far above those of 2026-12-02 (56.2 and 91.6 s, older code). The speed of the machine evidently differed between runs. At batch 8 the ASR time is 42% (`fast`) and 49% (`best`) below batch 2; measured against the translation time of the same run it is only about 12% and 22% below. At batch 4 the same comparison gives about 15% less for `fast` and no gain for `best`.

Other results: the translation sent 18 batches in every run, without half retries or line fallbacks. The vocalization recall and speech false-drop rate are the same in all six preset runs (ASR 0.857 and 0.227). Unmatched cues: 16 `no_vad_span` on the two annotated clips in every run, one `empty_span` on `mr-thank-you-1936`, and one `text_unmatched` on `humanity-balloons-1937` in `fast` at 4 and 8 and `best` at 4. Not measured in these runs: an 8 GB card, CUDA, the ctranslate2 backend and more beams (the [beams run](#more-beams-at-batch-1) came later).

## Results (CPU)

CPU runs were tried on an Intel Core i5-14600KF (20 threads, 62 GiB RAM, torch 2.15.0+cpu) and stopped before any clip finished: the speech recognition kept only a few of the 20 threads busy, so it was too slow. No CER, chrF or runtime was recorded, so the table stays pending. The GPU run above is the one to use.

| Preset | CER | chrF | Total runtime (s) |
| --- | --- | --- | --- |
| `best` | pending | pending | pending |
| `fast` | pending | pending | pending |

The CPU numbers that exist are translations of the `ja.srt` cues (no ASR): [earlier translations as context](translation-context.md) (total chrF is lower with the context, also on the [GPU](translation-context.md#gpu-run)), [translation-models.md](translation-models.md) (with the [GPU run](translation-models.md#measured-on-gpu)) and the [glossary comparison](bench.md#glossary-comparison).
