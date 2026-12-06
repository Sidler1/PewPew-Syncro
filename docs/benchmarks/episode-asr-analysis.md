# ASR speed: episode against clips

Why speech recognition with `best` took about 3 times as long per audio second (about 4 times in decoding alone) on the episode of the [alpha acceptance run](presets.md#alpha-acceptance-run) as on the clips of [Baseline Stage 1](presets.md#baseline-stage-1). An analysis of existing figures, followed by a [CPU count of the temperature fallback](#temperature-fallback-cpu-count-on-best) on the clips.

**Result:** model load is not the cause. The extra time is in decoding. The temperature fallback, first taken as the most likely main cause, is [ruled out as the main cause](#temperature-fallback-cpu-count-on-best): on the CPU it fired on 2 of 54 windows of the clips. It was not counted on the episode or on a GPU. What the main cause is, is not known.

## Sources

- Clips: the report blocks [`best`](bench_best_20261205.md) and [`fast`](bench_fast_20261205.md), commit `eea346d`, 945.4 s in six clips.
- Episode: the founder's [report block](bench_episode_20261205.md), commit `7849865`, 1422.1 s. `steps/asr.py` and `config.py` are the same in both commits.
- Both: RX 9070, `transformers` backend, same torch, 1 beam, batch 4 (`best`) and 8 (`fast`). One run each. The clip run set `PYTORCH_ALLOC_CONF=expandable_segments:False`, the episode run set no allocator variable.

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
| VAD window seconds | 401.0 | unknown | 401.0 | unknown |
| Decode seconds per VAD window second | 0.117 | unknown, at least 0.195 | 0.066 | unknown, at least 0.075 |
| Total (s) | 106.7 | 346.0 | 69.3 | 178.3 |

- Per audio second the episode took 3.05 times (`best`) and 2.53 times (`fast`) as long in the ASR step, and 3.95 and 2.68 times as long in decoding.
- The guard counts exist only for the batched `ctranslate2` path ([Tables](bench.md#tables)). With `transformers` they are always 0 and say **nothing about temperature fallback**.
- VAD window seconds are the merged spans handed to Whisper, silent gaps up to 1 s included. They are not from the baseline run but from VAD-only runs with the same VAD settings: 360.2 s for the five public clips ([CPU sweep](vad-sweep.md#cpu-vad-minimum-speech-duration)) and 40.8 s for [`dbz-goku-vs-vegeta`](vad-sweep.md#result-dbz-goku-vs-vegeta), 64 windows in total. Pure speech seconds without the merged gaps are not known for all six clips.
- The lower bounds for the episode assume that the windows covered all of its 1422.1 s.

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

## Cause

**Denser speech alone: unlikely for `best`.** The clip windows cover 42 % of the clip audio, so the episode can be at most 2.4 times as dense in window seconds. Even if its windows covered everything, the clip rate would give 166 s of decoding for `best` (measured 277.9 s) and 94 s for `fast` (measured 107.1 s). This holds only as far as decode time follows window seconds, which it does loosely: among the clips `best` needs 0.05 s per window second on `sisters-gion-1936` and 0.21 s on `humanity-balloons-1937`.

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

- VAD window count, window seconds and speech seconds of the episode.
- How many windows fell back on the episode, and how often; on a GPU also for the clips.
- Characters or tokens decoded on the episode.
- Which decoding work makes up most of the extra time.
- Whether the opening and ending were [skipped](../usage.md#skipping-opening-and-ending), or sung parts were decoded.
- Why `fast` spent 19.6 s of its ASR step outside load and decode, against 6.6 s for `best`. Running first may explain it; not checked.
- The spread between runs.

The subtitle files of the episode run would show how much text it holds, but not the windows or the fallbacks. They were not used here.

## Lever: not tested

**Shorten the temperature list of `best` from (0.0, 0.2, 0.4, 0.6, 0.8, 1.0) to (0.0, 0.4, 0.8).** Not applied: `best` keeps the full list. Neither its speed nor its CER was measured on a GPU.

- Goal: `best` under about 300 s on this episode, so at least 46 s less, which is 17 % of its decode time.
- Why it was not tested: it halves the most decodes a failing window can get, but windows rarely failed on the clips. The saving is expected to be a few percent of decode time, far short of the goal. This is a judgement from the [count](#temperature-fallback-cpu-count-on-best), not a measurement, and does not justify a GPU run of its own.
- Risk: more windows may keep a bad transcript, so CER can rise.
- `HALLUCINATION_GUARDS` is shared by both presets and backends, so a change has to be limited to `best` or checked for all of them.
- If the counts of a later episode run show many fallback windows, test it as a separate change with the regression bench: no regression against [Baseline Stage 1](presets.md#baseline-stage-1). The clips can show a quality loss, but not whether the episode gets under 300 s.
