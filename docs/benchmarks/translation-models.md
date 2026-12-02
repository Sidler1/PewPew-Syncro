# Translation models for 8 GB

Which Ollama translation models fit an 8 GB GPU together with their KV cache, and how well they translate the [benchmark clips](clips.md). The numbers are relative like all [benchmark numbers](bench.md#reading-the-numbers): the `de.srt` reference is machine-made.

**`translategemma:12b` does not fit.** It was the default of both [presets](../usage.md#presets) and is now [opt-in](../usage.md#larger-translation-model). Loaded, Ollama reports 7.51 GiB (8.06 GB) for it, and a KV cache comes on top, so it is above 8 GiB (see [Memory](#memory)). The other models below fit.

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
| `translategemma:12b` | 726.6 | 7.51 | 0.56 to 1.50 | no |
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

`ollama.com` has only `q4_K_M` (the default `12b` tag), `q8_0` and `bf16` for `translategemma`, so there is no `q3_K_M` or `iq4` tag in the Ollama library. Smaller quants exist as community GGUF files on Hugging Face, for example `mradermacher/translategemma-12b-it-i1-GGUF` (file sizes from the repository listing: `i1-IQ4_XS` 6.55 GB, `i1-Q3_K_M` 6.01 GB). They were not measured: `ollama pull hf.co/...` is denied in the sandbox (host `hf.co`). A lower quant also lowers quality, so measure it before using it (commands below).

## Recommendation

- **`best`: `qwen3.5:9b`.** Highest chrF on all four clips (56.82 against 54.25 for the 12b baseline), 30% less CPU time than the 12b, and about 2.1 GiB of headroom under 8 GiB even with the upper KV estimate.
- **`fast`: `translategemma:4b`.** About 3 times faster than the 12b on CPU and 2.7 GiB in memory, at 2.6 chrF points below the 12b and 5.2 below `qwen3.5:9b`. If the quality loss matters more than the time, use `qwen3.5:9b` for both presets.
- Not recommended: `qwen3:8b` (lowest chrF, only 8% faster than `qwen3.5:9b`) and `translategemma:12b` (does not fit).

Caveats: one run per model on 126 cues; chrF differences of one or two points are within what a changed prompt does by itself (see the [glossary comparison](bench.md#glossary-comparison)); the references come from a machine translation, so a model that translates like the reference model is favoured; the output was scored but not read by a German speaker. The presets in `config.py` use the two recommended models above.

## GPU VRAM (pending)

No GPU was available, so the peak VRAM of Ollama per model is pending (on CPU the bench shows 0). On the GPU machine, with the [ROCm](../install-rocm.md) or [CUDA](../install-cuda.md) setup done (`--extra rocm-gfx110x` or `--extra cuda` on other cards), run one command per model; `total.steps.translate.vram_gib` in each result file is the peak `size_vram` that Ollama reports during the step, and `total.chrf` and `total.seconds` give the quality and the runtime on the GPU:

```bash
ollama pull translategemma:12b && ollama pull translategemma:4b && ollama pull qwen3.5:9b && ollama pull qwen3:8b
for model in translategemma:12b translategemma:4b qwen3.5:9b qwen3:8b; do
  uv run --extra rocm pewpew-syncro-bench --translate-only --translation-model "$model" \
    --output "benchmarks/results/translate-${model//[:\/]/-}.json"
done
```

For the smaller 12b quants (`hf.co` must be reachable):

```bash
ollama pull hf.co/mradermacher/translategemma-12b-it-i1-GGUF:i1-IQ4_XS
ollama pull hf.co/mradermacher/translategemma-12b-it-i1-GGUF:i1-Q3_K_M
uv run --extra rocm pewpew-syncro-bench --translate-only \
  --translation-model hf.co/mradermacher/translategemma-12b-it-i1-GGUF:i1-IQ4_XS \
  --output benchmarks/results/translate-12b-iq4_xs.json
```

Run the second command again with `i1-Q3_K_M`. A step above 8 GiB is flagged in the table and in `over_limit`.
