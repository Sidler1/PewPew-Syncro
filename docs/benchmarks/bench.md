# Benchmark command

```bash
uv run --extra rocm pewpew-syncro-bench   # or --extra cuda
```

Runs stage 1 of the pipeline (`extract_audio`, `transcribe`, `translate`; the same steps and checks as `pewpew-syncro`) on every [fetched clip](clips.md) and scores it with the [metrics](metrics.md). Ollama must be running. A clip is skipped with a note when it is not fetched or when its `ja.srt` or `de.srt` is missing or empty. A clip that fails is reported, the others still run, and the exit code is 1.

| Option | Meaning |
| --- | --- |
| `--asr-model`, `--asr-beams`, `--asr-batch-size`, `--translation-model`, `--source-lang`, `--target-lang` | Same as the main command |
| `--clips NAME ...` | Benchmark only these clips |
| `--media DIR` | Folder of the fetched clips (default `benchmarks/media`) |
| `--output FILE` | JSON result (default `benchmarks/results/<timestamp>.json`, git-ignored) |
| `--label NAME` | Name of the settings preset, stored in the JSON |
| `--vram-limit-gb N` | Flag steps above this peak VRAM (default 8, in GiB) |
| `--fail-over-limit` | Exit with 1 when a step is above the limit |

## Output

Two aligned tables: per clip and `TOTAL`, the CER of the transcript against `ja.srt`, the chrF of the translation against `de.srt`, the start and end deviation (mean/max seconds), unmatched reference cues and runtime; then runtime and peak VRAM of every step. A step above the limit is marked `!! >8GB`. In the total row CER and chrF are computed over the concatenated texts of all clips, runtime is summed per step and VRAM is the maximum.

The JSON file holds the label, timestamp, settings (the full config including models, beams and batch size, the VRAM limit), the backend (torch version, `torch.version.hip` or `torch.version.cuda`, GPU name, Ollama model and host), the same metrics, runtime and VRAM per clip, step and total, the skipped and failed clips and an `over_limit` flag. Compare two files to compare two presets.

## VRAM

- `transcribe`: `torch.cuda.max_memory_allocated` after `reset_peak_memory_stats` (CUDA and ROCm builds). It counts tensors torch allocated, not the cache or other processes. Without a GPU the value is `n/a`.
- `translate`: Ollama runs the model, torch does not see it. The command polls Ollama's `/api/ps` every 0.5 s during the step and reports the largest `size_vram` of the translation model. The model is unloaded when the step ends, so a very short step can be missed (`n/a`).
- `extract_audio` uses no GPU (`n/a`).

The JSON states the source of every value in `vram_source`.
