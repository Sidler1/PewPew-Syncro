# Usage

Install first: [AMD (ROCm)](install-rocm.md) or [NVIDIA (CUDA)](install-cuda.md).

```bash
uv run --extra rocm pewpew-syncro video.mkv     # RDNA3: --extra rocm-gfx110x, NVIDIA: --extra cuda
```

Always pass the extra (`rocm`, `rocm-gfx110x` or `cuda`; see the [GPU table](install-rocm.md#2-uv-and-the-python-packages)): a plain `uv run` re-syncs the environment without it and swaps torch. If that happened and torch or triton is broken, recreate the environment with `rm -rf .venv && uv sync --extra <extra>`. The examples below use `rocm`; replace it with your extra.

The pipeline runs six steps and prints progress: `extract_audio`, `transcribe`, `write_source_srt`, `translate`, `write_srt`, `mux_subtitles`. Without a series, `translate` unloads the translation model from Ollama when it ends. With `--series` a seventh step, `suggest`, runs right after `translate`: the model stays loaded between the two and `suggest` unloads it when it ends; if the translation fails, it is unloaded at once. Before the first step it checks ffmpeg and Ollama. With [`--separate-voice`](#voice-separation) two more steps run last, after `mux_subtitles`: `separate_voice` and `add_background_track`.

## Options

| Option | Default | Meaning |
| --- | --- | --- |
| `input_video` | required | Video file to process |
| `--source-lang` | `ja` | Spoken language (Whisper language code); also picks the [audio track](#audio-track) |
| `--target-lang` | `de` | Subtitle language |
| `--preset` | `best` | `best` or `fast`, see [Presets](#presets); the four options below override it |
| `--asr-model` | preset | Whisper model: a Hugging Face repository id or a local directory, see [Models](#models) |
| `--asr-beams` | preset | Whisper beams; 1 is greedy. Higher values grow the decoder cache and take longer; 5 beams at batch size 1 peaked at 6.21 GiB and took about twice the ASR time ([measured](benchmarks/presets.md#more-beams-at-batch-1)) |
| `--asr-batch-size` | preset | Speech spans decoded at once; raise only with spare VRAM |
| `--translation-model` | preset | Ollama model tag |
| `--translation-context` | `0` | Earlier lines passed to the translator as context, see [Translation context](#translation-context) |
| `--translation-context-mode` | `translated` | `translated`: context lines with their translations; `source`: source lines only |
| `--asr-backend` | `transformers` | Whisper runtime: `transformers` or `ctranslate2`, see [ASR backend](#asr-backend) |
| `--asr-redecode` | off | `ctranslate2` with batch size 2 or more: decode spans that fail a hallucination guard again, see [Batch size on ctranslate2](#batch-size-on-ctranslate2) |
| `--asr-split-at-gaps` | off | Decode word timestamps and split segments at silent gaps, see [Word timestamps](#word-timestamps) |
| `--no-vad` | VAD on | Recognise the whole audio in fixed windows instead of the speech Silero VAD finds, see [Voice activity detection](#voice-activity-detection) |
| `--vad-merge-gap-s` | `1` | Recognise speech spans at most this many seconds apart as one window of up to 30 s; `0` is off; no effect with `--no-vad`. See [Merging spans](#merging-spans) |
| `--vad-rescue-threshold` | off | Experimental: a second VAD pass at this lower threshold; speech it finds outside the first-pass windows is decoded, and kept only if `avg_logprob >= -0.7` and `no_speech_prob <= 0.3`. See [Rescue pass](#rescue-pass-experimental) |
| `--vad-extra` | off | Experimental: `firered` runs FireRedVAD on the CPU as an extra speech pass and decodes the speech it finds outside the first-pass windows, with the same keep rule as the rescue pass. See [Extra speech pass](#extra-speech-pass-experimental) |
| `--glossary` | none | Glossary file with fixed term translations, see [Glossary](#glossary) |
| `--series` | none | Name of a series in the library; its glossary and character register are used, see [Series](features/glossary.md#series) |
| `--library` | `library.sqlite3` | Series library file |
| `--opening`, `--ending` | none | Opening or ending to skip as `START-END`, seconds or mm:ss, see [Skipping opening and ending](#skipping-opening-and-ending) |
| `--import-characters` | none | Character list file (TSV, CSV or JSON) to add to `--series` as pending suggestions instead of processing a video, see [Series](#series) |
| `--separate-voice` | off | Also write the voice and the background of the audio track as two WAV stems, see [Voice separation](#voice-separation) |
| `--separation-extra` | from torch | `rocm`, `cuda` or `cpu`: the extra of the separation environment; needs `--separate-voice` to matter, see [Voice separation](#voice-separation) |
| `--separation-model` | `bandit-plus` | `bandit-plus` or the opt-in `bandit-v2-multi` (Bandit v2 `multi`, CC BY-SA 4.0 weights): the model of `--separate-voice`; fetch its weights first, see [Voice separation](#voice-separation) |
| `--output-dir` | `output` | Directory for all results |

The Ollama address comes from the `OLLAMA_HOST` environment variable (default `http://localhost:11434`). Without a usable GPU the speech recognition falls back to the CPU with a warning; it is very slow. Both ASR values must be at least 1.

### Audio track

`extract_audio` takes exactly one audio track of the video, in this order:

1. the first track tagged with the source language: the `--source-lang` code itself, or its three-letter codes for `de`, `en`, `es`, `fr`, `it`, `ja`, `ko`, `nl`, `pt`, `ru` and `zh` (for `ja`: `ja` or `jpn`);
2. else the first track with the default flag;
3. else the first audio track.

The chosen track (stream number, language tag and, if ffmpeg lists them, channels) is logged at info level, which the command line does not show. If a video has several audio tracks and none is tagged with the source language, a warning names the track used instead. The output video keeps all audio tracks.

If that warning names the wrong track, tag the right one and process the new file. With any ffmpeg, this copies all streams without re-encoding and tags stream `0:2` as Japanese (use your stream's number after `-metadata:s:`, and the input's file extension):

```bash
ffmpeg -i video.mkv -map 0 -c copy -metadata:s:2 language=jpn tagged.mkv
```

`ffmpeg -i video.mkv` lists the streams and their numbers.

### Presets

| Preset | `--asr-model` | `--asr-beams` | `--asr-batch-size` | `--translation-model` |
| --- | --- | --- | --- | --- |
| `best` (default) | `openai/whisper-large-v3` | 1 | 4 | `qwen3.5:9b` |
| `fast` | `openai/whisper-large-v3-turbo` | 1 | 8 | `translategemma:4b` |

A setting given on the command line replaces the value of the preset; the others keep it. For example `--preset fast --asr-beams 5` uses the `fast` model with 5 beams. The web interface offers the same two presets ([web.md](web.md)); measured quality and runtime are in [benchmarks/presets.md](benchmarks/presets.md). `fast` swaps the speech model (about 1.6x faster, slightly worse) and uses the smaller `translategemma:4b`, which translates about 3 times faster on the CPU but scores lower in chrF. Both translation models fit an 8 GB card with their KV cache. The earlier default `translategemma:12b` fits by only 0.5 GiB (7.50 GiB measured) and translates worse than `qwen3.5:9b` (see [Larger translation model](#larger-translation-model)).

### ASR backend

`--asr-backend` (`Config.asr_backend`) selects how Whisper runs:

| Value | Runtime | Where |
| --- | --- | --- |
| `transformers` (default) | Hugging Face transformers on torch | NVIDIA, AMD and CPU |
| `ctranslate2` | faster-whisper on CTranslate2 | NVIDIA (the `cuda` extra) and CPU |

ROCm always uses `transformers`: with a ROCm build of torch, `ctranslate2` logs a warning and falls back. The `ctranslate2` backend uses `float16` for `best`, `int8_float16` for `fast` and `int8` on the CPU. `openai/whisper-large-v3` and `openai/whisper-large-v3-turbo` map to the faster-whisper models `large-v3` and `large-v3-turbo`, and these two names are accepted too; any other `--asr-model` must be the repository id of a CTranslate2 model (for example `Systran/faster-whisper-medium`) or a local directory. The web interface always uses the default.

#### Batch size on ctranslate2

`--asr-batch-size` (`Config.asr_batch_size`) picks the decoding path of the `ctranslate2` backend. Both paths get the same spans, from Silero VAD or the [fixed windows](#voice-activity-detection) of `--no-vad`, and the same guard values and settings (language, task, beams) are passed to faster-whisper, except `compression_ratio_threshold`: the two backends compute the ratio differently (`transformers` over token ids, faster-whisper over UTF-8 text), so `transformers` uses 1.35 and `ctranslate2` uses 2.4, faster-whisper's default. The effect of 2.4 on CER and runtime on an NVIDIA GPU is pending; the commands are in [install-cuda.md](install-cuda.md#asr-backend-ctranslate2).

| `--asr-batch-size` | Path |
| --- | --- |
| 1 | One `transcribe` call per VAD span (the span loop) |
| 2 or more (`best` uses 4, `fast` 8) | faster-whisper's `BatchedInferencePipeline` decodes the precomputed VAD spans in batches of that size, with its own `vad_filter` off |

faster-whisper's batched pipeline accepts the guards but ignores them: it decodes every span once, at temperature 0. The program therefore applies them to its output, once the batched decode is done:

1. A segment with `no_speech_prob` above `no_speech_threshold` and `avg_logprob` below `log_prob_threshold` is silence and is dropped.
2. Only with `--asr-redecode` (`Config.asr_redecode`, off by default): a span where another segment has a `compression_ratio` above `compression_ratio_threshold` or an `avg_logprob` below `log_prob_threshold` is decoded again by the span loop, one span at a time, with all guards and the temperature fallback. The result replaces the span's batched segments. Without the flag the span keeps its batched segments.

With `--asr-redecode`, decode time rises by the spans decoded again: each costs one more `transcribe` call, which may try several temperatures. The [bench report](benchmarks/bench.md) counts under `asr_guards` the spans that lost all their segments as silence (`silence_dropped`) and the spans decoded again (`redecoded`). The `transformers` backend ignores the flag.

**Re-decoding is off by default** because it did not pay off in a [CPU int8 measurement](benchmarks/vad-sweep.md#cpu-int8-guards-on-the-batched-path) (`fast`, batch 8, VAD): total speech-only CER was about 0.440 with the guards and re-decoding against 0.423 without, and decoding took markedly longer. The 0.423 run predates the guards, so it had no silence drop either. A [GPU confirmation](benchmarks/vad-sweep.md#confirm-the-re-decode-default-on-a-gpu) is pending.

The batched path is still not equivalent to the loop:

- **Same:** the VAD spans (they are passed as clip timestamps, so segment times stay on the video timeline), beams, language and task, and per-segment timestamps.
- **Different:** for spans that are not decoded again, the pipeline does not use the loop's initial-timestamp limit or hallucination-silence filter, and decodes at most the first 30 s of a span (VAD spans are about that long at most).
- **Fallback:** if the installed faster-whisper has no `BatchedInferencePipeline`, the loop runs with a warning. A batch size lowered to 1 after a GPU out-of-memory ([VRAM](#vram-on-16-gb-cards)) also runs the loop, for all spans.

The `transformers` backend passes the guards and the temperature fallback to Whisper at every batch size.

The temperature fallback samples. Both backends therefore set a fixed random seed before decoding; it is not a setting.

**The default stays `transformers`.** The comparison of both backends on an NVIDIA GPU, including the batched path, is still to be done: transcribe time, CER against the loop and peak VRAM are pending. `ctranslate2` may become the CUDA default if its CER stays within 0.5 points of `transformers`; the commands are in [install-cuda.md](install-cuda.md#asr-backend-ctranslate2).

### Voice activity detection

By default Silero VAD cuts the audio into speech spans before Whisper runs. These `Config` fields set it:

| Field | Default | Meaning |
| --- | --- | --- |
| `vad_threshold` | `0.5` | Speech probability above which Silero counts audio as speech; above 0 and below 1. Lower values keep weaker speech and more noise |
| `vad_pad_ms` | `30` | Padding added around each speech span in milliseconds; 0 or more |
| `vad_min_speech_ms` | `250` | Speech spans shorter than this many milliseconds are dropped; 0 or more. Lower values keep shorter sounds |
| `vad_merge_gap_s` | `1` | [Merges neighbouring spans](#merging-spans) at most this many seconds apart; 0 or more, `0` is off |

The defaults of `vad_threshold`, `vad_pad_ms` and `vad_min_speech_ms` are Silero's own; lower thresholds [raised the CER on the CPU](benchmarks/vad-sweep.md#decision-the-default-stays-vad_threshold--05), so 0.5 stays. For `vad_min_speech_ms`, a [VAD-only sweep](benchmarks/vad-sweep.md#cpu-vad-minimum-speech-duration) compared 0, 100 and 250, and 100 [raised the CER over the five clips run on the CPU](benchmarks/vad-sweep.md#decision-the-default-stays-vad_min_speech_ms--250), so 250 stays. Padding of 200 and 400 ms [did not meet the rule for a change](benchmarks/vad-sweep.md#decision-the-default-stays-vad_pad_ms--30) in a CPU run, so 30 stays. The main command has no option for these three; the [benchmark](benchmarks/bench.md) sets them with `--vad-threshold`, `--vad-pad-ms` and `--vad-min-speech-ms` to compare values. A value outside the range is rejected when the `Config` is built.

#### Merging spans

Without merging, Whisper gets one window per speech span, many of them very short. `--vad-merge-gap-s S` (`Config.vad_merge_gap_s`, also a [benchmark](benchmarks/bench.md) option) joins consecutive spans into one window while the gap to the next span is at most `S` seconds and the window, from the first start to the last end with the gaps included, stays within 30 s. The audio in the gaps is decoded too. Times stay on the video timeline, and [skip ranges](#skipping-opening-and-ending) are cut out of the merged windows. The default is `1`, chosen from a [CPU measurement](benchmarks/vad-sweep.md#cpu-int8-merging-vad-spans); a [GPU run](benchmarks/vad-sweep.md#confirm-on-a-gpu) on the RX 9070 (`transformers`, `best`) kept it: CER 0.345 against 0.378 with merging off, ASR decode 44.2 s against 84.9 s ([blocks](benchmarks/bench_vad-merge-gap-1_20261207.md), [off](benchmarks/bench_vad-merge-gap-0_20261207.md)). `0` turns merging off, and with [`--no-vad`](#without-vad) the setting has no effect. The web interface uses the default.

After the merged windows are decoded, `snap_to_spans` (`steps/asr.py`) snaps segment times back onto the speech spans as they were before merging (skip ranges cut out): a start that falls in a silent gap moves forward to the start of the next speech span, an end in a gap moves back to the end of the previous one. Edges inside speech stay, also when the segment crosses a gap. A segment that overlaps no speech span, for example one entirely in a gap, keeps its times. The [hallucination filter](#hallucination-filter) runs first, on the unsnapped times. With merging off or `--no-vad` nothing changes.

#### Word timestamps

`--asr-split-at-gaps` (`Config.asr_split_at_gaps`, off by default, also a [benchmark](benchmarks/bench.md) option) makes both backends decode word timestamps and keep them, in video time, in `Segment.words`. `split_at_gaps` (`steps/asr.py`) then splits a segment whose words lie on both sides of a silent gap between the unmerged speech spans: a word belongs after the gap when its midpoint is at or past the middle of the gap, and each part takes its times and text from its words. The parts are [snapped](#merging-spans) like any segment. Only [merged windows](#merging-spans) hold such gaps, so with merging off or `--no-vad` nothing is split. The `transformers` pipeline then returns single words instead of segments, so the program forms the segments itself: one ends after a word that ends a sentence (`。` `！` `？` `.` `!` `?`) and before a pause of 0.5 s or more. They can therefore differ from the segments without the setting. When the [hallucination filter](#hallucination-filter) collapses a repeated phrase, it removes the words of the dropped copies too. The setting stays off ([decision](benchmarks/vad-sweep.md#decision-splitting-stays-off-by-default)) although a [CPU measurement](benchmarks/vad-sweep.md#with-splitting-at-silent-gaps) on `ctranslate2` shows better timing: on `transformers` there is only a CPU run on one clip, without a timing gain at batch size 1 and unfinished at batch size 8.

**Retried windows on `transformers`:** when the temperature fallback decodes only some windows of a batch again, transformers fails in `_extract_token_timestamps` (`IndexError: index 0 is out of bounds for dimension 0 with size 0`; the [RX 9070 runs](benchmarks/bench_split-on-run1_20261207.md) crashed on it, **fixed since commit `9d6884e`**; the runs are kept as they were). `_guard_token_timestamps` (`steps/asr.py`) extracts the words of such a batch without the window lengths and logs a warning; if the extraction fails all the same, the batch gets zero timestamps (its words are not split at gaps) and a warning says why. A window without audio is not given to Whisper at all. A GPU out-of-memory in the extraction is not caught there: since commit `b28a1ac` it reaches the batch-size fallback described below. Other batches are extracted as before. This only concerns `--asr-split-at-gaps` on `transformers`.

**Memory limit on `transformers`:** word timestamps need much more host memory. In that [CPU run](benchmarks/vad-sweep.md#transformers-on-the-cpu) (`fast`, a 150 s clip) the peak RSS at batch size 1 was 13252 MiB with the setting and 5022 MiB without it, and RSS plus swap reached 15414 MiB. At the preset batch size 8 the run with the setting was stopped at 29927 MiB because the host ran short of memory; without it, it completed at 6200 MiB. So on the CPU, add `--asr-batch-size 1` and still expect this much more memory. The program does not lower the batch size for this by itself. Longer videos and the `best` preset on the CPU were not measured.

**GPU memory on `transformers`:** on the RX 9070 (15.9 GiB) the peak ASR VRAM of the `transcribe` step with the setting was **15.89 GiB** and **15.12 GiB** (runs [1](benchmarks/bench_split-on-run1_20261207.md) and [2](benchmarks/bench_split-on-run2_20261207.md), `best`, batch size 4), against **6.34 GiB** without it ([run 1](benchmarks/bench_split-off-run1_20261207.md), [run 2](benchmarks/bench_split-off-run2_20261207.md)). Both runs with the setting hit a GPU out-of-memory at batch size 4 and went on at batch size 2 (the report says "transcribe time and VRAM include the failed attempts"), so the figure is the card running full during the failed attempt. So with the setting, batch size 4 does not fit the 8 GiB bar, nor even the 16 GiB card; the program then halves the batch size after the GPU out-of-memory and starts over (as in these runs), and fails with a GPU memory error only below batch size 1. It is a crash and slow-down risk, not an offload (host memory) case: transformers does not spill to the host. The peak at batch size 2 alone was not measured.
- **Cause (by the code path and a small test, not by a measurement on the GPU).** For word timestamps Whisper's `generate` runs with `output_attentions`. The encoder then returns its self-attention of every layer and head over all 1500 frames, which nothing reads: layers x heads x 1500 x 1500 x 2 bytes per window, which is 32 x 20 x 1500 x 1500 x 2 = **2.68 GiB per window** for `large-v3` in fp16 (the tiny test model returns exactly the same formula, `tests/test_asr.py::test_word_timestamps_keep_the_encoder_attention_of_every_layer_and_head`). Batch size 4 is 10.7 GiB of attention next to the 2.9 GiB model, so it runs out of memory; batch size 2 needs about 5.4 GiB of it. The attention also leaves the memory-saving `sdpa` kernel for the eager one. Next to it come the decoder's cross attention (about 1.8 MiB per window and generated token, for the timestamps) and the scores of all steps, which are small by comparison. Beams (1 in `best`), the window length (Whisper always pads to 30 s) and the measurement (the peak counters correctly include the failed attempt; they are only high because of it) are not the cause.
- **Fix.** `_skip_encoder_attentions` (`steps/asr.py`) calls the encoder without `output_attentions`. The timestamps come from the decoder's cross attention alone, which stays; the test shows the same token ids and the same token timestamps with and without it on the tiny model (`test_word_timestamps_leave_the_encoder_attention_out_and_change_nothing_else`). The saving is 2.68 GiB per window of the batch by the formula; the encoder also runs with `sdpa` as without the setting, so the transcript can differ in rare fp16 rounding cases on the GPU. **The new peak is not measured yet:** pending, see [open-measurements.md](benchmarks/open-measurements.md#asr-split-gaps-gpu). Until then, add `--asr-batch-size 2` or 1 on an 8 GiB card.
- The two runs with the setting crashed on `humanity-balloons-1937` in `_extract_token_timestamps`, fixed since commit `9d6884e` ([Retried windows](#word-timestamps) above); the figures are from the first clip only, and a run after the fix is pending.

#### Without VAD

`--no-vad` (`Config.vad = False`, also a [benchmark](benchmarks/bench.md) option) skips speech detection: Whisper gets consecutive windows of at most `MAX_SPAN_SECONDS` (30 s, `steps/asr.py`) over the whole audio, so speech the VAD would miss still reaches it. A last window shorter than 0.25 s is not decoded, and segments of zero length are dropped. [Skip ranges](#skipping-opening-and-ending) are still removed. `vad_threshold`, `vad_pad_ms`, `vad_min_speech_ms` and `vad_merge_gap_s` then have no effect.

The cost:

- Silence, music and noise are decoded too, so there are more seconds to decode and speech recognition takes longer.
- Whisper may invent text on noise. Only its no-speech guards (`no_speech_threshold`, `logprob_threshold`, `compression_ratio_threshold`) and the [hallucination filter](#hallucination-filter) protect against that (the batched `ctranslate2` path [drops silence after the batch](#batch-size-on-ctranslate2) and applies the others only with `--asr-redecode`).

**The default stays VAD on.** The web interface always uses the default. On the RX 9070 (`best`, `transformers`, [VAD on](benchmarks/bench_vad-on_20261207.md) against [VAD off](benchmarks/bench_vad-off_20261207.md), two fight clips) `--no-vad` lowered the speech false-drop from 0.227 to 0.091 (2 of 22 lines instead of 5), but raised the CER of `dbz-goku-vs-vegeta` from 0.347 to 0.531, lowered the vocalization recall from 0.929 to 0.571 and made the ASR decode 7.7 times longer (147.8 s against 19.1 s). Details: [benchmarks/bench.md](benchmarks/bench.md#vad-on-and-off-gpu-comparison).

#### Rescue pass (experimental)

`--vad-rescue-threshold P` (`Config.vad_rescue_threshold`, also a [benchmark](benchmarks/bench.md) option) is **off by default and experimental**; the web interface does not use it. It is meant for the [lines the VAD misses](known-limitations.md#missing-lines-in-fast-fight-heavy-scenes) in fast, fight-heavy scenes. With it, the VAD runs a second time at the lower threshold `P` (above 0 and below `vad_threshold`, for example `0.3`; it needs the VAD, so it is rejected with `--no-vad`). The second-pass spans that overlap no first-pass window by more than 0.1 s, and that are not shorter than `vad_min_speech_ms`, are decoded in the same model load. What they decode to is kept only if it passes the **rescue keep rule**: drop when the average log-probability is below -0.7 (`avg_logprob < -0.7`) or the no-speech probability is above 0.3 (`no_speech_prob > 0.3`; the normal guards are -1.0 and 0.6), then the [hallucination filter](#hallucination-filter). A value exactly at a limit is kept. The kept segments are snapped to the rescue spans and merged by start time into the segments of the first pass. The first pass is not changed, and with the flag off nothing is scored.

The rule is the same on both ASR backends, but they get the two values differently:

- **`ctranslate2`:** faster-whisper reports both values for every segment while it decodes. Each rescued segment is kept or dropped on its own, and the rescue windows are also decoded with the tighter limits (`logprob_threshold -0.7`, `no_speech_threshold 0.3`), so the temperature fallback already works against them.
- **`transformers`:** the pipeline does not report them, so after decoding, each rescued window (a rescue span is at most one 30 s window) is scored once more with one teacher-forced pass of the Whisper model over the decoded text: `avg_logprob` is the mean log-probability of the text tokens and the end token, `no_speech_prob` the probability of the no-speech token at the first position. The window is kept or dropped as a whole, so one weak sentence drops all the segments of its window. The rescue windows are decoded with the normal guards (-1.0 and 0.6); the tighter limits act only as this drop afterwards. A window that cannot be scored (a prompt token the tokenizer does not know) is kept with a warning, and one with no text yields no segment anyway.

Remaining differences, stated plainly: the `transformers` rule is per window, not per segment; its decode does not use the tighter limits; and its values come from a separate scoring pass, so they can differ slightly from the scores of the generation pass that `ctranslate2` uses. Whether the same windows are dropped on both backends has not been measured. The cost is a second VAD run and the decode of the extra windows. The benchmark report counts the extra windows decoded and the segments kept.

The expected effect is a lower share of lost lines than the 0.227 of the default, a total CER no worse than the 0.345 of the default (`best`, RX 9070) and a few seconds more ASR decode. **This is the aim, not a measurement:** no run of the pass has numbers yet, see [known limitations](known-limitations.md#missing-lines-in-fast-fight-heavy-scenes) and [VAD sweep](benchmarks/vad-sweep.md#vad-rescue-pass-experimental). The GPU confirmation is pending in the part [`vad-rescue-gpu`](benchmarks/open-measurements.md#vad-rescue-gpu) of `scripts/founder-measure.sh`.

#### Extra speech pass (experimental)

`--vad-extra firered` (`Config.vad_extra`, also a [benchmark](benchmarks/bench.md) option) is **off by default and experimental**; the web interface does not use it, and `--vad-extra` knows only the value `firered`. It is a second source of speech spans for the same [lost lines](known-limitations.md#missing-lines-in-fast-fight-heavy-scenes) as the [rescue pass](#rescue-pass-experimental), but with a different detector: FireRedVAD (the `fireredvad` package, in the `rocm`, `rocm-gfx110x` and `cuda` extras, see the [AMD](install-rocm.md) and [NVIDIA](install-cuda.md) guides) runs on the **CPU** over the whole audio, and its speech spans, cut into windows of at most 30 s, replace the lower Silero threshold of the rescue pass. Like it, the option needs the VAD (it is rejected with `--no-vad`).

- **Which spans are decoded:** FireRedVAD spans are clipped at the skipped opening and ending, and then go through the same selection as the rescue pass: a span that overlaps a first-pass window (or a rescue span) by more than 0.1 s, or that is shorter than `vad_min_speech_ms`, is not decoded. No `vad_pad_ms` padding is added.
- **Which text is kept:** the same drop rule as the rescue pass, on both backends, through the same code: drop when `avg_logprob < -0.7` or `no_speech_prob > 0.3`, then the [hallucination filter](#hallucination-filter), and the `transformers` backend scores each extra window as a whole after decoding ([details](#rescue-pass-experimental)). The kept segments are merged by start time into the first-pass segments, which are not changed.
- **With `--vad-rescue-threshold`:** the two options combine. Both passes run in the same model load, the extra spans that coincide with a rescue span are decoded once (the rescue span wins), and each pass keeps its text under the same rule. With only one of them, or neither, the other pass is not run; with `--vad-extra` off, FireRedVAD is neither imported nor called and the output equals the one without it.
- **Cost and install:** the extra pass adds one CPU run of FireRedVAD over the audio and the decode of the extra windows. The weights (about 2.4 MB) are fetched on first use from Hugging Face, or ahead with `uv run pewpew-syncro-fetch-models --cue-events --only-cue-events`. The benchmark report counts spans found, extra windows decoded and segments kept (`extra_found`, `extra_spans`, `extra_segments`) and names the pass in its VAD line.

```bash
uv run --extra rocm pewpew-syncro video.mkv --vad-extra firered
```

**Measured on the CPU, not confirmed on the GPU, and not better than the default.** On the five clips of the CPU run (`best`, `transformers`, without the local-only `dbz-goku-vs-vegeta`) the pass recovered one lost line of `priest-of-darkness-fight-1936` (speech false-drop 0.333 to 0.167, 2 of 6 to 1 of 6), but the CER rose, and 5 of the 7 speech lines it added overlap no reference cue. So the default stays off. The figures, the blocks and the verdict are in the [VAD sweep](benchmarks/vad-sweep.md#extra-speech-pass-fireredvad-experimental); the GPU part [`vad-extra-firered-gpu`](benchmarks/open-measurements.md#vad-extra-firered-gpu) is open and nothing waits for it.

### Hallucination filter

After recognition, on both backends, the transcribe step cleans the segments before translation:

- A phrase repeated three or more times in a row inside a segment is collapsed to one copy. The phrase must be at least two characters long, contain something other than digits and number separators (`,` `.` `，` `．`) and not be a single repeated character, so numbers (`2000`, `1,000,000,000`) and drawn-out sounds (`ドドドド`, `ーーー`) stay.
- A segment with the same text as the previous kept segment, starting within 2.5 s of its end, is dropped.
- A segment that only holds a known Whisper outro hallucination (`ご視聴ありがとうございました`, `チャンネル登録` and a few similar) is dropped.

Texts are compared without whitespace and punctuation. [Vocalizations](#vocalizations) are never changed or dropped. The counts of dropped and shortened segments are in `AsrStats`; the [benchmark](benchmarks/bench.md) report prints them per clip.

### VRAM on 16 GB cards

The default batch sizes (4 for `best`, 8 for `fast`, both greedy) were measured to stay under the 8 GiB bar: recognition peaked at 6.46 GiB for `best` and 3.83 GiB for `fast`, while `best` at 8 took 8.89 GiB ([measurements](benchmarks/presets.md#batch-size-gpu)). They are the largest measured sizes below about 7 GiB with the CER judged unchanged within noise. For `fast` that was a [closer call](benchmarks/presets.md#chosen-batch-sizes): its total CER was 0.532 at 8 against 0.520 at 2. A [repeat](benchmarks/presets.md#batch-size-2-against-the-preset-sizes-2026-12-07) with the newer code gave 0.333 at 8 against 0.330 at 2 (`best`: 0.345 at both 4 and 2), so the sizes stay; the same setting repeated gave the same CER. `--asr-batch-size 2` restores the earlier setting and needs less VRAM (2.99 GiB for `fast`, 5.37 GiB for `best`). The runs used the `transformers` backend on a 16 GB AMD card; an 8 GB card, CUDA and `ctranslate2` are not measured. The fp16 Whisper model takes about 3 GB for `best` and the decoder cache grows with beams times batch size, so lower `--asr-batch-size` when you raise `--asr-beams`; `--asr-beams 5 --asr-batch-size 1` on `best` peaked at 6.21 GiB ([measured](benchmarks/presets.md#more-beams-at-batch-1)), at no clear quality gain. If transcription runs out of GPU memory, the transcribe step keeps the loaded model, halves the batch size automatically down to 1 (for example 8, 4, 2, 1) and decodes all spans again, on both ASR backends. It then logs a warning that names the size that worked; pass it as `--asr-batch-size` to avoid the failed attempts. The job fails with the [GPU out-of-memory error](#troubleshooting) only if batch size 1 also runs out of memory. Running out of memory while loading the model is not retried: the job fails at once with the same error. Whisper is released before the translation model is loaded, so the two never share the card.

Models that Ollama still keeps in VRAM take room from Whisper. Before the steps start, the pipeline asks Ollama (`/api/ps`) and logs one warning that names each model with its VRAM in GiB and the fix, `ollama stop <model>`. A resident model that is the configured translation model is unloaded automatically (the translation loads it again); other models are never unloaded. The check never fails a job: when Ollama cannot be asked or a model cannot be unloaded, the run goes on. The benchmark runs the check outside its measured steps.

```bash
uv run --extra rocm pewpew-syncro video.mkv --asr-beams 5 --asr-batch-size 1
```

#### Expandable segments

There is no allocator default: `pewpew-syncro`, `pewpew-syncro-web` and `pewpew-syncro-bench` set no option of PyTorch's caching allocator. To set one, such as expandable segments, use `PYTORCH_ALLOC_CONF` (or `PYTORCH_CUDA_ALLOC_CONF` / `PYTORCH_HIP_ALLOC_CONF`) in your environment; your value reaches PyTorch unchanged, and the benchmark report lists these variables under its environment variables. For example, to turn expandable segments off explicitly:

```bash
PYTORCH_ALLOC_CONF=expandable_segments:False uv run --extra rocm pewpew-syncro video.mkv
```

An earlier default that enabled expandable segments was removed because it crashed the transcribe step on ROCm (AMD Radeon RX 9070, `HSA_STATUS_ERROR_EXCEPTION` in `index_elementwise_kernel`). With `expandable_segments:False` the runs of both presets went through ([`best`](benchmarks/bench_best_20261205.md), [`fast`](benchmarks/bench_fast_20261205.md)).

- **ROCm:** do not set `expandable_segments:True`.
- **CUDA:** not measured. The [CUDA notes](https://github.com/pytorch/pytorch/blob/v2.15.0/docs/source/notes/cuda.md) of the pinned torch 2.15.0 document `expandable_segments` as experimental.

## Models

`pewpew-syncro-fetch-models` downloads the Whisper models of both presets for every installed ASR backend (the ctranslate2 ones only with the `cuda` extra) and runs `ollama pull` for both translation models. It prints one line per model, keeps going when one fails and exits with 1 then. Silero VAD ships inside the `silero-vad` package. After it, runs are offline for Whisper: the pipeline and the benchmark load it from the local Hugging Face cache and never download. When a model is missing they fail before any work with `Whisper model '<id>' is not downloaded` and a fix: `run pewpew-syncro-fetch-models` for a preset model, otherwise the download command for that repository and a pointer to this section (see **ASR** below). The hosts the download needs are listed in the install guides ([CUDA](install-cuda.md#network-access-during-setup), [ROCm](install-rocm.md#network-access-during-setup)).

- **ASR:** any Hugging Face Whisper checkpoint, for example `openai/whisper-large-v3-turbo` (about 1.6x faster, slightly worse) or `kotoba-tech/kotoba-whisper-v2.2`. `--asr-model` takes the repository id (with the `/`) or a local model directory; a size name such as `medium` is rejected, and only the [`ctranslate2` backend](#asr-backend) also knows `large-v3` and `large-v3-turbo`. A value that can only be a path (it starts with `.`, `/` or `~`, ends with `/` or has more than one `/`) must be an existing directory. The program does not expand `~`; write `--asr-model ~/model` (a space, no quotes) so that the shell does. The presets' models come from `pewpew-syncro-fetch-models`; any other checkpoint must be downloaded once with `uv run --extra <extra> python -c "from huggingface_hub import snapshot_download; snapshot_download('<id>', allow_patterns=['*.json', '*.txt', 'model.safetensors', 'model-*.safetensors'])"`, because runs do not download. The patterns skip the other weight formats of a repository; leave them out for a checkpoint without safetensors weights. For a CTranslate2 repository (`--asr-backend ctranslate2`) use `['config.json', 'preprocessor_config.json', 'model.bin', 'tokenizer.json', 'vocabulary.*']`.
- **Translation:** any Ollama tag you pulled, for example `gemma4:12b` or `qwen3:14b`. Run `ollama pull <tag>` first. `qwen3.5:9b` (`best`) and `translategemma:4b` (`fast`) are the defaults; models other than `translategemma` get a prompt that asks for numbered lines. When the model does not return the expected numbered lines for a batch, the batch is retried once as two halves, then line by line; each step logs a warning. The counts are in the [benchmark report](benchmarks/bench.md#translation-counts).

```bash
ollama pull qwen3:14b
uv run --extra rocm pewpew-syncro video.mkv --translation-model qwen3:14b
```

### Translation context

`--translation-context N` (`Config.translation_context`, also a [benchmark](benchmarks/bench.md) option) passes the N lines before a request to the translation model. The default is `0` for both presets: no earlier lines are sent. N must not be negative. The web interface always uses the default.

`--translation-context-mode` (`Config.translation_context_mode`, also a benchmark option) chooses what is sent for these lines; it has no effect with N `0`:

- `translated` (default): each line with the translation it got, as `japanese = translation` below `Previous lines (already translated, do not repeat):`.
- `source`: only the Japanese lines, below `Previous lines (for context only, do not translate):`.

In both modes only the lines of the request are numbered and translated.

It is off because in the measurements of 2026-12-03 3 lines in `translated` mode scored a lower total chrF than off (`best` 54.61 against 55.90, `fast` 51.40 against 51.90), and with them `best` made a visible error on `humanity-balloons-1937` ("Augenschmuck" for a blind person). 3 lines in `source` mode (2026-12-05) did not beat off either (`best` 55.58 against 55.90, `fast` 51.87 against 51.90), and `best` made the same error with them. The GPU run of 2026-12-07 (3 lines in `translated` mode) gave the same result: `best` 56.2 against 57.3 off, `fast` 51.5 against 51.8, at the same runtime. Off does not reach the 56.82 of `best` with the earlier code, which numbered the preceding Japanese lines along with each batch; that is not the `source` mode. Set N above 0 to measure again: [benchmarks/translation-context.md](benchmarks/translation-context.md#gpu-run).

### Larger translation model

`translategemma:12b` is opt-in. Its weights are 8.1 GB, and the GPU run of 2026-12-07 measured 7.50 GiB of VRAM for it in the translate step at the configured context of 4096 tokens, with no CPU offload, so it fits the 8 GiB bar with 0.5 GiB to spare (on a 15.9 GiB card; a real 8 GB card is not measured, and other programs on the card can push it into CPU offload, see below). It is not a preset because `qwen3.5:9b` translates better (chrF 57.3 against 53.8) with 5.22 GiB, and `translategemma:4b` needs 2.68 GiB for 2.0 chrF less. Pull it and select it with `--translation-model`, which replaces the model of either preset:

```bash
ollama pull translategemma:12b
uv run --extra rocm pewpew-syncro video.mkv --translation-model translategemma:12b
```

Measurements and the comparison with the defaults: [benchmarks/translation-models.md](benchmarks/translation-models.md).

### Translation model and CPU offload

A translation model that does not fit into the free VRAM is run partly on the CPU by Ollama, and translation becomes very slow. After the first batch the translate step asks Ollama (`/api/ps`) and, when part of the model is not in VRAM, logs one warning per run:

```text
Ollama runs '<model>' partly on the CPU (<in VRAM> GiB of <total> GiB in VRAM), so translation is slow. Use --preset fast or close other GPU programs.
```

The warning does not stop the job, and a failed query is ignored. To fix it, run with `--preset fast` (the smaller translation model), pick a smaller `--translation-model`, or close other programs that use the GPU. The [benchmark](benchmarks/bench.md#ollama-cpu-offload) flags the same case as `offload`.

## Glossary

`--glossary FILE` pins term translations (one `japanese = german` pair per line):

```bash
uv run --extra rocm pewpew-syncro video.mkv --glossary glossary.txt
```

Format, entry selection and prompt budget: [features/glossary.md](features/glossary.md).

## Series

A series keeps a glossary, a character register and name and term suggestions across episodes. `--series NAME` uses the series with that name from the library file given by `--library` (default `library.sqlite3` in the current directory):

```bash
uv run --extra rocm pewpew-syncro video.mkv --series "My Show" --library web-jobs/library.sqlite3
```

- **Storage:** one SQLite file. The web server keeps it at `<jobs-dir>/library.sqlite3` (`web-jobs/library.sqlite3` by default). The command line never creates it or a series: create and edit series in the [web interface](web.md#series-library), then point `--library` at that file. A missing file, an unknown name or a name used by several series stops the run before any step.
- **Translation:** the series glossary is merged with `--glossary` (the series wins) and the register notes are added to the prompt, see [features/glossary.md](features/glossary.md#series).
- **Suggestions:** the `suggest` step stores new names and terms as pending suggestions; confirm or reject them in the web interface. A failure of this step is only logged.

To add the characters of a list file as pending suggestions, run `pewpew-syncro --import-characters cast.tsv --series "My Show" --library web-jobs/library.sqlite3`. The format is described in [features/glossary.md](features/glossary.md#character-list-import); an example is [characters.example.tsv](features/characters.example.tsv). The option needs `--series` and no video, reads the file offline and prints how many suggestions were added. Nothing reaches the register until you confirm the suggestions in the web interface. A bad row stops the import with its position and adds nothing.

Speakers and voices are not part of the series library yet.

## Skipping opening and ending

Songs would produce wrong subtitles, so the opening and ending are kept out of speech recognition and translation. Speech spans are cut at the ranges before recognition (a piece left by a cut that is shorter than 0.25 s is dropped), and a segment whose middle lies inside a range is dropped before translation. Audio and video stay unchanged: the `.wav` and the `.mkv` are the full length and the subtitle times are the times of the episode.

The ranges come from three sources; per kind (opening, ending) only the best source that found something is used, in the order **manual > chapter > auto**:

| Source | Where it comes from |
| --- | --- |
| `manual` | `--opening START-END` and `--ending START-END` |
| `chapter` | Chapter titles of the video |
| `auto` | Music that recurs in other episodes of the series |

**Manual.** `START-END` is two times in seconds or `mm:ss` (also `h:mm:ss`), the start before the end, for example `--opening 0:05-1:35` or `--ending 1330-1420`. Each option is optional and sets only its own kind.

```bash
uv run --extra rocm pewpew-syncro video.mkv --opening 0:05-1:35 --ending 22:10-23:40
```

**Chapter.** The chapters are read with the ffmpeg from the uv install. A chapter is an opening or ending when its whole title, case-insensitive and with an optional number (`OP1`, `Ending 2`), is one of:

| Kind | Titles |
| --- | --- |
| opening | `OP`, `Opening`, `Intro`, `Introduction`, `Opening Theme`, `Opening Credits`, `オープニング` |
| ending | `ED`, `Ending`, `Outro`, `Credits`, `End Credits`, `Ending Theme`, `Ending Credits`, `Closing`, `エンディング` |

Other titles such as `Prologue`, `Part A` or `Preview` are ignored. Without chapters nothing is detected; if ffmpeg cannot read the video, a warning is logged.

**Auto.** It needs `--series` ([Series](#series)) and at least two episodes of the same series, because it looks for music that occurs in more than one of them. The first and last 4 minutes of each episode's audio get a compact fingerprint (numpy only, no extra package) that is stored in the series library. Music of 55 to 120 s that also occurs in the same part of one of the last 4 other episodes becomes the opening (start of the episode) or ending (end). The first episode of a series finds nothing; the fingerprints are stored for every episode, also when a manual or chapter range is used, and episodes shorter than 8 minutes are not analysed.

The ranges used are printed at the end (`Skipped opening: 5-95 s (manual)`) and are in `skip_ranges` of the job in the [web interface](web.md#use). Further detectors can be passed to `Pipeline(detectors=...)`.

## Vocalizations

Shouts, gasps and laughs would get invented subtitle text, so they are not translated and not written to the `.srt` files. After recognition each segment gets a `kind`, `speech` or `vocalization`, from the recognised text alone (`vocalization.classify`, no extra model). A segment can only be a vocalization when, apart from spaces and common punctuation (`…`, `、`, `！`, `〜` and similar), it is at least two characters of kana and nothing else. It then is one, at any length, if it is:

- a run of the vowel `あ`, `う` or `お` (`あー`, `ああっ`),
- a run of another single kana that occurs at least three times, such as a laugh (`ははは`),
- a known interjection (`くっ`, `うわ`, `ぐあ`, `はぁ`, `きゃあ`, `ふん` and similar), also stretched (`うわあああ…っ`).

Everything else stays speech: any kanji, other scripts, a single mora, ordinary words (also `いい` or `ええ`) and any text with a question mark (`はぁ？` is "Huh?", not a gasp).

The recognised segments (`Segment.kind`, `PipelineContext.segments`) keep their `kind`. Translation, [glossary suggestions](features/glossary.md) and the `.srt` files use only the `speech` segments, so a vocalization is neither translated nor written to the subtitle file. A missed or wrong classification costs one line, not the transcript. Data without a `kind` is speech. The web job view does not show the kind. How well the rule works on a clip is measured by the [vocalization benchmark](benchmarks/vocalizations.md).

## Voice separation

`--separate-voice` (`Config.separate_voice`, **off by default**) splits the audio track of the source language into two stems with BandIt Plus: the voice (the speech) and the background (music and effects mixed). The stems are written next to the subtitles, see [Outputs](#outputs). The step runs after the video is muxed, so a failure of the separation leaves the subtitles and the `.mkv` written. The command then prints the `Subtitles:` and `Video:` lines as after a successful run (no stem lines), then `Error:` with the reason on stderr, and still exits with code 1; the web interface instead ends the job as done, see [Web interface](web.md#job-cards). A second step, `add_background_track`, then adds the background to the `.mkv` as an extra audio track, see [Outputs](#outputs).

**ASR and VAD are not changed.** They still run on the original mix (`video.wav`); the stems are made separately, from the same audio track as chosen by [Audio track](#audio-track). The stems do not change the subtitles. The web interface offers it as an opt-in checkbox with a select for the model, see [web.md](web.md#use).

**Alignment with the video.** Both stems start at t=0 of the video, like the video itself, so they can be laid over it as they are. Some files hold an audio track that starts after the video (for example 0.5 s in); the step reads the start of the audio and of the video from their first frames and pads the start of the track with silence by that difference before the separation. Audio that starts with the video or earlier is not changed. After the separation each stem is compared with the extracted track: a stem that is longer or shorter by more than one video frame (from the video's frame rate, 1/24 s if it is not known) fails the run with an error that names the stem and both lengths, and no stem is written. The subtitles match it too: the 16 kHz WAV that the ASR and the VAD read is padded with the same silence by the same offset (the start is read from the same audio stream that is extracted), so the subtitle times, the skip ranges and the chapter times are all in video time. A file whose audio starts with the video or earlier is extracted as before.

**Long tracks are separated in parts.** The worker extracts the track once and loads the model once, then separates it in parts of 300 s that overlap by 5 s (`PART_SECONDS` and `OVERLAP_SECONDS` in `separation_worker.py`; not options). Each part starts 295 s after the previous one. Both stems are appended to their files as the parts come, and in each overlap the two parts are joined with a linear crossfade (the weight of the new part rises from 0 to 1 over the 5 s), so there is no jump in level at a seam and no gap or repeat. A track of up to 300 s is one part, handled as a single model call. Only one part (plus the overlap) is held in RAM at a time, so the peak RAM of the worker depends on the size of a part and stays about flat as the track gets longer, instead of growing with the length of the episode. Measured on the CPU with a synthetic signal: 1.96 GiB for a 60 s track, 2.79 GiB for 299 s (one part) and 3.18 GiB for 610 s (three parts), so doubling the audio from one part to three added 0.39 GiB; longer tracks than three parts were not measured ([details](research/voice-separation-trial.md#peak-ram-with-parts-cpu)). The length of the stems and the alignment check above apply to the whole track as before. The [seam comparison](benchmarks/bench.md#seam-comparison) of the separation bench has been run on six clips with BandIt Plus (2026-12-07, parts of 45 s, not 300 s; a second run of 2026-12-15 with `bandit-v2-multi` on seven clips is in [section 9 of the evaluation](benchmarks/separation-parts-eval.md#9-founder-gpu-run-of-2026-12-15-bandit-v2-and-overlord) and its [block](benchmarks/bench_separation-bandit-v2_20261215.md)). In the BandIt Plus run the three quality values moved by at most 0.008 (leakage), 0.3 dB (RMS) and 0.8 dB (loss) and 18 of 19 seams differ by 0.0912 or less in the largest sample difference, one by 0.3497 ([evaluation](benchmarks/separation-parts-eval.md#3-seams-parted-run-against-the-one-part-run)). Parts of 300 s were not exercised, no whole episode was separated in parts yet, and whether the seams can be heard is **pending**: nobody has listened ([listening pointers](benchmarks/bench.md#listening-pointers-pending)).

**Install the separation extra first.** The model package `msst` needs torch below 2.12, while the app's extras use torch 2.15.0, so the two cannot share an environment. The step runs the model in a worker process of its own environment, `.venv-separation` in the repository root, which you create once with the extra for your GPU. Run it in the repository root; it does not touch `.venv`:

```bash
UV_PROJECT_ENVIRONMENT=.venv-separation uv sync --extra separation-rocm   # AMD, see install-rocm.md
UV_PROJECT_ENVIRONMENT=.venv-separation uv sync --extra separation-cuda   # NVIDIA, see install-cuda.md
UV_PROJECT_ENVIRONMENT=.venv-separation uv sync --extra separation-cpu    # no GPU: slow
```

Then run the app as before, with the app's own extra:

```bash
uv run --extra rocm pewpew-syncro video.mkv --separate-voice
```

The extra of the separation is taken from the torch of the app's environment (`+rocm` gives `rocm`, `+cpu` gives `cpu`, any other build gives `cuda`; without torch, `cpu`). `--separation-extra rocm|cuda|cpu` sets it explicitly; `cpu` runs the model on the CPU, any other value needs a GPU that torch in `.venv-separation` can see. Install steps and package versions: [AMD](install-rocm.md#optional-voice-separation) and [NVIDIA](install-cuda.md#optional-voice-separation).

**Model files, downloaded on first use.** The checkpoint `model_bandit_plus_dnr_sdr_11.47.chpt` and its config `config_dnr_bandit_bsrnn_multi_mus64.yaml` come from release `v.1.0.3` of Music-Source-Separation-Training on GitHub and are kept in `$XDG_CACHE_HOME/pewpew-syncro/bandit-plus/` (default `~/.cache/pewpew-syncro/bandit-plus/`). The release publishes no checksums, so the program checks each file against a SHA-256 recorded in the [trial](research/voice-separation-trial.md#3-weights-and-config) (files as downloaded on 2026-12-05). A download goes to a `.part` file and is moved into place only when the sum matches; on a mismatch or a network error it is removed and the run fails with an error. A cached file with a wrong sum is deleted and downloaded again. The hosts are `github.com` and `release-assets.githubusercontent.com`. The release states no licence for them; they are the authors' non-commercial weights, see the licence warning below.

**Licence warning: the BandIt Plus weights are non-commercial.** The authors publish their checkpoints under CC BY-NC 4.0 (Zenodo record 10160698), and the downloaded file is a repackaged copy of one of them; the release it comes from states no licence of its own. Use `--separate-voice` only for non-commercial purposes, credit the authors (Watcharasupat et al.), do not redistribute the weights, and do not use the stems commercially without the authors' permission. The authors' own checkpoint has the same licence, so it is no substitute. The licensed alternative is Demucs `htdemucs_ft` (MIT per the Demucs repository), which the app does not offer yet. Sources and caveats: [Licences](research/voice-separation-trial.md#licences) and [license.md](license.md).

**Checked before any work.** Right after the ffmpeg check, and before the ASR and Ollama checks, the run looks for `.venv-separation/bin/python` with `msst` and fetches and verifies the model files. A missing extra fails the run at once with `Error:` (no traceback) and the exact command to run, and exit code 1:

```text
Error: Voice separation is not installed: <repository>/.venv-separation has no msst.
Fix: in the repository root run `UV_PROJECT_ENVIRONMENT=.venv-separation uv sync --extra separation-rocm`; ...
```

The command names the extra that fits your torch (or `--separation-extra`). Network and checksum problems also show up at this point, before the speech recognition.

**Bandit v2 `multi` (opt-in).** `--separation-model bandit-v2-multi` separates with Bandit v2 `multi` instead of BandIt Plus; the stems, file names and format are the same (voice is its `speech` stem, background is `music` plus `sfx`), the same `separation-*` extras serve both, and the default stays `bandit-plus`. Its weights are not fetched by a run: the check fails before any work with the command to run, `uv run pewpew-syncro-fetch-models --separation-model bandit-v2-multi --only-separation`. That command downloads the 447 MB checkpoint from `zenodo.org` and a 2 kB config from `raw.githubusercontent.com` (pinned to a commit of the MSST repository), checks both by SHA-256 and stores them in `~/.cache/pewpew-syncro/bandit-v2-multi/`, next to the `bandit-plus` folder; without `--only-separation` it also fetches the Whisper and Ollama models. On the first run the worker converts the training checkpoint into a model-only file next to it (read with `weights_only=True`, so no pickled code runs). Choices: `bandit-plus` (default) and `bandit-v2-multi`; the same option exists on `pewpew-syncro-bench` (`--separation`, or `--episode --separate-voice`) and `pewpew-syncro-fetch-models`, and the web interface offers it as the select **Separation model** ([web.md](web.md#separation-model)). The weights are CC BY-SA 4.0 (BandIt Plus: CC BY-NC 4.0); licence, source and feasibility: [voice separation trial](research/voice-separation-trial.md#bandit-v2-multi-feasibility-and-licence). **Measured on the GPU** (founder run of 2026-12-15 on the RX 9070, `--inference-batch-size 1`): [bench_separation-bandit-v2_20261215.md](benchmarks/bench_separation-bandit-v2_20261215.md) holds runtime, peak VRAM and voice leakage of `bandit-v2-multi` per clip. Peak VRAM was 1.30 GiB reserved (0.98 GiB allocated) on every clip, the wall time 53.8 to 55.0 s per film clip of 150.0 s except 104.6 s for `priest-of-darkness-fight-1936`, and the leakage on the five 1936 films 0.072 to 0.264 except 0.602 for `sisters-gion-quiet-1936` (same block, one clip group; the built clip, `dbz-goku-vs-vegeta` and the four Overlord clips are kept apart, with BandIt Plus next to it, in [section 9 of the evaluation](benchmarks/separation-parts-eval.md#9-founder-gpu-run-of-2026-12-15-bandit-v2-and-overlord); the Overlord blocks are [BandIt Plus](benchmarks/bench_separation-overlord_20261215.md) and [Bandit v2](benchmarks/bench_separation-overlord-bandit-v2_20261215.md)). The judge is Silero, which does not hear shouts, so the leakage of a shout cue says nothing, and nobody has listened (the listening sheet is empty): the quality is not rated and BandIt Plus stays the default. **Still open:** the peak VRAM with the pinned 8 chunks (not run), the listening verdict, the BandIt Plus per-cue-kind rows on `dbz-goku-vs-vegeta` (that block is Bandit v2 only), and the CER and chrF of the Overlord clips (that run crashed with a `ModuleNotFoundError` from transformers). A CPU check on 30 s windows of the five public clips (before the GPU run) found that Bandit v2 puts more of the speech into its `speech` stem than BandIt Plus on two of the four clips where BandIt Plus fails, at about 1.3 times the CPU time and 9.7 to 11.2 GiB of RAM per window: [per-stem values](benchmarks/separation-parts-eval.md#8-bandit-v2-multi-per-stem-on-30-s-windows-cpu). That RAM peak comes from the 8 chunks the model runs per forward pass; the bench tools and the worker take an opt-in `--inference-batch-size N` (a positive whole number, `pewpew-syncro-bench --separation --inference-batch-size 1`, or `pewpew-syncro-bench --episode FILE --separate-voice --inference-batch-size 1`) that runs fewer at a time: on the CPU 1 chunk gave 2.2 GiB of RAM (not VRAM) with the same stems up to rounding and about 6 to 13 % more time ([measurements](benchmarks/separation-parts-eval.md#memory-peak-of-bandit-v2-multi-ram-on-the-cpu)). Unset, nothing changes; the command line does not set it for the pipeline step, and a web job with `bandit-v2-multi` passes `--inference-batch-size 1` (the value of the GPU run below; a web job with BandIt Plus passes none, see [web.md](web.md#separation-model)). On the GPU the run of 2026-12-15 used 1 chunk and peaked at 1.30 GiB VRAM reserved ([block](benchmarks/bench_separation-bandit-v2_20261215.md)); the peak with the pinned 8 chunks was not run and stays open ([`separation-clips-bandit-v2`](benchmarks/open-measurements.md#separation-clips-bandit-v2)).

**Runtime and memory, reported by the step.** After the stems are written, the step shows what the separation cost, measured inside its worker process: the total wall time of the worker, split into the ffmpeg extraction (with the alignment padding), the model run (loading included) and the joining of the parts (summing music and effects into the background, crossfading and writing the stems); the peak VRAM that torch reserved and allocated, in GiB (`n/a` on the CPU, where there is none); and the peak RAM of the worker process. The same line is written to the log and printed by the command after the stem paths, for example:

```text
Voice separation: 63.7 s (extract 0.2 s, model 61.8 s, mix 0.2 s), peak VRAM 0.97 GiB reserved / 0.71 GiB allocated, peak RAM 2.88 GiB
```

(The figures in the example are those of the clip `dbz-goku-vs-vegeta` (195.3 s) in the [run of 2026-12-07](benchmarks/bench_separation_20261207.md), one part; the three phases add up to 62.2 s of the 63.7 s total.) The worker hands them to the step as one JSON line, the last line of its output. If the line is missing or unreadable the step only logs a warning and prints no figures; the stems are written and the run does not fail. `pewpew-syncro-bench --episode FILE --separate-voice` (optionally `--separation-extra`) adds the step to the [episode run](benchmarks/bench.md#episode-runs): the step appears in the step table as usual, and the report gets a `voice separation (worker process ...)` table and the `separation` object in the episode's result JSON (`wall_seconds`, `extract_seconds`, `model_seconds`, `mix_seconds`, `peak_vram_reserved_gib`, `peak_vram_allocated_gib`, `peak_rss_gib`; `null` where unknown).

**Runtime and memory, measured (part-wise step).** From the founder's run of 2026-12-07 on the RX 9070 (`separation-rocm`, BandIt Plus, parts of 300 s with 5 s overlap), six clips of 150.0 s to 195.3 s, so one part each ([block](benchmarks/bench_separation_20261207.md), [evaluation](benchmarks/separation-parts-eval.md#1-stability-runtime-peak-vram-peak-ram)):

| Value | Measured |
| --- | --- |
| Wall time per clip | 52.3 to 63.7 s (model 50.9 to 61.75 s of it); 345.1 s for the six clips together, 945.4 s of audio |
| Peak VRAM | 0.97 GiB reserved on every clip (0.71 GiB allocated), well within 8 GiB |
| Peak RAM of the worker | 2.79 to 2.88 GiB; the maximum is the 195.3 s clip |

**Not measured yet:** a whole 24-minute episode in 5 parts of 300 s (runtime, peak VRAM and RAM): the founder's run of 2026-12-15 tried an episode, but its block is `CRASHED` in step `transcribe` (`ModuleNotFoundError` from transformers) and holds no separation result ([block](benchmarks/bench_separation-episode_20261215.md)), so these values are open ([open-measurements.md](benchmarks/open-measurements.md#separation-episode)); the earlier whole-file figures below must not be read as the step's cost. The seams were measured only with parts of 45 s. The separation quality has not been rated: the listening verdict is **pending** ([pointers](benchmarks/bench.md#listening-pointers-pending)). To measure an episode, run `scripts/bench-separation.sh --episode FILE` ([docs](benchmarks/bench.md#separation-script)).

> **History: old whole-file figures (not the current step).** Before the worker separated in parts, the trial separated a whole file in one go. On the RX 9070 (`separation-rocm`, torch 2.11.0+rocm7.2) a whole 24-minute episode (1422.14 s of audio) took 394.62 s (about 6.6 min, 3.6 times faster than real time), with a peak of 0.97 GiB VRAM reserved (0.71 GiB allocated) and 10.26 GiB peak host RAM. They stay as history only: the RAM grew with the length of the track, which parts avoid, and the time covers the model run but not the extraction and mixing. Whole output: [bench_separation-episode_20261206.md](benchmarks/bench_separation-episode_20261206.md); details: [trial](research/voice-separation-trial.md#whole-episode-run).

### Voice-stem warning

Right after the stems are written, the step checks whether the voice stem holds any speech and warns if it does not: `voice separation removed little or no speech on this file`.

**What is computed.** The RMS of the voice stem relative to the RMS of the original audio track (the one the speech recognition used), in dB, taken only inside the cues of this run's source-language subtitles (`video.ja.srt`). 0 dB means the voice stem is as loud as the original there; a silent voice stem gives -120 dB (the floor). The two files are read in blocks on the CPU, so nothing is loaded whole; there is no model and no VRAM. The check was not timed separately. The logic is the one of the bench value `voice_rms_in_cues_db` ([bench.md](benchmarks/bench.md#reference-based-values)), which uses the same code.

**Threshold.** The warning is set when the value is below **-20 dB**; exactly -20 dB or higher gives none. The figures behind it are existing measurements of BandIt Plus on the CPU ([per-stem table, section 6](benchmarks/separation-parts-eval.md#6-per-stem-check-on-30-s-windows-cpu)): the failed separations had the voice stem at -103.1 dB (`sisters-gion-quiet-1936`) and -48.0 dB (`priest-of-darkness-fight-1936`), the working ones at -1.7 dB (`mr-thank-you-1936`) and -0.9 dB (the built clip, [kept block](benchmarks/bench_separation-built-cpu_20261213.md), column `voice_dB`). -20 dB lies in the large gap between them; it is not tuned on more data.

**Where it shows.**

| Place | What you see |
| --- | --- |
| Log | A warning line with the sentence and the value, for example `... (voice stem -60.0 dB of the original inside the cues).` |
| Command line | After the `Voice separation:` line of the summary: `Warning: voice separation removed little or no speech on this file` |
| Web interface | On the `done` card, a red box `Warning: voice separation removed little or no speech on this file`, see [web.md](web.md#job-cards) |
| Job JSON | In the `separation` object: `voice_rms_in_cues_db` (the value in dB, `null` when not computed) and `voice_warning` (the sentence, `null` when there is no warning) |

**A warning only.** The job stays `done`, the stems, the subtitles and the `.mkv` are written as usual and stay available, and the exit code of the command stays 0.

**No value, no warning.** Without cues in the source subtitles, without `--separate-voice`, or when the check fails for any reason (for example the stem and the original track differ in length by more than 1 s), no value is stored and no warning is shown; a failed check only writes an info line to the log. If the worker's figures were unreadable, the value is not stored either, so the command line, the web card and the JSON show nothing; only the log line is written. A job record saved before the check existed has neither field and loads as before.

**What it does not catch.** It catches a voice stem that is nearly silent in the cues, not a partial failure. In the same table the voice stem of `humanity-balloons-1937` is at -4.1 dB and that of `sisters-gion-1936` at -5.8 dB, yet the Silero share of the cue time in it is 0.467 of 0.827 and 0.312 of 0.953 in the mix: much of the speech sits in another stem. Such a stem is only 4 to 6 dB below the original, so it raises no warning. A missing warning therefore does not show that the separation is good; the quality has not been rated ([listening verdict pending](benchmarks/bench.md#listening-pointers-pending)).

## Outputs

For `video.mkv` and the defaults, in `output/`:

| File | Content |
| --- | --- |
| `video.wav` | 16 kHz mono audio used for recognition |
| `video.ja.srt` | Japanese transcript (at most 2 lines of 16 characters, read at 7 characters per second), without vocalizations and skip ranges, named after `--source-lang`; written before the translation, so it is there even if that fails |
| `video.de.srt` | Translated subtitles (at most 2 lines of 42 characters, read at 17 characters per second) |
| `video.de.mkv` | The source streams, copied, plus the new subtitles as a track tagged with the target language; with `--separate-voice` also the [background track](#background-track) |
| `video.ja.voice.wav` | Only with [`--separate-voice`](#voice-separation): the speech stem of the source-language audio track, named after `--source-lang` |
| `video.ja.background.wav` | Only with `--separate-voice`: music and effects of that track mixed (32-bit float WAV) |

The tool prints the paths of the `.srt` and the `.mkv` when it finishes, and with `--separate-voice` also `Voice stem: ...` and `Background stem: ...`.

### Background track

With `--separate-voice` (in the web interface: **Separate voice**) the `.mkv` gets one more audio track with the background stem, so the dub-free music and effects can be played with the video without extra files. The step `add_background_track` adds it right after the separation; the WAV stems stay next to the `.mkv` unchanged.

| Property | Value |
| --- | --- |
| Codec | FLAC, 24-bit |
| Title | `Background (no voice)` |
| Language | the source language, as the other tracks are tagged (`jpn` for `ja`) |
| Default | no, so normal playback is unchanged: the original audio stays the default track |
| Position | after the existing audio tracks, so with one original track it is the second audio track |

All other streams (video, audio, subtitles, attachments) are copied as they were, with their default flags. The `.mkv` is rewritten through a temporary file next to it that replaces it only when ffmpeg succeeded. If the remux fails (ffmpeg error, missing stem), the temporary file is removed, the subtitle `.mkv` is kept as it was, a warning `Could not add the background track to ...` is logged with the reason, and the run goes on: the stems are still written and the job still counts as done. Without `--separate-voice`, or when the separation fails, nothing is remuxed.

To listen to it, switch the audio track in the player:

- **mpv:** press `#` to cycle through the audio tracks, or start with `--aid=2` (the second audio track, for a file with one original track).
- **VLC:** menu **Audio > Audio Track**, then pick `Background (no voice)`.

The track holds the separated background only, as good as the separation model made it; the separation quality has not been rated yet.

The `.mkv` keeps every video, audio and subtitle track of the source and its attachments (such as the fonts of ASS subtitles), copied without re-encoding. The new track is the first subtitle track and the only one flagged as default; other flags such as `forced` stay. Matroska cannot hold every subtitle format:

- `mov_text` (the usual `.mp4` subtitles) is converted to SRT.
- ASS/SSA, SRT, WebVTT, PGS, VobSub, DVB, HDMV text and ARIB subtitles are copied.
- Any other format (for example TTML) is left out with a warning.

Cover art attached to the source ends up as an extra video track.

The line length and reading speed follow the language of each file: 16 characters and 7 characters per second for `ja`, 42 and 17 for any other language. Japanese is wrapped by character count, preferably after `。、！？!?` or a closing bracket. In both `.srt` files cues never overlap, and a cue that is shorter than 1 s or would be read faster than its reading speed is extended into the gap before the next cue. The extension keeps 0.08 s before the next cue, never makes a cue longer than 7 s and never shortens or moves one, so a cue followed closely by the next one can stay shorter than 1 s. A cue also ends no later than 7 s after its start, or after the time its text takes to read at the file's reading speed if that is longer, so a short line recognised over a long silence does not stay on screen through it. Text that needs more than 7 s keeps up to its reading time; two full lines in either layout above need less. A recognised line that is split into several cues shares its time between them by text length, and the limit applies to each cue. Only where recognised lines overlap is a cue cut at the next start, or, if that would leave less than 0.2 s, the next one starts later. The benchmark metrics use the raw recognised segments and are not affected.

## Web interface

To upload videos in a browser instead, run `uv run --extra rocm pewpew-syncro-web`; see [web.md](web.md).

## Benchmark clips

To fetch the licensed Japanese test clips, run `uv run --extra rocm pewpew-syncro-fetch-clips` (it copies the five ready-cut clips from the checkout in under a second, no film download); see [benchmarks/clips.md](benchmarks/clips.md). To measure quality, runtime and VRAM of the pipeline on them, run `uv run --extra rocm pewpew-syncro-bench`; see [benchmarks/bench.md](benchmarks/bench.md).

## Licenses

The project is GPL-3.0-or-later. The licenses of the dependencies and models, including the proprietary NVIDIA libraries and the Gemma terms, are in [license.md](license.md).

## Troubleshooting

Errors print `Error:`, the problem, a `Fix:` line and the pages to read, and the exit code is 1. No work is done when a check fails.

| Message | Cause and fix |
| --- | --- |
| `No ffmpeg binary found` | The bundled ffmpeg is missing. Run `uv sync --extra <extra>` (see the install guide), or set `IMAGEIO_FFMPEG_EXE` to a system ffmpeg. |
| `ffmpeg at ... does not run` | The binary is broken or not executable. Set `IMAGEIO_FFMPEG_EXE` to a working ffmpeg. |
| `Ollama is not installed` | Install Ollama (step 3 of the install guide), then run `ollama serve`. |
| `Ollama is installed but not reachable at ...` | Start it with `ollama serve` or `systemctl start ollama`. If it listens elsewhere, set `OLLAMA_HOST`. |
| `Could not list Ollama models` | Restart Ollama. |
| `'...' is neither a Whisper repository id nor a local model directory` | `--asr-model` got a value without `/` that is neither an existing directory nor a path (see the next row), such as the size name `medium`. Pass a repository id (`openai/whisper-medium`, on `ctranslate2` `Systran/faster-whisper-medium`) and download it once (see [Models](#models)). |
| `'...' looks like a path, but is not an existing directory` | `--asr-model` got a path (it starts with `.`, `/` or `~`, ends with `/` or has more than one `/`) that is no directory: a typo, a relative path from another working directory, a file, or a `~` the shell did not expand. Pass an existing model directory or a repository id (see [Models](#models)). |
| `Whisper model '...' is not downloaded` | For a preset model run `pewpew-syncro-fetch-models`; it downloads only the models of both presets. For any other `--asr-model` the `Fix:` line gives the `snapshot_download` command with the repository id and the file patterns of the backend and points to [Models](#models); replace `<extra>` with your extra and run it once. A relative directory with one `/`, such as `models/mine`, reads like a repository id and gets this message when it does not exist. |
| `Ollama model '...' is not available` | Run `ollama pull <model>` with the tag from the message. |
| `The GPU ran out of memory in the transcribe step (model ..., preset ..., batch size ...)` | Whisper did not fit the card (CUDA and ROCm, both ASR backends). During transcription the batch size is first halved automatically down to 1, with a warning that names the size that worked (see [VRAM on 16 GB cards](#vram-on-16-gb-cards)); the job fails only if batch size 1 also runs out of memory. Running out of memory while loading the model is not retried. The message names the configured batch size. Run with `--preset fast` (smaller model; not named when the preset is already `fast`) or close other programs that use the GPU. After a failure while decoding with more than 1 beam (both presets use 1), the message also names `--asr-beams 1`. The web interface shows the same message on the failed job. |
| `Ollama runs '...' partly on the CPU (... GiB of ... GiB in VRAM), so translation is slow.` | A warning, not an error: the translation model does not fit into the free VRAM. Run with `--preset fast` or close other programs that use the GPU (see [Translation model and CPU offload](#translation-model-and-cpu-offload)). |
| `Ollama could not translate with '...' (HTTP ...): ...` | Ollama rejected the request; the text after the colon is Ollama's own error. For a memory error (for example `model requires more system memory`) run with `--preset fast` or free GPU memory used by other programs (see [Translation model and CPU offload](#translation-model-and-cpu-offload)). The same message appears on a failed web job and in the `failed` entry of the benchmark. |
| `Ollama at ... did not answer the request for '...' (batch of ... lines, timeout 600 s): ...` | The connection failed or the answer took longer than the timeout. Check that `ollama serve` is running; with `--preset fast` the model answers faster. |
| `Could not unload '...' from Ollama` | A warning, not an error: the translation model may stay in VRAM. Run `ollama stop <model>`. |
| `Voice separation is not installed: ... has no msst.` | `--separate-voice` was given but `.venv-separation` is missing or has no `msst`. Run the command in the `Fix:` line in the repository root (see [Voice separation](#voice-separation)). |
| `Could not download the voice separation file ...` / `The downloaded voice separation file ... is corrupt` | The model download failed or its SHA-256 did not match; the file was not kept. Check that `github.com` and `release-assets.githubusercontent.com` are reachable and run again. |
| `Voice separation failed with exit code ...` | The worker failed; the last lines of its output follow. The subtitles and the `.mkv` are already written and their paths are printed before the error; the exit code stays 1. `torch sees no GPU` means the separation extra has no usable GPU: use `--separation-extra cpu` with the `separation-cpu` environment. |
| `Input video not found` | The path is wrong. |
| `No GPU available, running speech recognition on the CPU` | torch has no GPU build or no GPU is visible. Run `uv sync --extra <extra>` and repeat the verification in the install guide. |
