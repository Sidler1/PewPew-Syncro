# Translation models for 8 GB

Which Ollama translation models fit an 8 GB GPU together with their KV cache, and how well they translate the [benchmark clips](clips.md). The numbers are relative like all [benchmark numbers](bench.md#reading-the-numbers): the `de.srt` reference is machine-made.

**`translategemma:12b` fits the 8 GiB bar, barely, and stays opt-in.** It was the default of both [presets](../usage.md#presets) and is now [opt-in](../usage.md#larger-translation-model). On CPU the estimate "Ollama `size` plus a KV cache" put it above 8 GiB (see [Memory](#memory)); the [GPU run](#measured-on-gpu) measured 7.50 GiB in VRAM with no offload, so 0.5 GiB of headroom on a 15.9 GiB card (a real 8 GB card was not measured). It scores below `qwen3.5:9b` (53.8 against 57.3 chrF) and needs 2.8 times the VRAM of `translategemma:4b`, so no preset uses it. The other models below fit with more room.

Two sets of numbers follow. The [CPU run](#measured-on-cpu) (2026-12-02) ranks the four models. The [GPU run](#measured-on-gpu) (2026-12-07) measures the VRAM and repeats the ranking, plus two smaller 12b quants.

## Measured on CPU

| | |
| --- | --- |
| Date | 2026-12-02 |
| Machine | Intel Core i5-14600KF (20 threads), 62 GiB RAM, no GPU used |
| Backend | Ollama 0.40.19 on CPU (`size_vram` is 0), `num_ctx` 4096, temperature 0, `think` off, batch of 15 lines |
| Input | `pewpew-syncro-bench --translate-only`: the `ja.srt` cues of the four clips are the ASR result, so ASR errors do not enter; scored with chrF against `de.srt`; no glossary; one run per model |
| Check | The `translategemma:12b` run gives the same chrF as the earlier [glossary comparison](bench.md#glossary-comparison) (54.25), so the runs are repeatable |

Every run had 10 batches and 10 requests, with no half retries and no line-by-line fallbacks.

### chrF (higher is better)

| Model | humanity-balloons-1937 | mr-thank-you-1936 | sisters-gion-1936 | sisters-gion-quiet-1936 | TOTAL |
| --- | --- | --- | --- | --- | --- |
| `translategemma:12b` (baseline) | 48.46 | 47.10 | 49.66 | 41.13 | 54.25 |
| `translategemma:4b` | 39.25 | 44.15 | 47.92 | 35.84 | 51.65 |
| `qwen3.5:9b` | 51.58 | 51.06 | 50.78 | 44.52 | 56.82 |
| `qwen3:8b` | 41.63 | 41.51 | 45.32 | 41.31 | 50.41 |

`TOTAL` is computed over the concatenated texts, so it is above every clip and is only comparable with another `TOTAL`.

### Runtime and memory

| Model | Runtime (s) | Ollama `size` (GiB) | Estimated KV cache at 4096 (GiB) | Fits 8 GiB |
| --- | --- | --- | --- | --- |
| `translategemma:12b` | 726.6 | 7.51 | 0.56 to 1.50 | no by this estimate; measured on the [GPU](#measured-on-gpu): 7.50 GiB, yes |
| `translategemma:4b` | 241.5 | 2.69 | 0.19 to 0.53 | yes |
| `qwen3.5:9b` | 512.6 | 5.76 | 0.13 (+ recurrent state) | yes |
| `qwen3:8b` | 470.7 | 5.54 | 0.56 | yes |

Runtime is the sum of the `translate` step over the four clips, on the CPU; it only ranks the models and says nothing about GPU speed. Per clip (s):

| Model | humanity-balloons-1937 | mr-thank-you-1936 | sisters-gion-1936 | sisters-gion-quiet-1936 |
| --- | --- | --- | --- | --- |
| `translategemma:12b` | 159.4 | 124.1 | 326.5 | 116.6 |
| `translategemma:4b` | 52.1 | 41.6 | 111.2 | 36.6 |
| `qwen3.5:9b` | 111.3 | 84.5 | 235.8 | 81.0 |
| `qwen3:8b` | 107.0 | 84.7 | 207.8 | 71.2 |

### Memory

- **Ollama `size`** is the largest `size` that `/api/ps` showed while the model was loaded (polled every second; `context_length` was 4096 in every case). I did not check whether it already includes the KV cache, so it is not added to the KV estimate blindly: the fit column uses `size` plus the upper KV estimate, which is the safe side. The `translategemma` files are 8.11 GB (12b) and 3.3 GB (4b); Ollama's `size` is lower, probably because the unused vision part is not loaded.
- **KV cache** is estimated, not measured: `layers with KV x 4096 tokens x KV heads x (key length + value length) x 2 bytes` (f16, the Ollama default). The layer count, KV heads and key/value lengths come from `/api/show` (`model_info`):

  | Model | Layers | KV heads | Key + value length | Note |
  | --- | --- | --- | --- | --- |
  | `translategemma:12b` | 48 | 8 | 256 + 256 | |
  | `translategemma:4b` | 34 | 4 | 256 + 256 | |
  | `qwen3.5:9b` | 32 | 4 | 256 + 256 | Only every 4th layer has attention (`full_attention_interval` 4), so 8 layers hold a KV cache; the state of the other layers is not included |
  | `qwen3:8b` | 36 | 8 | 128 + 128 | |

  For the two `translategemma` models the first number of the range assumes sliding-window attention (window 1024 from `sliding_window`, one global layer in six, as in the Gemma 3 design), the second assumes full attention in every layer. Ollama's real value is between them.
- 8 GiB is the limit of [`pewpew-syncro-bench`](bench.md#peak-vram-and-the-limit). The transcription model is unloaded before translation, so the two steps do not share the card.

### Smaller 12b quants

`ollama.com` has only `q4_K_M` (the default `12b` tag), `q8_0` and `bf16` for `translategemma`, so there is no `q3_K_M` or `iq4` tag in the Ollama library. Smaller quants exist as community GGUF files on Hugging Face, for example `mradermacher/translategemma-12b-it-i1-GGUF` (file sizes from the repository listing: `i1-IQ4_XS` 6.55 GB, `i1-Q3_K_M` 6.01 GB). They could not be pulled in the sandbox (host `hf.co`), so the CPU run has none; the [GPU run](#smaller-12b-quants-gpu) measured both.

## Recommendation

Based on the CPU run above and confirmed by the [GPU run](#measured-on-gpu) (same ranking, no preset changes).

- **`best`: `qwen3.5:9b`.** Highest chrF on all four clips (56.82 against 54.25 for the 12b baseline on CPU; 57.3 against 53.8 on the GPU), 30% less CPU time than the 12b, and about 2.1 GiB of headroom under 8 GiB even with the upper KV estimate (measured: 5.22 GiB on the GPU).
- **`fast`: `translategemma:4b`.** About 3 times faster than the 12b on CPU and 2.7 GiB in memory, at 2.6 chrF points below the 12b and 5.2 below `qwen3.5:9b`. If the quality loss matters more than the time, use `qwen3.5:9b` for both presets (on the GPU +2.5 chrF for `fast` at 5.22 GiB, see [the swap](presets.md#translation-model-swap)).
- Not recommended: `qwen3:8b` (lowest chrF, only 8% faster than `qwen3.5:9b` on CPU and no better than `translategemma:4b` on the GPU) and `translategemma:12b` (fits 8 GiB by 0.5 GiB, but 3.5 chrF below `qwen3.5:9b` on the GPU and 2.8 times the VRAM of the 4b for 2.0 chrF more).

Caveats: one run per model on 126 cues; chrF differences of one or two points are within what a changed prompt does by itself (see the [glossary comparison](bench.md#glossary-comparison)); the references come from a machine translation, so a model that translates like the reference model is favoured; the output was scored but not read by a German speaker. The presets in `config.py` use the two recommended models above.

## Measured on GPU

| | |
| --- | --- |
| Date | 2026-12-07 |
| Machine | AMD Radeon RX 9070 (15.9 GiB), ROCm, Intel Core i5-14600KF, 62.3 GiB RAM |
| Code | commit `31c6130`, Ollama 0.40.21, `num_ctx` 4096, temperature 0, translation context 0, glossary off |
| Input | `pewpew-syncro-bench --translate-only --preset best --translation-model MODEL` on the six clips: the `ja.srt` cues are the ASR result; chrF counts the four clips with a `de.srt`; one run per model |

Blocks (full, verbatim, status `ok`, no half retries, line fallbacks or offload in any): [`translategemma:12b`](bench_translate-translategemma-12b_20261207.md), [`qwen3:8b`](bench_translate-qwen3-8b_20261207.md), [`i1-IQ4_XS`](bench_translate-12b-i1-IQ4_XS_20261207.md), [`i1-Q3_K_M`](bench_translate-12b-i1-Q3_K_M_20261207.md). The two preset models were not run again for this table: `qwen3.5:9b` and `translategemma:4b` are the context-0 blocks [`context-0-best`](bench_context-0-best_20261207.md) and [`context-0-fast`](bench_context-0-fast_20261207.md), which have the same settings (translation context 0, same commit, same machine).

chrF (higher is better):

| Model | humanity-balloons-1937 | mr-thank-you-1936 | sisters-gion-1936 | sisters-gion-quiet-1936 | TOTAL |
| --- | --- | --- | --- | --- | --- |
| `qwen3.5:9b` | 50.9 | 51.8 | 52.6 | 44.6 | 57.3 |
| `translategemma:12b` | 48.5 | 47.9 | 49.1 | 41.3 | 53.8 |
| `translategemma:12b` `i1-Q3_K_M` | 45.9 | 40.5 | 49.6 | 44.3 | 53.2 |
| `translategemma:12b` `i1-IQ4_XS` | 47.4 | 43.1 | 48.1 | 41.6 | 52.4 |
| `translategemma:4b` | 39.6 | 44.3 | 48.4 | 41.1 | 51.8 |
| `qwen3:8b` | 43.3 | 44.2 | 46.1 | 38.4 | 51.4 |

Peak VRAM (`size_vram` that Ollama reports during the step, the maximum seen while polling) and runtime (sum of the `translate` step over all six clips, 13 requests each):

| Model | Peak VRAM (GiB) | Offload | Under 8 GiB | Runtime (s) |
| --- | --- | --- | --- | --- |
| `translategemma:12b` | 7.50 | none | yes, 0.50 GiB left | 52.7 |
| `translategemma:12b` `i1-IQ4_XS` | 6.69 | none | yes, 1.31 GiB left | 42.5 |
| `translategemma:12b` `i1-Q3_K_M` | 6.18 | none | yes, 1.82 GiB left | 40.9 |
| `qwen3.5:9b` | 5.22 | none | yes | 38.2 |
| `qwen3:8b` | 5.20 | none | yes | 32.1 |
| `translategemma:4b` | 2.68 | none | yes | 27.0 |

- **Same ranking as on CPU.** `qwen3.5:9b` first (CPU 56.82 with the earlier code, 55.90 with context 0), then the 12b (CPU 54.25), then `translategemma:4b` and `qwen3:8b`. The GPU `TOTAL` of each model is within 1.5 chrF of its CPU value (12b 53.8 against 54.25, `translategemma:4b` 51.8 against 51.65, `qwen3:8b` 51.4 against 50.41, `qwen3.5:9b` 57.3 against 55.90 with context 0), which is the size of the changes between the runs (Ollama 0.40.21 instead of 0.40.19, other hardware).
- **VRAM.** The measured peaks are at or below the CPU `size` of [Memory](#memory) (12b 7.50 against 7.51, `qwen3.5:9b` 5.22 against 5.76, `qwen3:8b` 5.20 against 5.54, 4b 2.68 against 2.69), so the estimate "`size` plus KV cache" in the CPU table overstated the need. With it the 12b did not fit; measured, it does, with 0.50 GiB to spare at context 4096. Runtimes cover six clips here and four on CPU, so they do not compare with the CPU table.
- **Runtime.** On the GPU the order is the size order: the 12b needs 1.4 times the time of `qwen3.5:9b` and 2.0 times that of the 4b.
- **Limits.** One run per model on 126 cues against a machine-made reference; per-clip values move by several points (the `i1-Q3_K_M` is 7.4 below the 12b on `mr-thank-you-1936` and 3.0 above it on `sisters-gion-quiet-1936`). The card has 15.9 GiB, so a real 8 GB card is not measured, and 0.50 GiB of headroom is little once another program uses the card. Nobody who speaks German read the output.

### Decision: model choice

No default changes. The presets keep `qwen3.5:9b` (`best`) and `translategemma:4b` (`fast`):

- `translategemma:12b` fits under 8 GiB (7.50 GiB), so "does not fit" is withdrawn in all pages. It stays opt-in, because it scores 3.5 chrF below `qwen3.5:9b` for 2.3 GiB more VRAM and 1.4 times the runtime, and 2.0 chrF above `translategemma:4b` for 4.8 GiB more VRAM and twice the runtime.
- `qwen3:8b` is not recommended: it has the lowest chrF (51.4), below `translategemma:4b` (51.8) at about twice its VRAM.

### Smaller 12b quants (GPU)

The question was whether a smaller quant lets the 12b fit 8 GiB. Both quants fit, and so does the default `q4_K_M` tag, so the quants are not needed for that:

- `i1-IQ4_XS`: 6.69 GiB (0.81 less than the default tag), chrF 52.4 (1.4 lower), 42.5 s.
- `i1-Q3_K_M`: 6.18 GiB (1.32 less), chrF 53.2 (0.6 lower), 40.9 s.
- Against `translategemma:4b` (2.68 GiB, 51.8, 27.0 s) they give 0.6 and 1.4 more chrF for 3.5 to 4.0 GiB more VRAM and 1.5 times the runtime; against `qwen3.5:9b` (5.22 GiB, 57.3, 38.2 s) they are 4.1 to 4.9 chrF lower for 1.0 to 1.5 GiB more VRAM.

No quant is adopted: none beats a preset model, the `Q3_K_M` is within the noise of the default 12b tag in `TOTAL` (and 3.0 above it on one clip, 7.4 below it on another), and both need `ollama pull hf.co/...` of a community file instead of the library. The commands were:

```bash
ollama pull hf.co/mradermacher/translategemma-12b-it-i1-GGUF:i1-IQ4_XS   # and :i1-Q3_K_M
uv run --extra rocm pewpew-syncro-bench --translate-only --translation-model hf.co/mradermacher/translategemma-12b-it-i1-GGUF:i1-IQ4_XS
```

To measure a model again, run `uv run --extra rocm pewpew-syncro-bench --translate-only --translation-model MODEL --output benchmarks/results/translate-NAME.json`; `total.steps.translate.vram_gib` is the peak `size_vram`, `total.chrf` and `total.seconds` give quality and runtime. A step above 8 GiB is flagged in the table and in `over_limit`.
