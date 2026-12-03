# Preset measurements

Quality and runtime of the [presets](../usage.md#presets) `best` and `fast` on the [benchmark clips](clips.md), measured with [`pewpew-syncro-bench`](bench.md). Read the [numbers](bench.md#reading-the-numbers) as relative: the references are machine-made.

**Status: measured on GPU once, CPU pending.** One run of both presets on an AMD Radeon RX 9070 is checked below; the raw report is [bench_result.md](bench_result.md) (kept unchanged). It is a single run per preset on machine-made references, so read differences of a few points or seconds with care. Values that did not pass the check are marked and explained. Everything not measured says pending.

| Preset | ASR model | Translation model |
| --- | --- | --- |
| `best` | `openai/whisper-large-v3` | `qwen3.5:9b` |
| `fast` | `openai/whisper-large-v3-turbo` | `translategemma:4b` |

Both presets use greedy decoding (1 beam) and batch size 2; they differ in the speech model and the translation model. Why these translation models: [translation-models.md](translation-models.md).

## Run on the GPU

Prerequisites and the full option list are in [bench.md](bench.md). Run both presets on the same clips and the same machine, one after the other, in one command:

```bash
uv run --extra rocm pewpew-syncro-fetch-clips      # once; --extra rocm-gfx110x or --extra cuda on other cards
ollama pull qwen3.5:9b && ollama pull translategemma:4b   # once
uv run --extra rocm pewpew-syncro-bench --preset fast best
```

The run ends with one [report block](bench.md#report-block) on stdout. The founder copies it 1:1 (everything from `===== PEWPEW BENCH REPORT =====` to `===== END REPORT =====`, also after a crash) and hands it over. An agent checks the numbers against the block and fills the tables below, together with the date, GPU, torch/ROCm version, CPU, RAM and Ollama version, all taken from the block. The bench never writes this page.

## Results (GPU)

Run of 2026-12-02 (report time 12:33 +01:00), checked against the code and the report's own sums. Six clips ran, none was skipped or failed, and nothing crashed. This block was recorded before the bench printed audio lengths and realtime factors, so it has none (see Speed below); later blocks carry them per clip and in `TOTAL` ([Realtime factor](bench.md#realtime-factor)).

- Commit: `e241891-dirty` (tracked files were modified, so the exact code state is not reproducible from the commit alone)
- GPU: AMD Radeon RX 9070 (gfx1201), 15.9 GiB VRAM
- torch `2.15.0+rocm7.14`, HIP `7.14.60850`, CUDA none. This block also says "ROCm 10.1.0", then without a label: that is the system install read from `/opt/rocm/.info/version`, not the ROCm torch ran on (HIP 7.14 from the torch wheel), so use the HIP version for the backend. The bench now prints it as `system ROCm` next to the HIP version
- Env variables: none (no `HSA_OVERRIDE_GFX_VERSION` needed on gfx1201)
- CPU: Intel Core i5-14600KF, 14 physical / 20 logical cores, RAM 62.3 GiB
- OS: Linux 7.3.3-1-cachyos, Ollama 0.40.19
- Settings: as the preset table above (1 beam, batch 2, transformers backend, `device` cuda, glossary off, VRAM limit 8 GiB)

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
- **Presets.** Models, 1 beam and batch 2 in the block are exactly the `PRESETS` of `config.py`; `settings.preset` is `fast` and `best`.
- **Speed.** The clips are 5 x 150 s and one of 195 s, about 945 s of audio ([clips.md](clips.md)); this block predates the measured `audio_seconds` and realtime factors, so the factors here are calculated from the clip lengths in `clips.md` and the step times of the block (945 s divided by the step seconds). New runs print them measured. ASR runs about 17x (`fast`) and 10x (`best`) faster than real time, the whole stage 1 about 10.5x and 6.6x. That is plausible for a 16 GiB RDNA4 card with batch 2 and model loading included for every clip.
- **VRAM.** Per step, the larger of reserved and device-used is reported ([bench.md](bench.md#peak-vram-and-the-limit)). `best`: allocated 3.89, reserved 4.33, device-used 4.95 GiB. `fast`: allocated 1.85, reserved 2.39, device-used 3.01 GiB. The device-used value is about 0.6 GiB above reserved in both, a constant that fits the HIP context plus other users of the card. The Ollama sizes (`size_vram`) are the same on every clip because the model is loaded once per step: 5.22 GiB for `qwen3.5:9b`, 2.68 GiB for `translategemma:4b`. All plausible for fp16 Whisper (large-v3 about 1.55 B parameters) and 4-bit Ollama models with a 4096 context.

### Problems and warnings in the report

There is no crash, traceback, skipped or failed clip, over-limit warning, half retry or line fallback (`status: ok`, `skipped` and `failed` empty). What the report does show:

- **High CER on three clips.** `priest-of-darkness-fight-1936` is above 1 (1.081 / 1.177), `sisters-gion-quiet-1936` is 0.894 / 1.017. A CER above 1 means the transcript is longer than the reference. Likely cause: the references leave out noisy or sparse passages (12 cues in 150 s for the fight clip, 18 cues for the quiet clip), and Whisper writes text there, which counts as errors ([Reference quality](bench.md#reference-quality)). Possible hallucinations in the noise are not ruled out; the transcripts were not inspected. These CERs say little about recognition quality.
- **Lines without ASR text.** The 16 `unmatched` cues of both presets are the lines the ASR gave no text for, not wrong text. In the vocalization table this is 11 of 14 vocalizations and 5 of 22 speech lines, so the speech false-drop rate is 0.227 for both presets, while the rule alone drops no speech (`reference` 0.000). The numbers and the start/end deviations of these two clips are identical for `fast` and `best`, so the cause is upstream of the Whisper model: no Silero VAD span overlaps the line, or the shared hallucination guards in `steps/asr.py` (`no_speech_threshold`, `logprob_threshold`, `compression_ratio_threshold`) drop the text. The annotations of both clips are unchecked machine drafts (11 of 12 cues of the fight clip are ambiguous), so some of these lines may not exist in the audio. Read [vocalizations.md](vocalizations.md) before quoting them. This block predates the split of unmatched cues by cause, so it has no counts for the three causes (`no VAD span`, `span, empty text`, `text, unmatched`, see [Unmatched cues by cause](bench.md#unmatched-cues-by-cause)); they are pending until a GPU run prints them.
- **`fast` slower than `best` once.** On `priest-of-darkness-fight-1936` the ASR step took 7.5 s with `fast` and 6.8 s with `best`, on every other clip `best` needs 1.2 to 2.0 times as long. Likely cause: the clip has little speech, so loading and the length of the decoded text dominate, and `fast` probably wrote more text (CER 1.177 against 1.081). One run each, so this may be noise.
- **ROCm label.** The block's "ROCm" is the system install, the backend is HIP 7.14. Fixed in the bench: later blocks label it `system ROCm` next to the HIP version.
- **Dirty commit.** `e241891-dirty`: the run is not exactly reproducible from the commit.

### Does `best` fit 8 GB?

**Yes, as measured, with 2.8 GiB to spare** (8 - 5.22). The largest value of `best` is 4.95 GiB in the ASR step (Whisper large-v3, device-used, which includes the HIP context and other users of the card) and 5.22 GiB in the translation step (`qwen3.5:9b` in Ollama); both are below the 8 GiB limit (about 8.6 GB), and the report marks no step as over the limit. The steps do not add up: the pipeline frees the Whisper model (`release_gpu_memory`) before the translation and unloads the Ollama model after it. Limits of this evidence: the card has 15.9 GiB, so a real 8 GB card was not measured; only 1 beam and batch 2 were run (more beams grow the decoder cache); and the Ollama number depends on the context size it allocates.

### Pending

- Both presets on an 8 GB card: `uv run --extra rocm pewpew-syncro-bench --preset fast best` on that card. The bench now flags a translation model that Ollama runs partly on the CPU (`offload`, [Ollama CPU offload](bench.md#ollama-cpu-offload)); check that no step is flagged, because the `size_vram` of an offloaded model is below what it needs.
- More beams and batch 1 on `best` (VRAM headroom): `uv run --extra rocm pewpew-syncro-bench --preset best --asr-beams 5 --asr-batch-size 1`.
- Translation model alone (ASR held fixed): `uv run --extra rocm pewpew-syncro-bench --preset best --translation-model translategemma:4b` and `uv run --extra rocm pewpew-syncro-bench --preset fast --translation-model qwen3.5:9b`.
- Spread between runs: repeat `uv run --extra rocm pewpew-syncro-bench --preset fast best`.
- Unmatched cues by cause on the two annotated clips (needs the GPU; the counts are `unmatched_cues` per clip and in `total`): `uv run --extra rocm pewpew-syncro-bench --clips dbz-goku-vs-vegeta priest-of-darkness-fight-1936 --preset best`.
- VAD sweep on the same clips, to see whether the lost lines come back (threshold 0.35 and pad 200 ms are example values, defaults are 0.5 and 30 ms): `uv run --extra rocm pewpew-syncro-bench --clips dbz-goku-vs-vegeta priest-of-darkness-fight-1936 --preset best --vad-threshold 0.35 --vad-pad-ms 200`. The block's `VAD:` line tells the runs apart.
- ctranslate2 backend on an NVIDIA GPU (transcribe time, CER against the span loop and peak VRAM against the 8 GiB bar; all pending). Batch 1 is the span loop, batch 2 is the preset batch size and runs the batched path without guards ([usage.md](../usage.md#batch-size-on-ctranslate2)):
  - `uv run --extra cuda pewpew-syncro-bench --preset best --asr-backend ctranslate2 --asr-batch-size 1 --output benchmarks/results/asr-ctranslate2-loop.json`
  - `uv run --extra cuda pewpew-syncro-bench --preset best --asr-backend ctranslate2 --output benchmarks/results/asr-ctranslate2-batched.json`

  The table to fill is in [install-cuda.md](../install-cuda.md#pending-cuda-measurements). Use `--preset fast` instead for the `fast` preset.
- Effect of the per-backend `compression_ratio_threshold` (`transformers` 1.35, `ctranslate2` 2.4) on CER and transcribe time: pending, needs an NVIDIA GPU. Run these two and compare `total.cer` and `total.steps.transcribe.seconds`:
  - `uv run --extra cuda pewpew-syncro-bench --asr-backend transformers --output benchmarks/results/asr-transformers.json`
  - `uv run --extra cuda pewpew-syncro-bench --asr-backend ctranslate2 --asr-batch-size 1 --output benchmarks/results/asr-ctranslate2-loop.json`
- CPU runs: pending, see below.

### Findings and next steps

In priority order, each with its evidence from [bench_result.md](bench_result.md):

1. **Find why speech lines get no ASR text.** Evidence: speech false-drop 0.227 (5 of 22 lines) and 11 of 14 vocalizations without text, identical for both presets; the rule alone drops no speech. The bench now counts the unmatched cues by cause ([Unmatched cues by cause](bench.md#unmatched-cues-by-cause)): `no_vad_span` against `empty_span` (cut by the guards in `steps/asr.py`) against `text_unmatched`. Both GPU runs of the pending list (baseline and VAD sweep) give the numbers, which are still pending; then try a looser `no_speech_threshold` if `empty_span` dominates. Proposal only; the vocalization recall may drop when more text comes through.
2. **Have a person listen to the two annotated clips.** Evidence: `annotation_status` is `unchecked`, 11 of 12 cues of the fight clip are ambiguous. The vocalization numbers above rest on these drafts.
3. **Inspect the transcripts of the high-CER clips.** Evidence: CER 1.081 / 1.177 (fight clip) and 0.894 / 1.017 (quiet clip). Decide whether Whisper hallucinates there or the reference misses speech, and either fix the guards or mark these clips as not comparable on CER.
4. **Measure on an 8 GB card and with more beams.** Evidence: the verdict above rests on a 15.9 GiB card with 1 beam and batch 2; use the first two commands of the pending list.
5. **Separate ASR and translation in the `best` vs `fast` gap.** Evidence: `best` has the better chrF on all four clips (+1.3 to +8.1) but also the better ASR, so the gain cannot be assigned to one model. Use the swapped-model commands of the pending list. Repeat the run once to see the spread (single run now).
6. **Make the report block easier to read (done).** Evidence: the block said "ROCm 10.1.0" next to HIP 7.14 and had no audio length, so no realtime factor. The bench now labels the system ROCm and prints `audio_s`, `rt_transcribe`, `rt_translate` and `rt_total` per clip and in `TOTAL`, plus a derived `minutes per 24-min episode` line per preset ([Realtime factor](bench.md#realtime-factor)). Nothing left to do except reading them in the next run.

## Results (CPU)

CPU runs were tried on an Intel Core i5-14600KF (20 threads, 62 GiB RAM, torch 2.15.0+cpu) and stopped before any clip finished: the speech recognition kept only a few of the 20 threads busy, so it was too slow. No CER, chrF or runtime was recorded, so the table stays pending. The GPU run above is the one to use.

| Preset | CER | chrF | Total runtime (s) |
| --- | --- | --- | --- |
| `best` | pending | pending | pending |
| `fast` | pending | pending | pending |

The CPU numbers that exist are translations of the `ja.srt` cues (no ASR): [Earlier translations as context](#earlier-translations-as-context), [translation-models.md](translation-models.md) and the [glossary comparison](bench.md#glossary-comparison).

## Earlier translations as context

Each translation batch gets the previous lines with their German translations as context. Measured with and without this on 2026-12-03, translation only, on the CPU. **chrF dropped:** `best` loses 2.21 points in `TOTAL` and is worse on three of four clips; `fast` loses 0.25, with two clips up and two down. The GPU results above and [translation-models.md](translation-models.md) were measured without the context.

| | |
| --- | --- |
| Before / after | commit `b375afb` / the same code plus the context change (only `steps/translate.py` differs in `src/`) |
| Machine | Intel Core i5-14600KF (20 threads), 62 GiB RAM, no GPU used |
| Backend | Ollama 0.40.19 on CPU, `num_ctx` 4096, temperature 0 |
| Command | `pewpew-syncro-bench --translate-only --preset <preset>` (run as a module from each source tree), glossary off, one run per preset and side |

chrF (higher is better):

| Clip | `best` before | `best` after | Difference | `fast` before | `fast` after | Difference |
| --- | --- | --- | --- | --- | --- | --- |
| humanity-balloons-1937 | 51.58 | 46.44 | -5.14 | 39.25 | 40.63 | +1.38 |
| mr-thank-you-1936 | 51.06 | 48.31 | -2.75 | 44.15 | 43.25 | -0.90 |
| sisters-gion-1936 | 50.78 | 48.12 | -2.66 | 47.92 | 47.21 | -0.71 |
| sisters-gion-quiet-1936 | 44.52 | 47.68 | +3.16 | 35.84 | 36.05 | +0.21 |
| TOTAL | 56.82 | 54.61 | -2.21 | 51.65 | 51.40 | -0.25 |

Translation runtime, sum over these four clips (s):

| Preset | Before | After |
| --- | --- | --- |
| `best` | 487.6 | 447.7 |
| `fast` | 230.7 | 198.5 |

How to read it:

- **The baseline repeats.** All "before" values equal the `qwen3.5:9b` and `translategemma:4b` rows in [translation-models.md](translation-models.md#chrf-higher-is-better).
- **Only later batches change.** The first batch has no earlier lines, and the first 15 cues of every clip came out the same. Each run on these four clips had 10 batches and 10 requests, with no half retries and no line-by-line fallbacks. No Japanese text or `ja = de` line of the context block showed up in the output.
- **One visible error.** On `humanity-balloons-1937` with `best`, 9 of the 12 cues after the first batch changed. In 5 of them the new text says "Augenschmuck" where the old text and the reference speak of a blind person.
- **Limits.** One run per side on 126 cues against a machine-made reference, and nobody who speaks German judged the output. The runtimes are single CPU runs in a fixed order (before first), so the shorter "after" times do not show that the context makes translation faster.
