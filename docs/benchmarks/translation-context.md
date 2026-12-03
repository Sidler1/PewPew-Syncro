# Earlier translations as context

Each translation batch gets the previous lines with their German translations as context. Measured with and without this on 2026-12-03, translation only, on the CPU. **chrF dropped:** `best` loses 2.21 points in `TOTAL` and is worse on three of four clips; `fast` loses 0.25, with two clips up and two down. The [GPU results](presets.md#results-gpu) and [translation-models.md](translation-models.md) were measured without the context.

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
