# Earlier translations as context

A translation batch can get the previous lines as context, with their German translations or as Japanese lines only. The settings are `Config.translation_context` and `Config.translation_context_mode`, as the options `--translation-context N` and `--translation-context-mode` ([usage.md](../usage.md#translation-context)). **The default is `0` (off) for both presets.** In the measurements below (2026-12-03, translation only, on the CPU) `0` scores a higher `TOTAL` chrF than 3 lines of context: 55.90 against 54.61 for `best` and 51.90 against 51.40 for `fast`. With the context, `best` also made an [error](#reading) on `humanity-balloons-1937` ("Augenschmuck"). 3 [source lines only](#source-lines-only) (2026-12-05) do not score higher than `0` either: 55.58 against 55.90 for `best` and 51.87 against 51.90 for `fast`. The [GPU run](#gpu-run) (2026-12-07) agrees: 3 lines with translations score 56.2 against 57.3 for `best` and 51.5 against 51.8 for `fast`, so the default stays `0`. The [GPU results](presets.md#results-gpu) and [translation-models.md](translation-models.md) were measured without the context.

## With translations

Three setups were measured on 2026-12-03:

- **before:** the code before the setting existed. It numbered the 3 preceding Japanese lines along with each batch and dropped their translations.
- **context 3:** the 3 preceding lines with their German translations as context.
- **context 0** (default): no earlier line is sent.

To measure this mode (`translated`, the default mode) again, compare `pewpew-syncro-bench --translate-only --preset <preset> --translation-context 3` (any N above 0 turns the context on) with the same command with `0`.

| | |
| --- | --- |
| Date | 2026-12-03, all three setups |
| Code | before: commit `b375afb`; context 3: the same code plus the context change (only `steps/translate.py` differs in `src/`); context 0: commit `06c2da5` |
| Machine | Intel Core i5-14600KF (20 threads), 62 GiB RAM, no GPU used |
| Backend | Ollama 0.40.19 on CPU, `num_ctx` 4096, temperature 0 |
| Models | `best`: `qwen3.5:9b`; `fast`: `translategemma:4b` |
| Command | `pewpew-syncro-bench --translate-only --preset <preset>` (run as a module from the source tree), for context 0 with `--translation-context 0` and `--clips` naming the four clips below; glossary off, one run per preset and setup |

chrF (higher is better), `best`:

| Clip | before | context 3 | context 0 | 0 minus before | 0 minus 3 |
| --- | --- | --- | --- | --- | --- |
| humanity-balloons-1937 | 51.58 | 46.44 | 48.00 | -3.58 | +1.56 |
| mr-thank-you-1936 | 51.06 | 48.31 | 50.05 | -1.01 | +1.74 |
| sisters-gion-1936 | 50.78 | 48.12 | 50.15 | -0.63 | +2.03 |
| sisters-gion-quiet-1936 | 44.52 | 47.68 | 44.39 | -0.13 | -3.29 |
| TOTAL | 56.82 | 54.61 | 55.90 | -0.92 | +1.29 |

chrF, `fast`:

| Clip | before | context 3 | context 0 | 0 minus before | 0 minus 3 |
| --- | --- | --- | --- | --- | --- |
| humanity-balloons-1937 | 39.25 | 40.63 | 40.74 | +1.49 | +0.11 |
| mr-thank-you-1936 | 44.15 | 43.25 | 43.34 | -0.81 | +0.09 |
| sisters-gion-1936 | 47.92 | 47.21 | 49.03 | +1.11 | +1.82 |
| sisters-gion-quiet-1936 | 35.84 | 36.05 | 35.30 | -0.54 | -0.75 |
| TOTAL | 51.65 | 51.40 | 51.90 | +0.25 | +0.50 |

Translation runtime, sum over these four clips (s):

| Preset | before | context 3 | context 0 |
| --- | --- | --- | --- |
| `best` | 487.6 | 447.7 | 500.6 |
| `fast` | 230.7 | 198.5 | 243.3 |

### Reading

- **The default against 3 lines of context.** `0` is higher in `TOTAL` for both presets and on three of four clips each; `sisters-gion-quiet-1936` is the exception for both. This supports leaving the context off.
- **The default against the old code.** `best` loses 0.92 in `TOTAL` and is lower on all four clips, so `0` does not reach the earlier 56.82. `fast` is 0.25 higher in `TOTAL`, with two clips up and two down.
- **The baseline matches.** All "before" values equal the `qwen3.5:9b` and `translategemma:4b` rows in [translation-models.md](translation-models.md#chrf-higher-is-better).
- **Only later batches can differ.** The first batch of a clip has no earlier lines, so its prompt is the same in all three setups. With context 3, the first 15 cues of every clip came out the same as before. Every run on these four clips had 10 batches and 10 requests, with no half retries and no line-by-line fallbacks, and no Japanese text or `ja = de` line showed up in the output.
- **One visible error with the context.** On `humanity-balloons-1937` with `best` and context 3, 9 of the 12 cues after the first batch changed against before. In 5 of them the new text says "Augenschmuck" where the old text and the reference speak of a blind person. The context 0 output does not contain "Augenschmuck".
- **Limits.** One run per preset and setup on 126 cues against a machine-made reference, and nobody who speaks German judged the output. The runtimes are single CPU runs at different times (context 0 in a later session), so they do not show which setup is faster.

## Source lines only

`--translation-context-mode source` sends the 3 preceding Japanese lines without German, in an unnumbered block that the model is told not to translate. Only the lines of the batch are numbered. This is not the **before** setup above, which numbered the preceding lines along with the batch: its 56.82 (`best`) and 51.65 (`fast`) say nothing about this mode.

| | |
| --- | --- |
| Date | 2026-12-05 |
| Code | commit `3955e7d`, for both setups |
| Machine | Intel Core i5-14600KF (20 threads), 62 GiB RAM, no GPU used |
| Backend | Ollama 0.40.19 on CPU, `num_ctx` 4096, temperature 0 |
| Models | `best`: `qwen3.5:9b`; `fast`: `translategemma:4b` |
| Runs | glossary off, one run per preset and setup; `pewpew-syncro-bench` run as a module from the source tree |

```bash
CLIPS="humanity-balloons-1937 mr-thank-you-1936 sisters-gion-1936 sisters-gion-quiet-1936"
pewpew-syncro-bench --translate-only --preset best --translation-context 0 --clips $CLIPS
pewpew-syncro-bench --translate-only --preset best --translation-context 3 --translation-context-mode source --clips $CLIPS
pewpew-syncro-bench --translate-only --preset fast --translation-context 0 --clips $CLIPS
pewpew-syncro-bench --translate-only --preset fast --translation-context 3 --translation-context-mode source --clips $CLIPS
```

chrF (higher is better):

| Clip | `best` context 0 | `best` source 3 | source minus 0 | `fast` context 0 | `fast` source 3 | source minus 0 |
| --- | --- | --- | --- | --- | --- | --- |
| humanity-balloons-1937 | 48.00 | 46.66 | -1.34 | 40.74 | 40.76 | +0.02 |
| mr-thank-you-1936 | 50.05 | 49.38 | -0.67 | 43.34 | 43.25 | -0.09 |
| sisters-gion-1936 | 50.15 | 50.17 | +0.02 | 49.03 | 48.26 | -0.77 |
| sisters-gion-quiet-1936 | 44.39 | 44.95 | +0.56 | 35.30 | 36.76 | +1.46 |
| TOTAL | 55.90 | 55.58 | -0.32 | 51.90 | 51.87 | -0.03 |

Translation runtime, sum over these four clips (s):

| Preset | context 0 | source 3 |
| --- | --- | --- |
| `best` | 421.0 | 433.5 |
| `fast` | 195.8 | 219.2 |

### Reading

- **No preset changes.** Source-only context does not beat `0` in `TOTAL` for either preset, so both keep context `0`. The difference for `fast` (-0.03) is too small to call either setup better; two clips are up and two down for both presets.
- **Context 0 repeats.** Its chrF per clip and in `TOTAL` equals the context 0 values of 2026-12-03.
- **Only later batches differ.** The first 15 cues of every clip are the same in both setups. Of the 66 later cues, 44 changed with `best` and 43 with `fast`.
- **The same visible error.** On `humanity-balloons-1937` with `best` and source context, 5 cues say "Augenschmuck" where the Japanese text and the reference speak of a blind person. The context 0 output does not contain the word, and neither does `fast`.
- **One retry.** With source context, one `fast` batch of `sisters-gion-1936` returned 14 numbered lines instead of 15 and was translated again in halves (12 requests instead of 10, no line-by-line fallbacks). The other three runs needed no retry. The source-context outputs contain no Japanese characters and no context title.
- **Limits.** One run per preset and setup on 126 cues against a machine-made reference, nobody who speaks German judged the output, and `source` mode was not measured on the GPU. The runtimes are single CPU runs and include the retry for `fast`.

## GPU run

`--translation-context 3` (mode `translated`, the default mode) against `--translation-context 0`, translation only, on the GPU.

| | |
| --- | --- |
| Date | 2026-12-07 |
| Code | commit `31c6130` for all four runs |
| Machine | AMD Radeon RX 9070 (15.9 GiB), ROCm, Intel Core i5-14600KF, 62.3 GiB RAM |
| Backend | Ollama 0.40.21, `num_ctx` 4096, temperature 0 |
| Models | `best`: `qwen3.5:9b`; `fast`: `translategemma:4b` |
| Runs | `pewpew-syncro-bench --translate-only --preset <preset> --translation-context <N>`, glossary off, one run per preset and setting, all six clips (chrF counts the four with a `de.srt`) |

Blocks (full, verbatim, status `ok`): [`context-3-best`](bench_context-3-best_20261207.md), [`context-0-best`](bench_context-0-best_20261207.md), [`context-3-fast`](bench_context-3-fast_20261207.md), [`context-0-fast`](bench_context-0-fast_20261207.md).

chrF (higher is better), `best`:

| Clip | context 3 | context 0 | 0 minus 3 |
| --- | --- | --- | --- |
| humanity-balloons-1937 | 48.6 | 50.9 | +2.3 |
| mr-thank-you-1936 | 52.1 | 51.8 | -0.3 |
| sisters-gion-1936 | 49.9 | 52.6 | +2.7 |
| sisters-gion-quiet-1936 | 45.6 | 44.6 | -1.0 |
| TOTAL | 56.2 | 57.3 | +1.1 |

chrF, `fast`:

| Clip | context 3 | context 0 | 0 minus 3 |
| --- | --- | --- | --- |
| humanity-balloons-1937 | 39.6 | 39.6 | 0.0 |
| mr-thank-you-1936 | 44.1 | 44.3 | +0.2 |
| sisters-gion-1936 | 46.8 | 48.4 | +1.6 |
| sisters-gion-quiet-1936 | 41.5 | 41.1 | -0.4 |
| TOTAL | 51.5 | 51.8 | +0.3 |

Translation runtime, sum over the six clips (s), 13 requests in each run, no half retries or line fallbacks:

| Preset | context 3 | context 0 |
| --- | --- | --- |
| `best` | 38.8 | 38.2 |
| `fast` | 26.9 | 27.0 |

### Decision

**The default stays `0` for both presets.** The rule is the one of the CPU runs: the context is on only if it scores a higher `TOTAL` chrF than off. It does not.

- `0` is higher in `TOTAL` for both presets (+1.1 `best`, +0.3 `fast`), the same sign as on the CPU (+1.29 and +0.50). For `best` it is higher on two of four clips (+2.3 and +2.7) and lower on two (-0.3 and -1.0); `fast` is 0.3 higher in `TOTAL` with one clip equal, two up and one down, which is too small to call.
- The context does not cost or save time: the runtime differs by 0.6 s (`best`) and 0.1 s (`fast`).
- The GPU `context 0` value of `best` (57.3) is 1.4 above the CPU one (55.90); that of `fast` (51.8) is the CPU one (51.90) within 0.1. Compare only within a run set.
- Not checked: whether `best` with the context again wrote "Augenschmuck" on `humanity-balloons-1937`. The subtitle files of the run are not committed, only its scores. `source` mode was not run on the GPU: it did not beat `0` on the CPU, and the translated mode, which the GPU run covers, does not either.
- Limits: as above, one run per preset and setting on 126 cues against a machine-made reference; per-clip differences of one or two points are within the changes of a prompt.
