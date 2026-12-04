# VAD sweep

Which speech lines the Silero VAD loses before Whisper sees them, for a grid of `vad_threshold` and `vad_pad_ms` ([Voice activity detection](../usage.md#voice-activity-detection)). Measured with `pewpew-syncro-bench --vad-only`, which runs ffmpeg and the VAD on the CPU, without Whisper or Ollama. The last section compares [ASR with and without VAD on the CPU](#cpu-int8-asr-with-and-without-vad).

**Only one of the two annotated clips ran.** `dbz-goku-vs-vegeta` was skipped because its local, copyrighted video was not available ([clips.md](clips.md)). There are no numbers for it here. Everything below rests on `priest-of-darkness-fight-1936`: 150 s, 12 annotated cues (6 speech, 6 vocalization), an [unchecked machine draft](vocalizations.md#sources-of-the-current-annotation) with 11 cues flagged ambiguous.

## Setup

| | |
| --- | --- |
| Date | 2026-12-03 |
| Commit | `1b3a43c` |
| Machine | CPU only (Intel i5-14600KF, 14 cores, 20 threads), Linux 7.3.3; `CUDA_VISIBLE_DEVICES=""` |
| Software | Python 3.14.10 (a pip virtual environment, not the Python 3.12 of `pyproject.toml`), torch 2.15.0+cpu, silero-vad 6.3, ffmpeg 9.0.2 from imageio-ffmpeg |
| Clip | Fetched with `pewpew-syncro-fetch-clips --only priest-of-darkness-fight-1936` (source checksums verified) |
| Runs | One |

The sweep, as the project runs it:

```bash
uv run --extra rocm pewpew-syncro-bench --vad-only --clips dbz-goku-vs-vegeta priest-of-darkness-fight-1936 \
  --vad-threshold 0.2 0.3 0.35 0.4 0.5 --vad-pad-ms 30 100 200 300   # or --extra rocm-gfx110x, --extra cuda
```

## Grid: `priest-of-darkness-fight-1936`

"Without span" counts the cues that no VAD span overlaps, so Whisper cannot produce text for them. A cue with a span can still end up without text. `span s` is the summed length of all spans, and the last column is its difference to the current default 0.5 / 30.

| Threshold | Pad (ms) | Cues without span (of 12) | Speech without span (of 6) | Vocalizations without span (of 6) | Spans | Span s | Against 0.5 / 30 (s) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0.2 | 30 | 5 | 1 | 4 | 19 | 30.6 | +18.4 |
| 0.2 | 100 | 5 | 1 | 4 | 19 | 33.1 | +20.9 |
| 0.2 | 200 | 5 | 1 | 4 | 19 | 36.6 | +24.4 |
| 0.2 | 300 | 5 | 1 | 4 | 19 | 39.2 | +27.0 |
| 0.3 | 30 | 6 | 2 | 4 | 19 | 19.7 | +7.5 |
| 0.3 | 100 | 6 | 2 | 4 | 19 | 22.1 | +9.9 |
| 0.3 | 200 | 6 | 2 | 4 | 19 | 25.5 | +13.3 |
| 0.3 | 300 | 6 | 2 | 4 | 19 | 28.6 | +16.4 |
| 0.35 | 30 | 7 | 2 | 5 | 16 | 17.0 | +4.8 |
| 0.35 | 100 | 7 | 2 | 5 | 16 | 19.2 | +7.0 |
| 0.35 | 200 | 7 | 2 | 5 | 16 | 22.1 | +9.9 |
| 0.35 | 300 | 7 | 2 | 5 | 16 | 24.7 | +12.5 |
| 0.4 | 30 | 7 | 2 | 5 | 18 | 15.0 | +2.8 |
| 0.4 | 100 | 7 | 2 | 5 | 18 | 17.4 | +5.2 |
| 0.4 | 200 | 7 | 2 | 5 | 18 | 20.5 | +8.3 |
| 0.4 | 300 | 7 | 2 | 5 | 18 | 23.4 | +11.2 |
| **0.5** | **30** | **7** | **2** | **5** | **16** | **12.2** | **0 (current default)** |
| 0.5 | 100 | 7 | 2 | 5 | 16 | 14.9 | +2.7 |
| 0.5 | 200 | 7 | 2 | 5 | 16 | 17.8 | +5.6 |
| 0.5 | 300 | 7 | 2 | 5 | 16 | 20.3 | +8.1 |

At 0.5 / 30 the counts of cues, speech lines and vocalizations without a span (7, 2, 5) equal the counts without ASR text of this clip in both presets of the [GPU report block](bench_result.md).

## Findings

- **Padding recovered no cue.** At every threshold, 30 to 300 ms give the same counts and only add span time.
- **Only 0.2 recovers a speech line:** cue 3 (`おいおい！こいつ…`, ambiguous). At 0.3 the one cue recovered against 0.5 is the call `よっ！` (cue 12, annotated as an ambiguous vocalization).
- **Cue 6 (`やろう！`), the only cue not flagged ambiguous, has no span anywhere in the grid.**
- **Most of the added time at 0.2 is outside the annotated cues.** Overlap of the spans with the cues and with the `not_transcribed` ranges of the clip's `metadata.json` (passages nobody could read), computed from the same spans with a one-off script that is not part of the bench:

| Threshold / pad | Span s | Inside annotated cues | In `not_transcribed` ranges only | In neither |
| --- | --- | --- | --- | --- |
| 0.5 / 30 | 12.2 | 6.4 | 3.7 | 2.1 |
| 0.3 / 30 | 19.7 | 9.1 | 7.4 | 3.2 |
| 0.2 / 30 | 30.6 | 12.9 | 10.6 | 7.1 |

## Proposed default (to be confirmed by one GPU run)

**`vad_threshold = 0.2`, `vad_pad_ms = 30`.** Not applied: `Config` still has 0.5 / 30.

| | 0.5 / 30 | 0.2 / 30 |
| --- | --- | --- |
| Span seconds (of 150 s of audio) | 12.2 | 30.6 (**+18.4 s**, 2.5 times) |
| Spans (one Whisper input each) | 16 | 19 |
| Cues without span | 7 of 12 | 5 of 12 |
| Speech lines without span | 2 of 6 | 1 of 6 |
| Vocalizations without span | 5 of 6 | 4 of 6 |

**The evidence is weak.** The gain is one ambiguous speech line and one vocalization on one clip with an unchecked annotation. 0.2 is also the lowest value of the grid. The extra span time may be quiet speech or noise on which Whisper writes text that is not there; the sweep cannot tell. A recovered vocalization is not a gain by itself, because it then has to be dropped by the vocalization rule.

## Confirm on a GPU

Run both settings on the same commit, with the Goku-vs-Vegeta video in its clip folder:

```bash
uv run --extra rocm pewpew-syncro-bench --clips dbz-goku-vs-vegeta priest-of-darkness-fight-1936 --preset best \
  --output benchmarks/results/vad-050.json
uv run --extra rocm pewpew-syncro-bench --clips dbz-goku-vs-vegeta priest-of-darkness-fight-1936 --preset best \
  --vad-threshold 0.2 --vad-pad-ms 30 --output benchmarks/results/vad-020.json
# NVIDIA: --extra cuda
```

The 0.5 / 30 run is the baseline; the 0.2 / 30 run is the one that decides. Take the proposal only if:

- the speech false-drop rate of the `asr` source falls and no clip loses speech lines it had before,
- the added segments in the `ja.srt` of the [subtitle folder](bench.md#subtitle-files) are speech when listened to, not text invented on noise,
- CER and the transcribe runtime do not get clearly worse.

Run the CPU sweep above on `dbz-goku-vs-vegeta` as well: it has more cues (24) and may favour another setting.

## CPU int8: ASR with and without VAD

**CPU int8 numbers. They are not comparable in absolute terms to the GPU baseline** ([GPU report block](bench_result.md), [presets.md](presets.md#results-gpu)): another backend (`ctranslate2` instead of `transformers`), int8 weights, no GPU. With the batch size 8 of the `fast` preset, `ctranslate2` also runs without the hallucination guards and the temperature fallback ([usage.md](../usage.md#batch-size-on-ctranslate2)). Read only VAD against `--no-vad` within this section. `dbz-goku-vs-vegeta` was not run.

| | |
| --- | --- |
| Date | 2026-12-04 |
| Commit | `c3148df` |
| Machine | CPU only (Intel i5-14600KF, 14 cores, 20 threads), Linux 7.3.3; `CUDA_VISIBLE_DEVICES=""`; not an idle machine |
| Software | Python 3.14.10 (a pip virtual environment, not the Python 3.12 of `pyproject.toml`), torch 2.15.0+cpu, faster-whisper 1.2.1, ctranslate2 4.9.1, silero-vad 6.3, transformers 5.24.1, ffmpeg 9.0.2 from imageio-ffmpeg |
| Model | `fast` preset: Whisper large-v3-turbo (`mobiuslabsgmbh/faster-whisper-large-v3-turbo`), int8, beams 1, batch size 8; CPU threads left at the faster-whisper default (4) |
| VAD run | Defaults: threshold 0.5, pad 30 ms |
| Clips | The five [fetched clips](clips.md#clips), 750 s of audio, source checksums verified |
| Runs | Two of each mode, alternating |

### Commands

As run, in the pip environment with the packages above (options for the media and result folders left out):

```bash
export PYTHONPATH=src CUDA_VISIBLE_DEVICES="" HF_HUB_DISABLE_XET=1
python -m pewpew_syncro.benchmarks.fetch
python -c "from huggingface_hub import snapshot_download; from pewpew_syncro.fetch import allow_patterns; snapshot_download('mobiuslabsgmbh/faster-whisper-large-v3-turbo', allow_patterns=allow_patterns('ctranslate2'))"
CLIPS="humanity-balloons-1937 mr-thank-you-1936 priest-of-darkness-fight-1936 sisters-gion-1936 sisters-gion-quiet-1936"
python -m pewpew_syncro.benchmarks.bench --asr-only --asr-backend ctranslate2 --preset fast --clips $CLIPS
python -m pewpew_syncro.benchmarks.bench --asr-only --asr-backend ctranslate2 --preset fast --clips $CLIPS --no-vad
python -m pewpew_syncro.benchmarks.bench --vad-only --clips $CLIPS   # span counts and span seconds
```

`python -m pewpew_syncro.benchmarks.bench` is `pewpew-syncro-bench`.

### CER

Against `ja.srt`, lower is better; the difference is `--no-vad` minus VAD. Both runs of a mode wrote identical subtitle files, so CER and the counts below did not vary.

| Clip | VAD | `--no-vad` | Difference |
| --- | --- | --- | --- |
| humanity-balloons-1937 | 0.618 | 0.639 | +0.021 |
| mr-thank-you-1936 | 0.324 | 0.259 | -0.065 |
| priest-of-darkness-fight-1936 | 1.323 | 1.581 | +0.258 |
| sisters-gion-1936 | 0.419 | 0.330 | -0.089 |
| sisters-gion-quiet-1936 | 0.953 | 0.890 | -0.064 |
| TOTAL | 0.553 | 0.515 | -0.039 |

### False-drop and cues without text

The [speech false-drop rate](vocalizations.md) needs a `vocalizations.tsv`, which of these five clips only `priest-of-darkness-fight-1936` has. For the other four there is **no false-drop figure**; the nearest measure is the number of `ja.srt` cues that no ASR segment overlaps.

| `priest-of-darkness-fight-1936` (source `asr`) | VAD | `--no-vad` |
| --- | --- | --- |
| Speech false-drop rate | 0.50 (3 of 6) | 0.00 (0 of 6) |
| Speech lines without ASR text | 3 of 6 | 0 of 6 |
| Vocalization recall | 0.83 (5 of 6) | 0.67 (4 of 6) |
| Vocalizations without ASR text | 5 of 6 | 2 of 6 |

| Clip | Cues without segment, VAD | Cues without segment, `--no-vad` |
| --- | --- | --- |
| humanity-balloons-1937 | 1 of 27 | 1 of 27 |
| mr-thank-you-1936 | 1 of 24 | 1 of 24 |
| priest-of-darkness-fight-1936 | 8 of 12 | 2 of 12 |
| sisters-gion-1936 | 0 of 57 | 1 of 57 |
| sisters-gion-quiet-1936 | 0 of 18 | 0 of 18 |
| TOTAL | 10 of 138 | 5 of 138 |

By [cause](bench.md#unmatched-cues-by-cause), the 10 with VAD are 7 without a VAD span (all in the fight clip), 2 with an empty span and 1 with text outside the cue; all 5 with `--no-vad` are text outside the cue. The hallucination filter dropped 17 and shortened 6 segments with VAD, 4 and 3 with `--no-vad`.

### Decoded seconds

`asr_decode_seconds` (without model load), run 1 / run 2. Spans are the Whisper inputs; with `--no-vad` every clip is 5 windows covering 150 s.

| Clip | Spans, VAD | Span s, VAD | Decode s, VAD | Decode s, `--no-vad` | VAD / `--no-vad` |
| --- | --- | --- | --- | --- | --- |
| humanity-balloons-1937 | 45 | 78.2 | 193.3 / 191.1 | 24.1 / 24.0 | 8.0 / 8.0 |
| mr-thank-you-1936 | 37 | 49.1 | 317.3 / 158.7 | 22.5 / 22.7 | 14.1 / 7.0 |
| priest-of-darkness-fight-1936 | 16 | 12.2 | 88.0 / 70.4 | 23.9 / 24.2 | 3.7 / 2.9 |
| sisters-gion-1936 | 68 | 93.6 | 309.8 / 292.9 | 25.6 / 25.6 | 12.1 / 11.5 |
| sisters-gion-quiet-1936 | 35 | 51.5 | 151.1 / 153.9 | 25.4 / 24.9 | 5.9 / 6.2 |
| TOTAL | 201 | 284.6 | 1059.5 / 867.0 | 121.5 / 121.3 | 8.7 / 7.1 |

### Reading these results

- **`--no-vad` decoded 7 to 9 times faster in total**, although it passes on 750 s of audio instead of 284.6 s. The batched path of faster-whisper pads every span to a 30 s window, so the time follows the number of spans (201 against 25): in run 2 each clip took about 4.2 to 4.4 s per span with VAD. This is a property of this path and says nothing about the runtime on the GPU or with `transformers`.
- **Runtimes with VAD vary between runs** (`mr-thank-you-1936`: 317 s and 159 s). The load average reached about 11 during the first VAD run and was about 5 to 6 at the end of the second, above the 4 threads of the bench, so other work shared the machine.
- **CER is lower without VAD on three clips and in total, higher on two**, by far the most on the fight clip, whose reference leaves out long unreadable passages.
- **The false-drop of 0 without VAD does not mean the lines were recognised.** Any overlapping speech segment counts, and the `--no-vad` output of the fight clip has long runs of `あ` and one segment over the whole last 30 s window, while its CER is worse. Six speech lines of one unchecked annotation are also too few for a rate.
- The references are unchecked machine drafts ([clips.md](clips.md#open-points)). These runs do not decide the VAD default; the [GPU comparison](bench.md#vad-on-and-off-gpu-comparison) is still open.
