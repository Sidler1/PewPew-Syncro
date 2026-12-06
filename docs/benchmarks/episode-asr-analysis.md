# ASR speed: episode against clips

Why speech recognition with `best` took about 3 times as long per audio second (about 4 times in decoding alone) on the episode of the [alpha acceptance run](presets.md#alpha-acceptance-run) as on the clips of [Baseline Stage 1](presets.md#baseline-stage-1). An analysis of existing figures, followed by the [VAD windows of the episode](#vad-windows-of-the-episode) (a CPU-only VAD sweep of the episode) and a [CPU count of the temperature fallback](#temperature-fallback-cpu-count-on-best) on the clips.

**Result:** model load is not the cause. The extra time is in decoding. The episode is not denser in speech (its VAD windows cover 39 % of the audio, the clips' 42 %), but it has **more and shorter windows: 136 of 556.5 s against 64 of 401.0 s**. Each window is padded to 30 s for Whisper, so the number of windows, not their seconds, drives decode time. That accounts for a factor of 1.4 per audio second, but not for the whole of 3.95: each window also took 2.8 times as long on the episode (2.04 s against 0.73 s). The temperature fallback, first taken as the most likely main cause, is [ruled out as the main cause](#temperature-fallback-cpu-count-on-best): on the CPU it fired on 2 of 54 windows of the clips. It was not counted on the episode or on a GPU. What makes up the remaining factor 2.8 per window is not known. A [larger merge gap](#lever-fewer-windows-not-tested) would cut the windows by half; it is the only lever with a measured effect on decode time. The runtime target of about 350 s is met at 346.0 s, so it is not needed for acceptance.

## Sources

- Clips: the report blocks [`best`](bench_best_20261205.md) and [`fast`](bench_fast_20261205.md), commit `eea346d`, 945.4 s in six clips.
- Episode: the founder's [report block](bench_episode_20261205.md), commit `7849865`, 1422.1 s. `steps/asr.py` and `config.py` are the same in both commits.
- VAD windows of the episode: the founder's CPU-only [VAD report block](bench_vad-episode_20261206.md), commit `186dbd6`, 2026-12-06, the same episode file and the default VAD settings of the episode run (threshold 0.5, pad 30 ms, minimum speech 250 ms, merge gap 1 s). Between `7849865` and `186dbd6` only `bench.py`, `steps/asr.py` and `steps/base.py` changed in `src/`, so the VAD itself is the same code.
- Clip and episode runs: RX 9070, `transformers` backend, same torch, 1 beam, batch 4 (`best`) and 8 (`fast`). One run each. The clip run set `PYTORCH_ALLOC_CONF=expandable_segments:False`, the episode run set no allocator variable.

## Figures

| | `best` clips | `best` episode | `fast` clips | `fast` episode |
| --- | --- | --- | --- | --- |
| Audio (s) | 945.4 | 1422.1 | 945.4 | 1422.1 |
| ASR step (s) | 62.6 | 286.8 | 37.8 | 143.6 |
| ASR load (s) | 10.9 (6 loads) | 2.3 (1 load) | 6.3 (6 loads) | 16.9 (1 load) |
| ASR decode (s) | 46.8 | 277.9 | 26.6 | 107.1 |
| Rest of the ASR step (s) | 4.9 | 6.6 | 4.9 | 19.6 |
| Realtime factor, decode (`rt_transcribe`) | 20.2 | 5.1 | 35.6 | 13.3 |
| Realtime factor, total (`rt_total`) | 8.9 | 4.1 | 13.6 | 8.0 |
| Decode seconds per audio second | 0.050 | 0.195 | 0.028 | 0.075 |
| ASR filter, dropped / shortened | 2 / 2 | 3 / 1 | 13 / 2 | 4 / 1 |
| ASR guards, silence dropped / redecoded | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| VAD windows | 64 | 136 | 64 | 136 |
| VAD window seconds | 401.0 | 556.5 | 401.0 | 556.5 |
| Decode seconds per VAD window | 0.73 | 2.04 | 0.42 | 0.79 |
| Decode seconds per VAD window second | 0.117 | 0.499 | 0.066 | 0.192 |
| Total (s) | 106.7 | 346.0 | 69.3 | 178.3 |

- Per audio second the episode took 3.05 times (`best`) and 2.53 times (`fast`) as long in the ASR step, and 3.95 and 2.68 times as long in decoding.
- The guard counts exist only for the batched `ctranslate2` path ([Tables](bench.md#tables)). With `transformers` they are always 0 and say **nothing about temperature fallback**.
- VAD windows and window seconds are the merged spans handed to Whisper, silent gaps up to 1 s included. They are not from the benchmark runs themselves but from VAD-only runs with the same VAD settings. Clips: 54 windows of 360.2 s for the five public clips ([CPU sweep](vad-sweep.md#whisper-windows), also the [counts](#counts) below) plus 10 windows of 40.8 s for [`dbz-goku-vs-vegeta`](vad-sweep.md#result-dbz-goku-vs-vegeta), 64 windows and 401.0 s in total. Episode: 136 windows and 556.5 s, from the [VAD report block](bench_vad-episode_20261206.md). Pure speech seconds without the merged gaps are not known for the clips; for the episode the sweep gives 457.2 s at merge gap 0.
- The decode seconds per window are the decode seconds of the ASR step divided by the windows. They include any retries and say nothing about single windows.

## Model load: ruled out

- `best` loaded in 2.3 s on the episode, 0.7 % of 346.0 s. Without any load it would still take 343.7 s. The six loads of the clips took 10.9 s, so loading weighs more on the clips, not less.
- `fast` loaded in 16.9 s (9.5 % of 178.3 s). The first load of a run includes importing the ASR library, and `fast` ran first. The load is not part of the decode figures, and decoding alone is already 2.68 times the clip rate.
- At the clip decode rate the episode would decode in 70.4 s (`best`) and 40.0 s (`fast`). The excess is 207.5 s and 67.1 s. For `best` that is more than the whole difference of 185.5 s between the measured total and the clip total scaled to 1422.1 s (160.5 s).

## How decoding spends time

From `steps/asr.py`:

- The VAD spans are at most `MAX_SPAN_SECONDS` (30 s, one Whisper window), merged across gaps up to 1 s within that limit. Each window is one input of the pipeline, decoded in batches of the preset size.
- `HALLUCINATION_GUARDS` sets `temperature` (0.0, 0.2, 0.4, 0.6, 0.8, 1.0), `compression_ratio_threshold` 1.35 and `logprob_threshold` -1.0. A decode that fails a threshold is repeated at the next temperature, so hard audio can be decoded up to six times. The time of these repeats is inside `asr_decode_s`, and the runs analysed here did not count them (the bench now reports [ASR counts](bench.md#asr-counts)).
- Weights are `float16` on the GPU in both runs, so precision is no difference.
- An out-of-memory [batch size fallback](bench.md#asr-batch-size-fallback) would also add decode time. It logs a warning, and the recorded output of the episode run has [none](presets.md#alpha-acceptance-run).

## VAD windows of the episode

The founder's CPU-only [VAD sweep of the episode](bench_vad-episode_20261206.md) (`--episode --vad-only`, commit `186dbd6`, 2026-12-06, no GPU, Whisper or Ollama) gives the number of windows Whisper receives at each [merge gap](../usage.md#merging-spans). The episode has 1422.1 s of audio.

| Merge gap | Windows | Window seconds | Share of the audio |
| --- | --- | --- | --- |
| 0 s (VAD alone) | 335 | 457.2 | 32 % |
| **1 s (default, as in the episode run)** | **136** | **556.5** | **39 %** |
| 3 s | 68 | 686.1 | 48 % |
| 30 s | 40 | 968.1 | 68 % |

At the default the episode has 136 windows of 4.1 s on average. The 64 windows of the six clips average 6.3 s. Per audio minute that is 5.7 windows on the episode against 4.1 on the clips (1.4 times as many), while the windows cover 39 % of the episode audio and 42 % of the clip audio.

**Denser speech: ruled out, in window seconds and as the whole explanation.** The window seconds of the episode per audio second are 8 % lower than on the clips, not higher. The earlier argument (the episode can be at most 2.4 times as dense in window seconds) is no longer needed, because the window seconds are now measured.

**The number of windows drives decode time more than their length.** Whisper pads every window to 30 s, so a batch costs about the same for a short window and a long one. The committed measurements agree:

- **CPU int8, `fast`, `ctranslate2`, five clips** ([merge rows](vad-sweep.md#cpu-int8-merging-vad-spans), run 1): the window seconds rise 1.8 times from merging off to a gap of 30 s, while decoding falls by a factor of 9.

  | Merge gap | Windows | Window seconds | Decode s | Decode s per window |
  | --- | --- | --- | --- | --- |
  | 0 s | 201 | 284.6 | 878.1 | 4.4 |
  | 1 s | 54 | 360.2 | 242.7 | 4.5 |
  | 3 s | 32 | 400.0 | 151.7 | 4.7 |
  | 30 s | 20 | 513.7 | 96.0 | 4.8 |

  Run 2 gives 884.8, 246.7, 151.3 and 98.8 s. The same section notes the time follows the number of spans, and the machine was shared. This is another backend and device than the episode run, so only the shape counts, not the seconds.
- **CPU `float32`, `best`, `transformers`, five clips** ([report block](bench_asr-cpu-best_20261206.md), JSON `asr_decode_seconds` and `generate_attempts` per clip): one generate attempt cost 177 to 255 s, so about the same, while the window seconds per clip range from 16.2 to 124.6 (7.7 times). The per-clip values are 223 s (`humanity-balloons-1937`, 1561.0 s over 7 attempts), 177 s (`mr-thank-you-1936`, 884.6 s over 5), 236 s (`priest-of-darkness-fight-1936`, 472.5 s over 2), 226 s (`sisters-gion-1936`, 677.4 s over 3) and 255 s (`sisters-gion-quiet-1936`, 764.2 s over 3); in total 4359.7 s over 20, 218 s. Retry attempts hold only the windows that fell back and cost about as much as full batches, which fits the padding.

**On the GPU, window count explains a part, not all.** From the committed figures, with batch 4 (`best`):

- Clips: 64 windows, decode 46.8 s, so 0.73 s per window. At least 18 batches of four (the clips are decoded one after another: 3, 4, 2, 3, 3 and 3 batches), so at most 2.6 s per batch.
- Episode: 136 windows, decode 277.9 s, so 2.04 s per window. At least 34 batches, so at most 8.2 s per batch.
- Decode per audio second is 3.95 times higher on the episode. That is 1.41 times as many windows per audio second times 2.80 times the decode seconds per window. At the clip cost per window the episode's 136 windows would take 99 s, not 277.9 s.
- An earlier estimate of about 550 windows for the episode (277.9 s of decode at about 2 s per batch, about 140 batches) is **not supported**: the sweep counts 136 windows, so 34 batches of four. The figure of about 1.5 to 2.2 s per GPU batch behind that estimate is not in any committed report block and is not used here. If a batch took that long, 34 batches would decode in 51 to 75 s, so batches on the episode must be slower or more numerous (retries) than that.

Which of the two it is, is not known: neither the generate attempts nor the fallback windows were counted on the episode, and the number of tokens decoded is not known. The excess of 2.8 times per window can come from retries, from longer or runaway decodes, or from the conditions of the run (the clip run set `PYTORCH_ALLOC_CONF=expandable_segments:False`, the episode run no allocator variable).

## Cause

**Denser speech alone: ruled out for `best`** (see [VAD windows of the episode](#vad-windows-of-the-episode)). The episode has fewer window seconds per audio second than the clips, but 1.4 times as many windows per audio second, and the number of windows is what decode time follows. That explains a factor of 1.4 of the 3.95. The other 2.8 (decode seconds per window) is [not known](#unknown).

The number of lines gives no sign of a denser episode either. It had 16 translation batches without retries, at most 240 lines of speech or about 10 per audio minute. The 14 batches of the six clips allow 126 to 210 lines, 8 to 13 per minute. More text per line, or more windows, could still be part of the cause.

**Temperature fallback on hard audio: ruled out as the main cause.** It was first taken as the most likely one. The later [CPU count](#temperature-fallback-cpu-count-on-best) found it rare on the clips: 2 of 54 windows. Even if both had been decoded at all six temperatures, that would be 10 extra window decodes on top of 54 (19 % more), while `best` took 3.95 times as long per audio second in decoding as on the clips. This compares numbers of window decodes, not their seconds, and takes the episode to fall back about as rarely as the clips. Its rate was not counted.

- What had pointed to it: the content alone changes the decode rate several times over among the clips, and `best` slowed down more than `fast` (3.95 against 2.68 times) although both get the same VAD windows from the same file (their batch sizes differ, which may play a part).
- Also, weakly: peak ASR VRAM of `best` rose from 6.12 to 6.68 GiB, which would fit longer decodes, but the allocator setting differed too.
- Not ruled out: longer decodes without any fallback, which would look the same in these figures. The ASR filter changed no more segments per minute than on the clips, but it only sees the final text.

**Other:** a generally slower machine is not indicated by translation, which took 0.040 s per audio second with `best` against 0.046 s on the clips (0.035 s without their model loads). That is Ollama, not torch. ASR times on this machine have [differed between days](presets.md#reading-the-runtimes), and the effect of the allocator setting on speed was not measured.

## Temperature fallback: CPU count on `best`

**The temperature fallback fires on this path, but rarely: on the CPU, on the clips, 2 of 54 windows (3.7 %) were decoded again at a temperature above 0. It is therefore ruled out as the main cause of the slow `best` ASR on the episode. The [shorter temperature list](#lever-not-tested) (0.0, 0.4, 0.8) was not tested on the GPU.**

The episode's own rate was not counted. The new [ASR counts](bench.md#asr-counts), VAD windows and fallback windows among them, will show it in the next episode run on the GPU that happens for another reason. No GPU run is requested for this.

### In the pinned library

Read in the transformers 5.24.1 wheel that `uv.lock` pins. Short-form batched decoding does use the fallback:

- `pipelines/automatic_speech_recognition.py`, `AutomaticSpeechRecognitionPipeline.preprocess`: without `chunk_length_s`, an input of at most 30 s goes to the feature extractor with its default padding (`max_length`, one 30 s window), so `generate` sees short-form input.
- `models/whisper/generation_whisper.py`, `WhisperGenerationMixin.generate`: the condition `is_shortform = total_input_frames <= num_segment_frames` does not guard the fallback. Short and long input go through the same `while (seek < max_frames).any()` loop, which calls `generate_with_fallback`. `_maybe_warn_unused_inputs`, whose warning says the thresholds are ignored in short-form, is defined but not called in this file.
- Same file, `generate_with_fallback`: loops `for fallback_idx, temperature in enumerate(temperatures)`. After each attempt only the windows that `_need_fallback` marked are decoded at the next temperature, until none is left or the list ends.
- Same file, `_need_fallback`: marks a window whose compression ratio is above `compression_ratio_threshold` or whose average log probability is below `logprob_threshold`. A window with a no-speech probability above `no_speech_threshold` and such a low log probability is skipped instead.

### Counts

[Report block](bench_asr-cpu-best_20261206.md): commit `a311235`, `pewpew-syncro-bench --asr-only --preset best` with the GPU hidden (`CUDA_VISIBLE_DEVICES=""`), `transformers`, `float32`, batch 4, one run. It covers the five public clips; the local-only `dbz-goku-vs-vegeta` was skipped. Redaction in the block: in two places (the `skipped dbz-goku-vs-vegeta` line and the result JSON) exactly the local home and cache prefix before `pps/media/` was replaced with `<cache>`; everything else is verbatim. The [counts](bench.md#asr-counts):

| Clip | VAD windows | VAD window s | Windows decoded | Fallback windows | Generate attempts | Of these retries | Decodes per window |
| --- | --- | --- | --- | --- | --- | --- | --- |
| humanity-balloons-1937 | 11 | 94.2 | 11 | 1 (9.1 %) | 7 | 4 | 1.36 |
| mr-thank-you-1936 | 13 | 61.7 | 13 | 1 (7.7 %) | 5 | 1 | 1.08 |
| priest-of-darkness-fight-1936 | 8 | 16.2 | 8 | 0 | 2 | 0 | 1.00 |
| sisters-gion-1936 | 10 | 124.6 | 10 | 0 | 3 | 0 | 1.00 |
| sisters-gion-quiet-1936 | 12 | 63.5 | 12 | 0 | 3 | 0 | 1.00 |
| TOTAL | 54 | 360.2 | 54 | 2 (3.7 %) | 20 | 5 | 1.09 |

The last two columns are derived. A generate attempt is one batch at one temperature. As many windows were decoded as were fed in, so the attempts at temperature 0 are one per started batch of four, 15 in total, and the other 5 are retries. With one fallback window in a clip, each retry held that window alone: the one on `humanity-balloons-1937` was decoded 5 times (temperatures 0.0 to 0.8), the one on `mr-thank-you-1936` twice (0.0 and 0.2). The counts do not say whether the last attempt passed the thresholds or was skipped as silence, which threshold failed, or how many seconds the retries took.

### For the lever

- One window went through five of the six temperatures, the case that (0.0, 0.4, 0.8) shortens.
- With that list the `humanity-balloons-1937` window would be decoded at most 3 times instead of 5. The `mr-thank-you-1936` window would be retried at 0.4 instead of 0.2: it would need one retry or two, and its text and the CER may change. If the first window ended at 0.8 and the second at 0.4, 18 of the 20 attempts would remain. This is arithmetic, not a measurement.
- It does not show that the episode would save the 46 s that [the lever](#lever-not-tested) aimed for. For the fallback to explain the slower episode, it would have to fire far more often or run longer there than on the clips.

### CPU against GPU

- The CPU run used `float32`, the GPU runs `float16`. A window near a threshold may fall back on one and not the other, and the sampled retries above temperature 0 need not match across devices. These are not GPU counts.
- Against the GPU [`best` block](bench_best_20261205.md) (another commit): the three clips without a fallback here have the same CER there; the two with one differ (0.586 here and 0.556 on the GPU for `humanity-balloons-1937`, 0.219 and 0.223 for `mr-thank-you-1936`). The GPU run counted nothing, so this does not show what fell back there.
- The CPU runtimes say nothing about speed on the GPU.

## Length-sorted decode: CPU effect

**Result: on the CPU the sort did not make `best` faster in total (decode 4345.3 s unsorted, 4456.1 s sorted, +2.5 %), and CER did not regress (bench `TOTAL` 0.352 to 0.343).** Four of the five clips decoded 1.9 to 4.5 % faster; `humanity-balloons-1937` decoded 12.1 % slower and had one more generate attempt. One run of each, so this is an indication, not a proven effect.

[Both report blocks](bench_asr-cpu-best-sorted_20261206.md), kept unchanged: unsorted at `3fa3f26` (the goal base), sorted at `c2ba223` (adds the [length sort](../../src/pewpew_syncro/steps/asr.py) of `49c226b`). Same command as the [count above](#counts): `pewpew-syncro-bench --asr-only --preset best` on the five public clips, GPU hidden, `transformers`, batch 4, one after the other. The commits differ only in `steps/asr.py` and its test.

| Clip | `asr_decode_s` unsorted | sorted | Change | Generate attempts unsorted / sorted | CER unsorted / sorted |
| --- | --- | --- | --- | --- | --- |
| humanity-balloons-1937 | 1565.7 | 1754.8 | +189.1 s (+12.1 %) | 7 / 8 | 0.5858 / 0.5503 |
| mr-thank-you-1936 | 880.4 | 863.7 | -16.7 s (-1.9 %) | 5 / 5 | 0.2186 / 0.2186 |
| priest-of-darkness-fight-1936 | 469.5 | 456.0 | -13.5 s (-2.9 %) | 2 / 2 | 1.4032* / 1.4032* |
| sisters-gion-1936 | 670.6 | 656.4 | -14.2 s (-2.1 %) | 3 / 3 | 0.2935 / 0.2935 |
| sisters-gion-quiet-1936 | 759.1 | 725.3 | -33.8 s (-4.5 %) | 3 / 3 | 0.8686* / 0.8686* |
| TOTAL | 4345.3 | 4456.1 | +110.8 s (+2.5 %) | 20 / 21 | 0.3523 / 0.3430 |
| TOTAL without `humanity-balloons-1937` | 2779.6 | 2701.4 | -78.2 s (-2.8 %) | 13 / 13 | |

\* Not comparable on CER, left out of the bench `TOTAL`.

- **CER did not regress.** Bench `TOTAL` (the three comparable clips): 0.3523 to 0.3430. Speech-only CER over all five clips, pooled like the [threshold section](vad-sweep.md#cpu-int8-vad-threshold) with a one-off script on the saved subtitle files (it reproduces every per-clip CER and the `TOTAL` of both blocks): 0.4689 to 0.4613. The subtitle files of the four other clips are byte-identical; only `humanity-balloons-1937` differs, from about 111 s on, 0.5858 to 0.5503. The sort is not shown to be the reason for that gain: see the next point.
- **Fallback sampling changed on one clip.** The number of windows fed (54), decoded (54) and retried at a temperature above 0 (2: one each on `humanity-balloons-1937` and `mr-thank-you-1936`) is the same in both runs. The generate attempts rose from 20 to 21, all on `humanity-balloons-1937` (7 to 8): a retry batch holds only the windows that fell back, and the sort puts windows into other batches, so the retries ran on different input and sampled differently. The sampling is seeded (`ASR_SEED`, set once per clip before decoding in `steps/asr.py`), so the same batches would sample the same way; other batches draw other values from the same stream. The earlier [CPU block](bench_asr-cpu-best_20261206.md) (`a311235`, unsorted, 7 attempts, CER 0.5858, `asr_decode_s` 1561.0 s for that clip) agrees with the unsorted run here, so the unsorted result repeated.
- **The slowdown is on the one clip with the extra attempt.** The extra generate attempt is a plausible cause of the 189 s, because a failing window can decode up to its token limit; the time of single attempts was not measured. Without that clip the sort saved 2.8 %.
- **Spread:** the two unsorted runs (`a311235` and `3fa3f26`) differ by 0.3 % in total decode (4359.7 s and 4345.3 s) and by at most 1 % per clip. The 1.9 to 4.5 % gains of the four clips are above that, but one pair of runs cannot exclude a day-to-day effect (see [reading the runtimes](presets.md#reading-the-runtimes)).
- **Gain is small on the clips:** each clip has 8 to 13 windows, so at most three batches of four; sorting changes little there. An episode has far more windows per batch; it was not measured.

The regression check against [Baseline Stage 1](presets.md#baseline-stage-1) comes with the founder's next regular bench run. These are CPU values; no GPU run was requested for this.

## Unknown

- Speech seconds of the episode without merged gaps are known from the sweep only at merge gap 0 (457.2 s in 335 windows); for the clips they are not known.
- Why each window cost 2.8 times as much on the episode (2.04 s against 0.73 s per window), with the same model and batch size.
- How many generate attempts and fallback windows the episode had, and how often; on a GPU also for the clips.
- Characters or tokens decoded on the episode.
- Whether the opening and ending were [skipped](../usage.md#skipping-opening-and-ending), or sung parts were decoded.
- Why `fast` spent 19.6 s of its ASR step outside load and decode, against 6.6 s for `best`. Running first may explain it; not checked.
- The spread between runs.

The subtitle files of the episode run would show how much text it holds, but not the windows or the fallbacks. They were not used here.

## Lever: fewer windows (not tested)

**Merge VAD spans across larger gaps, for example 3 s instead of 1 s (`--vad-merge-gap-s 3`).** Not applied and not tested on the episode. The default stays 1 s ([decision](vad-sweep.md#decision-the-default-is-vad_merge_gap_s--1)).

- **Effect on the windows:** from the [VAD report block](bench_vad-episode_20261206.md), 3 s halves the episode's windows, from 136 to 68 (34 batches of four become 17), while the window seconds grow by 23 % (556.5 to 686.1 s). 30 s gives 40 windows of 968.1 s.
- **Evidence that fewer windows decode faster:** the [CPU merge rows](#vad-windows-of-the-episode) on the clips, 1 s to 3 s: 54 to 32 windows (41 % fewer), decode 242.7 to 151.7 s (38 % faster; 37.5 % in run 1, 38.7 % in run 2), CER 0.423 to 0.427. That is CPU int8 `fast` on the `ctranslate2` backend, and the episode runs on a GPU with `transformers`; the shape (cost per window flat, window seconds irrelevant) also appears on the CPU with `best`, but nothing was measured for it on a GPU.
- **How much it could save:** the goal at the time (about 300 s, since relaxed to about 350 s) was 46 s less decode for `best` (17 % of 277.9 s). If decode followed the window count as on the CPU clips, half the windows would save something near half of the decode time, far more than 46 s. Only a factor of 1.4 of the 3.95 per audio second is [explained by the window count](#vad-windows-of-the-episode), so the real saving on the episode may well be smaller. If the unexplained 2.8 times per window comes from a few long or retried decodes, merging can even lengthen them.
- **Costs, measured on the clips:** the CER is within the spread of the runs (0.423 to 0.427). Subtitle timing is worse: [before the cap on long cues](vad-sweep.md#before-snapping) the mean start deviation rises from 0.76 to 1.45 s and the mean end deviation from 0.87 to 1.27 s, the longest segment from 7.5 to 28.4 s, and in the final `.ja.srt` cues four more reference cues (11 to 15 of 138) have no cue. With the cap, the mean start deviation is 0.60 s at 1 s and 0.75 s at 3 s. Snapped edges were measured only at 0 and 1 s, and 1 s is already worse than merging off (mean start deviation 0.72 s against 0.39 s).
- **Does it look worth a test? Only for speed, since the runtime target is met: one founder-requested run on a GPU.** It is the only lever with a measured effect on decode time. The shorter temperature list was ruled out by the CPU count, and the window count of the episode is now known to be 1.4 times higher per audio minute than on the clips. The run would be `--episode` with `--preset best --vad-merge-gap-s 3`, compared with the 277.9 s decode of the [episode run](bench_episode_20261205.md); its [ASR counts](bench.md#asr-counts) would also show the generate attempts and fallback windows that are unknown. It would show the saving, not the timing cost; that needs the clips, and only a clear saving justifies a default change. This analysis neither runs nor requests that test.

## Lever: not tested

**Shorten the temperature list of `best` from (0.0, 0.2, 0.4, 0.6, 0.8, 1.0) to (0.0, 0.4, 0.8).** Not applied: `best` keeps the full list. Neither its speed nor its CER was measured on a GPU.

- Goal at the time: `best` under about 300 s on this episode, so at least 46 s less, which is 17 % of its decode time. The founder relaxed the target to about 350 s on 2026-12-06, and the measured 346.0 s [meets it](../alpha-acceptance.md); this lever is no longer needed for acceptance.
- Why it was not tested: it halves the most decodes a failing window can get, but windows rarely failed on the clips. The saving is expected to be a few percent of decode time, far short of the goal. This is a judgement from the [count](#temperature-fallback-cpu-count-on-best), not a measurement, and does not justify a GPU run of its own.
- Risk: more windows may keep a bad transcript, so CER can rise.
- `HALLUCINATION_GUARDS` is shared by both presets and backends, so a change has to be limited to `best` or checked for all of them.
- If the counts of a later episode run show many fallback windows, test it as a separate change with the regression bench: no regression against [Baseline Stage 1](presets.md#baseline-stage-1). The clips can show a quality loss, but not how much faster the episode gets.
