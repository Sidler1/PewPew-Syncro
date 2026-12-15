# Benchmark command

`pewpew-syncro-bench` runs stage 1 of the pipeline (`extract_audio`, `transcribe`, `translate`; the same steps and checks as `pewpew-syncro`) on every [fetched clip](clips.md), scores the result with the [metrics](metrics.md) and measures runtime and peak VRAM per step. Use it to compare settings (models, beams, batch size) on the same clips. With `--episode` it instead measures the whole pipeline on one video without references, see [Episode runs](#episode-runs).

**The numbers are relative.** The reference subtitles are not human-checked: `ja.srt` is drafted from three ASR models and `de.srt` is machine-translated from it (see [clips.md](clips.md#open-points)). A CER or chrF of 0 is neither reachable nor the goal. Compare runs with each other, on the same clips, and do not read a single value as the true error rate. See [Reading the numbers](#reading-the-numbers).

## Prerequisites

1. The install guide for your GPU is done ([AMD](../install-rocm.md) or [NVIDIA](../install-cuda.md)).
2. The clips are fetched and cut; they are not part of the repository:
   ```bash
   uv run --extra rocm pewpew-syncro-fetch-clips   # or --extra rocm-gfx110x, --extra cuda
   ```
   Use `--only NAME ...` to fetch a subset. The fetch copies the ready-cut clips from the checkout (43 MB, 0.2 s measured); only `--from-films` downloads the films (about 3.6 GB), see [clips.md](clips.md#fetch).
3. Ollama is running and has the translation model, by default `ollama pull qwen3.5:9b` (`ollama pull translategemma:4b` for `--preset fast`). Without it the check fails before any work is done. [`--asr-only`](#asr-only-runs) and [`--vad-only`](#vad-only-sweep) need no Ollama.

## Run

```bash
uv run --extra rocm pewpew-syncro-bench   # or --extra rocm-gfx110x, --extra cuda
```

A clip is skipped with a note when it is not fetched or when its `ja.srt` or `de.srt` is missing or empty. A clip with a `vocalizations.tsv` needs no `de.srt` (its `chrf` is `null` and it is left out of the total chrF) and may keep its video in its own folder; it also gets a third table with [vocalization recall and speech false-drop rate](vocalizations.md). A clip that fails is reported, the others still run, and the exit code is 1. Running out of GPU memory in the transcribe step counts as such a failure when lowering the batch size does not help (see [ASR batch size fallback](#asr-batch-size-fallback)): the clip is listed under `failed` with the message (step, model, preset, batch size and the [fix](../usage.md#troubleshooting)), and the next clips and presets still run. The command exits with 0 otherwise, also when a step is above the VRAM limit, unless `--fail-over-limit` is given. Without a clip to run it exits with 1 and writes nothing.

| Option | Meaning |
| --- | --- |
| `--preset {best,fast} ...` | Model settings, see [Presets](../usage.md#presets) (default `best`; `fast` and `best` with `--episode`); the model options below override it. Several names run one after the other (`--preset fast best`), each with its own result file (`<name>-<preset>.json`). Stored in the JSON as `settings.preset` |
| `--asr-backend`, `--asr-model`, `--asr-beams`, `--asr-batch-size`, `--asr-redecode`, `--asr-split-at-gaps`, `--translation-model`, `--translation-context`, `--translation-context-mode`, `--source-lang`, `--target-lang` | Same as the main command (see [usage.md](../usage.md)) |
| `--no-vad` | Same as the main command: fixed windows instead of speech detection, see [Without VAD](../usage.md#without-vad) (default: VAD on). Stored as `settings.vad` (`false`); `--vad-threshold`, `--vad-pad-ms`, `--vad-min-speech-ms` and `--vad-merge-gap-s` then have no effect. Not together with `--vad-only` |
| `--vad-threshold P ...` | Silero VAD speech threshold, above 0 and below 1 (default `0.5`, the value `Config.vad_threshold` has). Lower values keep weaker speech, see [Voice activity detection](../usage.md#voice-activity-detection). Stored as `settings.vad_threshold`. Several values need `--vad-only` |
| `--vad-pad-ms MS ...` | Padding around each VAD speech span in milliseconds, 0 or more (default `30`, `Config.vad_pad_ms`). Stored as `settings.vad_pad_ms`. Several values need `--vad-only` |
| `--vad-min-speech-ms MS ...` | VAD speech spans shorter than this many milliseconds are dropped, 0 or more (default `250`, `Config.vad_min_speech_ms`). Stored as `settings.vad_min_speech_ms`. Several values need `--vad-only` |
| `--vad-merge-gap-s S ...` | Same as the main command: [merge speech spans](../usage.md#merging-spans) at most `S` seconds apart (default `1`, the value `Config.vad_merge_gap_s` has, from a [CPU measurement](vad-sweep.md#cpu-int8-merging-vad-spans), confirmed on the GPU on 2026-12-07 ([figures](vad-sweep.md#confirm-on-a-gpu)); `0` is off). No effect with `--no-vad`. Stored as `settings.vad_merge_gap_s`. The [unmatched causes](#unmatched-cues-by-cause) then refer to the merged windows. Several values need `--vad-only` |
| `--vad-only` | Run only the VAD on the CPU, see [VAD-only sweep](#vad-only-sweep); with `--episode` on that video, see [VAD sweep of an episode](#vad-sweep-of-an-episode). Not together with `--translate-only`, `--asr-only` or `--no-vad` |
| `--clips NAME ...` | Benchmark only these clips. Not together with `--episode` |
| `--episode FILE` | Run the whole pipeline on this video instead of the clips and measure it, without references, see [Episode runs](#episode-runs) |
| `--media DIR` | Folder of the fetched clips (default `benchmarks/media`) |
| `--output FILE` | JSON result (default `benchmarks/results/<UTC timestamp>.json`) |
| `--glossary` / `--no-glossary` | Use each clip's `glossary.txt` in the translation prompt (default: off, so runs stay comparable), see [Glossary comparison](#glossary-comparison) |
| `--translate-only` | Skip audio and ASR: the `translate` step runs on the `ja.srt` cues of each clip, so no fetched media is needed. CER and timing then compare the reference with itself (0), and only chrF and the translate runtime mean something. Stored as `settings.translate_only`. Used for [translation-models.md](translation-models.md) and [translation-context.md](translation-context.md) |
| `--asr-only` | Run only `extract_audio` and `transcribe`, without Ollama, see [ASR-only runs](#asr-only-runs). Stored as `settings.asr_only`. Not together with `--translate-only` or `--vad-only` |
| `--separation` | Run only the voice separation step on the clips with a `ja.srt` and score the stems against the cues, see [Separation quality](#separation-quality). Not together with `--translate-only`, `--asr-only`, `--vad-only`, `--episode`, `--glossary`, `--separate-voice` or `--preset`. `--clips` selects the clips. Run it with [`scripts/bench-separation.sh`](#separation-script) |
| `--seam-part-seconds N` | With `--separation`: separate each clip a second time in parts of N seconds and compare it with the normal run, see [Seam comparison](#seam-comparison). `--seam-overlap-seconds S` (default 5) sets their overlap; N must be longer than twice S |
| `--separation-extra {rocm,cuda,cpu}` | Extra of the separation environment `.venv-separation` (default: from the installed torch, see [Voice separation](../usage.md#voice-separation)). With `--separation` or `--episode --separate-voice` |
| `--separation-model {bandit-plus,bandit-v2-multi}` | Model of the separation (default `bandit-plus`; `bandit-v2-multi` needs its weights fetched first, see [Voice separation](../usage.md#voice-separation)). With `--separation` or `--episode --separate-voice`; a `--separation` report names a non-default model in its settings. Measured on the GPU with `--inference-batch-size 1` in the founder run of 2026-12-15 ([block](bench_separation-bandit-v2_20261215.md), read in [separation-parts-eval.md, section 9](separation-parts-eval.md#9-founder-gpu-run-of-2026-12-15-bandit-v2-and-overlord)); the pinned 8 chunks were not run; a CPU per-stem check of the five public clips is in [separation-parts-eval.md, section 8](separation-parts-eval.md#8-bandit-v2-multi-per-stem-on-30-s-windows-cpu) |
| `--inference-batch-size N` | Chunks the separation model runs per forward pass (a positive whole number; less memory, more time; default: the model's config). With `--separation`, or `--episode --separate-voice`, where it is passed to the separation worker as its option of the same name; otherwise refused. The `settings` of the report name it only when it is given |
| `--vram-limit-gb N` | Flag steps above this peak VRAM (default 8, in GiB) |
| `--fail-over-limit` | Exit with 1 when a step is above the limit or Ollama ran the translation model partly on the CPU ([offload](#ollama-cpu-offload)) |

## Compare runs

Run each preset on the same clips. The preset sets the models, beams and batch size; any model option you add replaces its value, and `settings` in the JSON holds the resolved values.

```bash
uv run --extra rocm pewpew-syncro-bench --preset fast best
uv run --extra rocm pewpew-syncro-bench --preset best --asr-beams 5 --asr-batch-size 1
uv run --extra rocm pewpew-syncro-bench --preset best --vad-threshold 0.35 --vad-pad-ms 200   # VAD sweep, example values
```

To compare the ASR backends on an NVIDIA GPU, add `--asr-backend ctranslate2`. With `--asr-batch-size` 2 or more it runs the batched path over the VAD spans, with 1 the span loop; the batched path drops silence after the batch, and only with `--asr-redecode` (off by default, from a [CPU measurement](vad-sweep.md#cpu-int8-guards-on-the-batched-path)) decodes the spans failing the other guards again, with the temperature fallback ([usage.md](../usage.md#batch-size-on-ctranslate2)). The pending GPU run should [include `--asr-redecode`](vad-sweep.md#confirm-the-re-decode-default-on-a-gpu) to confirm that default. Compare `total.cer`, `total.steps.transcribe.seconds`, `total.steps.transcribe.vram_gib` and `total.unmatched_cues` between the two; `total.asr_guards` of the batched file shows how many spans the guards acted on. `settings.asr_backend` and `settings.asr_batch_size` in each file say which path ran. The commands are in [install-cuda.md](../install-cuda.md#asr-backend-ctranslate2); the results are pending.

The measured quality and runtime of both presets are in [presets.md](presets.md).

Every run writes its own file in `benchmarks/results/` (git-ignored; the name is the UTC start time, so files sort by date). Compare the files by the same keys, for example `total.cer`, `total.chrf`, `total.seconds` and `total.steps.<step>.vram_gib`. `settings` and `backend` in each file say what produced the numbers, so two files are only comparable when they ran on the same clips and the same machine.

The ASR temperature fallback is seeded with a fixed constant, so repeat runs on the same machine with the same settings should give the same `ja` subtitles and CER. So far this is checked only with `ctranslate2` on CPU int8: two `--preset fast --no-vad --asr-batch-size 1` runs of `priest-of-darkness-fight-1936` wrote identical `ja` subtitle files; `transformers`, the batched path and GPUs are unchecked. Runs on other machines or with different settings, including after an [ASR batch size fallback](#asr-batch-size-fallback), may still differ.

## VAD on and off: GPU comparison

[`--no-vad`](../usage.md#without-vad) against VAD on, run on the RX 9070 on 2026-12-07 (commit `31c6130`, `best`, `transformers`, batch 4, no allocator variable). Blocks: [VAD on](bench_vad-on_20261207.md) and [VAD off](bench_vad-off_20261207.md), both `ok`, both clips run. The comparison uses the two clips with a [`vocalizations.tsv`](vocalizations.md), `dbz-goku-vs-vegeta` and `priest-of-darkness-fight-1936`; the values are those of `TOTAL` (345.3 s of audio).

| | VAD on | VAD off |
| --- | --- | --- |
| CER (`dbz-goku-vs-vegeta`; the fight clip is [not comparable](#cer)) | 0.347 | 0.531 |
| CER of the fight clip (left out of `TOTAL`) | 1.403 | 1.581 |
| Speech false-drop (`asr`) | 0.227 (5 of 22 lines) | 0.091 (2 of 22) |
| Vocalization recall (`asr`) | 0.929 | 0.571 |
| Unmatched cues (`no_vad_span` / `text_unmatched`) | 17 (16 / 1) | 7 (0 / 7) |
| Mean start / end deviation (s) | 0.86 / 0.56 | 1.36 / 0.79 |
| Windows decoded (generate attempts, fallback windows) | 18 (5, 0) | 16 (29, 6) |
| ASR decode, `asr_decode_seconds` (s) | 19.1 | 147.8 |
| ASR step incl. load, `steps.transcribe` (s) | 63.1 | 162.1 |
| Peak VRAM ASR (GiB) | 6.00 | 6.61 |

Per clip, the false-drop is 0.188 to 0.125 on `dbz-goku-vs-vegeta` (3 of 16 lines to 2) and 0.333 to 0.000 on the fight clip (2 of 6 to 0). Both references are unchecked machine drafts, so the numbers show agreement with the drafts. The subtitle files of the runs are not committed, so the text behind the CER rise cannot be read here.

- **VAD off finds more speech lines**: 3 of the 5 dropped lines come back, and the 16 `no_vad_span` cues disappear, because every window is decoded. That is the direction the [lost-lines finding](presets.md#findings-and-next-steps) asked for.
- **It costs accuracy and time**: the `dbz-goku-vs-vegeta` CER rises by 0.184, the vocalization recall falls from 0.929 to 0.571, and the decode takes 7.7 times as long (147.8 s against 19.1 s): Whisper gets 345.3 s of audio instead of 57.0 s of speech spans, with 29 instead of 5 generate attempts and 6 windows retried at temperature > 0.
- **Decision: the default stays VAD on** ([usage.md](../usage.md#without-vad)). Three recovered lines do not pay for a CER of 0.531 and 7.7 times the decode time. The limits: one preset, two clips, one pass each. On the CPU `ctranslate2` path `--no-vad` was [7 to 9 times faster](vad-sweep.md#reading-these-results) instead, so no speed figure carries over between backends.

Commands of the run. First put the local video of `dbz-goku-vs-vegeta` into `benchmarks/clips/dbz-goku-vs-vegeta/` (a single `.mp4`, `.mkv` or `.webm`), fetch the other clip and the models, and have Ollama running:

```bash
uv run --extra rocm pewpew-syncro-fetch-clips --only priest-of-darkness-fight-1936   # or --extra rocm-gfx110x, --extra cuda
uv run --extra rocm pewpew-syncro-fetch-models
```

Then run both modes on the same commit and machine:

```bash
uv run --extra rocm pewpew-syncro-bench --preset best --clips dbz-goku-vs-vegeta priest-of-darkness-fight-1936 --output benchmarks/results/vad-on.json
uv run --extra rocm pewpew-syncro-bench --preset best --clips dbz-goku-vs-vegeta priest-of-darkness-fight-1936 --no-vad --output benchmarks/results/vad-off.json
```

Check that both clips are under `clips` (not `skipped` or `failed`) and that `settings.vad` is `true` in the first file and `false` in the second. Compare these keys under `total` and under each entry of `clips`:

| What | JSON key | Note |
| --- | --- | --- |
| Speech false-drop | `vocalization.asr.speech_false_drop_rate` | Lower is better; read it with `vocalization.asr.vocalization_recall` |
| Unmatched cue classes | `unmatched_cues.no_vad_span`, `unmatched_cues.empty_span`, `unmatched_cues.text_unmatched`, and their sum `timing.unmatched` | With `--no-vad` the [causes](#unmatched-cues-by-cause) refer to the fixed windows, so `no_vad_span` should be 0; compare the sum |
| CER | `cer` | Invented text raises it, as does any text in passages the reference left out; see `asr_filter.dropped` and `asr_filter.shortened` too. The fight clip is [not comparable](#cer), so `total.cer` of this run is the CER of `dbz-goku-vs-vegeta` |
| ASR runtime | `asr_decode_seconds` | Also `steps.transcribe.seconds`, which includes model load, VAD and cleanup. If `asr_batch_size_used` differs between the files, the runtimes are not comparable ([fallback](#asr-batch-size-fallback)) |

Neither clip has a `de.srt`, so `chrf` is `null`. Both references are unchecked machine drafts ([vocalizations.md](vocalizations.md#sources-of-the-current-annotation)), so the numbers show agreement with the drafts, not the true error rates.

## ASR-only runs

`--asr-only` compares ASR settings (backend, model, beams, batch size, VAD) without a translation. It runs `extract_audio` and `transcribe` on each clip and skips the `translate` step. Ollama is not checked, asked or told to unload a model, and need not be installed. It needs ffmpeg, the fetched clips and the Whisper model.

```bash
uv run --extra rocm pewpew-syncro-bench --asr-only --preset fast best   # or --extra rocm-gfx110x, --extra cuda
uv run --extra rocm pewpew-syncro-bench --asr-only --no-vad
uv run --extra rocm pewpew-syncro-bench --asr-only --vad-threshold 0.35 --vad-pad-ms 200
CUDA_VISIBLE_DEVICES="" uv run --extra cuda pewpew-syncro-bench --asr-only --asr-backend ctranslate2 --preset fast   # on the CPU (slow)
```

It combines with `--no-vad`, with one value each of `--vad-threshold`, `--vad-pad-ms`, `--vad-min-speech-ms` and `--vad-merge-gap-s`, and with a CPU run. Not with `--translate-only` or `--vad-only`.

There is no device option: to run on the CPU, hide the GPU with `CUDA_VISIBLE_DEVICES=""`. Speech recognition runs on the CPU when torch sees no GPU; `settings.asr_device` is then `cpu` and `backend.gpu` is `null`, while `settings.device` keeps the configured value (`cuda`). The `ctranslate2` backend needs the `cuda` extra, also on the CPU; with a ROCm build of torch `transformers` runs instead, although `settings.asr_backend` still says `ctranslate2` (see [ASR backend](../usage.md#asr-backend)).

A clip needs no `de.srt`. The report has CER, timing, the [unmatched cues by cause](#unmatched-cues-by-cause), the ASR filter counts, the [vocalization scores](vocalizations.md) and the [ASR load and decode seconds](#runtime), and writes the `ja` [subtitle files](#subtitle-files). These show `n/a`:

- chrF, also in `CER / chrF per clip`
- the translation model, `Translation runtime (s)` and `Peak VRAM translation (GiB)` in the summary
- the [translation counts](#translation-counts) `batch`, `half`, `fb` and `req`
- every column of the [translation timings](#translation-timings) table
- `rt_translate`

In the JSON `chrf`, the values of `translate_timing` and `realtime.translate` are `null`, the `translate` counts are 0 and `steps` has no `translate` entry. `seconds`, `realtime.total` and the minutes per episode cover the two steps that ran. `--translation-model`, `--translation-context`, `--translation-context-mode` and `--glossary` have no effect.

## Episode runs

`--episode FILE` runs a whole episode through the pipeline and measures it. It needs no reference subtitles and scores nothing: the report has no CER or chrF. It is meant for the [alpha acceptance](../alpha-acceptance.md) run: that a whole episode runs through, how long it takes and how much VRAM it needs.

```bash
uv run --extra rocm pewpew-syncro-bench --episode ~/videos/episode.mkv --output benchmarks/results/episode.json   # or --extra rocm-gfx110x, --extra cuda
```

Without `--preset` it runs `fast` and then `best` (a normal run defaults to `best` only), so Ollama needs both translation models (see [Prerequisites](#prerequisites)); `--preset best` runs one. The clips need not be fetched.

Every step of the pipeline runs and is measured: `extract_audio`, `transcribe`, `write_source_srt`, `translate`, `write_srt` and `mux_subtitles`. The opening and ending are detected from the chapters of the video as in the main command ([skipping](../usage.md#skipping-opening-and-ending)); the bench has no series or manual range options. The checks before the first step and this detection are in no step time.

The model options, `--preset`, `--no-vad`, one value each of the four `--vad-*` options, `--output`, `--vram-limit-gb` and `--fail-over-limit` apply; `--media` has no effect. `--clips`, `--translate-only`, `--asr-only` and `--glossary` are usage errors with `--episode`, as is a `FILE` that does not exist (exit code 2). `--vad-only` is allowed and changes the run to a [VAD sweep of the episode](#vad-sweep-of-an-episode).

`--separate-voice` (with `--separation-extra rocm|cuda|cpu`, default from the installed torch) adds the opt-in [voice separation](../usage.md#voice-separation) as a last step and is a usage error without `--episode`. The report then has a table `voice separation (worker process; VRAM n/a on the CPU)` with the worker's total, extract, model and mix seconds, peak VRAM reserved and allocated, and peak RAM, and every episode section of the result JSON has a `separation` object with the same figures (`null` when the worker gave none). The step's own row in the step table shows its time as seen from the benchmark process; its VRAM and RAM columns do not include the worker, which is why the worker's figures are reported separately. Without the flag nothing changes.

#### Episode separation metrics

With `--separate-voice` the report also scores the stems with the same five metrics as the [clip bench](#separation-quality) (definitions in [metrics.md](metrics.md#separation-quality)), after the pipeline has finished, on the CPU and outside the measured steps. The block has a table headed `separation quality (cues: own ASR transcript, not a reference; dB values: -120 = floor)` with the columns `clip`, `cues`, `cue s`, `voice_leakage`, `leakage_floor`, `rms_ratio_db`, `voice_rms_in_cues_db` and `music_effects_loss_db`, followed by the four columns of the [two split losses](#the-two-split-losses), named by their keys. The JSON has the same values as `clips.<name>.separation_quality` and `total.separation_quality`; the keys are `cues_label`, `vad_note`, `not_computed`, `audio_seconds`, `cues`, `cue_seconds`, the five metrics and the four split-loss keys (`null` when not computed). Without `--separate-voice` none of this is added.

| JSON field | Meaning here |
| --- | --- |
| `voice_leakage` | Share of the cue time in which Silero finds speech in the background stem, 0 to 1; towards 0 is better |
| `leakage_floor` | Share of the time outside the cues in which Silero finds speech in the same background stem, 0 to 1: the judge's false alarms, the reference for `voice_leakage`. Here it also contains the speech the VAD dropped (see below) |
| `rms_ratio_db` | RMS of the background relative to the mix inside the cues; clearly below 0 is better |
| `voice_rms_in_cues_db` | RMS of the voice stem relative to the mix inside the cues; about 0 means the voice stem holds nearly everything there, towards -120 means it is near silent |
| `music_effects_loss_db` | Energy of mix minus background relative to the mix outside the cues; -120 is the floor (nothing lost) |
| `loss_speech_free_db`, `loss_speech_free_seconds`, `loss_speech_db`, `loss_speech_seconds` | The same loss split by the speech Silero finds on the original mix, each side with its seconds; `null` under 1 s of that side ([The two split losses](#the-two-split-losses)) |

**The cues are the pipeline's own ASR transcript, not a reference.** An episode has no `ja.srt`: the cues are the merged segments the ASR step produced in the same run. They are not checked against the dialogue. A line the transcript misses is outside the cues, and a hallucinated line is inside them. The block and the JSON say so in `cues_label`.

**Lines the VAD dropped count as outside the cues, which raises `leakage_floor`.** The ASR step decodes only what the VAD passes. Speech the VAD dropped is therefore in no cue, so the metrics treat it as time outside the cues. If the voice stem or the background holds that speech, Silero finds it there and `leakage_floor` rises, although it is not a false alarm. It can also add to `music_effects_loss_db`, because the voice stem takes that speech out of the background. The block repeats this in a `note:` line and the JSON in `vad_note`. A high `leakage_floor` on an episode can therefore mean dropped speech as well as noise or music; the ASR counts of the same run say how much the VAD dropped. The metrics are only as meaningful as the transcript.

**Not computed.** When the metrics cannot be made, the run still succeeds. `not_computed` is then a reason (for example no ASR segments, segments outside the audio, a missing voice or background stem, a track that could not be extracted again, a different sample rate, or a failure of the metrics; the reasons never contain paths), the numbers are `null`, and the block has a line `separation quality <clip>: not computed: <reason>`.

**Reading them against the six-clip metrics.** The clip numbers of [Separation quality](#separation-quality) use the cues of a reference `ja.srt`; the episode numbers use the ASR cues. Do not put them in one table as if they were the same measurement:

- The cue sets differ, so `voice_leakage`, `leakage_floor` and the other values are comparable only in direction (the same reading of better and worse), not as figures. The ASR cues are usually shorter than the reference cues (dropped lines, merged segments), which moves speech from the cues to the outside and raises `leakage_floor`.
- The domains differ. The clip set is five films of the 1930s, with noisy, narrow-band audio on which Silero may flag noise or music as speech, and one anime clip (`dbz-goku-vs-vegeta`, a fight scene with loud effects). The episode is an anime episode, whose audio is of a different kind (not a 1930s recording). A clip value from a 1930s film is no target for the episode. The anime clip is the closest clip to compare with; the 1930s clips say little about an anime episode.
- A change between two episode runs (another model, other part sizes) on the same episode and the same ASR settings is the safest comparison. Another VAD or ASR setting changes the cues and so the metrics, even with the same stems.

The values are relative like the other bench numbers, and none tells whether the result sounds good: use the listening excerpts of [`scripts/bench-separation.sh`](#separation-script) for that. No GPU run with these values exists: the run of 2026-12-15 failed in the ASR step before any episode result ([block](bench_separation-episode_20261215.md), [open-measurements.md](open-measurements.md#separation-episode)), so they are still open.

#### Seam disagreement

With `--separate-voice` the worker also says how much the two parts disagree where they meet. A track longer than one part (300 s) is separated in overlapping parts, and each overlap is made twice: the previous part gives its last 5 s, the next part its first 5 s. The worker crossfades them. Before it does, it compares the two versions of each overlap, per stem (`voice` and `background`) and per seam. The comparison changes nothing in what is written (the crossfade and the stems are bit-identical to those without it).

| Field (per stem and seam) | Meaning |
| --- | --- |
| `seam_s` | The seam in seconds: the middle of the crossfade, the same position as in the [seam comparison](#seam-comparison) |
| `disagreement_db` | `10 * log10(energy(tail - head) / energy(mixed))`: the energy of the difference of the two versions of the overlap, relative to the energy of the crossfaded overlap that is written, summed over all frames and channels. 0 dB means the parts differ as much as the signal is loud; **lower is better** |
| `max_abs_diff` | The largest absolute sample difference of the two versions within the overlap. Full scale is 1.0; 0 means identical |

**Floor.** `disagreement_db` is never below -120 dB. Identical parts, and an overlap without energy (silence), give exactly -120: the floor, the same one as in the other dB values of the block. A value at the floor means "no disagreement measured", not a very small one.

**Where to find it.** The JSON has the lists as `clips.<name>.separation.seams.voice` and `.background` (and the same under `total.separation`), one entry per seam in order with `seam_s`, `disagreement_db` and `max_abs_diff`. A track that fits in one part has empty lists; when the worker gave no figures (older runs) the `seams` key is absent. The report block has one line below the worker table, the **background seams row**: `seams <name> (background): -31.2@297.5s, -28.0@592.5s dB; max -28.0 dB at 592.5 s, max abs diff 0.0735 (...)` (the numbers here only show the format). It lists `disagreement_db@seam_s` for each seam of the background stem, the worst one and the largest `max_abs_diff`; for a single part it reads `none, the track fits in one part`. The voice stem's figures are in the JSON only.

**How to read it.** Lower means the parts agree: the model gave nearly the same stem for the overlap whichever part it saw it in, so the crossfade has little to hide. A high value (towards 0 dB) means the two parts produced different stems for the same 5 s, and the crossfade blends two different answers; that is where a jump or a change in the character of the background is most likely to be heard. It is a self-consistency figure: there is no one-part run of the episode to compare with (the whole episode in one part is the old whole-file trial, which was too heavy to repeat for every run), so it cannot say that a seam is right, only that the two parts disagree about it. Two parts can also agree and both be wrong. It does not replace listening: the seam excerpts below say what the disagreement sounds like.

**How it relates to the clip seam comparison.** The [seam comparison](#seam-comparison) of the clip bench (`--seam-part-seconds`, parts of 45 s in `separation_bench.py`) separates each clip twice, in parts and in one part, and measures the difference of the two backgrounds around the seams (`max_background_difference`, the metric deltas). That has a reference, the one-part run. The seam disagreement needs no second run, because it compares the two versions the parts give of their own overlap. The two are related but not equal: both look at the same place, the seam, and both are low when the parts agree. When the parts agree exactly (the floor) the crossfade changes nothing there, but two parts can agree with each other and still differ from the one-part run, which saw more context. The clip comparison says how far the parted result is from the one-part result; the episode figure says how much the parts disagree among themselves. Do not put the two in one table: they use other part sizes (45 s against 300 s parts, both with 5 s overlap), other clips and other quantities (`max_background_difference` is a sample difference of two stems, `max_abs_diff` of the disagreement is the difference of two versions of the overlap before mixing).

**The second seam excerpt is cut at the worst background seam.** The script cuts two 20 s background excerpts of the episode ([the two seam excerpts](#separation-script)): the first is always at seam 1; the second is at the seam from seam 2 on with the largest background `disagreement_db` (the earliest one if equal; seam 1 is not a candidate, so if it is the worst the next largest is cut). The script reads the figures from `total.separation.seams.background` of `episode.json` and prints a `Note:` line with the seam number and its value. Without usable figures (no figures, an old JSON, one part, or part sizes that give another number of seams) it cuts seams 1 and 2 as before. The file name carries the real seam number, `..._seam<N>.wav`, and so does the row of the [listening sheet](#listening-sheet). Listen to this excerpt first: if the worst seam cannot be heard, the milder ones are unlikely to be audible.

No episode run with these figures exists: the run of 2026-12-15 crashed in step `transcribe` with a `ModuleNotFoundError` from `transformers` ([block](bench_separation-episode_20261215.md)), so the seam figures of the parts of 300 s are still open ([open-measurements.md](open-measurements.md#separation-episode)).

### Files

With two presets, as by default, the command above writes `episode-fast.json` and `episode-best.json`; with one preset it writes `episode.json`. The pipeline writes its files into one folder per preset next to them, `episode-fast/` and `episode-best/` (`<result stem>-<preset>/`, also with one preset). For a video `episode.mkv` and the default languages a folder holds `episode.wav`, `episode.ja.srt`, `episode.de.srt` and `episode.de.mkv` (the muxed video keeps the suffix `.mkv` whatever the input has). These subtitles are the final ones of the pipeline, not the raw [hypothesis files](#subtitle-files) of a clip run.

### Report

The [report block](#report-block) has the usual start and end lines and run info, plus the line `mode: episode <file name> (full pipeline, no references, output not scored)`. It holds:

- a summary: the model table (`Preset`, `ASR model`, `Translation model`, `Beams`, `Batch`), a table with `Preset`, `audio_s`, `ASR runtime (s)`, `Translation runtime (s)`, `Total runtime (s)`, `rt_total`, `Peak VRAM ASR (GiB)`, `Peak VRAM translation (GiB)` and `Ollama offload` (`yes` or `no`), and per preset the `minutes per 24-min episode` line, here derived from the [realtime factor](#realtime-factor) measured on this episode;
- per preset: runtime, `peak RSS MiB`, VRAM and the limit and offload flags of every step with a `total` row, the [translation counts](#translation-counts), the ASR filter and ASR guard counts (see [Tables](#tables)), the [ASR counts](#asr-counts), the [translation timings](#translation-timings) and the audio length, ASR load and decode seconds and realtime factors.

There are no tables of CER, chrF, timing deviation, unmatched cues or vocalizations.

The JSON has the top-level keys of a [normal run](#json) (`timestamp`, `settings`, `backend`, `system`, `clips`, `total`, `skipped` (empty), `failed`, `over_limit`, `offload` and, only after an unexpected error, `crash`), plus:

| Key | Content |
| --- | --- |
| `mode` | `episode` |
| `episode` | File name of the video |

The entry of the episode (in `clips` and `total`) also holds `skip`, see [Skip ranges](#skip-ranges).

`clips` has one entry, named after the file without its suffix, and `total` is the same entry. It holds:

| Key in the entry | Content |
| --- | --- |
| `seconds` | Sum of the step times |
| `audio_seconds` | Length of the extracted audio |
| `realtime` | `transcribe`, `translate` and `total`, see [Realtime factor](#realtime-factor) |
| `steps` | The six steps above, each with the step keys described under [JSON](#json) |
| `asr_load_seconds`, `asr_decode_seconds` | See [Runtime](#runtime) |
| `asr_batch_size_used` | See [ASR batch size fallback](#asr-batch-size-fallback) |
| `asr_filter`, `asr_guards` | The filter and guard counts, see [Tables](#tables) |
| `asr_counts` | `vad_windows`, `vad_window_seconds`, `windows_decoded`, `generate_attempts`, `fallback_windows`, see [ASR counts](#asr-counts) |
| `translate`, `translate_timing` | See [Translation counts](#translation-counts) and [Translation timings](#translation-timings) |
| `over_limit`, `offload` | `true` when any step is above the VRAM limit or Ollama ran the model partly on the CPU |

The keys `cer`, `chrf`, `cer_comparable`, `timing`, `unmatched_cues` and `vocalization` are absent, not `null`. The `skip` object is described under [Skip ranges](#skip-ranges).

### Exit code

When the episode fails with an expected error (for example a missing model or running out of GPU memory), it is listed under `failed`, `clips` is empty, `total` is `null`, the other preset still runs and the exit code is 1. An unexpected error ends the run with a `CRASHED` block and exit code 1. A step above `--vram-limit-gb` or an [Ollama CPU offload](#ollama-cpu-offload) is flagged and warned about; `--fail-over-limit` makes it exit with 1, without it the run exits with 0.

## VAD-only sweep

`--vad-only` measures how many reference lines the VAD loses before Whisper sees them. It extracts the audio of each clip once and runs only Silero VAD on the CPU, for every combination of the `--vad-threshold`, `--vad-pad-ms`, `--vad-min-speech-ms` and `--vad-merge-gap-s` values, so many settings can be compared in minutes. It needs ffmpeg and the fetched clips, but no GPU, Whisper model or Ollama.

```bash
uv run --extra rocm pewpew-syncro-bench --vad-only --vad-threshold 0.2 0.35 0.5 --vad-pad-ms 30 200   # or --extra rocm-gfx110x, --extra cuda
```

The four options take one or more values (defaults `0.5`, `30`, `250` and `1`). Merging changes `spans` and `span_seconds`, and covers lines that lie in a merged gap; use `--vad-merge-gap-s 0` to see what the VAD alone finds. `--clips`, `--media` and `--output` apply as in a normal run, and clips are skipped by the same rules ([Run](#run)). The preset and model options, `--glossary`, `--vram-limit-gb` and `--fail-over-limit` have no effect.

The run ends with one report block on stdout (same start and end lines as the [report block](#report-block)) and writes one JSON file. The JSON holds `timestamp`, `mode` (`vad_only`), `system`, `clips`, `total`, `skip` (the [skip ranges](#skip-ranges) per clip), `skipped`, `failed` and, only after an unexpected error, `crash`. Each entry of `clips` and `total` is a list with one row per setting; `total` sums the counts over the clips that ran.

| JSON key | Column | Meaning |
| --- | --- | --- |
| `vad_threshold`, `vad_pad_ms`, `vad_min_speech_ms`, `vad_merge_gap_s` | `threshold`, `pad ms`, `min speech ms`, `gap s` | The setting of the row |
| `cues` | `cues` | `ja.srt` cues |
| `cues_without_span` | `cues without span` | Cues no speech span overlaps |
| `spans` | `spans` | Number of speech spans |
| `span_seconds` | `span s` | Summed length of the spans in seconds |
| `audio_seconds` | `audio s` | Duration of the extracted audio in seconds; `null` (`unknown`) when it could not be read |

`annotation` is `null` for a clip without a [`vocalizations.tsv`](vocalizations.md). Otherwise it fills a second table, `annotated lines without a span`, and in `total` it covers only the annotated clips:

| JSON key in `annotation` | Column | Meaning |
| --- | --- | --- |
| `speech` | `speech` | Annotated speech lines |
| `speech_without_span` | `no span` (first) | Speech lines no span overlaps |
| `speech_false_drop_ratio` | `false-drop` | `speech_without_span` / `speech`; lower is better |
| `vocalizations` | `vocalizations` | Annotated vocalizations |
| `vocalizations_without_span` | `no span` (second) | Vocalizations no span overlaps |
| `vocalization_drop_ratio` | `drop ratio` | `vocalizations_without_span` / `vocalizations` |

**Skip ranges are applied.** The sweep cuts the same opening and ending ranges out of the spans that `transcribe` cuts out, so `spans`, `span_seconds` and the lost lines cover the audio Whisper gets: it runs the detectors of the pipeline (`default_pipeline`, the list an [episode run](#episode-runs) uses: the chapter detector, and the detector of music recurring in a series, which finds nothing without a series and so nothing in the bench). Manual ranges of the config combine with them as in the pipeline, the best source per kind winning (manual, then chapter, then auto). A cue that lies inside a skipped range is therefore counted as `cues without span`, as it is in a normal run. The ranges and the seconds they remove are in the block and the JSON, see [Skip ranges](#skip-ranges). Sweeps made before this change did not apply the chapter ranges; their counts include the opening and ending.

A ratio is `null` (`n/a` in the table) when there is no line of that kind. Any overlap counts, so a span that overlaps only the edge of a line already covers it. A setting with fewer lost lines usually passes more `span_seconds` on to Whisper; the sweep does not show what Whisper makes of them. The exit code is 1 when a clip fails, no clip ran or the sweep crashed.

### Skip ranges

Where the opening and ending of a clip or an episode were detected, the report records them, so a run says which audio was left out. This is added in the [VAD sweep](#vad-only-sweep) (also of an [episode](#vad-sweep-of-an-episode)) and in the [episode run](#episode-runs); a normal clip run has no detectors and shows nothing.

- **Block:** a heading line `skip ranges in effect (opening and ending, cut out before transcription; removed = merged seconds)`, then one line per clip or episode: `skip ranges <name>: opening chapter 0.0-90.0 s, ending chapter 1300.0-1390.0 s; removed 180.0 s`, or `skip ranges <name>: none; removed 0.0 s`. Times are seconds with one decimal; no path appears.
- **JSON:** an object `skip` with the keys below. In the VAD sweep it is a top-level key that maps each clip name to it (the rows of `clips` stay per VAD setting, the ranges do not depend on it); in an episode run it is a key of the episode's entry in `clips` and `total`.

| Key | Meaning |
| --- | --- |
| `ranges` | The ranges in effect (`context.skip_ranges` after the pipeline resolved them), ordered by start: `kind` (`opening` or `ending`), `source` (`manual`, `chapter` or `auto`), `start` and `end` in seconds of the episode, rounded to 3 decimals |
| `removed_seconds` | Total length of the ranges in seconds, rounded to 3 decimals. Overlapping ranges count once |

### VAD sweep of an episode

`--episode FILE --vad-only` sweeps the VAD over one whole video, for example to count the speech windows an episode gives Whisper at each `--vad-merge-gap-s` value. It runs ffmpeg and Silero on the CPU only: no ASR, no translation, no Whisper or Ollama, no GPU.

```bash
uv run pewpew-syncro-bench --episode ~/videos/episode.mkv --vad-only --vad-merge-gap-s 0 1 3 30 --output benchmarks/results/episode-vad.json
```

The report block and the JSON are those of the [VAD-only sweep](#vad-only-sweep) with one clip named after the video file without its suffix, one row per setting (one per gap in the example) and these differences:

- The chapter ranges of the video are cut out of the windows, as for a [normal sweep](#vad-only-sweep).
- `spans` is the number of windows fed to Whisper at that setting, `span_seconds` their summed length and `audio_seconds` the duration of the audio.
- There are no reference subtitles, so `cues` and `cues_without_span` are `null` (`n/a` in the table) and `annotation` is `null`. Nothing is scored.
- The JSON has `episode` with the file name, and the block has an `episode:` line. Neither holds the path of the video; the `Results:` line and messages of a failed run show paths relative to the repository, or with `~` for the home folder, so the block can be [kept](#kept-report-blocks) as it is.

`--clips`, `--translate-only`, `--asr-only` and `--glossary` are still usage errors with `--episode`, and so is `--no-vad` with `--vad-only` (exit code 2). The exit code is 1 when the extraction fails or the sweep crashes.

A measured grid and the [decision to keep `vad_threshold` at 0.5](vad-sweep.md#decision-the-default-stays-vad_threshold--05) are in [vad-sweep.md](vad-sweep.md).

## Separation quality

`--separation` runs the [voice separation](../usage.md#voice-separation) of the pipeline on each clip that has a `ja.srt` and a fetched video: the step's own worker process, with its parts and its runtime and memory figures, not a second implementation. No ASR, VAD run for ASR, translation or Ollama is involved; the speech metrics use Silero on the CPU. It needs the separation environment (`--separation-extra`, default from the installed torch); a missing one fails every clip with the install command. Clips without a `ja.srt` or not fetched are skipped with a reason, as in the other modes.

In the code, `src/pewpew_syncro/benchmarks/separation_bench.py` holds this mode (the excerpts, the seam comparison, `separate_clip`, the result and its report block); `bench.py` parses the arguments and runs it over the clips, and the helpers both share (the block markers, `ClipInput`, `Crash`, `format_table`, `display_path`, `redact_paths`) are in `report_common.py`.

```bash
uv run pewpew-syncro-bench --separation --separation-extra rocm --output benchmarks/results/separation.json
```

Each clip is scored with the [separation metrics](metrics.md#separation-quality), the cues being those of its `ja.srt` and the mix the same extracted track the worker separates:

| JSON field | Table column | Meaning |
| --- | --- | --- |
| `voice_leakage` | `leakage` | Share of the cue time in which Silero finds speech in the background stem, 0 to 1 |
| `mix_speech_in_cues` | `mix_speech` | The same judge and settings as `voice_leakage` on the original mix instead of the background stem: the speech Silero hears in the cues before any separation, so the most leakage there could be. Per clip, the same for every model; also in the `separation_quality` of an episode run with `--separate-voice`. `null` (`n/a`) when the cues hold no time |
| `rms_ratio_db` | `RMS in cues dB` | RMS of the background relative to the mix inside the cues |
| `music_effects_loss_db` | `loss out of cues dB` | Energy of mix minus background relative to the mix outside the cues; -120 is the floor (nothing lost) |
| `loss_speech_free_db`, `loss_speech_free_seconds` | `loss out of cues, speech-free dB`, `speech-free s` | The same loss as `loss out of cues dB`, over the out-of-cue time in which Silero finds **no** speech on the original mix, and the seconds of that time. `null` (`n/a`) under 1 s of that time; the seconds are shown anyway. See [The two split losses](#the-two-split-losses) |
| `loss_speech_db`, `loss_speech_seconds` | `loss out of cues, speech dB`, `speech s` | The same loss over the out-of-cue time in which Silero finds speech on the original mix, and the seconds of that time. `null` (`n/a`) under 1 s of that time; the seconds are shown anyway |
| `leakage_floor` | `leak_floor` | Share of the time outside the cues in which Silero finds speech in the same background stem, 0 to 1: the judge's false alarms |
| `voice_rms_in_cues_db` | `voice_dB` | RMS of the voice stem relative to the mix inside the cues in dB (20 log10 of the amplitude ratio) |
| `stems` | second table `per stem` | Per stem (`background`, `music`, `effects`) the `rms_in_cues_db` (the stem's RMS relative to the mix inside the cues) and the `leakage` (the same judge on that stem). `background` is music plus effects and repeats `rms_ratio_db` and `voice_leakage`; `music` and `effects` are the raw stems the model returned before they are added. A stem that was not written (an older run, a model without separate stems, an unreadable file) has the string `absent` for both values. The TOTAL row is the mean over the clips that have the stem. Also in the `separation_quality` of an episode run with `--separate-voice` (`stems` is `null` there when the metrics were not computed) |
| `wall_seconds`, `extract_seconds`, `model_seconds`, `mix_seconds` | `wall s` | Runtime and its phases, from the worker |
| `peak_vram_reserved_gib`, `peak_vram_allocated_gib` | `peak VRAM GiB` | `null` (`n/a`) on the CPU |
| `peak_rss_gib` | `peak RSS GiB` | Peak RAM of the worker process |
| `audio_seconds`, `cues`, `cue_seconds` | `audio s`, `cues` | Length of the track, merged cues and their summed length |
| `si_sdr_voice_db` | `SI-SDR voice dB` | Scale-invariant SDR of the voice stem against the true speech, see [Reference-based values](#reference-based-values); `null` (`n/a`) without references |
| `si_sdr_background_db` | `SI-SDR bg dB` | The same for the background stem against the true background; `null` (`n/a`) without references |
| `speech_in_background_db` | `speech in bg dB` | Speech left in the background stem, relative to the true speech; `null` (`n/a`) without references |

#### The two split losses

`loss out of cues dB` is one number for all the time outside the cues. The two split losses divide that time by where Silero hears speech on the **original mix**, and show each part with its seconds. Full definition: [metrics.md](metrics.md#separation-quality).

- **Judge and seconds.** The judge is Silero on the original mix, run once per clip (once per episode) and shared with `mix_speech`. Out-of-cue time inside its speech spans is the speech side, the rest the speech-free side; the two `s` columns add up to the out-of-cue time.
- **Minimum and `n/a`.** A side needs at least 1 s for a dB value; below that the value is `null` in the JSON and `n/a` in the table, and its seconds stay.
- **TOTAL.** Per side, the mean over the clips that have a value for that side (`n/a` clips are left out) and the sum of the seconds of those same clips; with no such clip the value is `n/a` and the seconds 0.00. The table has a note line with this rule. A report of an older run without the keys shows `n/a` in all four columns.
- **Where.** Four columns after `peak RSS GiB` (before the reference-based columns, if any), in the clip table, the `HUMAN TOTAL` section of [human-reference clips](#human-reference-clips-in-the-separation-bench) and the JSON of every clip, `total` and `human_reference`; dB with one decimal, seconds with two. In an episode run with `--separate-voice` the four JSON keys are also in `separation_quality`, and the [episode table](#episode-separation-metrics) has them as columns named by the keys (one decimal).
- **The overall value stays.** `music_effects_loss_db` (`loss out of cues dB`) keeps its definition and its value, and so do all other columns and keys; it is not the mean of the two split values.
- **Limit.** Silero does not hear shouts and may miss voices under music, so speech-free time can still contain voice that no cue covers: a loss there is not proof of a pure music and effects loss. The loss in speech time can include music and effects under the voice. The split does not say which model is better and gives no default.

#### Reference-based values

A clip whose `metadata.json` has a `references` key also has the true stems, and the three values above compare the model's stems with them. The key names two WAV files relative to the clip folder; both are time-aligned with the mix (sample 0 is sample 0 of the mix audio), have the same length and sample rate as the extracted track, and add up to the mix:

```json
"references": {"speech": "reference-speech.wav", "background": "reference-background.wav"}
```

- `si_sdr_voice_db`, `si_sdr_background_db`: scale-invariant SDR in dB, 10 log10(|t|² / |estimate − t|²) with t = (⟨estimate, reference⟩ / ⟨reference, reference⟩) · reference, both signals zero-mean. Higher is better; a stem that is the reference up to a gain gives 120, an unrelated one a very low value.
- `speech_in_background_db`: 10 log10(|p|² / |speech|²), p being the projection of the background stem onto the true speech (same projection, both zero-mean). About 0 means the background still holds all the speech, a very low value means none of it.

The values are computed on the mono downmix over the common length of the two signals. Decibels are clamped to -120 and 120 (the floor and the ceiling stand in for -inf and +inf), so the JSON has no `inf` or `NaN`. A value is `null` without the reference it needs (the speech reference serves two values, the background one the third) or when that reference is silent. The bench does not resample: a reference whose rate differs from the extracted track's fails the clip with a message naming the file. The three columns and their notes appear in the table only when at least one clip has a value; a run without references has the same table as before, and the JSON has the three keys as `null`. The `TOTAL` row has the mean over the clips that have the value.

**Values of the built clip (CPU, 2026-12-13, and GPU, 2026-12-15).** `built-inakura-terraces` ([clips.md](clips.md#built-clip-with-true-stems), 60.0 s, 8 cues of 39.4 s) with the three reference-based values next to its other metrics. The `bandit-plus` row is one CPU run (`pewpew-syncro-bench --separation --separation-extra cpu --clips built-inakura-terraces`, no seam comparison); its full block is kept as [bench_separation-built-cpu_20261213.md](bench_separation-built-cpu_20261213.md), the result JSON as [bench_separation-built-cpu_20261213.json](bench_separation-built-cpu_20261213.json). The `bandit-v2-multi` row is the row of the clip in the GPU block of the founder run of 2026-12-15 ([bench_separation-bandit-v2_20261215.md](bench_separation-bandit-v2_20261215.md), RX 9070, extra `rocm`, `--inference-batch-size 1`, peak VRAM 1.30 GiB, leak_floor 0.000).

| Model | SI-SDR voice dB | SI-SDR bg dB | speech in bg dB | leakage | mix_speech | RMS in cues dB | loss out of cues dB | leak_floor | voice_dB | wall s | peak RSS GiB |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `bandit-plus` (CPU) | 24.0 | 18.3 | -47.1 | 0.000 | 0.904 | -7.5 | -39.5 | 0.000 | -0.9 | 480.6 | 1.93 |
| `bandit-v2-multi` (GPU, 2026-12-15) | 23.2 | 17.5 | -42.2 | 0.000 | 0.904 | -7.6 | -35.9 | 0.000 | -0.9 | 53.6 | 2.13 |

Per stem (RMS in cues dB, leakage), `bandit-plus` (CPU): `background` -7.5, 0.000; `music` -10.0, 0.033; `effects` -11.3, 0.000. `bandit-v2-multi` (GPU): `background` -7.6, 0.000; `music` -8.5, 0.000; `effects` -17.7, 0.000.

*How to read them.* The three reference-based values compare the stems with the exact true stems of the built clip and need no judge; `leakage`, `leak_floor` and `mix_speech` still use Silero. They are one run per model on one built 60 s clip, on two different devices (wall seconds and RAM do not compare), so they show what each model gave on this clip and are not comparable with the Silero-only values of the film clips. **Reading:** by the reference-based values `bandit-v2-multi` is slightly lower than BandIt Plus (SI-SDR voice 23.2 against 24.0 dB, SI-SDR background 17.5 against 18.3 dB) and leaves more speech in the background (-42.2 against -47.1 dB; a higher value means more is left); the Silero leakage is 0.000 for both, so the judge does not separate them on this clip. One clip, one speaker, one run each: this does not rank the models. A BandIt Plus run of this clip on the GPU is in no block and stays open. The block was kept as it was written: it holds no local path or account name, so nothing was redacted; its `modified:` line names the two files that were uncommitted when it ran (`docs/benchmarks/open-measurements.md`, `scripts/founder-measure.sh`), not files the bench reads.

**Where the raw stems come from.** The bench passes `--stems-dir` to the separation worker, which then also writes the raw `music.wav` and `effects.wav` (32-bit float, chunked and crossfaded like the other outputs, so memory stays bounded). They land in `stems/<clip>/` next to the result file for `--separation`, and in `stems/` of the preset's result folder for `--episode --separate-voice`; they stay in the git-ignored results folder. The app and the pipeline never set `--stems-dir`, so their outputs, runtime and VRAM are unchanged. The parts `separation-clips`, `separation-clips-bandit-v2`, `separation-episode` and `separation-episode-bandit-v2` of `scripts/founder-measure.sh` run these bench modes. The GPU run of 2026-12-15 measured the per-stem values for `bandit-v2-multi` on the seven clips and for both models on the four Overlord clips ([block](bench_separation-bandit-v2_20261215.md)); the per-stem values of BandIt Plus on the films and on `dbz-goku-vs-vegeta` on the GPU, and of the whole episode, are still open (no block holds them).

**What good values look like.** The first GPU run (2026-12-07, six clips, one part each) gave leakage 0.008 to 0.920, RMS in the cues -0.0 to -2.4 dB and loss out of the cues -22.4 to -36.7 dB ([bench_separation_20261207.md](bench_separation_20261207.md), read in [separation-parts-eval.md](separation-parts-eval.md#2-quality-per-clip)); nobody has listened, so these are values, not a range of good ones. The GPU run of 2026-12-15 gives per-group values, not a range of good ones: [section 9](separation-parts-eval.md#9-founder-gpu-run-of-2026-12-15-bandit-v2-and-overlord). The three values are relative like the other bench numbers: compare runs and models on the same clips. By their definitions the direction is:

| Metric | Unit | Better | Reading |
| --- | --- | --- | --- |
| `voice_leakage` | share, 0 to 1 | Towards 0 | 0 means Silero finds no speech in the background inside the cues, 1 means speech in all cue time. Silero is the judge, so quiet speech remnants below its threshold do not count; it says nothing about the sound quality. The 1930s clips have noisy, narrow-band audio, so Silero may also flag noise and music as speech and the value need not reach 0 |
| `rms_ratio_db` | dB | Clearly below 0 | 0 dB means the background is as loud as the mix inside the cues (the voice was not removed), a negative value means the background there is quieter. Music and effects under the voice also count, so a very low value can mean that they were removed with the voice. Read it together with `music_effects_loss_db` |
| `music_effects_loss_db` | dB | Towards -120 (the floor) | Outside the cues the background should equal the mix, so what is lost (mix minus background) should be small against the mix: -120 is nothing lost, 0 dB is all of it. A high value outside speech means music and effects were taken out with the voice, or the stem is shifted or distorted |

**`mix_speech` without a separation.** It needs no model and no GPU, so one CPU run per clip serves every model: `uv run python -m pewpew_syncro.benchmarks.mix_speech --clips <name> [<name> ...]` (the clips fetched like for `--separation`; the local-only `dbz-goku-vs-vegeta` needs its file copied first) prints a table and one JSON line. Compare `leakage` with it: a `leakage` near `mix_speech` means the background kept all the speech Silero hears in the mix; a `mix_speech` that is itself low means Silero hears little speech in the cues of that clip to begin with.

**Reading `mix_speech` and the per-stem rows.**

- **`leakage / mix_speech`** is the share of the speech Silero hears in the mix that is **not removed** from the background: 1 means none was removed, 0 means all. `leakage` can only be above `mix_speech` through the judge's noise, so a ratio near 1 says the model did not take the speech out as far as the judge can tell, and a high `leakage` next to an equally high `mix_speech` is not speech the model added. Both values need the same cues, which holds for one clip in any run. A low `mix_speech` (few cue seconds with speech in the mix) makes the ratio unreliable; read the two values then, not the ratio.
- **`per stem` table.** `background` repeats the clip's `rms_ratio_db` and `voice_leakage`. `music` and `effects` are the raw stems before they are added, so they show where speech remains: if `leakage` is high in `music` but low in `effects` the voice stayed in the music stem, and the reverse for effects. Their `rms_in_cues_db` shows how much of the mix energy each stem holds inside the cues. A value `absent` is a stem that was not written or could not be read, not a zero.
- **Models and runs.** `mix_speech` is the same for every model on a clip, so it is the common baseline of a model comparison; the per-stem rows are per model.
- **Values so far.** The five public clips have `mix_speech` 0.767, 0.776, 0.159, 0.920 and 0.789 from a CPU run, and the GPU leakage of BandIt Plus is 0.96 to 1.00 of it ([separation-parts-eval.md](separation-parts-eval.md#2-quality-per-clip)). The run of 2026-12-15 adds the `mix_speech` of `dbz-goku-vs-vegeta`, **0.434**, and of the built clip, 0.904 (the other values of that block are the same as before: 0.767, 0.776, 0.159, 0.920 and 0.789 for the five films), and the per-stem values of Bandit v2 for all seven clips ([bench_separation-bandit-v2_20261215.md](bench_separation-bandit-v2_20261215.md)); the four Overlord clips have 0.806, 0.782, 0.546 and 0.660 ([bench_separation-overlord_20261215.md](bench_separation-overlord_20261215.md)). The per-stem values of BandIt Plus on the films and on `dbz-goku-vs-vegeta` stay **open**: the only block with those clips and BandIt Plus is the one of 2026-12-07, which has no per-stem table.

**Reading `leakage` with `leak_floor` and `voice_dB`.** `leakage` alone cannot say whether the speech Silero finds in the background is audible speech. The other two values give the context (all three are in the clip table and the JSON of every run; the `seam` block has them for the normal and the parted run, with deltas):

- `leakage_floor` runs the same judge on the same stem outside the cues, where the stem holds no dialogue, so what it finds there is false alarms on noise or music. It is the reference for `leakage`; 0 means no false alarm, `null` (`n/a`) means the cues cover the whole clip.
- `voice_rms_in_cues_db` is how loud the voice stem is against the mix inside the cues: about 0 dB means the voice stem holds nearly everything there, a very negative value (towards -120, the floor of a silent stem) means it is near silent. The separation step of the pipeline computes the same value against the job's own cues and warns below -20 dB, see [Voice-stem warning](../usage.md#voice-stem-warning); both share one implementation.

| What you see | Reading |
| --- | --- |
| High `leakage`, low `leak_floor`, `voice_dB` very negative | The model left the voice in the background: the judge is quiet outside the cues, so the speech it finds inside them is real, and the voice stem that should carry it is near silent |
| High `leakage`, high `leak_floor` | The judge fires on noise or music (the old 1930s clips): `leakage` overstates the audible speech. Compare `leakage` with `leak_floor` and treat only the part above the floor as speech |
| Low `leakage`, `voice_dB` moderate (a few dB below 0) | The voice went to the voice stem and the background is clean in the cues |

Like the other values these are relative: compare runs and models on the same clips. The next `scripts/founder-measure.sh` run produces both values with no extra step, because it runs this bench through `scripts/bench-separation.sh`.

None of the first three tells whether the result sounds good: a stem that is silent in the cues has perfect leakage and RMS values, and the loss value outside the cues is what exposes it. Use the [listening excerpts](#separation-quality) for that; the founder's [listening rating](../research/voice-separation-trial.md#founder-listening-rating) is still open. `wall s` and the peaks show the cost: on the RX 9070 the step took 52.3 to 63.7 s per clip of 150.0 to 195.3 s at 0.97 GiB VRAM reserved and 2.79 to 2.88 GiB RAM, one part each with BandIt Plus ([evaluation](separation-parts-eval.md#1-stability-runtime-peak-vram-peak-ram)); with `bandit-v2-multi` and 1 chunk, 53.6 to 67.0 s on six clips and 104.6 s on `priest-of-darkness-fight-1936`, at 1.30 GiB VRAM reserved (0.98 GiB allocated) and 2.13 to 3.17 GiB RAM ([run of 2026-12-15](separation-parts-eval.md#9-founder-gpu-run-of-2026-12-15-bandit-v2-and-overlord)). No whole episode was run in parts yet: the episode run of 2026-12-15 crashed in the ASR step. The old whole-file [trial run](../usage.md#voice-separation) (history, before the step separated in parts) took 394.62 s for 1422.14 s of audio at 0.97 GiB VRAM reserved.

A metric is `null` (`n/a`) when it is undefined, for example no cues. The `TOTAL` row has the means of the metrics over the clips, the sums of audio and wall seconds and the maxima of the peaks. The block has the standard frame, `mode: separation quality`, the `separation:` line (extra, part and overlap length) and the JSON line; the JSON has `mode` `separation`, `settings`, `system`, `clips`, `total`, `skipped` and `failed`. The exit code is 1 when a clip fails, no clip ran or the run crashed.

**Listening excerpts.** For each clip a 20 s excerpt of the mix and of the background is written next to the result file as `excerpts/<clip>.mix.wav` and `excerpts/<clip>.background.wav` (float WAV at the track's 44.1 kHz). The offset is the start of the first cue, moved back so that the excerpt fits in the clip; a clip shorter than 20 s is written whole. Mix and background always use the same offset (`excerpt_start_s` in the JSON). The JSON names the files relative to its own folder (`excerpts/<clip>.mix.wav`), and the block shows the `Results:` path like the other modes, so no absolute path ends up in a [kept block](#kept-report-blocks).

**Per cue kind (clips with a `vocalizations.tsv`).** A clip that has a [`vocalizations.tsv`](vocalizations.md) gets a third table in the block, after the `per stem` table, with one row per cue kind (`speech`, `vocalization`) and the columns `clip`, `cue kind`, `cues`, `RMS in cues dB`, `voice_dB` and `leakage`. Each row is the clip's normal metric called with only the cues of that kind (row n of the file labels cue n of `ja.srt`):

- `RMS in cues dB`: RMS of the background stem relative to the mix inside the cues of the kind (the value of `rms_ratio_db`).
- `voice_dB`: RMS of the voice stem relative to the mix inside those cues (`voice_rms_in_cues_db`).
- `leakage`: share of those cues in which Silero finds speech in the background stem (`voice_leakage`).
- `cues` is the number of merged cues of the kind; the JSON also has `cue_seconds` for their summed length.

In the JSON the rows are the key `by_cue_kind` of the clip (`clips.<clip>.by_cue_kind.<kind>`, with `cues`, `cue_seconds`, `rms_ratio_db`, `voice_rms_in_cues_db` and `voice_leakage`); a clip without a `vocalizations.tsv` has no such key and no rows, and the table is left out of a run in which no clip has them. A kind with no cue in the clip has `cues` 0 and `n/a` (`null`) for the three values. If the file is malformed, or does not match `ja.srt` (another number of rows or other times), the per-kind rows of that clip are dropped, the other values of the clip are unchanged, and the bench prints one line on stderr (`vocalizations.tsv of <clip> not used, no per-kind rows: <reason>`).

**Silero does not hear shouts.** The leakage judge is Silero, a speech detector, and it is known to miss shouts, grunts and screams in fight scenes (the same detector loses such lines in the pipeline, see [Missing lines in fast, fight-heavy scenes](../known-limitations.md#missing-lines-in-fast-fight-heavy-scenes)). So for the `vocalization` rows `leakage` says little: a vocalization left in the background stem can still give a low value. Read the two RMS rows there (`RMS in cues dB` of the background and `voice_dB` of the voice stem); the `leakage` of the `speech` row keeps its usual reading. The first values are from the Bandit v2 run of 2026-12-15 ([bench_separation-bandit-v2_20261215.md](bench_separation-bandit-v2_20261215.md)): `dbz-goku-vs-vegeta` `speech` (16 cues) RMS -4.6 dB, voice_dB -2.4, leakage 0.000 and `vocalization` (8 cues) RMS -0.1 dB, voice_dB -17.9, leakage 0.000; `priest-of-darkness-fight-1936` `speech` (6 cues) RMS -1.0 dB, voice_dB -8.2, leakage 0.074 and `vocalization` (6 cues) RMS 0.0 dB, voice_dB -38.3, leakage 0.069. In both clips the vocalization cues stay in the background as loud as the mix (RMS near 0 dB) and the voice stem holds much less there than in the speech cues; the leakage of the vocalization rows is not evidence either way. The same rows for BandIt Plus are **open**: they come only from a BandIt Plus clip run on a commit that prints them, and the founder run of 2026-12-15 did not run BandIt Plus on the clips.

**Conclusion of the founder run of 2026-12-15 for this mode** (blocks [`bandit-v2-multi` on seven clips](bench_separation-bandit-v2_20261215.md), [BandIt Plus](bench_separation-overlord_20261215.md) and [`bandit-v2-multi`](bench_separation-overlord-bandit-v2_20261215.md) on the Overlord clips; RX 9070, one run each, `--inference-batch-size 1`; read per clip group in [separation-parts-eval.md, section 9](separation-parts-eval.md#9-founder-gpu-run-of-2026-12-15-bandit-v2-and-overlord)).

- **What the numbers show.** The leakage of `bandit-v2-multi` is 0.231, 0.125, 0.264 and 0.602 on the four 1936 clips where BandIt Plus had 0.755, 0.758, 0.920 and 0.789 in the block of 2026-12-07 (below 0.5 on three, not on `sisters-gion-quiet-1936`, so that expectation of the open-measurements entry is met for three of four); 0.000 on `dbz-goku-vs-vegeta`; and 0.000, 0.000, 0.189 and 0.000 on the four Overlord clips against 0.262, 0.074, 0.546 and 0.473 for BandIt Plus. The peak VRAM is 1.30 GiB reserved and 0.98 GiB allocated (BandIt Plus 0.97 and 0.71 GiB), so the expectation of about 1 GiB holds for allocated memory. The loss out of the cues is larger with Bandit v2 on every clip that has both models.
- **What they do not show.** Silero is the judge: it does not hear shouts (the `vocalization` rows), it fires on noise on the 1930s clips (`leak_floor`), and it loses 9 of 24 annotated cues of `dbz-goku-vs-vegeta` in the mix already ([cue events](bench_cue-events-dbz_20261215.md)). Nobody listened: the [listening sheet](listening-sheet_20261215.md) is empty. One run per model and clip; the BandIt Plus values of the films are from another run and commit; the built clip compares a CPU with a GPU run; the pinned 8 chunks, the whole episode and the seams of parts of 300 s are not measured; the ASR modes of the same run crashed before any result.
- **Decision.** No default, model or setting is changed by these numbers; `bandit-plus` stays the default.

### Seam comparison

The worker separates a track in overlapping parts and crossfades them (default parts of 300 s, 5 s overlap), so a clip longer than a part has seams where the result could differ from a one-part run. `--separation --seam-part-seconds N [--seam-overlap-seconds S]` makes that visible on the short clips: each clip is separated a second time by the worker with parts of N s (the normal run stays as it is; the pipeline step never passes the sizes) and each clip gets a `seam` block in the JSON; the other fields stay those of the normal run. Without the flag the block and the JSON have no seam fields at all. The normal run uses the worker's default parts of 300 s, so it is one part for clips up to 300 s (`1p` in the table).

| JSON field (in `clips.<clip>.seam`) | Meaning |
| --- | --- |
| `one_part`, `parted` | `voice_leakage`, `rms_ratio_db`, `music_effects_loss_db`, `leakage_floor`, `voice_rms_in_cues_db` of the normal run and of the parted run (`parted` also has its `wall_seconds`) |
| `delta` | parted minus normal for the five metrics (`null` if either is undefined) |
| `seams_s` | Seam times in seconds, the middle of each crossfade, from `separation_seams.seam_positions` (the arithmetic of the worker's split); empty when the clip fits in one part |
| `max_background_difference`, `max_background_difference_overall` | Largest absolute sample difference of the two background stems within ±2.5 s of each seam, and the largest of them (`null` without a seam). Full scale is 1.0; 0 means identical there |
| `excerpt`, `excerpt_start_s` | 20 s of the parted background centred on the first seam (moved to fit in the clip), `excerpts/<clip>.background_seam1.wav`; not written without a seam |
| `max_seam_index`, `max_seam_s`, `max_excerpt_start_s`, `max_excerpt` | The seam with the largest background difference (1-based index, time; the first of equal ones; `null` if none is known), and where a 20 s excerpt of the parted background centred on it starts, `excerpts/<clip>.background_seam_max.wav`. `max_excerpt_start_s` is `null` and `max_excerpt` absent when that is the first seam (`background_seam1` covers it); no key without a seam |
| `part_seconds`, `overlap_seconds` | The sizes of the parted run (also `settings.seam_part_seconds`, `seam_overlap_seconds`, `seam_window_seconds`) |

The block gets a second table with both runs, the deltas (the `leak_floor` and `voice_dB` columns follow the first nine), the seam count and the largest seam difference, and one line per clip with the difference at each seam. Its first run (2026-12-07, parts of 45 s with 5 s overlap on six clips) is in [bench_separation_20261207.md](bench_separation_20261207.md) and evaluated in [separation-parts-eval.md](separation-parts-eval.md#3-seams-parted-run-against-the-one-part-run): 19 seams, largest sample difference 0.3497; parts of 300 s were not exercised, and the [listening verdict is pending](#listening-pointers-pending). The second run (2026-12-15, `bandit-v2-multi`, seven clips, same parts of 45 s with 5 s overlap, [bench_separation-bandit-v2_20261215.md](bench_separation-bandit-v2_20261215.md)) has a leakage delta of +0.000 on every clip and a largest sample difference of 0.0522 at 82.5 s of `dbz-goku-vs-vegeta` (the BandIt Plus run had 0.3497 at that position), 0.0127 on `sisters-gion-1936` and 0.0089 on `priest-of-darkness-fight-1936`, at most 0.0038 on the other four; parts of 300 s are still not exercised ([section 9](separation-parts-eval.md#9-founder-gpu-run-of-2026-12-15-bandit-v2-and-overlord)).

### Separation script

[`scripts/bench-separation.sh`](../../scripts/bench-separation.sh) does the whole run in one command, from the repository root, with relative paths only:

```bash
scripts/bench-separation.sh                          # AMD: separation-rocm, all public clips
scripts/bench-separation.sh --clips humanity-balloons-1937   # only these clips (fetched, too)
SEPARATION_EXTRA=cuda scripts/bench-separation.sh    # NVIDIA
scripts/bench-separation.sh --episode FILE           # also the whole episode, see below
scripts/bench-separation.sh --episode-only --episode FILE   # only the episode, no clip bench
scripts/bench-separation.sh --separation-model bandit-v2-multi   # the opt-in model on all clips (fetch its weights first)
```

**Mini set on the CPU.** `scripts/separation-mini.sh` runs this script on the built clip `built-inakura-terraces` and then the 30 s window of `sisters-gion-1936`, one model, one run after the other in the foreground (13 min 16 s for BandIt Plus, kept as [bench_separation-mini-cpu_20261214.md](bench_separation-mini-cpu_20261214.md)). What it is, why that window and how to read it: [separation-mini-set.md](separation-mini-set.md). Workers use it by default for a separation run on the CPU: [Rules for worker runs on the CPU](separation-mini-set.md#rules-for-worker-runs-on-the-cpu).

**Stem cache.** `stem_window` keeps the separated stems of a window and reuses them when the audio, model weights and configuration are unchanged (`--no-stem-cache` switches it off). The bench, `founder-measure.sh` and the timed runs of `separation-mini.sh` never use it. Key, location, options, size and the measured cold (727 s) and cached (9 s) run of the mini windows: [stem-cache.md](stem-cache.md).

**`--separation-model MODEL` (optional).** Passed on to the clip bench like any other argument (so `--separation-model bandit-v2-multi` runs `pewpew-syncro-bench --separation --separation-model bandit-v2-multi`); with `--episode FILE` the episode run gets the same model, so both use one model, and the `Episode run:` line names it. Without it nothing changes (BandIt Plus, no option added). The script does not fetch the weights of `bandit-v2-multi`; run `pewpew-syncro-fetch-models --separation-model bandit-v2-multi --only-separation` first (`scripts/founder-measure.sh` does it in its setup). **`--inference-batch-size N` (optional).** Passed on to the clip bench the same way and, with `--episode FILE`, to the episode run (as `pewpew-syncro-bench --episode FILE --separate-voice --inference-batch-size N`, which hands it to the separation worker; without `--separation` or `--episode --separate-voice` the bench refuses it): the model runs N chunks per forward pass, so a smaller N uses less memory and more time; unset, the model's config is used (8 for `bandit-v2-multi`, 1 for BandIt Plus), and the report names the value in its settings only when it is given, in the clip bench report and in the result JSON of the episode run alike. On the CPU, 1 chunk lowers the peak RAM of Bandit v2 from 9.8 to 11.1 GiB to 2.2 GiB with the same stems up to rounding ([memory peak](separation-parts-eval.md#memory-peak-of-bandit-v2-multi-ram-on-the-cpu); RAM, not VRAM). The part `separation-clips-bandit-v2` of `scripts/founder-measure.sh` passes it (value 1). Its part is `separation-clips-bandit-v2`, with the file `bench_separation-bandit-v2_<date>.md`; measured on the GPU with this option in the founder run of 2026-12-15, see [open-measurements.md](open-measurements.md#separation-clips-bandit-v2) and [separation-parts-eval.md, section 9](separation-parts-eval.md#9-founder-gpu-run-of-2026-12-15-bandit-v2-and-overlord).

**`--episode-only` (optional).** Together with `--episode FILE` (required, checked before any work, exit code 2 if missing) it runs the environment setup (steps 1 and 2 below) and only the episode step, with no clip fetch, no clip bench and no seam comparison; it takes no other argument than `--separation-model MODEL` and `--inference-batch-size N`, which go to the episode run (`scripts/bench-separation.sh --episode-only --episode FILE --separation-model bandit-v2-multi --inference-batch-size 1`). The progress line reads `3/3`, the block starts with `Clip bench skipped (--episode-only): this block holds the episode run only; ...` followed by the episode block, and the seam excerpts of the episode are cut as below. A failing episode run ends with exit 1 and does not claim that clip results are complete. [`scripts/founder-measure.sh`](#founder-measurement-script) uses it for its part `separation-episode`, so the episode can run without the clip bench.

**`--episode FILE` (optional).** Measures the voice separation of a whole episode as the pipeline builds it, in addition to the clip bench. `--episode FILE` and `--episode=FILE` are both accepted; every other argument still goes to the clip bench. The file must exist (checked before any work; a missing value or file is a usage error, exit code 2). Without the option the script does exactly what is described below, in four steps. With it there are five, and the fifth follows the clip bench:

- **What runs.** `pewpew-syncro-bench --episode FILE --separate-voice --preset best --separation-extra <extra> --output benchmarks/results/separation/<UTC time>/episode.json`, with the same `<extra>` as the separation environment of the clip bench (`SEPARATION_EXTRA`). It is the [episode run](#episode-runs) with the opt-in voice separation, with the preset `best` only, so the separation runs once, not once per preset. Why only `best`: the separation does not depend on the preset, `best` has the higher VRAM peak of the two and the `fast` episode run was already recorded. The result is `episode.json` in the run folder; the pipeline files and the stems are in `episode-best/` (see [Files](#files)). It takes a while.
- **What is appended to the block.** After the clip block the script adds an empty line, the line `Episode run: pewpew-syncro-bench --episode <file> --separate-voice --preset best --separation-extra <extra>` and the whole report block of the episode run (the step table, the table of the worker's runtime phases, peak VRAM and peak RAM, and the JSON lines), then, only if the run failed, the line `The episode run exited with <code>: ...`. The result is the one block to paste; it is also saved as `report-block.txt` (the episode block alone as `episode-report-block.txt`). The file in the `Episode run:` line is shown relative to the repository root, never as an absolute path, so the block can be [kept](#kept-report-blocks). The clip bench's own block is unchanged.
- **The two seam excerpts.** The script cuts two 20 s excerpts of the episode's background stem (cut inside the uv environment of the script: `pewpew_syncro.benchmarks.seam_excerpts` slices them out of the WAV in Python, keeping the stem's own sample format and calling no ffmpeg at all, so the script needs no system `ffmpeg` or `ffprobe` and nothing on the `PATH` beyond `uv` and the basic shell tools), `excerpts/<episode name>.background_seam1.wav` and `excerpts/<episode name>.background_seam2.wav` (float WAV, next to the clip excerpts), so the first seam and a second one can be listened to; the second is cut at the seam with the largest background [seam disagreement](#seam-disagreement) when the episode JSON has the figures, and at seam 2 otherwise (the file is then named after the real seam number, `..._seam<N>.wav`). The stem is the `*.background.wav` in `episode-best/`; no other folder is searched. A seam is the middle of a crossfade between two parts, which `separation_seams.seam_positions` computes from the length of the stem (read from its WAV header) and the worker's own part and overlap defaults (`PART_SECONDS`, `OVERLAP_SECONDS`, read from the worker module, not from `SEAM_PART_SECONDS`, which only sets the clip comparison). Each excerpt starts 10 s before its seam, so the seam is in the middle, moved back to start at 0 s at the earliest and to end at the end of the stem at the latest. The script lists both files with the seam time and the start of the excerpt after the block.
- **Fewer seams.** An episode that fits in one part has no seam and gets no excerpt; one with a single seam gets only `..._seam1.wav`. In both cases the script prints a `Note:` line and the run is not a failure.
- **A failed episode run.** The clip block is printed all the same, followed by what the episode run printed and the line `The episode run exited with <code>`, and the script ends with an `Error:` line on stderr and exit code 1 (the clip results are complete). Excerpts are still cut if a stem was written. The excerpts can also fail on their own after a successful episode run: no background stem written, or the stem cannot be read or cut. The script then prints a `Note:` for the cause, an `Error:` line and exits with 1. A failing clip bench alone keeps its own exit code.

It runs, in this order, and stops at the first failing step:

1. `UV_PROJECT_ENVIRONMENT=.venv-separation uv sync --extra separation-<extra>`: the [separation environment](../usage.md#voice-separation).
2. `uv sync --extra <app extra>`: the environment the bench itself runs in (`rocm` for `SEPARATION_EXTRA=rocm`, `cuda` for `cuda`, none for `cpu`; `APP_EXTRA=rocm-gfx110x` overrides it).
3. `pewpew-syncro-fetch-clips` for the public clips (with `--clips NAME ...` only those; `SKIP_FETCH=1` skips it). Clips that are not public, such as `dbz-goku-vs-vegeta`, are not part of it.
4. `pewpew-syncro-bench --separation --separation-extra <extra> --output benchmarks/results/separation/<UTC time>/result.json`. The run fetches and checks the BandIt Plus weights first ([model files](../usage.md#voice-separation)); other arguments of the script are passed on. The script adds `--seam-part-seconds 45 --seam-overlap-seconds 5` ([seam comparison](#seam-comparison)); `SEAM_PART_SECONDS=0` turns it off, `SEAM_PART_SECONDS=N` and `SEAM_OVERLAP_SECONDS=S` change the sizes.

It sets no allocator variable or other environment tuning. At the end it prints the whole [report block](#report-block) between two marker lines, saved as `report-block.txt` next to the result, and the folder of the excerpts, `benchmarks/results/separation/<UTC time>/excerpts/` (`<clip>.mix.wav` and `<clip>.background.wav`); with the seam comparison on, it also names the seam excerpt `<clip>.background_seam1.wav`. The exit code is that of the bench: 1 when a clip fails, no clip ran or the run crashed, the block is printed then too. `benchmarks/results/` is git-ignored; to keep a block as a [founder run](#kept-report-blocks), commit it as `docs/benchmarks/bench_separation_<date>.md`.

**Checked so far (2026-12-06, agent sandbox, CPU only):** `bash -n`, and the four steps with `SEPARATION_EXTRA=cpu scripts/bench-separation.sh --clips humanity-balloons-1937` (an i5-14600KF, `separation-cpu`; environments already installed, clip and weights already present, so the downloads were not exercised there). It exited with 0 and printed the block, the excerpt folder and the result path, and wrote both excerpt files. `humanity-balloons-1937` (150.0 s, 27 cues): `leakage` 0.755, `RMS in cues dB` -1.6, `loss out of cues dB` -28.9, 1064.9 s wall, peak RAM 2.22 GiB. This is one noisy 1930s clip on the CPU: it shows that the mode runs, not how well the model separates. The high leakage and the small RMS drop mean that Silero still finds speech in the background stem and the background is nearly as loud as the mix in the cues, but nobody has listened to the excerpts, and the clip's narrow-band noise may count as speech for Silero, so do not read it as a verdict on BandIt Plus. The block of this run is not kept. The first GPU run of the clip part is the [kept block](bench_separation_20261207.md) of 2026-12-07; the episode part has not been run.

### Human-reference clips in the separation bench

The four local-only [Overlord clips](clips.md#overlord-clips-local-only-human-references) (dialogue, fight, quiet scene, music under speech) have cues timed by people. The separation bench handles them like this:

- **Taken only when named.** `--separation` (and so `scripts/bench-separation.sh`) separates and scores such a clip only if `--clips` names it, for example `scripts/bench-separation.sh --clips overlord-dialogue overlord-fight overlord-quiet overlord-music`. A plain run, and a run that names only other clips, leaves them out and lists each under the skipped clips with the reason `human-reference clip: scored only by the normal bench run, not in this mode`, so the results of earlier runs and their totals do not change. A named clip that is not set up (range not entered, video or `ja.srt` missing or empty) is skipped with its own reason, as in the normal bench ([Human-reference clips](#human-reference-clips)). The script does not try to fetch them (they are set up by hand; the fetch step is skipped when only local-only clips are named).
- **Reported apart from the 1936 clips.** The block has its own section headed `human reference clips (cues timed by people, offset checked; not part of the TOTAL above)`, with the same columns as the main table, one row per clip and a `HUMAN TOTAL` row, and its own per-stem table; the JSON has the same content under `human_reference` (`note`, `clips`, `total`), next to `clips` and `total`. The `TOTAL` row and the seam comparison cover the other clips only: a human-reference clip gets no seam run, and nothing of it enters a comparison with an earlier run. A run that names only human-reference clips is not a failure; the exit code is 1 only when a clip fails, nothing ran or the run crashed.
- **Audio stays local.** The excerpts (`excerpts-human/`) and the raw stems (`stems-human/`) of these clips are written next to the result file, in folders of their own, which git ignores. The bench checks with `git check-ignore` that they are ignored and fails the clip with a message instead of writing audio where git would take it. The video and the subtitles are copyrighted and stay on the founder's machine ([clips.md](clips.md#overlord-clips-local-only-human-references)); the block holds figures only and no subtitle text. Do not commit these folders or paste audio into an issue.
- **What it is for.** The part `overlord-separation` of `scripts/founder-measure.sh` runs it for BandIt Plus and `bandit-v2-multi`, as evidence for the model choice on modern anime. **Measured in the founder run of 2026-12-15** (both runs `ok`, no seam comparison on these clips): [BandIt Plus](bench_separation-overlord_20261215.md) and [`bandit-v2-multi`](bench_separation-overlord-bandit-v2_20261215.md), `HUMAN TOTAL` leakage 0.339 against 0.047, RMS in cues -5.2 against -7.6 dB, loss out of cues -19.5 against -12.9 dB, peak VRAM 0.97 against 1.30 GiB. Per clip, the table of the two blocks side by side and the reading are in [separation-parts-eval.md, section 9.4](separation-parts-eval.md#94-overlord-clips-with-human-timed-cues-local-only-both-models); the status is in [open-measurements.md#overlord-separation](open-measurements.md#overlord-separation). Silero is the judge, nobody listened, four clips of one episode.

## Cue events

The cue-events mode is a separate command, `pewpew-syncro-cue-events` (also `python -m pewpew_syncro.benchmarks.cue_events`), not an option of `pewpew-syncro-bench`. It answers one question about the annotated clips (those with a `vocalizations.tsv`): for the cues that the first VAD pass loses, is the sound speech that Silero misses, or singing, music or noise? It runs on the CPU, with no ASR, translation, GPU or Ollama, and changes no setting of the pipeline.

- **Lost cue:** an annotated cue that overlaps none of the windows the pipeline decodes (Silero with the default `Config`, then [merged](../usage.md#merging-spans)).
- **Label:** FireRedVAD's audio-event model (AED) runs on the whole 16 kHz track of the mix, and with `--stems DIR` holding `<clip>.voice.wav` also on the voice stem. A label (`speech`, `singing`, `music`) applies to a cue when its spans cover at least 50% of it; `none` when no label does. The report also gives the largest Silero speech probability inside each cue.
- **Output:** a markdown table per clip and a summary table (lost speech and vocalization cues, labelled speech or other, on the mix and on the stem). Notes use `<media>/…` and `<stems>/…` instead of local paths. With `--stems DIR` the table of each clip also has the columns `Silero max p (stem)` and `window found (stem)` (`yes`, `no` or `n/a`), and the report ends with one line per kind, `lost on the mix / recovered on the stem (speech|vocalization): <lost> / <recovered>`: a cue is recovered when a decode window overlaps it on the voice stem (same VAD settings). A kind with lost cues but no stem result reads `<lost> / n/a`. Without `--stems` none of this is added. The annotation is the [unchecked machine draft](vocalizations.md#sources-of-the-current-annotation), so so are the kinds in the table.

**Optional extra.** FireRedVAD is not part of the plain default install (`uv sync` without an extra). The GPU extras `rocm`, `rocm-gfx110x` and `cuda` now include it (`fireredvad` 0.0.2, for the opt-in [`--vad-extra firered`](../usage.md#extra-speech-pass-experimental)), so on a GPU install `uv run --extra rocm pewpew-syncro-cue-events` needs nothing more. Without a GPU extra, install it with `uv sync --extra cue-events` (it keeps the same pin and still works next to a GPU extra, for example `uv sync --extra rocm --extra cue-events`); without the package the command prints this hint and exits with 2. The package ships no weights: the two AED files (about 2.4 MB) are downloaded from Hugging Face (`huggingface.co`, with redirects to a `hf.co` CDN host) on first use, pinned to a fixed revision and SHA-256 checked, and kept in `$XDG_CACHE_HOME/pewpew-syncro/fireredvad-aed`. To fetch them ahead of time: `uv run pewpew-syncro-fetch-models --cue-events --only-cue-events`.

```bash
uv run pewpew-syncro-fetch-clips --only priest-of-darkness-fight-1936
uv run --extra cue-events pewpew-syncro-cue-events --output benchmarks/results/cue-events.md
```

| Option | Meaning |
| --- | --- |
| `--media DIR` | Folder of the fetched clips (default `benchmarks/media`) |
| `--clips NAME ...` | Only these clips (default: every clip with a `vocalizations.tsv`) |
| `--stems DIR` | Folder with a voice stem `<clip>.voice.wav` per clip, for the stem columns and the recovered lines (default none: the stem column shows `n/a` and the other additions are left out; the stems of [`scripts/check-lines.sh`](vocalizations.md#files) lie in `benchmarks/results/check-lines/stems/`) |
| `--output FILE` | Also write the report to this file |

The local-only clip `dbz-goku-vs-vegeta` is analysed only when its video is in its folder ([clips.md](clips.md)); otherwise a note says so and the run goes on with the others. A run takes seconds on the CPU. The [result and its reading](vocalizations.md#lost-cues-by-audio-event) are on the vocalization page.

## Dub timing

The dub-timing mode is a separate command, `python -m pewpew_syncro.benchmarks.dub_timing` (`src/pewpew_syncro/benchmarks/dub_timing.py`), not an option of `pewpew-syncro-bench`. It estimates how long each German cue takes to speak and divides that by the cue's slot (`end - start`). It runs on the CPU, standard library only: no ASR, translation, GPU, Ollama or media, and it changes no setting of the pipeline. The estimate is a German vowel-group syllable count over `SYLLABLES_PER_SECOND_DE` = 5.97 (Pellegrino, Coupé and Marsico 2011); method, source and limits are in [dub-timing.md](dub-timing.md#method).

```bash
python -m pewpew_syncro.benchmarks.dub_timing --top 5 --output benchmarks/results/dub-timing.md --json benchmarks/results/dub-timing.json
```

| Option | Meaning |
| --- | --- |
| `DE.SRT ...` | German SRT files, for example the output of an episode (default: `benchmarks/clips/*/de.srt`; a `ja.srt` next to it only adds the Japanese text and slot to the tables) |
| `--clips NAME ...` | Only these clips of `benchmarks/clips` |
| `--top N` | Longest-ratio cues listed per file and in total (default 5) |
| `--output FILE` | Also write the markdown report to this file |
| `--json FILE` | Also write the report as JSON |

The report has, per file and in total, the cue count, the cues skipped as zero-length or empty, the median ratio, the shares of cues above 1.0, 1.2 and 1.5, and the longest ratios. It is an estimate from text, not a TTS measurement. The [baseline on the four clip references](dub-timing.md#result) is on its own page; for the anime episode it is the CPU hook [`dub-timing-episode`](open-measurements.md#dub-timing-episode) of `scripts/founder-measure.sh`, which runs it with `--top 10` on the `de.srt` that a successful episode part of the same run left (no extra GPU time; a missing `de.srt` skips the part with the reason) and keeps the report as `bench_dub-timing-episode_<date>.md`.

## Founder measurement script

[`scripts/founder-measure.sh`](../../scripts/founder-measure.sh) is the one command for the measurements that are still open on the founder's RX 9070. The list is [open-measurements.md](open-measurements.md); the script has the same part ids in its `PART_TABLE` (part id, group, status, what it needs, file mode, repeat flag, command), the one place where a part is mapped to a command. It contains no measurement code: it calls [`scripts/bench-separation.sh`](#separation-script) and the existing `pewpew-syncro-bench` modes, `pewpew-syncro-fetch-clips`, `pewpew-syncro-fetch-models` and `ollama pull`, and needs only `uv`, `bash` and the basic tools (no system `ffmpeg` or `ffprobe`, no `git`).

```bash
scripts/founder-measure.sh --episode FILE --dbz Vegeta-Vs-Goku.mp4   # the open current parts only; both arguments are optional
scripts/founder-measure.sh --list                                    # part ids, groups, status and what each needs
scripts/founder-measure.sh --only batch-spread,translation-swap      # just these parts (a backlog or done part too); --skip ID leaves some out
scripts/founder-measure.sh --include-backlog --episode FILE          # also the frozen tuning backlog, with its Ollama models
scripts/founder-measure.sh --include-hold --episode FILE             # also the parts on hold
```

- **What a default run selects.** Only the parts that are open and needed for current work: status `open` in the groups `separation`, `regression` and `asr` (today `separation-clips-bandit-v2`, `separation-episode`, `separation-episode-bandit-v2` and `asr-split-gaps-gpu`). It leaves out, and says so, the **frozen tuning backlog** (group `backlog`, only on the founder's request: `--include-backlog`, or `--only ID` for one part), the **parts on hold** (`--include-hold` or `--only`) and the **parts that are done** and not in the backlog, such as `separation-clips` and `regression-baseline` (`--only ID` repeats one). `--only` runs exactly the named parts, in any group or status; `--skip` removes parts from any selection. The group and status of a part are columns of `PART_TABLE`, kept equal to the Overview table of open-measurements.md by a test; there is no second list.
- **What it says it left out.** One `Left out by default: backlog N, done N, hold N` line right before the paste block, one grouped `not run` line per reason in the summary (the ids, and `pass --include-backlog`, `use --only ID to repeat` or `pass --include-hold`), and the same reason in the `detail` column of the parts in `bench_run-summary_<date>.md`.

- **Setup.** `uv sync --extra separation-<extra>` (environment `.venv-separation`), `uv sync --extra <app extra>`, `pewpew-syncro-fetch-clips`, `pewpew-syncro-fetch-models` and `ollama pull` of the preset models of the selected parts only (`qwen3.5:9b` for `best`, `translategemma:4b` for `fast`: a part that runs `pewpew-syncro-bench` without `--asr-only` or `--vad-only` needs the models of its `--preset`, default `best`, and the episode run of `separation-episode` is `--preset best`; a part whose input is missing needs none, and a default run without the episode file pulls nothing; the backlog's own extra models are pulled by its parts, so only with `--include-backlog` or `--only`); the extras come from `SEPARATION_EXTRA` and `APP_EXTRA` like in `scripts/bench-separation.sh` (`rocm` by default). With the part `separation-clips-bandit-v2` selected it also runs `pewpew-syncro-fetch-models --separation-model bandit-v2-multi --only-separation` (447 MB); the part `separation-episode-bandit-v2` needs the same weights, so with it selected and the episode file given the fetch runs too, and once only when several Bandit v2 parts are selected (the episode run of that part is `--preset best` like the one of `separation-episode`, so its Ollama model is pulled as well). `SKIP_SETUP=1` leaves the setup out. A failed setup step is listed in the summary and the parts still run.
- **Inputs.** `--episode FILE` is passed to `separation-episode` and `separation-episode-bandit-v2` (each as its own invocation `scripts/bench-separation.sh --episode-only --episode FILE`, the second with `--separation-model bandit-v2-multi --inference-batch-size 1`: no clip bench, own status and files; neither depends on the other, and each does its own whole episode run, ASR included; `separation-clips` is a separate invocation without `--episode`, so with both selected the clips run once and the episode once, and with only the episode selected no clip bench runs) and to the parts on hold `episode-merge-gap-3` and `vad-extra-episode`. The local-only clip `dbz-goku-vs-vegeta` has no fetch command: put `Vegeta-Vs-Goku.mp4` in `benchmarks/clips/dbz-goku-vs-vegeta/` or pass `--dbz FILE`; the script checks its sha256 against the clip's `metadata.json`. A part whose input is missing is reported as skipped with the reason (the other parts run). **A command runs once per invocation:** when a part's command (its words without the per-part `--output` file) was already run by an earlier part, the later part gets a copy of that block and result JSON under its own name and the same status, and its summary line says `reused from <part> (<mode>)`; the `repeat` column of `PART_TABLE` marks the deliberate repeats (the run2 of a pair) that always run ([open-measurements.md](open-measurements.md#overview)).
- **Independent parts.** A part runs after another whatever its result; the script has no `set -e` across parts. A failing run (non-zero exit status, or exit 0 without a report block) fails its part: the summary shows one error line of its output and how many of its runs were ok. That line is chosen in this order: (1) if the output holds a report block with `status: CRASHED`, the `CRASH in ...` text of the first such block plus the last exception line of its trace (a line that starts with a name ending in `Error` or `Exception`, dotted names too, such as `torch.cuda.OutOfMemoryError: ...`; in a chained trace this is the final exception, not its cause; a crashed block without such a line gives the `CRASH in ...` text alone); (2) else the last line of the part's stderr that starts with an exception name or `Error:`; (3) else the last stderr line that mentions an error, `exited`, `failed` or `not found`; (4) else the last non-empty line of stderr, then of stdout. Progress lines (those with `peak RSS after` and those that start with `== `) are never the error line; when nothing else is left the cell says `no error line found` and the exit code column still shows the exit code. `scripts/bench-separation.sh` puts the same cause in its `Error: the episode run exited with N` message when its episode run crashed. A failed preparation step (for example an `ollama pull`) fails the part and skips its remaining runs. The exit status is 1 if any part failed, 0 otherwise, 2 for a usage error.
- **Where the results go.** Each run's report block, from `===== PEWPEW BENCH REPORT =====` to `===== END REPORT =====`, is saved unchanged as `docs/benchmarks/bench_<mode>_<date>.md` ([kept report blocks](#kept-report-blocks); `<date>` is today as `YYYYMMDD`, `<mode>` is named per run, see the files column of the overview table in open-measurements.md; an existing file is never overwritten, the name gets `_2`, `_3`). The separation runs save the whole block of `scripts/bench-separation.sh` each: `bench_separation_<date>.md` for `separation-clips`, `bench_separation-bandit-v2_<date>.md` for `separation-clips-bandit-v2` (the same clips with `--separation-model bandit-v2-multi`; its weights are fetched in the setup, only when the part is selected, and it needs the dbz clip like the six-clip baseline) `bench_separation-episode_<date>.md` for `separation-episode` and `bench_separation-episode-bandit-v2_<date>.md` for `separation-episode-bandit-v2` (the same episode run with `--separation-model bandit-v2-multi --inference-batch-size 1`). The CPU-only part `cue-events-dbz` (`pewpew-syncro-cue-events --clips dbz-goku-vs-vegeta`, [cue events](#cue-events)) saves the markdown table the command prints, whole, as `bench_cue-events-dbz_<date>.md`; that table has no report markers. Episode runs (`separation-episode`, `separation-episode-bandit-v2`, `episode-merge-gap-3`) also save their result JSON as `bench_<mode>_<date>.json`. The logs, the `--output` result files and everything else stay in the git-ignored `benchmarks/results/founder-measure/<UTC time>/`.
- **Path redaction.** Before a file is written, the repository, cache, data and home prefixes (`$PWD`, `$XDG_CACHE_HOME` or `~/.cache`, `$UV_CACHE_DIR`, `$XDG_DATA_HOME` or `~/.local/share`, `$HOME` and any other `/home/NAME`, `/Users/NAME`) are replaced by `<repo>`, `<cache>`, `<data>` and `<home>`, so the account name is not committed. The summary says so and counts the lines changed per file; the report files themselves hold nothing but the block (the run summary is a table). The bench already prints no user path, so normally the count is 0.
- **At the end.** The script prints one combined block (every saved report block, each after a `----- <file> -----` line) to paste into the chat, then a summary with every part as `ok`, `failed` (with its error line), `skipped` (with the reason) or `not run` (not selected, or on hold), and the list of files written. **It commits and pushes nothing**: the files are left untracked in `docs/benchmarks/`; an agent commits them, sets the parts to `done` in open-measurements.md and updates the docs that each entry names. A block of a run that crashed is saved too, marked in the file list as a crash block, not a result.
- **Skipped and failed parts.** Right before the combined block the script prints one prominent line per skipped part, `separation-episode NOT RUN: needs the episode file: run the script again with --episode FILE` for example, and one per failed part, `<part> FAILED (exit N): <last error line>`. It also writes `docs/benchmarks/bench_run-summary_<date>.md` (same date, `_2` suffix and path redaction as the report files): a table with every part, its status (`ok`, `skipped`, `failed`, `not run`), the reason or detail, the exit code and the last error line of a failed part. Commit it with the other files.
- **Tests.** `tests/test_founder_measure_script.py` runs the script with fake `uv`, bench, fetch and `ollama` commands and a fake `bench-separation.sh` on a `PATH` without `ffmpeg`, `ffprobe` and `git`; no GPU and no network.

### Listening sheet

When at least one separation part ran (`separation-clips`, `separation-clips-bandit-v2`, `separation-episode` or `separation-episode-bandit-v2`), `scripts/founder-measure.sh` also writes `docs/benchmarks/listening-sheet_<date>.md` (same `<date>`, `_2`, `_3` suffix and path redaction as the report files). It is made by `python -m pewpew_syncro.benchmarks.listening_sheet` (`src/pewpew_syncro/benchmarks/listening_sheet.py`, standard library only; `--out-dir`, `--date` and the result files as arguments) from the `result.json` of the clip runs and the `episode.json` of the episode run that `scripts/bench-separation.sh` printed, only for the parts that ran. The excerpts are the ones of [Separation quality](#separation-quality): `<name>.mix.wav`, `<name>.background.wav`, `<name>.background_seam<N>.wav` and `<name>.background_seam_max.wav`. No GPU run, no metric and no extra founder run: the sheet is a by-product of the run that is collected anyway.

The summary of the script has a `== Listening sheet` section with one of four lines: `listening sheet: docs/benchmarks/listening-sheet_<date>.md (N rows)`; `no separation part ran, no listening sheet` (the helper is not started); `no separation excerpts in the given result files, no listening sheet`; `listening sheet FAILED (exit N): <last error line>` (the exit status of the script and the status of the parts stay as they were). After the first, a second line can follow about an [earlier run that was reused](#listening-sheet), or a note that there was none. The sheet is also listed under "Files written".

**Columns.** `| clip or episode | model | kind | excerpt | voice_leakage | leakage_floor | voice_dB | speech audible in background (yes/no) | artefacts 1–5 | seam audible (yes/no) |`

- `clip or episode`, `model`, `kind` (`mix`, `background`, `seam 1`, `seam 2` …, `seam max`) and `excerpt` (the WAV path, relative to the repository) say what to listen to.
- `voice_leakage`, `leakage_floor` and `voice_dB` are the values of the result files, for orientation only (see [Separation quality](#separation-quality)). Background rows carry the metrics of the clip's own run. The seam rows of a clip carry those of the run in parts, because their excerpts are cut from the parted background; the seam rows of an episode carry those of the whole background stem. A `mix` row has no metric (the mix is not a stem), and a value that is missing, NaN or not a number in the result file is also shown as `absent`; the header of the sheet explains it.
- The last three columns are empty: speech audible in the background (yes/no), artefacts from 1 (clean) to 5 (very disturbing), and, on `seam` rows only, whether a jump can be heard where two parts meet (yes/no).

**Pairing by model.** The model of a row is `settings.separation_model` of its result file (default `bandit-plus`). Rows are sorted by clip, then kind (mix, background, seam 1 to 10, seam max), then model, so the same excerpt of two models (for example `bandit-plus` and `bandit-v2-multi` from `separation-clips-bandit-v2`) stands in adjacent rows and is heard one after the other.

**Pairing the episode excerpts of two models.** The rows of an episode result are identified by the episode file name that its JSON gives (`episode`; the clip name when the key is absent) and the length of its audio track in whole seconds (`audio_seconds`; unknown when absent). Only results with the same identity are one episode; results of other episodes, or of the same name with another audio length, are never paired, and an unknown length pairs only with an unknown one. When two models have results of the same episode, the seam excerpts stand side by side per seam number (the parts are cut by the same defaults, so the same number is the same time), and a seam that only one model's run has is listed with a row of the other model whose excerpt cell says `missing` (nothing to listen to; the row is not counted in `N rows`). The worst seam differs between models, so its number can appear for one model only. With the result of one model only, nothing is added. Every run of `scripts/bench-separation.sh` has its own folder `benchmarks/results/separation/<UTC time>` (a second run in the same second gets `-2`, `-3`), so the excerpt files of two runs cannot overwrite each other.

**Reusing the earlier BandIt Plus run.** When a run holds clip results only of a non-default model (for example `--only separation-clips-bandit-v2`) and none of the default model `bandit-plus`, the sheet would have no `bandit-plus` rows to pair with. The script then passes `--reuse-from benchmarks/results/separation` and the helper adds the newest earlier default-model clip run from there; it is **reused, not run again**: no GPU run, no new script part, and the done `separation-clips` part is not re-enabled.

**Reusing the earlier BandIt Plus episode run.** The same holds for the episode: when a run holds an episode result of a non-default model only (for example `--only separation-episode-bandit-v2`), the helper also adds the newest earlier default-model `episode.json` from `benchmarks/results/separation` (by the leading timestamp of the run folder, never of this run or a later one), but only if it is of the same episode (same identity as above) and its seam excerpt files exist; a file that is broken, of another episode or without excerpts is passed over. It is named in the summary as `reused, not run again`; with none the summary has a note and nothing fails. The run of 2026-12-15 of `separation-episode` failed and its JSON has no clips, so it would not qualify; a successful episode run is needed first.

- **When.** Only if this run has a clip result (mode `separation`) with a non-default model and none with the default model (no `separation_model` setting, or `bandit-plus`). A run that has a default-model clip result, and an episode-only run, reuse nothing.
- **Selection.** Among the `benchmarks/results/separation/<folder>/result.json` files, the folder with the newest leading UTC timestamp (`YYYYMMDDTHHMMSSZ`) wins. A folder name without such a timestamp is ignored. Never picked: a run of another model, a folder of this run's own result files, and a folder whose timestamp is not before the earliest of this run's folders. The choice is by folder name, not by file date.
- **Rows.** The rows of the reused file go through the same row code as the others, so a metric that run did not record shows as `absent`, and they are sorted next to the new model's rows of the same clip and kind. The sheet has a short paragraph that names the reused file (path redacted) and says the rows were not measured in this run.
- **Summary.** The `== Listening sheet` section gets a second line: `reused, not run again: <path> (newest earlier bandit-plus clip run by folder timestamp)`.
- **No earlier run.** If no folder qualifies, the sheet is written with the new model's rows only and the line is a note, `note: no earlier default-model clip run under <dir>, so the sheet has no bandit-plus clip rows`. A note only: nothing fails and the exit status stays 0.

**Redaction.** Every cell and the path printed on stdout go through the same replacement as the report files (`<repo>`, `<cache>`, `<data>`, `<home>`, and any other `/home/NAME` or `/Users/NAME`), so no account name reaches the sheet; the excerpt paths in the sheet are therefore not local absolute paths.

**Filling in and where the verdict goes.** The founder opens the file in a text editor, fills in the three columns and saves it under the same name; nothing is typed in a terminal. The filled-in sheet is the verdict, committed as it is (or its table pasted into the chat, for an agent to commit). It then feeds [separation-parts-eval.md, section 5](separation-parts-eval.md#5-listening-verdict) and [voice-separation-trial.md](../research/voice-separation-trial.md#founder-listening-rating); until it is filled in, the verdict stays pending ([listening pointers](#listening-pointers-pending)). Tests: `tests/test_listening_sheet.py` and the listening-sheet tests in `tests/test_founder_measure_script.py`.

## Output

### Report block

Every run ends with exactly one block on stdout, between `===== PEWPEW BENCH REPORT =====` and `===== END REPORT =====` (progress and errors go to stderr). Copy it 1:1 to share a run; it holds everything needed to read the numbers. The tables and JSON described here are those of a clip run; [episode runs](#episode-runs) and the [VAD-only sweep](#vad-only-sweep) differ:

- Run info: status (`ok`, `completed with failed clips` or `CRASHED`), commit, date, presets and the VAD settings (`VAD: threshold 0.5, pad 30 ms (vad true), merge gap 1 s, min speech 250 ms`, without the merge gap part when the gap is `0`; with `--no-vad` `VAD: off (vad false), fixed windows of up to 30 s`), so runs with different VAD settings can be told apart.
- Only for a dirty commit (`<hash>-dirty`), directly after the `commit:` line: `modified:` with the changed tracked files, separated by `, ` (`modified: a.py, b.py`), also in the [`--vad-only`](#vad-only-sweep) block. At most 10 paths are listed, then `+N more` for the rest. A renamed file shows its new path, paths are written as `git status --porcelain` prints them (so some are quoted), and untracked files neither appear nor make the commit dirty. A clean tree has no such line.
- GPU and VRAM, torch with its HIP/CUDA build and, next to it, the system ROCm (the install read from `/opt/rocm/.info/version`, `unknown` without it; it is not the HIP version torch was built with), the relevant environment variables.
- CPU model, cores, RAM, OS and Ollama version. A value that could not be determined shows `unknown`.
- The tables below (a summary first: models, results, CER/chrF per clip and one line per preset with the minutes per 24-minute episode, see [Realtime factor](#realtime-factor)), the skipped and failed clips with their reasons, the paths of the result files and of the [subtitle folders](#subtitle-files) and one compact JSON line per preset (the same content as the result file, with the machine under `system`).

No user path is printed, in the block or in the result JSON: a path inside the repository is written relative to it, one under the home folder with `~`, and a clip that was not fetched is skipped with `not fetched (<media>/<clip>/clip.mkv missing)`, relative to the `--media` folder. Home and repository prefixes in failed-clip messages, tracebacks and environment values are replaced the same way.

The block is also printed after an unexpected error. It then holds the results so far, the preset, clip and step that failed, the traceback and, in the JSON, a `crash` entry; the exit code is 1. The bench never writes [presets.md](presets.md); an agent checks the numbers in the block and fills it. A real block (RX 9070, both presets) is kept unchanged in [bench_result.md](bench_result.md); its checked values and findings are in [presets.md](presets.md#results-gpu).

### Kept report blocks

Every founder GPU run that a page in `docs/` cites is committed 1:1 as `docs/benchmarks/bench_<mode>_<date>.md`, like [bench_best_20261205.md](bench_best_20261205.md) and [bench_fast_20261205.md](bench_fast_20261205.md):

1. Save the whole block, from `===== PEWPEW BENCH REPORT =====` to `===== END REPORT =====`, verbatim as the only content of the file. This includes the result JSON lines at its end; never cut them off, also not for an [episode run](#episode-runs).
2. Name the file. `<date>` is the day in the block's `date:` line as `YYYYMMDD`. `<mode>` is the preset for a clip run with one preset (`best`, `fast`). A block is never split: for a clip run with both presets `<mode>` is `fast_best`, for an episode run with both presets `episode`. Other runs are named after what ran, for example `vad_stem` for a [VAD-only sweep](#vad-only-sweep) on a voice stem. Blocks that would get the same name need a more specific `<mode>`.
3. Link the file from the summary page that cites the run.

Two CPU blocks that are not founder GPU runs are kept the same way: [bench_asr-cpu-best_20261206.md](bench_asr-cpu-best_20261206.md) and, with the unsorted and the sorted run of `best` in one file, [bench_asr-cpu-best-sorted_20261206.md](bench_asr-cpu-best-sorted_20261206.md) (see [Length-sorted decode](episode-asr-analysis.md#length-sorted-decode-cpu-effect)).

The founder's whole-episode run of the [voice separation](../research/voice-separation-trial.md#whole-episode-run) (2026-12-06) is kept as [bench_separation-episode_20261206.md](bench_separation-episode_20261206.md). It is not a bench report block: it was made with the trial script, before the bench had a [`--separation` mode](#separation-quality), so the file holds the whole output of that script, which ends with its JSON report. The home path prefix was replaced by `<repo>`; nothing else was changed except trailing spaces at line ends.

**All kept blocks.** Every file `bench_<mode>_<date>.md` in this folder, by run. They are kept unchanged; this list only links them.

- **Founder run of `scripts/founder-measure.sh`, 2026-12-07, commit `31c6130`** ([open-measurements.md](open-measurements.md); the separation block is evaluated in [separation-parts-eval.md](separation-parts-eval.md)):
  - Separation: [bench_separation_20261207.md](bench_separation_20261207.md) (clip run with the seam comparison; no episode run in it).
  - Regression and batch size: [bench_fast_best_20261207.md](bench_fast_best_20261207.md), [bench_fast_best-batch2_20261207.md](bench_fast_best-batch2_20261207.md), [bench_beams5-batch1_20261207.md](bench_beams5-batch1_20261207.md).
  - VAD: [bench_vad-on_20261207.md](bench_vad-on_20261207.md), [bench_vad-off_20261207.md](bench_vad-off_20261207.md); merge gap [0](bench_vad-merge-gap-0_20261207.md), [1](bench_vad-merge-gap-1_20261207.md), [30](bench_vad-merge-gap-30_20261207.md); padding [30 ms run 1](bench_vad-pad-30-run1_20261207.md), [30 ms run 2](bench_vad-pad-30-run2_20261207.md), [200 ms run 1](bench_vad-pad-200-run1_20261207.md), [200 ms run 2](bench_vad-pad-200-run2_20261207.md).
  - Splitting at gaps: [off, run 1](bench_split-off-run1_20261207.md), [off, run 2](bench_split-off-run2_20261207.md); the two runs with the setting crashed: [on, run 1](bench_split-on-run1_20261207.md), [on, run 2](bench_split-on-run2_20261207.md) (status `CRASHED`, results partial, not results).
  - Translation: [translategemma:12b](bench_translate-translategemma-12b_20261207.md), [qwen3:8b](bench_translate-qwen3-8b_20261207.md), [12b IQ4_XS](bench_translate-12b-i1-IQ4_XS_20261207.md), [12b Q3_K_M](bench_translate-12b-i1-Q3_K_M_20261207.md); context [3 `best`](bench_context-3-best_20261207.md), [0 `best`](bench_context-0-best_20261207.md), [3 `fast`](bench_context-3-fast_20261207.md), [0 `fast`](bench_context-0-fast_20261207.md); model swap [`best` with 4b](bench_swap-best-4b_20261207.md), [`fast` with 9b](bench_swap-fast-9b_20261207.md).
- **Founder run of `scripts/founder-measure.sh`, 2026-12-15, commit `591ef9f` (worktree changed only in `benchmarks/clips/overlord-ranges.json`), blocks as the founder committed them** ([open-measurements.md](open-measurements.md#parts) has the status of every part; the whole inventory is in the run summary [bench_run-summary_20261215.md](bench_run-summary_20261215.md)):
  - Separation, status `ok`: [`separation-clips-bandit-v2`](bench_separation-bandit-v2_20261215.md) (the seven clips with the seam comparison and the per-cue-kind rows); [`overlord-separation`](open-measurements.md#overlord-separation) with [BandIt Plus](bench_separation-overlord_20261215.md) and with [`bandit-v2-multi`](bench_separation-overlord-bandit-v2_20261215.md). Read, split by clip group, in [separation-parts-eval.md, section 9](separation-parts-eval.md#9-founder-gpu-run-of-2026-12-15-bandit-v2-and-overlord).
  - Whole episode, status `CRASHED` (no result): [bench_separation-episode_20261215.md](bench_separation-episode_20261215.md) and its JSON [bench_separation-episode_20261215.json](bench_separation-episode_20261215.json).
  - ASR only, all eight blocks status `CRASHED` (no clip result, the crash is in `transformers`, not in the measured setting): [split off, run 1](bench_split-off-run1_20261215.md), [off, run 2](bench_split-off-run2_20261215.md), [on, run 1](bench_split-on-run1_20261215.md), [on, run 2](bench_split-on-run2_20261215.md); rescue [off](bench_vad-rescue-off_20261215.md) and [on](bench_vad-rescue-on_20261215.md); extra pass [off](bench_vad-extra-off_20261215.md) and [on](bench_vad-extra-on_20261215.md). The rescue-off and extra-off files are copies of `split-off-run1` (one command runs once per invocation).
  - Overlord clips, bench step `CRASHED` (no CER or chrF), with the checked subtitle offset of each clip in front of the block: [bench_overlord-human_20261215.md](bench_overlord-human_20261215.md).
  - Cue events, status `ok`: [bench_cue-events-dbz_20261215.md](bench_cue-events-dbz_20261215.md). The `text` column of the table held lines of the copyrighted clip's subtitles; it is replaced by `(text omitted)`, nothing else in the file was changed.
  - The listening sheet the script prepared, still empty: [listening-sheet_20261215.md](listening-sheet_20261215.md). The founder's blocks name `~` for the home prefix of the Python library lines; nothing was changed there.
- **CPU runs of the opt-in FireRedVAD extra pass (`--vad-extra firered`), 2026-12-08, commit `ff2cc68`, `best`, `transformers` on the CPU, `--asr-only`, five clips (`dbz-goku-vs-vegeta` is local-only and was not in the worktree; the blocks say `skipped`):** off, [bench_vad-extra-off-cpu_20261208.md](bench_vad-extra-off-cpu_20261208.md) (all five clips in one run); on, in two runs because one process could not finish the five clips within the two-hour limit of a background command, [priest and both sisters clips](bench_vad-extra-on-cpu-a_20261208.md) and [balloons and mr-thank-you](bench_vad-extra-on-cpu-b_20261208.md). The two on runs ran at the same time (and run a partly beside a stale earlier process), so **their seconds are inflated and not comparable with the off run**; the CER, the lines and the counts are not affected.
- **CPU memory peak of Bandit v2 `multi`, 2026-12-14, one 30 s window of `sisters-gion-1936` (RAM on the CPU, not VRAM):** the whole standard output of `stem_window` for [BandIt Plus](bench_stem-window-plus_20261214.md), [Bandit v2 with the pinned 8 chunks](bench_stem-window-v2-batch8_20261214.md) (and the [run that converted the checkpoint](bench_stem-window-v2-batch8-convert_20261214.md)), [with `--inference-batch-size 4`](bench_stem-window-v2-batch4_20261214.md) and [with 1](bench_stem-window-v2-batch1_20261214.md), not bench report blocks; read in [separation-parts-eval.md, memory peak](separation-parts-eval.md#memory-peak-of-bandit-v2-multi-ram-on-the-cpu).
- **CPU stem cache on the mini windows with BandIt Plus, 2026-12-14, commit `ae801b7`, cold run (727 s) and cached run (9 s) of `stem_window` on the built clip and one 30 s window of `sisters-gion-1936`:** [bench_stem-cache-mini-cpu_20261214.md](bench_stem-cache-mini-cpu_20261214.md), the whole output of the four calls with their wall seconds (the repository prefix of the torch warning line is replaced by `<repo>`); read in [stem-cache.md](stem-cache.md#measured-cold-and-cached-run-on-the-mini-set-cpu-bandit-plus).
- **CPU mini set with BandIt Plus, 2026-12-14, commit `c9d80e2`, the built clip and one 30 s window of `sisters-gion-1936`:** [bench_separation-mini-cpu_20261214.md](bench_separation-mini-cpu_20261214.md), the whole output of `scripts/separation-mini.sh` (the bench report block of the built clip and the stem table of the window; two warning lines have the home prefix replaced by `<repo>`); read in [separation-mini-set.md](separation-mini-set.md#measured-on-the-cpu-bandit-plus).
- **CPU per-stem check of Bandit v2 `multi`, 2026-12-13, five public clips, one 30 s window each:** [bench_stem-window-v2_20261213.md](bench_stem-window-v2_20261213.md) (the whole standard output of `python -m pewpew_syncro.benchmarks.stem_window --separation-model bandit-v2-multi`, not a bench report block) and its result line [bench_stem-window-v2_20261213.json](bench_stem-window-v2_20261213.json); read in [separation-parts-eval.md, section 8](separation-parts-eval.md#8-bandit-v2-multi-per-stem-on-30-s-windows-cpu).
- **Alpha acceptance and Baseline Stage 1, 2026-12-05:** [bench_episode_20261205.md](bench_episode_20261205.md), [bench_best_20261205.md](bench_best_20261205.md), [bench_fast_20261205.md](bench_fast_20261205.md); the earlier first GPU run, [bench_result.md](bench_result.md).
- **VAD-only CPU runs on a voice stem, 2026-12-05:** [bench_vad-stem-priest_20261205.md](bench_vad-stem-priest_20261205.md), [bench_vad-stem-priest_normalised_20261205.md](bench_vad-stem-priest_normalised_20261205.md).
- **2026-12-06:** the VAD-only CPU sweep on the episode, [bench_vad-episode_20261206.md](bench_vad-episode_20261206.md); the old whole-file separation trial (history), [bench_separation-episode_20261206.md](bench_separation-episode_20261206.md); the two CPU blocks named above, [bench_asr-cpu-best_20261206.md](bench_asr-cpu-best_20261206.md) and [bench_asr-cpu-best-sorted_20261206.md](bench_asr-cpu-best-sorted_20261206.md).

If a block is not available, the summary page says that it is not kept in the repository. Neither the block nor a missing number is reconstructed.

### Listening pointers (pending)

The listening verdict on the part-wise voice separation is **pending**: nobody has listened yet, and the metrics are not a rating ([evaluation, section 5](separation-parts-eval.md#5-listening-verdict)). The files are written by the run to the git-ignored `benchmarks/results/` of the founder's machine and are **not in the repository**; their presence was not checked from here. Paths relative to the repository root:

- **Seam excerpts** (20 s of the background of the parted run, parts of 45 s, centred on the first seam at 42.5 s), one per clip, in `benchmarks/results/separation/20261207T143326Z/excerpts/`: `dbz-goku-vs-vegeta.background_seam1.wav`, `humanity-balloons-1937.background_seam1.wav`, `mr-thank-you-1936.background_seam1.wav`, `priest-of-darkness-fight-1936.background_seam1.wav`, `sisters-gion-1936.background_seam1.wav`, `sisters-gion-quiet-1936.background_seam1.wav`. Verdict: pending.
- **Not covered by any excerpt in the run of 2026-12-07:** the largest seam differences are at the second seam, 82.5 s, of `dbz-goku-vs-vegeta` (0.3497) and `mr-thank-you-1936` (0.0912); that run cut no excerpt there. Since then the bench writes `<clip>.background_seam_max.wav` (see below). The run of 2026-12-15 (Bandit v2) wrote it for `dbz-goku-vs-vegeta`, `priest-of-darkness-fight-1936` and `sisters-gion-1936`, each at the seam at 82.5 s (excerpt from 72.5 s; [block](bench_separation-bandit-v2_20261215.md)), in `benchmarks/results/separation/20261215T011549Z/excerpts/` of the founder's machine, not in the repository; the sheet [listening-sheet_20261215.md](listening-sheet_20261215.md) lists them and is **empty**. Verdict: pending, nobody has listened.
- **`<clip>.background_seam_max.wav`** (new): 20 s of the parted background centred on the seam with the largest `max_background_difference` (same cutting, format and naming as `background_seam1`, which is unchanged). It is written only when that seam is not the first; when the largest difference is at the first seam, `background_seam1` already covers it and no duplicate is written (the block line `seam_max excerpt <clip>` says so). Without `--seam-part-seconds` nothing changes. Verdict: pending.
- **Mix and background excerpts** per clip, same folder: `<clip>.mix.wav` and `<clip>.background.wav`. Verdict: pending.
- **Background track of the episode `.mkv`:** **no such file exists yet**, because the run had no episode part. After the next run with `--episode FILE`, the background stem is `benchmarks/results/separation/<UTC time>/episode-best/<episode name>.background.wav` with the seam excerpts `benchmarks/results/separation/<UTC time>/excerpts/<episode name>.background_seam1.wav` and `..._seam2.wav`. The background audio track inside a muxed `.mkv` (`Background (no voice)`, second audio track) is made by a normal run `pewpew-syncro video.mkv --separate-voice` into `output/video.de.mkv` ([usage.md](../usage.md#background-track)). Verdict: pending.

### Subtitle files

Next to each result file the bench writes the timed hypothesis of every clip, so the lines can be read and compared with the references. For the result file `out.json` and the preset `best` the folder is `out-best/` (`<result stem>-<preset>/`), named in the block as `Subtitles: <folder>/`. It holds `<clip>.ja.srt` (the ASR segments as the pipeline got them, vocalizations included) and `<clip>.de.srt` (the translated segments with their times, plus the vocalizations as they are). They are rendered with the pipeline's SRT writer but keep the segment times of the transcribe step (see [Timing deviation](#timing-deviation-seconds-lower-is-better)): no minimum duration, no merging of cues and no dropped vocalizations. With `--translate-only` only the `de` file is written, with `--asr-only` only the `ja` file; `--separation` writes none (it has [listening excerpts](#separation-quality) instead). A clip that fails leaves the files of the steps that finished. Writing the files does not affect the metrics or the JSON; the [CER](#cer) leaves out the vocalizations that the `ja` file shows.

### CER

The CER compares only the ASR segments of kind speech with the reference; [vocalizations](../usage.md#vocalizations) are left out, as in the pipeline's final `.ja.srt`. The `ja.srt` reference is used whole, so a reference cue that is itself a vocalization counts as missing when the ASR segment for it is classed as one. Timing, unmatched cues and the [vocalization scores](vocalizations.md) use all segments. CER values measured while vocalizations still counted, including older ones in these benchmark documents, are not comparable where a run has vocalization segments. A [CPU int8 measurement](vad-sweep.md#speech-only-cer) shows the difference.

Clips with `"cer_comparable": false` in their `metadata.json` ([which and why](clips.md#not-comparable-on-cer)) keep their own CER, marked with `*` in the tables (`0.809*`) and explained by a footnote, but are left out of the `TOTAL` CER. Without another clip in the run the `TOTAL` CER is `n/a` (`null` in the JSON). A `TOTAL` CER that includes these clips, as older ones in these benchmark documents do, is not comparable with one that leaves them out.

### Tables

The block shows the preset, then eight aligned tables, each with a `TOTAL` row (a ninth one follows when a clip has a `vocalizations.tsv`):

1. Per clip: CER, chrF, start and end deviation (mean/max seconds), unmatched reference cues, runtime in seconds and the translation counts `batch`, `half`, `fb` and `req` (see [Translation counts](#translation-counts)).
2. Per clip, under the heading `unmatched cues by cause`: the unmatched reference cues of table 1 split by where the text got lost, in the columns `no VAD span`, `span, empty text` and `text, unmatched` (see [Unmatched cues by cause](#unmatched-cues-by-cause)).
3. Per clip, under the heading `ASR filter`: the segments the [hallucination filter](../usage.md#hallucination-filter) dropped and shortened (`dropped`, `shortened`; JSON key `asr_filter`).
4. Per clip, under the heading `ASR guards of the batched ctranslate2 path`: the spans that lost all their segments as silence (`silence_dropped`) and those decoded again by the span loop (`redecoded`, `0` without `--asr-redecode`; JSON key `asr_guards`). Both are `0` with `transformers` and batch size 1 (see [Batch size on ctranslate2](../usage.md#batch-size-on-ctranslate2)).
5. Per clip, under the heading `ASR counts`: `vad_windows`, `vad_window_seconds`, `windows_decoded`, `generate_attempts` and `fallback_windows` (JSON key `asr_counts`, see [ASR counts](#asr-counts)).
6. Per clip and step: runtime in seconds, `peak RSS MiB` and peak VRAM in GiB. `peak RSS MiB` (`transcribe` only) is the bench process's host RAM high-water mark after the step (`ru_maxrss`, without Ollama; it never falls, so it includes earlier clips and presets), also logged to stderr and flushed before and after each clip's `transcribe`, so a killed run keeps its last logged value. A step above the limit is marked `!! >8GB` (the number follows `--vram-limit-gb`), a translate step that Ollama partly ran on the CPU is marked `!! offload <n>GiB on CPU` (see [Ollama CPU offload](#ollama-cpu-offload)).
7. Per clip, under the heading `Ollama timings of translation, summed over its chat requests`: `translate_s`, `load_s`, `prompt_tok`, `prompt_s`, `output_tok`, `output_s` and `output_tok/s` (see [Translation timings](#translation-timings)).
8. Per clip: `audio_s` (length of the extracted audio in seconds), `asr_load_s` and `asr_decode_s` (Whisper model load and decode seconds, see [Runtime](#runtime)) and the realtime factors `rt_transcribe`, `rt_translate` and `rt_total` (see [Realtime factor](#realtime-factor)). A value that could not be determined shows `unknown`.
9. Only for clips with an annotation: per clip and source (`reference` or `asr`), the number of vocalizations, the recall, the number of speech lines and the false-drop rate (`vocalization_recall`, `speech_false_drop_rate`; see [vocalizations.md](vocalizations.md)).

In the `TOTAL` row CER and chrF are computed over the concatenated texts of the clips (CER without those [not comparable](#cer) on it; every other column covers all clips), the timing means are weighted by the matched cues and the maxima are the largest values, the three cause counts and the filter and guard counts are summed, the [ASR counts](#asr-counts) are summed (`n/a` unless every clip has the value), runtime is summed per step, the audio length, the ASR load and decode seconds and the Ollama timings are summed (`unknown` unless every clip has the value), and VRAM and peak RSS are the maximum over the clips.

### Human-reference clips

The four local-only [Overlord clips](clips.md#overlord-clips-local-only-human-references) are scored against human-written Japanese and German subtitles. Only the normal bench run scores them (CER and chrF like any clip); it reports them **apart**:

- The block ends with a separate section headed `human reference clips (CER against the human Japanese subtitles, chrF against the human German subtitles)`: one row per clip with its scene type, CER, chrF and seconds, and a `HUMAN TOTAL` row. The JSON has the same content under the key `human_reference` (`reference`, `note`, `clips`, `total`).
- **These numbers do not enter the overall figures.** The `TOTAL` rows, the realtime line per preset and every comparison with the baseline are computed from the machine-reference clips only. The human clips are not part of [Baseline Stage 1](presets.md#observation-clips).
- **The chrF against the human German translation is not comparable with the earlier baseline** (a human translation is freer and cut into other cues than the machine reference). The section carries a note saying so; compare the human clips only with each other.
- The references of these clips are cleaned of sound hints and speaker names before scoring ([clips.md](clips.md#cleaning-the-references)).
- **Skipped with a reason.** A clip whose range is not set up in `benchmarks/clips/overlord-ranges.json`, whose video is not in its folder, or whose `ja.srt` or `de.srt` is missing or empty is listed under the skipped clips with that reason (`range of <clip> not set up in benchmarks/clips/overlord-ranges.json: ...`, `video missing: ...`, `ja.srt and de.srt missing or empty ...`) and the run goes on. Without the files, as on every agent machine, no human section appears. The other modes (`--asr-only`, `--translate-only` and so on) leave these clips out with a reason. `--separation` takes them only when `--clips` names them ([below](#human-reference-clips-in-the-separation-bench)).

**The human-reference baseline (CER and chrF) is still pending**, see [open-measurements.md#overlord-human-reference](open-measurements.md#overlord-human-reference): it comes from one part of [`scripts/founder-measure.sh`](#founder-measurement-script), which keeps the block as `bench_overlord-human_<date>.md` and the baseline as `bench_human-reference-baseline_<date>.md`. The run of 2026-12-15 cut the clips and checked the subtitle offsets (answered, in [clips.md](clips.md#overlord-clips-local-only-human-references)), but its bench step crashed with a `ModuleNotFoundError` from `transformers` ([block](bench_overlord-human_20261215.md), `status: CRASHED`, step `transcribe`, no clip result), so no CER or chrF exists and none is quoted here.

### JSON

| Key | Content |
| --- | --- |
| `timestamp` | UTC start time (ISO 8601) |
| `settings` | The full config: `source_lang`, `target_lang`, `asr_model`, `asr_num_beams`, `asr_batch_size`, `translation_model`, `translation_context`, `asr_backend`, `asr_redecode`, `asr_split_at_gaps`, `vad` (`false` with `--no-vad`), `vad_threshold`, `vad_pad_ms`, `vad_min_speech_ms`, `vad_merge_gap_s`, `ollama_host`, `device`, `preset`, plus `asr_device` (where speech recognition runs: `device`, or `cpu` when torch sees no GPU; `null` with `--translate-only`), `glossary` (`true` when `--glossary` was given), `translate_only`, `asr_only`, `vram_limit_gb` and `vram_unit` |
| `system` | The machine as strings: `commit`, `date`, `gpu`, `vram_total`, `torch`, `torch_hip`, `torch_cuda`, `rocm`, `env`, `cpu_model`, `cpu_cores`, `ram_total`, `os`, `ollama` (empty value: `unknown` in the block), and `modified` (the text of the `modified:` line) only for a dirty commit. `rocm` is the system ROCm from `/opt/rocm/.info/version`, `unknown` when that file is missing; it is independent of `torch_hip` |
| `crash` | Only after an unexpected error: `preset`, `clip`, `step`, `trace` |
| `backend` | `torch` (version), `torch_hip` (ROCm build, else `null`), `torch_cuda` (CUDA build, else `null`), `gpu` (device name, `null` without a GPU), `ollama_model`, `ollama_host` |
| `clips` | One entry per clip that ran, see below |
| `total` | The same entry over all clips (`null` when no clip ran) |
| `skipped` | Clip name to the reason it was not run |
| `failed` | Clip name to the error message |
| `over_limit` | `true` when any step of any clip is above the limit |
| `offload` | `true` when Ollama ran the translation model partly on the CPU in any clip |

A `clips` entry also holds `cer_comparable` (`false` for a clip that is [left out of the total CER](#cer)); `total.cer` is `null` when no comparable clip ran. A `clips` entry and `total` hold `cer`, `chrf`, `timing` (`mean_start`, `max_start`, `mean_end`, `max_end`, `matched`, `unmatched`), `unmatched_cues` (`no_vad_span`, `empty_span`, `text_unmatched`; together they add up to `timing.unmatched`), `translate` (`batches`, `half_retries`, `line_fallbacks`, `requests`), `translate_timing` (see [Translation timings](#translation-timings)), `asr_filter` (`dropped`, `shortened`), `asr_guards` (`silence_dropped`, `redecoded`, see [Tables](#tables)), `asr_counts` (see [ASR counts](#asr-counts)), `asr_batch_size_used` (see [ASR batch size fallback](#asr-batch-size-fallback)), `asr_load_seconds` and `asr_decode_seconds` (rounded to 3 decimals, `null` when unknown, see [Runtime](#runtime)), `vocalization` (`null` without an annotation, else `reference` and `asr` with the counts, `vocalization_recall` and `speech_false_drop_rate`, see [vocalizations.md](vocalizations.md)), `seconds` (sum of the steps), `audio_seconds`, `realtime` (`transcribe`, `translate` and `total`), `over_limit` and `steps`. `audio_seconds` and the factors are `null` when the audio length is unknown, `realtime.transcribe` also when `asr_decode_seconds` is unknown. `steps` maps `extract_audio`, `transcribe` and `translate` to `seconds`, `vram_bytes`, `vram_gib`, `vram_source`, `vram_allocated_bytes`, `vram_reserved_bytes`, `vram_device_used_bytes`, `over_limit`, `ollama_size_bytes`, `ollama_size_vram_bytes`, `cpu_bytes`, `cpu_gib`, `offload` and `peak_rss_mib` (see [Tables](#tables), `null` except for `transcribe`). `vram_bytes` is the peak that the limit is checked against (see [Peak VRAM and the limit](#peak-vram-and-the-limit)). All VRAM values are `null` when nothing could be measured. `clips` entries and `total` also hold `offload` (any step); the step keys from `ollama_size_bytes` to `offload` are explained in [Ollama CPU offload](#ollama-cpu-offload).

## Glossary comparison

`--glossary` adds each clip's `glossary.txt` to the translation prompt ([features/glossary.md](../features/glossary.md)). To see its effect, run twice with the same settings and compare `total.chrf` and the `chrf` of each clip:

```bash
uv run --extra rocm pewpew-syncro-bench --no-glossary
uv run --extra rocm pewpew-syncro-bench --glossary
```

The German side of the clip glossaries is copied from `de.srt`, the chrF reference. The glossary therefore hands the metric some of its answer: the gain shows that the terms are applied, not how much better the German is in general.

### Measured: 2026-12-02

| | |
| --- | --- |
| Models | Translation `translategemma:12b` (Ollama 0.40.19, `num_ctx` 4096, temperature 0) |
| Backend | CPU only (20 cores, no GPU, no torch) |
| Input | Translation only: the `ja.srt` cues of each clip were used as the ASR result, so ASR errors do not enter. No media was fetched or transcribed, and the run did not use the `pewpew-syncro-bench` command. It ran the `translate` step of the pipeline on the `ja.srt` cues, once without and once with the clip's `glossary.txt`, and scored it with the same `chrf` function against `de.srt`. |
| Other settings | Identical in both runs (defaults, one run each) |

| Clip | Cues | Glossary entries | chrF without | chrF with | Difference |
| --- | --- | --- | --- | --- | --- |
| humanity-balloons-1937 | 27 | 4 | 48.46 | 48.76 | +0.30 |
| mr-thank-you-1936 | 24 | 1 | 47.10 | 45.00 | -2.10 |
| sisters-gion-1936 | 57 | 4 | 49.66 | 51.39 | +1.73 |
| sisters-gion-quiet-1936 | 18 | 2 | 41.13 | 39.60 | -1.53 |
| TOTAL | 126 | | 54.25 | 54.51 | +0.26 |

How to read it:

- **No clear gain.** Two clips gain, two lose, and the total moves by 0.26. With one run per setting and a model that rephrases freely, differences of a point or two are within what a changed prompt does by itself: with the glossary 7 to 33 lines per clip came out differently, although only a few terms apply.
- **`TOTAL` is above every clip.** It is computed over the concatenated texts of all clips, and n-grams of one clip can match the reference of another (the two `sisters-gion` clips are from the same film). It is only comparable with another `TOTAL`.
- The glossary German is copied from `de.srt`, so the metric already favours it; a larger gain would not have shown that the German is better in general.

## Reading the numbers

### CER (Japanese transcript, lower is better)

Character error rate of the ASR text against `ja.srt`: character edit distance divided by the length of the reference. 0 means identical, 0.1 means about one error per ten reference characters. It can exceed 1 when the transcript is much longer than the reference (for example hallucinated text). Both texts are normalised first with Unicode NFKC and casefolding, then whitespace, control characters and punctuation (including `、。！？「」…`) are dropped, so spacing and punctuation never count as errors. It compares text only, not timing.

### chrF (German translation, 0 to 100, higher is better)

Character n-gram F-score of the translation against `de.srt`: n-grams of order 1 to 6, beta 2 (recall counts more than precision), whitespace removed, as in Popović 2015 and the sacrebleu defaults. It is computed over the whole text of a clip, not per cue, so it does not depend on how the cues are split. The translation is made from the ASR transcript, not from `ja.srt`, so ASR errors lower chrF as well. Punctuation and case are kept. Several valid translations of one sentence differ, so even a perfect system scores below 100.

### Timing deviation (seconds, lower is better)

Each `ja.srt` cue is matched to the transcript segment that overlaps it most. The deviation is the absolute difference of start times and of end times. The tables show mean/max over the matched cues. A cue without any overlapping segment is `unmatched` and is not part of the means. A high `unmatched` count points to speech the ASR missed (or reference cues the ASR left out on purpose, such as noise). Segments that are split or merged differently from the reference cues raise the deviation without being wrong.

The segment times are those of the transcribe step. With [merged spans](../usage.md#merging-spans), starts and ends that fell in a silent gap between the original speech spans are already snapped back onto those spans; with `--vad-merge-gap-s 0` or `--no-vad` no time is snapped.

### Unmatched cues by cause

Each unmatched cue (no transcript segment overlaps it, see above) is assigned to one cause by the VAD spans the transcribe step handed to Whisper (`AsrStats` of the pipeline context: the Silero spans, [merged](../usage.md#merging-spans) unless the gap is `0`, or the fixed windows with `--no-vad`, after the opening and ending ranges were cut out, and those of them that produced no text after the Whisper guards):

| JSON key in `unmatched_cues` | Column | Meaning |
| --- | --- | --- |
| `no_vad_span` | `no VAD span` | No VAD span overlaps the cue: the VAD found no speech there. Try a lower `--vad-threshold` or a larger `--vad-pad-ms`. |
| `empty_span` | `span, empty text` | VAD spans overlap the cue, but every one of them produced no text: Whisper or its guards (`no_speech_threshold`, `logprob_threshold`, `compression_ratio_threshold`, the last one 1.35 on `transformers` and 2.4 on `ctranslate2`) dropped it. |
| `text_unmatched` | `text, unmatched` | An overlapping span produced text, but no segment overlaps the cue: the text lies outside the cue's time range, for example split or shifted. |

The counts are per clip and in `TOTAL`. With `--translate-only` no VAD runs and the reference is compared with itself, so all three are 0. A VAD sweep (`--vad-threshold`, `--vad-pad-ms`) shows in these counts whether the lost lines moved from the first column to text.

### ASR batch size fallback

When decoding runs out of GPU memory, the transcribe step retries with half the batch size ([usage.md](../usage.md#vram-on-16-gb-cards)). `asr_batch_size_used` of a clip is the size that worked, in `total` the smallest of the clips (`null` without a transcription). If it is below `settings.asr_batch_size`, the `Batch` column of the model table shows `8 (fallback 4)` and a line under the preset name lists the clips. The `transcribe` runtime and peak VRAM of such a clip include the failed attempts, and its text comes from the lower batch size, so do not compare it with a run without a fallback.

### Translation counts

| JSON key in `translate` | Column | Meaning |
| --- | --- | --- |
| `batches` | `batch` | Batches the step sent (retried halves are not counted) |
| `half_retries` | `half` | Batches whose answer could not be parsed and that were retried once as two halves |
| `line_fallbacks` | `fb` | Times a batch or a half was translated line by line, because it failed again after the half-size retry or had only one line |
| `requests` | `req` | Chat requests to Ollama, all of the above included |

`total.translate` is the sum over the clips. A high `fb` relative to `batch` means the model often does not keep the numbered-line format. The result is still translated, but with one request per line and without the context of the batch, so it is slower (`req` far above `batch`) and the German is usually worse. Try a smaller batch, another model or a clean glossary. A high `half` with a low `fb` means the halves usually repair it, at the cost of extra requests.

### Translation timings

Ollama's own figures, summed over all chat requests of the `translate` step, half-size retries and line-by-line fallbacks included:

| JSON key in `translate_timing` | Column | Ollama reply field | Meaning |
| --- | --- | --- | --- |
| `load_seconds` | `load_s` | `load_duration` | Loading the translation model |
| `prompt_tokens` | `prompt_tok` | `prompt_eval_count` | Prompt tokens evaluated |
| `prompt_seconds` | `prompt_s` | `prompt_eval_duration` | Reading the prompts |
| `output_tokens` | `output_tok` | `eval_count` | Tokens generated |
| `output_seconds` | `output_s` | `eval_duration` | Generating them |
| `output_tokens_per_second` | `output_tok/s` | | `output_tokens` / `output_seconds` |

A value is `null` (`unknown` in the block) when no reply of the clip had the field, and in `total` when any clip lacks it. `output_tokens_per_second` is also `null` when `output_seconds` is 0.

They show where the translate runtime (`translate_s`) goes: a large `load_s` means model loading (the model is unloaded after each clip), a large `prompt_s` long prompts, for example from `--translation-context`, and a large `output_s` generation, where `output_tok/s` compares the speed of models or machines. The three need not add up to `translate_s`.

### Runtime

Seconds measured with `time.perf_counter` around each step, including model loading. The models are loaded again for every clip. `seconds` of a clip and of `total` is the sum of the three steps, not the wall time of the run.

The `transcribe` step also times two of its parts, for both ASR backends:

| JSON key | Column | Meaning |
| --- | --- | --- |
| `asr_load_seconds` | `asr_load_s` | Loading the Whisper model. The first load of a run also includes importing the ASR library |
| `asr_decode_seconds` | `asr_decode_s` | Decoding the spans (VAD spans or fixed windows), including [batch size fallback](#asr-batch-size-fallback) retries |

They do not add up to the `transcribe` step seconds, which also cover reading the audio, the VAD and the cleanup. In `total` each is the sum over the clips, and `null` unless every clip has it. Both are unknown with `--translate-only`.

### ASR counts

What the `transcribe` step fed to Whisper and what Whisper made it decode, per clip or episode and in `total`. The JSON keys under `asr_counts` are also the column names:

| Key | Meaning |
| --- | --- |
| `vad_windows` | Windows fed to ASR: the VAD spans after merging, or the fixed windows with `--no-vad`; [skipped ranges](../usage.md#skipping-opening-and-ending) are cut out |
| `vad_window_seconds` | Summed length of these windows in seconds |
| `windows_decoded` | Windows of up to 30 s that Whisper's `generate` decoded. One window fed to ASR can need more than one: when Whisper stops at a timestamp before its end, the rest is decoded again |
| `generate_attempts` | Decoding calls inside `generate`: one per batch of windows and temperature |
| `fallback_windows` | Windows among `windows_decoded` that were decoded again at a temperature above 0 (counted once, however many temperatures they took) |

The last three are counted only with the `transformers` backend, at the check it runs on every window after each attempt. With `ctranslate2` they are `n/a` (`null` in the JSON): not counted, which does not mean that nothing fell back. After an [ASR batch size fallback](#asr-batch-size-fallback) they cover only the pass that succeeded, while `asr_decode_seconds` includes the failed ones. All five are `n/a` with `--translate-only`.

### Realtime factor

The bench reads the length of the extracted audio of each clip (`audio_seconds`, with `soundfile`, rounded to 3 decimals) and measures each factor as audio seconds divided by processing seconds. 10 means the processing needs a tenth of the audio length.

| JSON key in `realtime` | Column | Divided by |
| --- | --- | --- |
| `transcribe` | `rt_transcribe` | `asr_decode_seconds` |
| `translate` | `rt_translate` | Seconds of the `translate` step |
| `total` | `rt_total` | `seconds` of the clip (all three steps, model loading included) |

The ASR factor leaves out the model load because the bench loads the model for every clip: on short clips the load is a large and varying share of the step time, while an episode loads it only once. A `transcribe` factor from a result file without `asr_decode_seconds` was computed on the step seconds, so do not compare the two.

In the `TOTAL` row the audio seconds of all clips are divided by the summed processing seconds. A factor is `null` (`unknown` in the block) when the audio length is unknown, for example with `--translate-only` (no audio is extracted) or when the file cannot be read, or when the divisor is unknown or 0. `TOTAL` has no audio length unless every clip has one.

Each preset also gets one derived line in the summary: `minutes per 24-min episode` is 24 minutes divided by the measured `total` realtime factor, in minutes. It is derived from the clips of this run, not measured on an episode (an [episode run](#episode-runs) derives it from its episode). **On dense episodes the clip-derived value is an underestimate**, although the clip times include loading the models for every clip (see [Runtime](#runtime)): on the one measured episode it was 5.8 instead of 2.7 minutes with `best` and 3.0 instead of 1.8 with `fast` ([analysis](episode-asr-analysis.md), which does not prove density to be the reason).

### Peak VRAM and the limit

| Step | Source (`vram_source`) |
| --- | --- |
| `transcribe` | The larger of `vram_reserved_bytes` and `vram_device_used_bytes`, see below. `n/a` without a GPU. |
| `translate` | Ollama runs the model, torch does not see it. The command polls Ollama's `/api/ps` every 0.5 s during the step and reports the largest `size_vram` of the translation model (and records `size` and the CPU share, see [Ollama CPU offload](#ollama-cpu-offload)). The model is unloaded when the step ends, so a very short step can be missed (`n/a`). |
| `extract_audio` | No GPU use; `n/a`, `vram_source` is `null`. |

The torch step (`transcribe`) records three values, all in bytes and measured per step (they are `null` for the other steps):

| JSON key | Counts |
| --- | --- |
| `vram_reserved_bytes` | Peak of `torch.cuda.max_memory_reserved`: the pool of the caching allocator, which includes cached blocks that hold no tensor right now |
| `vram_device_used_bytes` | Peak of the device's used memory, total minus free from `torch.cuda.mem_get_info`, sampled every 0.5 s during the step and once at its end. It includes the CUDA/HIP context and other processes on the card, so run the bench on an idle GPU |
| `vram_allocated_bytes` | Peak of `torch.cuda.max_memory_allocated`: tensors only. Kept as a secondary value for comparison; it is not used for the peak |

`vram_bytes` (and `vram_gib`) is the larger of the reserved and the device-used value, and it is what `--vram-limit-gb` and `--fail-over-limit` check. The three values are `null` on CPU or when nothing could be measured. CUDA and ROCm builds behave the same, as torch exposes both under `torch.cuda`.

The two sources (torch and Ollama) measure different things, so compare VRAM only within the same step. The default limit is 8 GiB (`--vram-limit-gb`), because the steps run one after another and each must fit alone on the card. A step above the limit gets `!! >8GB` in the table and `over_limit: true` in the JSON. With `--fail-over-limit` the exit code is 1.

### Ollama CPU offload

When the translation model does not fit into VRAM, Ollama keeps the rest in RAM and runs that part on the CPU. `size_vram` then only counts the GPU part, so the step can look as if it fits the limit while it needs more and runs slowly. The bench therefore also reads `size` (the whole loaded model) from `/api/ps`, polled the same way as `size_vram`, and takes the CPU share as `size` minus `size_vram`. A run counts as offloaded when the largest CPU share seen during the step is above 0. A missing `size` counts as fully in VRAM.

The `translate` step of each clip holds:

| JSON key | Content |
| --- | --- |
| `ollama_size_bytes` | Largest `size` seen (`null` for the other steps or when the model was not seen) |
| `ollama_size_vram_bytes` | Largest `size_vram` seen, the same value as `vram_bytes` of this step |
| `cpu_bytes`, `cpu_gib` | Largest CPU share (`size` minus `size_vram`), 0 without offload |
| `offload` | `true` when `cpu_bytes` is above 0 |

Where `offload` shows up:

- **Block:** the table of runtime and VRAM adds `!! offload <n>GiB on CPU` to the step, and the summary table adds `(CPU offload)` after the translation VRAM of the preset. A line `Warning: Ollama ran the translation model partly on the CPU; its VRAM figure is not what the model needs.` is added to the notes.
- **JSON:** `offload` on the step, on each clip and on `total`, and at the top level next to `over_limit`. Over several clips the CPU share of `total` is the maximum.
- **Exit code:** the flag is independent of `over_limit` and of `--vram-limit-gb`. `--fail-over-limit` exits with 1 when a step is above the limit or any run offloaded.

The VRAM figure of an offloaded step is not what the model needs, so do not compare it with the limit or with other models. Use a smaller model or the `fast` preset, or close other programs that use the GPU. The pipeline itself warns about it too ([usage.md](../usage.md#translation-model-and-cpu-offload)).

## Reference quality

- `ja.srt` is machine-reconciled from three ASR models (Whisper large-v3, ReazonSpeech, NeMo Parakeet-ja) and not checked by a Japanese speaker. Cues the models disagreed on are listed in `uncertain_cues` of the clip's `metadata.json`. Because Whisper large-v3 is one of the three and also the default ASR model, the CER of that model is probably better than that of an unrelated model.
- Passages without speech the reference left out (music, singing, noise; `not_transcribed` in `metadata.json`) count as errors when the ASR writes text there.
- `de.srt` is machine-translated from `ja.srt` and not checked by a German speaker. chrF measures the similarity to that translation, not whether the German is correct.
- The cue times are machine-made too: speech spans come from Silero VAD, the same VAD the pipeline uses, and long cues were split at Parakeet token times. Timing deviation therefore shows agreement with these spans, not with a human's judgement.
- The 1930s optical sound is noisy and narrow-band, so results are harder than for modern material and should only be compared between runs.
