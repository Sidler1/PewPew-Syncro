# Preset measurements

Quality and runtime of the [presets](../usage.md#presets) `best` and `fast` on the [benchmark clips](clips.md), measured with [`pewpew-syncro-bench`](bench.md). Read the [numbers](bench.md#reading-the-numbers) as relative: the references are machine-made.

**Status: pending.** No measured value exists yet. Nothing below is estimated; the cells stay empty until a run fills them.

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

Date, machine and backend: pending.

| Preset | CER | chrF | ASR runtime (s) | Translation runtime (s) | Total runtime (s) | Peak VRAM ASR (GiB) | Peak VRAM translation (GiB) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `best` | pending | pending | pending | pending | pending | pending | pending |
| `fast` | pending | pending | pending | pending | pending | pending | pending |

Per clip (CER / chrF):

| Clip | `best` | `fast` |
| --- | --- | --- |
| humanity-balloons-1937 | pending | pending |
| mr-thank-you-1936 | pending | pending |
| sisters-gion-1936 | pending | pending |
| sisters-gion-quiet-1936 | pending | pending |
| TOTAL | pending | pending |

## Results (CPU)

CPU runs were tried on an Intel Core i5-14600KF (20 threads, 62 GiB RAM, torch 2.15.0+cpu) and stopped before any clip finished: the speech recognition kept only a few of the 20 threads busy, so it was too slow. No CER, chrF or runtime was recorded, so the table stays pending. The GPU run above is the one to use.

| Preset | CER | chrF | Total runtime (s) |
| --- | --- | --- | --- |
| `best` | pending | pending | pending |
| `fast` | pending | pending | pending |

The only CPU-side number that exists is the translation of the `ja.srt` cues (no ASR), see [Glossary comparison](bench.md#glossary-comparison). It does not depend on the preset.
