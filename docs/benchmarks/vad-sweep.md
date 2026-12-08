# VAD sweep

Which speech lines the Silero VAD loses before Whisper sees them, for a grid of `vad_threshold` and `vad_pad_ms` ([Voice activity detection](../usage.md#voice-activity-detection)). Measured with `pewpew-syncro-bench --vad-only`, which runs ffmpeg and the VAD on the CPU, without Whisper or Ollama. Five later sections compare [ASR with and without VAD](#cpu-int8-asr-with-and-without-vad), [merge gaps](#cpu-int8-merging-vad-spans), the [guards of the batched path](#cpu-int8-guards-on-the-batched-path), [VAD thresholds](#cpu-int8-vad-threshold) and [VAD padding](#cpu-int8-vad-padding) on the CPU. The last section runs the VAD on a [separated voice stem](#cpu-vad-on-the-separated-voice-stem). All sections before the merge gaps were measured without [span merging](../usage.md#merging-spans), except the [minimum speech duration](#cpu-vad-minimum-speech-duration), which shows both; `--vad-merge-gap-s 0` in the commands keeps it off. From now on the [bench CER](bench.md#cer) scores only speech segments. CER values here count all segments, vocalizations included, except those under [End to end: 100 against 250 ms](#end-to-end-100-against-250-ms), [Speech-only CER](#speech-only-cer), [With snapped segment edges](#with-snapped-segment-edges), [With splitting at silent gaps](#with-splitting-at-silent-gaps) and in the sections on the guards, the VAD thresholds and the VAD padding.

**Only one of the two annotated clips ran in the sweep.** `dbz-goku-vs-vegeta` was skipped because its local, copyrighted video was not available ([clips.md](clips.md)); its only numbers here are those on the [voice stem](#cpu-vad-on-the-separated-voice-stem). The grid and its findings rest on `priest-of-darkness-fight-1936`: 150 s, 12 annotated cues (6 speech, 6 vocalization), an [unchecked machine draft](vocalizations.md#sources-of-the-current-annotation) with 11 cues flagged ambiguous.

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
  --vad-threshold 0.2 0.3 0.35 0.4 0.5 --vad-pad-ms 30 100 200 300 --vad-merge-gap-s 0   # or --extra rocm-gfx110x, --extra cuda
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

## Proposal from the sweep (not taken)

The sweep alone pointed to `vad_threshold = 0.2` with `vad_pad_ms = 30`. The [end-to-end run](#cpu-int8-vad-threshold) did not support it, and [`Config` keeps 0.5 / 30](#decision-the-default-stays-vad_threshold--05).

| | 0.5 / 30 | 0.2 / 30 |
| --- | --- | --- |
| Span seconds (of 150 s of audio) | 12.2 | 30.6 (**+18.4 s**, 2.5 times) |
| Spans (one Whisper input each) | 16 | 19 |
| Cues without span | 7 of 12 | 5 of 12 |
| Speech lines without span | 2 of 6 | 1 of 6 |
| Vocalizations without span | 5 of 6 | 4 of 6 |

**The evidence of the sweep is weak.** The gain is one ambiguous speech line and one vocalization on one clip with an unchecked annotation. 0.2 is also the lowest value of the grid. The extra span time may be quiet speech or noise on which Whisper writes text that is not there; the sweep cannot tell. A recovered vocalization is not a gain by itself, because it then has to be dropped by the vocalization rule.

## CPU: VAD minimum speech duration

Silero drops speech shorter than [`vad_min_speech_ms`](../usage.md#voice-activity-detection) (default `250`). This VAD-only sweep compares 0, 100 and 250 ms at threshold 0.5 and pad 30 ms, without merging (gap `0`) and with the default merge gap of 1 s.

| | |
| --- | --- |
| Date | 2026-12-05 |
| Commit | `da924e9` |
| Machine | CPU only (Intel i5-14600KF, 14 cores, 20 threads), Linux 7.3.3; `CUDA_VISIBLE_DEVICES=""` |
| Software | Python 3.12.16 (a pip virtual environment, not uv), torch 2.15.0+cpu, silero-vad 6.3, ffmpeg 9.0.2 |
| Clips | The five public clips, cut by an earlier `pewpew-syncro-fetch-clips` run (source SHA-1 checked against `metadata.json`) |
| Missing | `dbz-goku-vs-vegeta`, skipped as not fetched: its local, copyrighted video was not available ([clips.md](clips.md)) |
| Runs | One |

The command (`$MEDIA` is the folder of the fetched clips):

```bash
CUDA_VISIBLE_DEVICES="" PYTHONPATH=src python -m pewpew_syncro.benchmarks.bench --vad-only \
  --vad-threshold 0.5 --vad-pad-ms 30 --vad-min-speech-ms 0 100 250 --vad-merge-gap-s 0 1 \
  --media "$MEDIA" --output benchmarks/results/vad-min-speech.json
```

The counts of cues and annotated lines without a span were the same with both merge gaps, so they appear once. Only `priest-of-darkness-fight-1936` has an annotation among the clips that ran, so the `TOTAL` of speech and vocalizations is that clip.

| Clip | Min speech (ms) | Cues without VAD span | Speech without span | Vocalizations without span | Spans, gap 0 | Span s, gap 0 | Spans, gap 1 | Span s, gap 1 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `humanity-balloons-1937` | 0 | 0 of 27 | n/a | n/a | 55 | 80.3 | 10 | 101.5 |
| `humanity-balloons-1937` | 100 | 0 of 27 | n/a | n/a | 52 | 79.9 | 10 | 100.7 |
| `humanity-balloons-1937` | **250** | 0 of 27 | n/a | n/a | 45 | 78.2 | 11 | 94.2 |
| `mr-thank-you-1936` | 0 | 0 of 24 | n/a | n/a | 43 | 50.1 | 13 | 66.4 |
| `mr-thank-you-1936` | 100 | 0 of 24 | n/a | n/a | 40 | 49.7 | 13 | 64.5 |
| `mr-thank-you-1936` | **250** | 0 of 24 | n/a | n/a | 37 | 49.1 | 13 | 61.7 |
| `priest-of-darkness-fight-1936` | 0 | 6 of 12 | 1 of 6 | 5 of 6 | 25 | 14.0 | 9 | 21.6 |
| `priest-of-darkness-fight-1936` | 100 | 6 of 12 | 1 of 6 | 5 of 6 | 22 | 13.6 | 8 | 20.4 |
| `priest-of-darkness-fight-1936` | **250** | 7 of 12 | 2 of 6 | 5 of 6 | 16 | 12.2 | 8 | 16.2 |
| `sisters-gion-1936` | 0 | 0 of 57 | n/a | n/a | 69 | 93.7 | 10 | 125.1 |
| `sisters-gion-1936` | 100 | 0 of 57 | n/a | n/a | 68 | 93.6 | 10 | 124.6 |
| `sisters-gion-1936` | **250** | 0 of 57 | n/a | n/a | 68 | 93.6 | 10 | 124.6 |
| `sisters-gion-quiet-1936` | 0 | 0 of 18 | n/a | n/a | 37 | 52.0 | 13 | 63.7 |
| `sisters-gion-quiet-1936` | 100 | 0 of 18 | n/a | n/a | 37 | 52.0 | 13 | 63.7 |
| `sisters-gion-quiet-1936` | **250** | 0 of 18 | n/a | n/a | 35 | 51.5 | 12 | 63.5 |
| TOTAL | 0 | 6 of 138 | 1 of 6 | 5 of 6 | 229 | 290.1 | 55 | 378.3 |
| TOTAL | 100 | 6 of 138 | 1 of 6 | 5 of 6 | 219 | 288.8 | 54 | 373.9 |
| TOTAL | **250** | 7 of 138 | 2 of 6 | 5 of 6 | 201 | 284.6 | 54 | 360.2 |

**Causes.** A VAD-only run can only find the cause [`no VAD span`](bench.md#unmatched-cues-by-cause); `span, empty text` and `text, unmatched` need Whisper and were not measured. A one-off script (not part of the bench) listed the cues of the fight clip from the same settings:

| Min speech (ms) | Cues of `priest-of-darkness-fight-1936` without a span |
| --- | --- |
| 0 and 100 | 1 `はぁっ`, 2 `ああ`, 6 `やろう！`, 7 `ん`, 8 `うわっ`, 12 `よっ！` |
| 250 | the same six and 3 `おいおい！こいつ…` |

**Does a value below 250 recover cues?** Yes, but only one:

- **Cue 3 (`おいおい！こいつ…`, speech, ambiguous) gets a span at 100 and at 0.** That span is 25.1 to 25.2 s, about 0.1 s of a cue from 22.4 to 26.0 s. Any overlap counts, and the sweep does not show whether Whisper writes the line from it.
- **`やろう！` (cue 6) is not recovered:** it has no span at 250, 100 or 0, so the minimum duration is not what loses it. The same holds for the five vocalizations without a span.
- **The other four clips had no cue without a span** at any of the three values, so they had nothing to recover.
- **Whisper gets more audio.** Against 250, the total span time grows by 4.2 s (100) and 5.5 s (0) without merging, and by 13.7 s and 18.1 s with the 1 s merge gap, whose windows include the gaps they bridge.

The gain rests on one ambiguous line of an [unchecked annotation](vocalizations.md#sources-of-the-current-annotation). The [end-to-end run](#end-to-end-100-against-250-ms) below measured what Whisper makes of the added audio, and the default [stays `250`](#decision-the-default-stays-vad_min_speech_ms--250).

### End to end: 100 against 250 ms

ASR with `vad_min_speech_ms` 250 (the default) and 100. 100 is the value run against the default because it recovers the same cue as 0 and passes on less audio; **0 was not run end to end.** **CPU int8 numbers from the `ctranslate2` backend, not comparable in absolute terms to the GPU baseline** ([GPU report block](bench_result.md), [presets.md](presets.md#results-gpu)). `dbz-goku-vs-vegeta` was not run: its local, copyrighted video was not available ([clips.md](clips.md)).

| | |
| --- | --- |
| Date | 2026-12-05 |
| Commit | `4cf73f2` |
| Machine | CPU only (Intel i5-14600KF, 14 cores, 20 threads), Linux 7.3.3; `CUDA_VISIBLE_DEVICES=""`; not an idle machine (1-minute load average 1.2 before the first run, 4.7 to 5.6 between the runs and after the last) |
| Software | Python 3.12.16 (a pip virtual environment, not uv), torch 2.15.0+cpu, faster-whisper 1.2.1, ctranslate2 4.9.1, silero-vad 6.3, transformers 5.24.1, ffmpeg 9.0.2 from imageio-ffmpeg 0.8.2 |
| Model | `fast` preset: Whisper large-v3-turbo, int8, beams 1, batch size 8 |
| Other settings | Defaults: threshold 0.5, pad 30 ms, merge gap 1 s, no re-decoding, no splitting at silent gaps |
| Clips | The five [fetched clips](clips.md#clips), 750 s of audio, cut from an earlier download of their sources (SHA-1 and SHA-256 of the sources checked again) |
| Runs | Four, two per value, in the order 250, 100, 100, 250. Both passes of a value wrote identical subtitle files |

Run from the repository root (options for the media and result folders left out):

```bash
export PYTHONPATH=src CUDA_VISIBLE_DEVICES="" HF_HUB_DISABLE_XET=1 HF_HUB_OFFLINE=1
CLIPS="humanity-balloons-1937 mr-thank-you-1936 priest-of-darkness-fight-1936 sisters-gion-1936 sisters-gion-quiet-1936"
for MS in 250 100 100 250; do
  python -m pewpew_syncro.benchmarks.bench --asr-only --asr-backend ctranslate2 --preset fast --clips $CLIPS --vad-min-speech-ms $MS
done
```

CER is the [speech-only](bench.md#cer) CER. The `TOTAL` of the bench leaves out the two clips [not comparable on CER](clips.md#not-comparable-on-cer). The CER over all five clips, the basis of the [threshold section](#cpu-int8-vad-threshold), was computed with a one-off script, not part of the bench, from the saved subtitle files; the same script reproduced every per-clip CER and the bench `TOTAL` of all four runs. False-drop and vocalization recall (source `asr`) come from `priest-of-darkness-fight-1936`.

| `vad_min_speech_ms` | 250 | 100 | 100 | 250 |
| --- | --- | --- | --- | --- |
| Run | 1 | 2 | 3 | 4 |
| CER, all five clips | 0.4227 | 0.4442 | 0.4442 | 0.4227 |
| CER, bench `TOTAL` (three clips) | 0.3203 | 0.3164 | 0.3164 | 0.3203 |
| Speech false-drop rate | 0.50 (3 of 6) | 0.17 (1 of 6) | 0.17 (1 of 6) | 0.50 (3 of 6) |
| Speech lines without any ASR text | 3 | 1 | 1 | 3 |
| Vocalization recall | 0.83 (5 of 6) | 0.83 (5 of 6) | 0.83 (5 of 6) | 0.83 (5 of 6) |
| Unmatched cues (of 138) | 11 | 9 | 9 | 11 |
| `no_vad_span` | 7 | 6 | 6 | 7 |
| `empty_span` | 1 | 0 | 0 | 1 |
| `text_unmatched` | 3 | 3 | 3 | 3 |
| Segments dropped / shortened by the filter | 8 / 3 | 6 / 2 | 6 / 2 | 8 / 3 |
| Decode s, total | 250.5 | 246.0 | 243.4 | 244.5 |
| Start deviation, mean / max (s) | 0.72 / 5.85 | 0.76 / 5.85 | 0.76 / 5.85 | 0.72 / 5.85 |
| End deviation, mean / max (s) | 0.73 / 5.09 | 0.76 / 5.09 | 0.76 / 5.09 | 0.73 / 5.09 |

No run dropped a span as silence or decoded one again.

Per clip, with the causes as `no_vad_span` / `empty_span` / `text_unmatched` and `asr_decode_seconds` (without model load) as pass 1 / pass 2:

| Clip | CER 250 | CER 100 | Causes 250 | Causes 100 | Decode s, 250 | Decode s, 100 |
| --- | --- | --- | --- | --- | --- | --- |
| humanity-balloons-1937 | 0.4172 | 0.4024 | 0 / 0 / 1 | 0 / 0 / 1 | 50.2 / 49.5 | 47.2 / 46.5 |
| mr-thank-you-1936 | 0.2470 | 0.2470 | 0 / 0 / 1 | 0 / 0 / 1 | 57.8 / 58.0 | 56.5 / 56.0 |
| priest-of-darkness-fight-1936 | 1.4032 | 1.7742 | 7 / 1 / 0 | 6 / 0 / 0 | 37.8 / 36.8 | 36.3 / 35.3 |
| sisters-gion-1936 | 0.3036 | 0.3036 | 0 / 0 / 0 | 0 / 0 / 0 | 48.3 / 46.8 | 47.0 / 46.2 |
| sisters-gion-quiet-1936 | 0.8093 | 0.8559 | 0 / 0 / 1 | 0 / 0 / 1 | 56.4 / 53.5 | 59.1 / 59.4 |
| TOTAL decode s | | | | | 250.5 / 244.5 | 246.0 / 243.4 |

- **The two speech lines that gain text do not gain their words** (subtitle files compared with the references by a one-off script). Cue 3 of the fight clip, `おいおい！こいつ…`, which now has a VAD span, gets `はい` (25.1 to 25.2 s). Cue 9, `ここで消えた！`, which had a span without text at 250, gets `おわり` (112.3 to 112.6 s). `やろう！` still has no segment. The lower false-drop counts any overlapping speech segment.
- **The fight clip gets more text:** 19 instead of 12 segments and 136 instead of 101 characters of speech, against a reference of 62. Its CER rises by 0.37. The quiet clip gains one segment, `ありがとうございました。` in 0.2 s (22.6 to 22.8 s), and its CER rises by 0.05.
- **`humanity-balloons-1937` is the only clip that improves,** by 0.015, and alone accounts for the lower bench `TOTAL`.
- **Decode time did not rise;** the number of [windows](#cpu-vad-minimum-speech-duration) at the 1 s merge gap is 54 for both values.

#### Decision: the default stays `vad_min_speech_ms = 250`

The rule: lower the value only if the speech-only CER does not rise. **It rises over all five clips, from 0.4227 to 0.4442 in both passes,** and on the fight clip, the only one with a cue to recover, from 1.4032 to 1.7742.

The bench `TOTAL` alone would read the other way (0.3203 to 0.3164). It does not decide here, because it leaves out the fight clip, where the recovered cue is, and the quiet clip, the two clips on which the CER rises. Their references are unreliable, so the size of the rise is weak evidence too. But nothing shows a gain on them either: the new text on the two speech lines does not match the references.

Limits of this evidence: only the `ctranslate2` backend on a CPU was run, not `transformers` (the default backend) or a GPU; 0 and values between 100 and 250 were not run end to end; the references are unchecked machine drafts ([clips.md](clips.md#open-points)) and nobody listened to the audio. `Config.vad_min_speech_ms` is unchanged.

## CPU int8: ASR with and without VAD

**CPU int8 numbers. They are not comparable in absolute terms to the GPU baseline** ([GPU report block](bench_result.md), [presets.md](presets.md#results-gpu)): another backend (`ctranslate2` instead of `transformers`), int8 weights, no GPU. At the batch size 8 of the `fast` preset, `ctranslate2` then ran without the hallucination guards and the temperature fallback; it now [drops silence, and applies the other guards and the fallback with `--asr-redecode`](../usage.md#batch-size-on-ctranslate2), and the runs of this section were not repeated ([before and after](#cpu-int8-guards-on-the-batched-path)). Read only VAD against `--no-vad` within this section. `dbz-goku-vs-vegeta` was not run.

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

In the pip environment with the packages above (options for the media and result folders left out):

```bash
export PYTHONPATH=src CUDA_VISIBLE_DEVICES="" HF_HUB_DISABLE_XET=1
python -m pewpew_syncro.benchmarks.fetch
python -c "from huggingface_hub import snapshot_download; from pewpew_syncro.fetch import allow_patterns; snapshot_download('mobiuslabsgmbh/faster-whisper-large-v3-turbo', allow_patterns=allow_patterns('ctranslate2'))"
CLIPS="humanity-balloons-1937 mr-thank-you-1936 priest-of-darkness-fight-1936 sisters-gion-1936 sisters-gion-quiet-1936"
python -m pewpew_syncro.benchmarks.bench --asr-only --asr-backend ctranslate2 --preset fast --clips $CLIPS --vad-merge-gap-s 0
python -m pewpew_syncro.benchmarks.bench --asr-only --asr-backend ctranslate2 --preset fast --clips $CLIPS --no-vad
python -m pewpew_syncro.benchmarks.bench --vad-only --clips $CLIPS --vad-merge-gap-s 0   # span counts and span seconds
```

`python -m pewpew_syncro.benchmarks.bench` is `pewpew-syncro-bench`.

### CER

Against `ja.srt`, lower is better; the difference is `--no-vad` minus VAD. Both runs of a mode wrote identical subtitle files, so CER and the counts below did not vary. These CPU int8 values count all segments; the bench now scores [speech segments only](#speech-only-cer).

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
- The references are unchecked machine drafts ([clips.md](clips.md#open-points)). These runs do not decide the VAD default; the [GPU comparison](bench.md#vad-on-and-off-gpu-comparison) does, and the default stays on. On the RX 9070 (`best`, `transformers`, `dbz-goku-vs-vegeta` and the fight clip; blocks [VAD on](bench_vad-on_20261207.md) and [VAD off](bench_vad-off_20261207.md)) the direction of the false-drop is the same as here, but the speed is the opposite: `--no-vad` took 147.8 s of ASR decode against 19.1 s, and the `dbz-goku-vs-vegeta` CER rose from 0.347 to 0.531. The false-drop fell from 0.227 (5 of 22 lines) to 0.091 (2 of 22), the vocalization recall from 0.929 to 0.571.

### Long vocalization runs: before and after (`--no-vad`)

The [vocalization rule](../usage.md#vocalizations) limited to 10 kana (before, `0d6a3ff`) against the rule without a length limit (after, `ee90685`), on `priest-of-darkness-fight-1936` only. The two source trees differ in `src/` only in `vocalization.py`. **CPU int8 numbers, not comparable in absolute terms to the GPU baseline.**

Same date, machine, model and clip as above, but Python 3.12.16 (a temporary virtual environment) and ffmpeg 9.0.2 from imageio-ffmpeg 0.8.2; torch, faster-whisper, ctranslate2 and transformers in the versions above. Load average about 2 to 5. The clip was cut from an earlier download of its source (checksum verified by the fetch command). Two runs of each, alternating.

```bash
export PYTHONPATH=src CUDA_VISIBLE_DEVICES="" HF_HUB_DISABLE_XET=1
python -m pewpew_syncro.benchmarks.fetch --only priest-of-darkness-fight-1936
python -c "from huggingface_hub import snapshot_download; from pewpew_syncro.fetch import allow_patterns; snapshot_download('mobiuslabsgmbh/faster-whisper-large-v3-turbo', allow_patterns=allow_patterns('ctranslate2'))"
MEDIA="$PWD/benchmarks/media" BEFORE="$(mktemp -d)"
git archive 0d6a3ff | tar -x -C "$BEFORE"
# once in "$BEFORE" (before) and once in the repository root (after)
python -m pewpew_syncro.benchmarks.bench --asr-only --asr-backend ctranslate2 --preset fast --clips priest-of-darkness-fight-1936 --no-vad --media "$MEDIA"
```

| | Before | After |
| --- | --- | --- |
| CER | 1.581 | 1.581 |
| Speech false-drop rate, source `asr` | 0.00 (0 of 6) | 0.00 (0 of 6) |
| Vocalization recall, source `asr` | 0.67 (4 of 6) | 0.67 (4 of 6) |
| Vocalizations without ASR text | 2 of 6 | 2 of 6 |
| Speech false-drop rate, source `reference` | 0.00 (0 of 6) | 0.00 (0 of 6) |
| Vocalization recall, source `reference` | 0.67 (4 of 6) | 0.67 (4 of 6) |
| Cues without segment | 2 of 12 | 2 of 12 |
| Decode s, run 1 / run 2 | 24.9 / 24.9 | 25.2 / 24.4 |

- **Nothing changed on this clip.** All four runs wrote the same `ja` subtitle file, and the CER equals the 1.581 of the table [above](#cer).
- **No segment changed its kind:** applying both versions of the rule to the 24 subtitle cues (a one-off script, not part of the bench) gives the same 11 vocalizations. The longest of them has 6 kana, so the old limit did not apply; the long runs of `あ` are many short consecutive segments. This clip therefore does not show the effect of the change.
- The CER of these runs cannot show it either: it counted all ASR segments, whatever their `kind`.

## CPU int8: merging VAD spans

[Span merging](../usage.md#merging-spans) off (`vad_merge_gap_s = 0`) against gaps of 1, 3 and 30 s, VAD on. **CPU int8 numbers. They are not comparable in absolute terms to the GPU baseline** ([GPU report block](bench_result.md), [presets.md](presets.md#results-gpu)), for the reasons given in the [section above](#cpu-int8-asr-with-and-without-vad); compare only the settings of this section with each other. `dbz-goku-vs-vegeta` was not run.

| | |
| --- | --- |
| Date | 2026-12-04 |
| Commit | `de9cbc1` |
| Machine | CPU only (Intel i5-14600KF, 14 cores, 20 threads), Linux 7.3.3; `CUDA_VISIBLE_DEVICES=""`; not an idle machine (load average about 3 to 8) |
| Software | Python 3.12.16 (a temporary virtual environment), torch 2.15.0+cpu, faster-whisper 1.2.1, ctranslate2 4.9.1, silero-vad 6.3, transformers 5.24.1, ffmpeg 9.0.2 from imageio-ffmpeg 0.8.2 |
| Model | `fast` preset: Whisper large-v3-turbo (`mobiuslabsgmbh/faster-whisper-large-v3-turbo`), int8, beams 1, batch size 8; CPU threads left at the faster-whisper default |
| VAD | Threshold 0.5, pad 30 ms |
| Clips | The five [fetched clips](clips.md#clips), 750 s of audio, source checksums verified |
| Runs | Two per setting, the second in reverse order. Both runs of a setting wrote identical subtitle files |

### Commands

Run from the repository root (options for the media and result folders left out):

```bash
export PYTHONPATH=src CUDA_VISIBLE_DEVICES="" HF_HUB_DISABLE_XET=1
python -m pewpew_syncro.benchmarks.fetch
python -c "from huggingface_hub import snapshot_download; from pewpew_syncro.fetch import allow_patterns; snapshot_download('mobiuslabsgmbh/faster-whisper-large-v3-turbo', allow_patterns=allow_patterns('ctranslate2'))"
CLIPS="humanity-balloons-1937 mr-thank-you-1936 priest-of-darkness-fight-1936 sisters-gion-1936 sisters-gion-quiet-1936"
python -m pewpew_syncro.benchmarks.bench --vad-only --clips $CLIPS --vad-merge-gap-s 0 1 3 30   # windows and window seconds
for GAP in 0 1 3 30 30 3 1 0; do
  python -m pewpew_syncro.benchmarks.bench --asr-only --asr-backend ctranslate2 --preset fast --clips $CLIPS --vad-merge-gap-s $GAP
done
```

### Whisper windows

Number of windows, with their summed length in seconds in brackets.

| Clip | Off | 1 s | 3 s | 30 s |
| --- | --- | --- | --- | --- |
| humanity-balloons-1937 | 45 (78.2) | 11 (94.2) | 7 (99.0) | 5 (121.3) |
| mr-thank-you-1936 | 37 (49.1) | 13 (61.7) | 7 (72.5) | 4 (110.3) |
| priest-of-darkness-fight-1936 | 16 (12.2) | 8 (16.2) | 5 (20.2) | 2 (46.0) |
| sisters-gion-1936 | 68 (93.6) | 10 (124.6) | 6 (137.0) | 5 (147.0) |
| sisters-gion-quiet-1936 | 35 (51.5) | 12 (63.5) | 7 (71.3) | 4 (89.1) |
| TOTAL | 201 (284.6) | 54 (360.2) | 32 (400.0) | 20 (513.7) |

### Decode seconds

`asr_decode_seconds` (without model load), run 1 / run 2.

| Clip | Off | 1 s | 3 s | 30 s |
| --- | --- | --- | --- | --- |
| humanity-balloons-1937 | 200.1 / 198.2 | 48.9 / 49.7 | 32.2 / 32.8 | 25.0 / 25.9 |
| mr-thank-you-1936 | 159.5 / 161.2 | 56.9 / 57.7 | 31.4 / 31.8 | 17.9 / 18.1 |
| priest-of-darkness-fight-1936 | 71.2 / 71.2 | 36.4 / 37.6 | 24.5 / 23.5 | 9.4 / 9.5 |
| sisters-gion-1936 | 294.2 / 295.8 | 46.2 / 47.1 | 29.8 / 29.4 | 24.9 / 26.2 |
| sisters-gion-quiet-1936 | 153.1 / 158.4 | 54.3 / 54.6 | 33.9 / 33.8 | 18.7 / 19.0 |
| TOTAL | 878.1 / 884.8 | 242.7 / 246.7 | 151.7 / 151.3 | 96.0 / 98.8 |

### CER

Against `ja.srt`, lower is better. CPU int8, counting all segments; for the bench's present rule see [Speech-only CER](#speech-only-cer).

| Clip | Off | 1 s | 3 s | 30 s |
| --- | --- | --- | --- | --- |
| humanity-balloons-1937 | 0.618 | 0.417 | 0.459 | 0.503 |
| mr-thank-you-1936 | 0.324 | 0.247 | 0.235 | 0.255 |
| priest-of-darkness-fight-1936 | 1.323 | 1.403 | 1.565 | 0.726 |
| sisters-gion-1936 | 0.419 | 0.304 | 0.319 | 0.309 |
| sisters-gion-quiet-1936 | 0.953 | 0.809 | 0.661 | 0.911 |
| TOTAL | 0.553 | 0.423 | 0.427 | 0.446 |

### False-drop and cues without text

Only `priest-of-darkness-fight-1936` has a [`vocalizations.tsv`](vocalizations.md), so its [speech false-drop rate](vocalizations.md) is also the total; the other four clips have **no false-drop figure**.

| `priest-of-darkness-fight-1936` and total (source `asr`) | Off | 1 s | 3 s | 30 s |
| --- | --- | --- | --- | --- |
| Speech false-drop rate | 0.50 (3 of 6) | 0.50 (3 of 6) | 0.50 (3 of 6) | 0.33 (2 of 6) |
| Vocalization recall | 0.83 (5 of 6) | 0.83 (5 of 6) | 0.83 (5 of 6) | 1.00 (6 of 6) |

| `ja.srt` cues no ASR segment overlaps | Off | 1 s | 3 s | 30 s |
| --- | --- | --- | --- | --- |
| humanity-balloons-1937 (of 27) | 1 | 1 | 0 | 0 |
| mr-thank-you-1936 (of 24) | 1 | 1 | 0 | 0 |
| priest-of-darkness-fight-1936 (of 12) | 8 | 8 | 8 | 8 |
| sisters-gion-1936 (of 57) | 0 | 0 | 1 | 1 |
| sisters-gion-quiet-1936 (of 18) | 0 | 1 | 1 | 0 |
| TOTAL (of 138) | 10 | 11 | 10 | 9 |

### Subtitle timing

Merging has a cost that CER and false-drop do not show. [Snapping segment edges](../usage.md#merging-spans) back onto the speech spans reduces it at 1 s but does not remove it.

#### With snapped segment edges

Gaps 0 and 1 s, re-measured on 2026-12-04 at commit `0179f8c`, which snaps the edges and [applies the guards](../usage.md#batch-size-on-ctranslate2) on the batched path. **CPU int8 numbers, not comparable in absolute terms to the GPU baseline.** Machine, model, VAD values and clips (cut from an earlier download of their sources, checksums verified) as above; Python 3.12.16 (a temporary virtual environment), torch 2.15.0+cpu, faster-whisper 1.2.1, ctranslate2 4.9.1, silero-vad 6.3, transformers 5.24.1, ffmpeg 9.0.2 from imageio-ffmpeg 0.8.2. Two passes per gap, in the order 0, 1, 1, 0. All values are run 1 / run 2. 3 s, 30 s and `--no-vad` were not re-measured.

```bash
export PYTHONPATH=src CUDA_VISIBLE_DEVICES="" HF_HUB_DISABLE_XET=1
CLIPS="humanity-balloons-1937 mr-thank-you-1936 priest-of-darkness-fight-1936 sisters-gion-1936 sisters-gion-quiet-1936"
for GAP in 0 1 1 0; do
  python -m pewpew_syncro.benchmarks.bench --asr-only --asr-backend ctranslate2 --preset fast --clips $CLIPS --vad-merge-gap-s $GAP
done
```

The timing deviation is `total.timing` of the report. "1 s, not snapped" is the same decode before the edges were moved: a one-off script, not part of the bench, kept the segments on both sides of the snapping and computed the deviation as the bench does. Only that column isolates the effect of snapping, since the guards also changed since the [earlier measurement](#before-snapping).

| All five clips, 138 reference cues | Off | 1 s, not snapped | 1 s | Off, earlier | 1 s, earlier |
| --- | --- | --- | --- | --- | --- |
| Start deviation, mean (s) | 0.39 / 0.40 | 0.76 / 0.76 | 0.72 / 0.72 | 0.40 | 0.76 |
| Start deviation, max (s) | 4.30 / 4.30 | 5.85 / 5.85 | 5.85 / 5.85 | 4.30 | 5.85 |
| End deviation, mean (s) | 0.36 / 0.35 | 0.86 / 0.85 | 0.72 / 0.71 | 0.36 | 0.87 |
| End deviation, max (s) | 3.53 / 3.53 | 5.09 / 5.09 | 5.09 / 5.09 | 3.53 | 5.09 |
| Reference cues without segment | 11 / 10 | 11 / 10 | 11 / 10 | 10 | 11 |
| Longest segment (s) | 3.8 / 3.8 | 7.5 / 7.5 | 7.5 / 7.5 | 3.8 | 7.5 |
| Segments longer than 7 s | 0 / 0 | 1 / 1 | 1 / 1 | 0 | 1 |

| Mean deviation (s), start; end | Off | 1 s, not snapped | 1 s |
| --- | --- | --- | --- |
| humanity-balloons-1937 | 0.57 / 0.57; 0.40 / 0.41 | 0.50 / 0.50; 0.53 / 0.53 | 0.54 / 0.54; 0.44 / 0.44 |
| mr-thank-you-1936 | 0.40 / 0.43; 0.59 / 0.55 | 0.85 / 0.85; 1.19 / 1.13 | 0.86 / 0.86; 1.17 / 1.11 |
| priest-of-darkness-fight-1936 | 2.50 / 2.50; 0.73 / 0.73 | 2.12 / 2.12; 0.62 / 0.62 | 2.15 / 2.15; 0.80 / 0.80 |
| sisters-gion-1936 | 0.11 / 0.13; 0.22 / 0.20 | 0.79 / 0.79; 0.96 / 0.96 | 0.71 / 0.71; 0.72 / 0.72 |
| sisters-gion-quiet-1936 | 0.52 / 0.50; 0.33 / 0.41 | 0.60 / 0.63; 0.59 / 0.62 | 0.52 / 0.55; 0.51 / 0.54 |

CER is the [speech-only](bench.md#cer) CER; snapping changes no text. Decode seconds are `asr_decode_seconds`.

| Clip | CER, off | CER, 1 s | Decode s, off | Decode s, 1 s |
| --- | --- | --- | --- | --- |
| humanity-balloons-1937 | 0.654 / 0.636 | 0.417 / 0.420 | 332.9 / 483.2 | 64.1 / 61.3 |
| mr-thank-you-1936 | 0.340 / 0.300 | 0.308 / 0.308 | 246.2 / 380.2 | 82.7 / 70.9 |
| priest-of-darkness-fight-1936 | 1.484 / 1.194 | 1.516 / 1.403 | 156.6 / 149.9 | 83.7 / 68.8 |
| sisters-gion-1936 | 0.436 / 0.429 | 0.304 / 0.304 | 392.6 / 435.8 | 58.6 / 56.1 |
| sisters-gion-quiet-1936 | 0.992 / 0.962 | 0.864 / 0.873 | 263.3 / 278.4 | 93.4 / 111.7 |
| TOTAL | 0.586 / 0.558 | 0.447 / 0.443 | 1391.7 / 1727.5 | 382.5 / 368.9 |

| Earlier totals | CER, off | CER, 1 s | Decode s, off | Decode s, 1 s |
| --- | --- | --- | --- | --- |
| Without guards and snapping (`de9cbc1`; CER of off also [speech-only](#speech-only-cer) at `48db2d3`) | 0.553 | 0.423 | 878.1 / 884.8 | 242.7 / 246.7 |
| With guards, without snapping (`cbfa3df`, [guards](#with-vad)) | not run | 0.439 / 0.440 | not run | 339.8 / 454.6 |

- **Timing at 1 s is still worse than with merging off:** the mean start deviation is 0.72 s against 0.39 / 0.40 s, the mean end deviation 0.72 / 0.71 s against 0.36 / 0.35 s.
- **Snapping gains 0.04 s on the mean start and 0.14 s on the mean end** at 1 s and leaves both maxima. It moved an edge of 72 of 136 / 138 segments. It only moves edges that lie outside the speech spans.
- **Not every clip gains.** The mean start gets slightly worse on three clips, and on the fight clip, with only 4 matched cues, the mean end rises from 0.62 to 0.80 s and the maximum start deviation from 3.90 to 4.30 s.
- With merging off, snapping moved no segment.
- The false-drop is the same in all four runs: speech false-drop rate 0.50 (3 of 6) and vocalization recall 0.83 (5 of 6), source `asr`.
- **Total CER is lower at 1 s than off in both runs**, but higher on the fight clip when the runs are paired. The runs vary: of the ten pairs of bench subtitle files, only that of `sisters-gion-1936` at 1 s was identical in both passes.
- **The decode times are inflated by other load and their ratio (3.6 and 4.7 times faster at 1 s) is rough.** The load average was about 7 to 11 during the passes at 1 s, but reached 73 at the start of the first pass without merging and above 50 during the second. With the guards, 61 / 59 of 201 spans were decoded a second time without merging and 11 / 11 of 54 at 1 s.
- Final `.ja.srt` cues were not re-measured.

#### With splitting at silent gaps

[`--asr-split-at-gaps`](../usage.md#word-timestamps) off and on at merge gap 1 s. **CPU int8 numbers from the `ctranslate2` backend, not comparable in absolute terms to the GPU baseline.** Measured on 2026-12-05 at commit `cf8c676`: machine, model, VAD values and clips (cut from an earlier download of their sources, checksums verified) as above; Python 3.12.16 (a temporary virtual environment), torch 2.15.0+cpu, faster-whisper 1.2.1, ctranslate2 4.9.1, silero-vad 6.3, transformers 5.24.1, ffmpeg from imageio-ffmpeg 0.8.2; no re-decoding (the present default); load average about 2 to 6. Two passes per setting, in the order off, on, on, off.

```bash
export PYTHONPATH=src CUDA_VISIBLE_DEVICES="" HF_HUB_DISABLE_XET=1
CLIPS="humanity-balloons-1937 mr-thank-you-1936 priest-of-darkness-fight-1936 sisters-gion-1936 sisters-gion-quiet-1936"
RUN="python -m pewpew_syncro.benchmarks.bench --asr-only --asr-backend ctranslate2 --preset fast --clips $CLIPS --vad-merge-gap-s 1"
$RUN                        # off
$RUN --asr-split-at-gaps    # on
$RUN --asr-split-at-gaps    # on
$RUN                        # off
```

| All five clips, 138 reference cues | Off, pass 1 | Off, pass 2 | On, pass 1 | On, pass 2 |
| --- | --- | --- | --- | --- |
| Start deviation, mean (s) | 0.72 | 0.72 | 0.41 | 0.41 |
| End deviation, mean (s) | 0.73 | 0.73 | 0.43 | 0.43 |
| CER, speech only, total | 0.423 | 0.423 | 0.422 | 0.422 |
| Decode s, total | 247.8 | 244.8 | 254.1 | 255.6 |
| Start / end deviation, max (s) | 5.85 / 5.09 | 5.85 / 5.09 | 4.30 / 3.55 | 4.30 / 3.55 |
| Reference cues without segment | 11 | 11 | 12 | 12 |
| Cues in the [bench subtitle files](bench.md#subtitle-files) / longest (s) | 135 / 7.5 | 135 / 7.5 | 188 / 3.4 | 188 / 3.4 |

| Mean deviation (s), start; end (both passes) | Off | On |
| --- | --- | --- |
| humanity-balloons-1937 | 0.54; 0.44 | 0.55; 0.34 |
| mr-thank-you-1936 | 0.86; 1.17 | 0.46; 0.67 |
| priest-of-darkness-fight-1936 | 2.15; 0.80 | 2.52; 0.86 |
| sisters-gion-1936 | 0.71; 0.72 | 0.14; 0.33 |
| sisters-gion-quiet-1936 | 0.52; 0.60 | 0.52; 0.53 |

- **Timing with splitting comes close to merging off** ([above](#with-snapped-segment-edges): 0.39 / 0.40 s start, 0.36 / 0.35 s end, measured with re-decoding). Most of the gain is on `mr-thank-you-1936` and `sisters-gion-1936`; the fight clip, with only 4 matched cues, gets worse.
- **No CER loss:** only the fight clip differs (1.403 off, 1.387 on).
- **Decode time rose by 2.5 and 4.4 %** in the paired passes.
- One more reference cue, in the quiet clip, no longer overlaps any segment and drops out of the deviation. False-drop and vocalization recall are unchanged (3 of 6 and 5 of 6, source `asr`).
- Both passes of a setting wrote identical subtitle files. ASR output can vary between runs, in particular with [re-decoding](#cpu-int8-guards-on-the-batched-path).

##### Decision: splitting stays off by default

The rule: on by default only if the timing deviation moves clearly towards that of merging off, without CER loss and without a meaningful loss of decode time. The `ctranslate2` runs meet it, but `Config.asr_split_at_gaps` applies to both backends, and **`transformers`**, the default backend and the only one on ROCm, **does not meet it in what could be [measured on the CPU](#transformers-on-the-cpu)**. The default therefore stays off:

- **Batch size 1** (one clip, one run per setting): no CER loss, but the mean start and end deviations did not fall (1.89 → 2.02 s and 0.78 → 0.84 s) and decode time rose by 15 %. Merging off was not run on this backend.
- **Preset batch size 8:** the run with splitting on did not finish, so there is no timing, CER or decode time for it.
- **Memory**, which the rule does not cover, also speaks against it: splitting multiplied the peak host RSS. [usage.md](../usage.md#word-timestamps) states this limit. The code does not cap the batch size for it: the setting is opt-in, `--asr-batch-size 1` already lowers it, only batch sizes 1 and 8 were measured on the CPU, and batch size 1 still needed 2.6 times the memory.
- On this backend the setting changes more than on `ctranslate2`: the pipeline returns single words and the program [forms the segments itself](../usage.md#word-timestamps), so CER and cue lengths may differ on other audio.
- Three earlier attempts at a CPU pass with the setting on (one on all clips, two on the fight clip, none longer than about 5 minutes) were ended from outside before they finished, without an error in the bench log. The cause is not known and memory use was not recorded.

Still pending is a GPU run of both backends at the preset batch size, with two passes of each setting, on a machine where a memory shortage does no harm:

```bash
for BACKEND in transformers ctranslate2; do   # ROCm (--extra rocm or rocm-gfx110x): transformers only
  RUN="uv run --extra cuda pewpew-syncro-bench --asr-only --preset best --asr-backend $BACKEND"
  $RUN --output benchmarks/results/split-off-$BACKEND.json
  $RUN --asr-split-at-gaps --output benchmarks/results/split-on-$BACKEND.json
done
```

Turn it on if `total.timing` falls clearly, `total.cer` is not worse, `total.asr_decode_seconds` is not meaningfully higher and the `transcribe` step stays within the [VRAM limit](bench.md#peak-vram-and-the-limit) on both backends.

##### `transformers` on the CPU

Splitting off and on, at the preset batch size 8 and at batch size 1, on `priest-of-darkness-fight-1936` only. **CPU float32 numbers, not comparable with the `ctranslate2` or GPU numbers.** Measured on 2026-12-05 at commit `bc949df`: Intel i5-14600KF (20 threads), 62.3 GiB RAM (`MemTotal` 65332428 kB) and 63800 MiB swap, Linux 7.3.3, `CUDA_VISIBLE_DEVICES=""`, shared machine (1-minute load average 1.7 to 4.4 at the start and end of the runs); Python 3.12.16 (a temporary virtual environment), torch 2.15.0+cpu, transformers 5.24.1, silero-vad 6.3, imageio-ffmpeg 0.8.2. `fast` preset (Whisper large-v3-turbo, beams 1), VAD 0.5 / 30, merge gap 1 s. The clip was fetched anew (source checksum verified). One run per setting, one at a time, in the order of the commands.

```bash
export PYTHONPATH=src CUDA_VISIBLE_DEVICES="" HF_HUB_DISABLE_XET=1
python -m pewpew_syncro.benchmarks.fetch --only priest-of-darkness-fight-1936
python -c "from huggingface_hub import snapshot_download; from pewpew_syncro.fetch import allow_patterns; snapshot_download('openai/whisper-large-v3-turbo', allow_patterns=allow_patterns('transformers'))"
RUN="python -m pewpew_syncro.benchmarks.bench --asr-only --asr-backend transformers --preset fast --clips priest-of-darkness-fight-1936"
$RUN                                          # off, batch 8
$RUN --asr-split-at-gaps                      # on, batch 8
$RUN --asr-batch-size 1                       # off, batch 1
$RUN --asr-split-at-gaps --asr-batch-size 1   # on, batch 1
```

A wrapper script, not part of the bench, sampled the process every 2 s and was set to kill it when the host's `MemAvailable` fell below 4096 MiB.

| | Off, batch 8 | On, batch 8 | Off, batch 1 | On, batch 1 |
| --- | --- | --- | --- | --- |
| Outcome | completed | **killed after 245 s** | completed | completed |
| [Peak RSS](bench.md#tables) after transcribe (MiB) | 6200 | not logged; highest sample 29927 | 5022 | 13252 |
| Decode s | 1682 | none | 545 | 627 |
| Start deviation, mean (s) | 1.89 | none | 1.89 | 2.02 |
| End deviation, mean (s) | 0.78 | none | 0.78 | 0.84 |
| CER, speech only | 1.145 | none | 1.258 | 1.258 |
| Reference cues without segment (of 12) | 7 | none | 7 | 7 |
| Highest sampled swapped memory (`VmSwap`, MiB) | not sampled | not sampled | 0 | 3671 |

**The killed run (on, batch 8).** The wrapper ended it (exit 137) at `MemAvailable` 3828 MiB. The last memory line of the bench is `peak RSS before transcribe 75.7 MiB`. The last sample, at 243 s, had an RSS of 29403 MiB. This looks like a shortage of host memory, not a session time limit: RSS had grown from 9348 MiB at 40 s to 19160 MiB at 121 s and 29927 MiB at 237 s, and the other runs lasted longer in the same session. The highest RSS is under half of the RAM, while `MemAvailable` had fallen by 43292 MiB since the start, about 13 GiB more than that RSS; where the rest went was not recorded. Whether the run would have finished without the wrapper is not known.

- **At batch size 1, splitting does not meet the rule above on this clip:** the same CER, slightly worse mean deviations, 15 % more decode time and 2.6 times the peak RSS. The deviations rest on 5 matched cues and there is one run per setting, so this is weak evidence about timing; it gives [no reason to change the default](#decision-splitting-stays-off-by-default).
- **At batch size 8, all 8 [windows](#whisper-windows) of the clip form one batch.** How memory develops over the further batches of a longer video was not measured.
- **RSS can understate the memory used:** with splitting on at batch size 1, part of the process was swapped out although over 35 GiB were available; the highest sample of RSS plus swap was 15414 MiB.
- **With splitting off, batch size 8 took 3.1 times as long as batch size 1**, with the same mean deviations and a different CER. The cause was not examined.
- **The decode times are those of about one busy core:** in the last three runs the CPU time of the process about equalled the elapsed time (not sampled in the first).
- Every completed run took longer than the 5 minutes of the earlier attempts. This does not show why those ended.

#### Before snapping

Measured before segment edges were snapped. **CPU int8 numbers**, re-measured on 2026-12-04 at commit `c8fe7c4`, which has the [cap on long cues](../usage.md#outputs) in the `.srt` files. Machine, software, model, VAD values and clips as in the [setup of this section](#cpu-int8-merging-vad-spans); one run per setting; load average about 4 to 6; `--no-vad` was added.

```bash
export PYTHONPATH=src CUDA_VISIBLE_DEVICES="" HF_HUB_DISABLE_XET=1
CLIPS="humanity-balloons-1937 mr-thank-you-1936 priest-of-darkness-fight-1936 sisters-gion-1936 sisters-gion-quiet-1936"
for OPT in "--vad-merge-gap-s 0" "--vad-merge-gap-s 1" "--vad-merge-gap-s 3" "--vad-merge-gap-s 30" --no-vad; do
  python -m pewpew_syncro.benchmarks.bench --asr-only --asr-backend ctranslate2 --preset fast --clips $CLIPS $OPT
done
```

**Recognised segments.** The timing deviation is `total.timing` of the report; the lengths are those of the [bench subtitle files](bench.md#subtitle-files). Both use the segments as recognised, so the cap does not change them. Off to 30 s equal the earlier measurement at `de9cbc1`.

| All five clips, 138 reference cues | Off | 1 s | 3 s | 30 s | `--no-vad` |
| --- | --- | --- | --- | --- | --- |
| Start deviation, mean / max (s) | 0.40 / 4.30 | 0.76 / 5.85 | 1.45 / 26.77 | 0.85 / 6.35 | 1.42 / 24.86 |
| End deviation, mean / max (s) | 0.36 / 3.53 | 0.87 / 5.09 | 1.27 / 20.71 | 0.81 / 5.46 | 1.00 / 21.50 |
| Reference cues without segment | 10 | 11 | 10 | 9 | 5 |
| Segments longer than 7 s | 0 | 1 | 1 | 3 | 6 |
| Longest segment (s) | 3.8 | 7.5 | 28.4 | 16.7 | 30.0 |

**Final `.ja.srt` cues, without → with the cap.** A one-off script, not part of the bench, kept the segments of these runs and built the cues as the pipeline does (`ja` layout, vocalizations left out, long texts split), once with the subtitle step of `7da6caf` (without the cap) and once with that of `c8fe7c4`. Deviations are computed as in the bench, but against these cues.

| All five clips, 138 reference cues | Off | 1 s | 3 s | 30 s | `--no-vad` |
| --- | --- | --- | --- | --- | --- |
| Cues longer than 7 s | 0 → 0 | 0 → 0 | 1 → 0 | 3 → 0 | 6 → 0 |
| Longest cue (s) | 3.4 → 3.4 | 6.0 → 6.0 | 28.4 → 7.0 | 16.7 → 7.0 | 30.0 → 7.0 |
| Start deviation, mean (s) | 0.40 → 0.40 | 0.60 → 0.60 | 1.32 → 0.75 | 0.73 → 0.69 | 1.41 → 0.90 |
| Start deviation, max (s) | 4.30 → 4.30 | 3.90 → 3.90 | 26.77 → 5.89 | 6.35 → 3.85 | 24.86 → 4.85 |
| End deviation, mean (s) | 0.39 → 0.39 | 0.74 → 0.74 | 1.21 → 0.67 | 0.76 → 0.77 | 1.01 → 0.73 |
| End deviation, max (s) | 3.53 → 3.53 | 4.11 → 4.11 | 20.71 → 3.94 | 5.46 → 4.34 | 21.50 → 4.94 |
| Reference cues without cue | 10 → 10 | 11 → 11 | 10 → 15 | 9 → 9 | 7 → 11 |

- The cap removed every cue longer than 7 s: one at 3 s, three at 30 s and six with `--no-vad`. Their texts have 5 to 28 characters.
- At 1 s it changes nothing: the one segment of 7.5 s has too much text for one cue and was already split.
- **Lower deviations are not all better timing.** With 3 s and `--no-vad`, 5 and 4 more reference cues no longer overlap any cue. No subtitle shows during them, and they drop out of the deviation.
- CER equals the tables above at 1, 3 and 30 s and with `--no-vad`. **Off differs:** 0.620 in total instead of 0.553, from the fight clip (3.064 instead of 1.323). A run of `あ、` of 223 characters now counts as a [vocalization](../usage.md#vocalizations), so the hallucination filter no longer collapses it; with it collapsed, the CER of the clip is 1.323 again. These CER values count all segments. The `.ja.srt` leaves vocalizations out, and from now on so does the bench CER ([below](#speech-only-cer)).

### Speech-only CER

The bench CER with merging off, [scoring only speech segments](bench.md#cer). **CPU int8 numbers**, not comparable in absolute terms to the GPU baseline.

Measured on 2026-12-04 at commit `48db2d3`: machine, model, VAD values and clips as above, Python 3.12.16 (a temporary virtual environment), torch 2.15.0+cpu, faster-whisper 1.2.1, ctranslate2 4.9.1, silero-vad 6.3, transformers 5.24.1, ffmpeg 9.0.2 from imageio-ffmpeg 0.8.2; one run, load average about 3 to 6. The clips were cut from an earlier download of their sources (checksums verified by the fetch command).

```bash
export PYTHONPATH=src CUDA_VISIBLE_DEVICES="" HF_HUB_DISABLE_XET=1
CLIPS="humanity-balloons-1937 mr-thank-you-1936 priest-of-darkness-fight-1936 sisters-gion-1936 sisters-gion-quiet-1936"
python -m pewpew_syncro.benchmarks.bench --asr-only --asr-backend ctranslate2 --preset fast --clips $CLIPS --vad-merge-gap-s 0
```

| Clip | Speech only (bench) | All segments of the same run (one-off script) |
| --- | --- | --- |
| humanity-balloons-1937 | 0.618 | 0.618 |
| mr-thank-you-1936 | 0.324 | 0.324 |
| priest-of-darkness-fight-1936 | 1.323 | 3.064 |
| sisters-gion-1936 | 0.419 | 0.419 |
| sisters-gion-quiet-1936 | 0.953 | 0.953 |
| TOTAL | 0.553 | 0.620 |

- **The fight clip is no longer inflated.** The difference is one vocalization segment, the run of `あ、` of 223 characters; no other clip has a vocalization segment.
- The speech-only values equal those measured over all segments at `de9cbc1` ([above](#cer-1)), when the hallucination filter still collapsed that run.
- **Merge gaps of 1, 3 and 30 s were not re-measured** at this commit (1 s was [later](#with-snapped-segment-edges)). A one-off check of the subtitle files saved from the `de9cbc1` runs finds no segment that the present rule classes as a vocalization, so leaving vocalizations out does not change their CER there (total 0.423, 0.427 and 0.446).
- **`--no-vad` was not re-measured.** Its output has [vocalization segments](#long-vocalization-runs-before-and-after---no-vad), so its CER values above are not comparable with speech-only ones.

### Decision: the default is `vad_merge_gap_s = 1`

The decision rests on the measurement at `de9cbc1`, before the cap, the guards and the snapping; the cue lengths and timing named here are those of the recognised segments. In the [re-run of off and 1 s](#with-snapped-segment-edges) with guards and snapping, 1 s still meets the rule below. The [GPU run](#confirm-on-a-gpu) of 2026-12-07 (`transformers`, `best`) confirms it: CER 0.345 against 0.378 with merging off, the same false-drop, the decode 44.2 s against 84.9 s.

The rule: a gap becomes the default if it cuts the decode time and neither the total CER nor the total false-drop is worse than with merging off. **All three gaps meet it.** `Config` now has 1 s, the best of them on balance:

- **1 s** has the lowest total CER (0.423 against 0.553), decodes 3.6 times faster than merging off, and keeps the false-drop rate. It adds the least non-speech audio to the windows, and its longest cue is the shortest of the merged settings.
- **3 s** is faster still, but has no better CER or false-drop than 1 s, and one cue of 28 s in the quiet clip with timing off by more than 20 s.
- **30 s** is the fastest (about 9 times faster than off) and the only one with a lower false-drop rate. That difference is one line, and the segment that now overlaps it (`どうぞ`) does not resemble the annotated text (`ここで消えた！`). Its total CER is higher than with 1 s and it produces cues up to 16.7 s. It is the alternative if speed matters most.

Limits of this evidence:

- The timing deviation is worse than with merging off: at 1 s also [with snapped segment edges](#with-snapped-segment-edges), at 3 and 30 s as measured [before snapping](#before-snapping), and not re-measured since. The rule does not include it.
- At 1 s the CER of the fight clip is higher than off (1.403 against 1.323), and one more cue has no segment in total. In the re-run the fight clip is again higher in both paired runs, while the number of cues without segment is the same off and at 1 s.
- The references and the one annotation are unchecked machine drafts ([clips.md](clips.md#open-points)), on five clips of old film sound.
- Only the batched `ctranslate2` path was run, at that time without hallucination guards; it now [drops silence, and applies the other guards with `--asr-redecode`](../usage.md#batch-size-on-ctranslate2). With all guards, only off and 1 s have been [measured](#with-snapped-segment-edges), 3 and 30 s not. Without them, its decode time followed the number of windows (about 4.4 to 4.9 s per window); the gain on a GPU or with `transformers` may differ.

### Confirm on a GPU

Done on the RX 9070 on 2026-12-07 (commit `31c6130`, `transformers` backend, `best`, batch 4, `--asr-only`, all six clips, one pass each). Blocks: [gap 0](bench_vad-merge-gap-0_20261207.md), [gap 1](bench_vad-merge-gap-1_20261207.md) and [gap 30](bench_vad-merge-gap-30_20261207.md), all `ok`. With the clips and the Whisper model fetched, and the Goku-vs-Vegeta video in its clip folder:

```bash
for GAP in 0 1 30; do
  uv run --extra rocm pewpew-syncro-bench --asr-only --preset best --vad-merge-gap-s $GAP \
    --output benchmarks/results/merge-gap-$GAP.json   # or --extra rocm-gfx110x, --extra cuda
done
```

| `TOTAL` | 0 s (off) | 1 s | 30 s |
| --- | --- | --- | --- |
| CER | 0.378 | 0.345 | 0.336 |
| Speech false-drop (`asr`) | 0.227 (5 of 22) | 0.227 | 0.227 |
| Vocalization recall (`asr`) | 0.857 | 0.929 | 0.929 |
| Windows decoded (generate attempts) | 226 (71) | 64 (22) | 24 (12) |
| ASR decode, `asr_decode_seconds` (s) | 84.9 | 44.2 | 43.0 |
| ASR step incl. load, `steps.transcribe` (s) | 108.8 | 61.9 | 60.0 |
| Mean start / end deviation (s) | 0.42 / 0.37 | 0.71 / 0.69 | 0.75 / 0.65 |
| Maximum start / end deviation (s) | 4.30 / 3.35 | 8.40 / 7.70 | 17.34 / 10.60 |
| Unmatched cues | 17 | 19 | 19 |
| Peak VRAM ASR (GiB) | 6.42 | 6.36 | 6.34 |

**The rule is met, so 1 s stays the default** (`Config` is unchanged). Against 0: the CER is lower (0.345 against 0.378), the false-drop is equal (0.227), the decode time falls by 48 % (84.9 s to 44.2 s, from 226 to 64 windows), and the vocalization recall is higher.

- **The cost is timing**, as already seen on the CPU: the mean deviations are 0.71 and 0.69 s against 0.42 and 0.37 s, and the largest start deviation is 8.40 s against 4.30 s (in the 1 s block it is `humanity-balloons-1937`; its mean there is 0.95 s). The rule has no limit for it. The 1 s values equal those of `best` in the [no-regression run](presets.md#no-regression-check-2026-12-07).
- **30 s does not win on the GPU path.** Its CER is 0.009 lower, but its decode is only 1.2 s (3 %) shorter than at 1 s, and its timing is worse (largest deviations 17.34 and 10.60 s). The CPU advantage of about 9 times over off is not there: at 30 s the decode is 2.0 times faster than off here (84.9 s to 43.0 s).
- **Limits:** one backend (`transformers`), one preset, one pass each, so no spread between runs; the references are unchecked machine drafts. The `--asr-redecode` half stays open, because only the batched `ctranslate2` path reads it ([Not on the RX 9070](open-measurements.md#not-on-the-rx-9070)); see [below](#confirm-the-re-decode-default-on-a-gpu).

## CPU int8: guards on the batched path

Batch size 8 without the [guards](../usage.md#batch-size-on-ctranslate2) (before, `1979844`), batch size 1, and batch size 8 with them (after, `cbfa3df`). **CPU int8 numbers, not comparable in absolute terms to the GPU baseline** ([GPU report block](bench_result.md), [presets.md](presets.md#results-gpu)). CER is the [speech-only](bench.md#cer) CER. All values are run 1 / run 2.

The guards measured here, and in the [run with snapped segment edges](#with-snapped-segment-edges), always decoded flagged spans again. That now needs `--asr-redecode`; add it to repeat these runs on current code.

Measured on 2026-12-04: machine, model, clips (cut from an earlier download of their sources, checksums verified) and threads as in the merge section, Python 3.14.10 (a temporary virtual environment), torch 2.15.0+cpu, faster-whisper 1.2.1, ctranslate2 4.9.1, silero-vad 6.3, transformers 5.24.1, ffmpeg 9.0.2 from imageio-ffmpeg 0.8.2. The second pass ran in reverse order. The machine was shared: load average about 3 to 7 in the first pass and 5 to 18 in the second.

VAD for all three: threshold 0.5, pad 30 ms, merge gap 1 s (the defaults), plus `--no-vad` on the fight clip.

```bash
export PYTHONPATH=src CUDA_VISIBLE_DEVICES="" HF_HUB_DISABLE_XET=1
python -m pewpew_syncro.benchmarks.fetch
python -c "from huggingface_hub import snapshot_download; from pewpew_syncro.fetch import allow_patterns; snapshot_download('mobiuslabsgmbh/faster-whisper-large-v3-turbo', allow_patterns=allow_patterns('ctranslate2'))"
CLIPS="humanity-balloons-1937 mr-thank-you-1936 priest-of-darkness-fight-1936 sisters-gion-1936 sisters-gion-quiet-1936"
RUN="python -m pewpew_syncro.benchmarks.bench --asr-only --asr-backend ctranslate2 --preset fast --media $PWD/benchmarks/media"
BEFORE="$(mktemp -d)"
git archive 1979844 | tar -x -C "$BEFORE"
python -m pewpew_syncro.benchmarks.bench --vad-only --clips $CLIPS --vad-merge-gap-s 1   # span counts
# before: in "$BEFORE"; batch 1 and after: in the repository root
$RUN --clips $CLIPS --vad-merge-gap-s 1                                  # before, after
$RUN --clips $CLIPS --vad-merge-gap-s 1 --asr-batch-size 1               # batch 1
$RUN --clips priest-of-darkness-fight-1936 --no-vad                      # before, after
$RUN --clips priest-of-darkness-fight-1936 --no-vad --asr-batch-size 1   # batch 1
```

### With VAD

| CER | Batch 8 before | Batch 1 | Batch 8 after |
| --- | --- | --- | --- |
| humanity-balloons-1937 | 0.417 / 0.417 | 0.417 / 0.420 | 0.420 / 0.435 |
| mr-thank-you-1936 | 0.247 / 0.247 | 0.308 / 0.300 | 0.267 / 0.267 |
| priest-of-darkness-fight-1936 | 1.403 / 1.403 | 1.500 / 1.516 | 1.468 / 1.500 |
| sisters-gion-1936 | 0.304 / 0.304 | 0.304 / 0.304 | 0.304 / 0.304 |
| sisters-gion-quiet-1936 | 0.809 / 0.809 | 0.856 / 0.852 | 0.860 / 0.818 |
| TOTAL | 0.423 / 0.423 | 0.446 / 0.446 | 0.439 / 0.440 |

| Decode s | Batch 8 before | Batch 1 | Batch 8 after |
| --- | --- | --- | --- |
| humanity-balloons-1937 | 51.3 / 56.2 | 50.4 / 59.4 | 62.2 / 65.7 |
| mr-thank-you-1936 | 56.8 / 61.9 | 57.1 / 60.8 | 75.2 / 86.8 |
| priest-of-darkness-fight-1936 | 36.1 / 42.4 | 49.5 / 48.4 | 65.7 / 92.5 |
| sisters-gion-1936 | 46.1 / 50.0 | 46.3 / 48.6 | 47.0 / 67.2 |
| sisters-gion-quiet-1936 | 54.9 / 63.9 | 66.1 / 72.6 | 89.7 / 142.5 |
| TOTAL | 245.2 / 274.3 | 269.4 / 289.9 | 339.8 / 454.6 |

Spans (here the [merged windows](#whisper-windows)) of batch 8 after, the same in both runs. The counters belong to the batched path: the code before has none, and batch size 1 applies the guards inside faster-whisper without counting.

| Clip | Spans | Decoded again | Dropped as silence |
| --- | --- | --- | --- |
| humanity-balloons-1937 | 11 | 2 | 0 |
| mr-thank-you-1936 | 13 | 2 | 0 |
| priest-of-darkness-fight-1936 | 8 | 2 | 0 |
| sisters-gion-1936 | 10 | 0 | 0 |
| sisters-gion-quiet-1936 | 12 | 5 | 0 |
| TOTAL | 54 | 11 | 0 |

In every run, 11 of 138 reference cues had no segment, and on the fight clip the speech false-drop rate (source `asr`) was 0.50 (3 of 6) and the vocalization recall 0.83 (5 of 6). The [hallucination filter](../usage.md#hallucination-filter) dropped / shortened in total 8 / 3 segments before (both runs), 12 / 2 and 9 / 2 at batch 1, and 9 / 1 and 10 / 1 after.

### `--no-vad`, fight clip

Five windows. Speech segments, their characters and the longest segment come from the [bench subtitle files](bench.md#subtitle-files) (a one-off script).

| | Batch 8 before | Batch 1 | Batch 8 after |
| --- | --- | --- | --- |
| CER | 0.839 / 0.839 | 3.177 / 1.661 | 1.613 / 1.129 |
| Decode s | 24.2 / 40.8 | 58.6 / 59.8 | 67.7 / 100.5 |
| Spans decoded again / dropped as silence | not counted | not counted | 3 / 0 in both runs |
| Segments dropped / shortened by the filter | 2 / 1, 2 / 1 | 6 / 0, 9 / 0 | 5 / 0, 5 / 0 |
| Speech false-drop, source `asr` | 0 of 6, 0 of 6 | 0 of 6, 0 of 6 | 0 of 6, 0 of 6 |
| Vocalization recall, source `asr` | 4 of 6, 4 of 6 | 2 of 6, 3 of 6 | 4 of 6, 5 of 6 |
| Reference cues without segment (of 12) | 2 / 2 | 2 / 3 | 2 / 3 |
| Speech segments (characters) | 13 (87), 13 (87) | 34 (274), 28 (157) | 25 (142), 16 (109) |
| Longest segment (s) | 30.0 / 30.0 | 5.0 / 6.0 | 3.0 / 5.3 |

### Reading these results

- **The guards did not lower the CER here.** With VAD, total CER is 0.439 / 0.440 after against 0.423 before, and no clip is better in both runs. Batch size 1 gives 0.446.
- **They cost decode time:** 11 of 54 spans were decoded a second time, and the total was 39 % higher than before in the first pass. `sisters-gion-1936`, with no such span, took about the same time there (47.0 against 46.1 s) but 67.2 against 50.0 s in the second pass, so the second-pass times are inflated by other load.
- **Results with the guards vary between runs.** Both runs before wrote identical subtitle files; those at batch 1 and after did not. The likely cause is the temperature fallback, which samples.
- **With `--no-vad`, batch 1 and batch 8 after have no 30 s segment but a higher CER:** more text counts as speech, and the unchecked reference leaves out unreadable passages. With one clip, five windows and this spread between runs, it says little about accuracy.
- Not measured here: a GPU, peak memory, and the merge gaps 0, 3 and 30 s with the guards. These runs alone therefore neither confirm nor overturn the [merge-gap decision](#decision-the-default-is-vad_merge_gap_s--1); merging off was run with the guards [later](#with-snapped-segment-edges).

### Confirm the re-decode default on a GPU

`--asr-redecode` is off by default because of the VAD runs above: total CER 0.423 without re-decoding (before) against 0.439 / 0.440 with it (after), and total decode time 245.2 / 274.3 s against 339.8 / 454.6 s (second pass inflated by other load). The "before" code had no silence drop either; in the "after" runs that drop emptied no span. The present default, silence drop without re-decoding, was not measured itself.

Still open: the pending GPU run should include `--asr-redecode`. Only the batched `ctranslate2` path reads it, so this needs an NVIDIA GPU:

```bash
uv run --extra cuda pewpew-syncro-bench --asr-only --asr-backend ctranslate2 --preset fast \
  --output benchmarks/results/redecode-off.json
uv run --extra cuda pewpew-syncro-bench --asr-only --asr-backend ctranslate2 --preset fast --asr-redecode \
  --output benchmarks/results/redecode-on.json
```

Keep it off unless re-decoding lowers `total.cer` by enough to justify the extra `total.asr_decode_seconds`; `total.asr_guards.redecoded` shows how many spans it decoded again.

## CPU int8: VAD threshold

End-to-end ASR with `vad_threshold` 0.5 (the default), 0.3 and 0.2. **CPU int8 numbers from the `ctranslate2` backend, not comparable in absolute terms to the GPU baseline** ([GPU report block](bench_result.md), [presets.md](presets.md#results-gpu)). `dbz-goku-vs-vegeta` was not run: its local, copyrighted video is not in its clip folder ([clips.md](clips.md)).

| | |
| --- | --- |
| Date | 2026-12-05 |
| Commit | `58bb3f6` |
| Machine | CPU only (Intel i5-14600KF, 14 cores, 20 threads), Linux 7.3.3; `CUDA_VISIBLE_DEVICES=""`; not an idle machine (1-minute load average 2.2 before the first run, 4.7 to 7.3 between the runs and after the last) |
| Software | Python 3.12.16 (a temporary virtual environment), torch 2.15.0+cpu, faster-whisper 1.2.1, ctranslate2 4.9.1, silero-vad 6.3, transformers 5.24.1, ffmpeg from imageio-ffmpeg 0.8.2 |
| Model | `fast` preset: Whisper large-v3-turbo, int8, beams 1, batch size 8 |
| Other settings | Defaults: pad 30 ms, merge gap 1 s, no re-decoding, no splitting at silent gaps |
| Clips | The five [fetched clips](clips.md#clips), 750 s of audio, cut from an earlier download of their sources (SHA-256 checked again) |
| Runs | Six, two per threshold, in the order 0.5, 0.3, 0.2, 0.2, 0.3, 0.5 |

### Commands

Run from the repository root (options for the media and result folders left out):

```bash
export PYTHONPATH=src CUDA_VISIBLE_DEVICES="" HF_HUB_DISABLE_XET=1 HF_HUB_OFFLINE=1
CLIPS="humanity-balloons-1937 mr-thank-you-1936 priest-of-darkness-fight-1936 sisters-gion-1936 sisters-gion-quiet-1936"
python -m pewpew_syncro.benchmarks.bench --vad-only --clips $CLIPS --vad-threshold 0.5 0.3 0.2 --vad-merge-gap-s 1   # windows
for T in 0.5 0.3 0.2 0.2 0.3 0.5; do
  python -m pewpew_syncro.benchmarks.bench --asr-only --asr-backend ctranslate2 --preset fast --clips $CLIPS --vad-threshold $T
done
```

Both passes of a threshold wrote identical subtitle files. ASR output can still vary between runs, for example on another machine.

### Per run

All five clips, 138 reference cues. CER is the [speech-only](bench.md#cer) CER. False-drop and vocalization recall (source `asr`) come from `priest-of-darkness-fight-1936`, the only one of these clips with a [`vocalizations.tsv`](vocalizations.md). Causes are those of [unmatched cues](bench.md#unmatched-cues-by-cause).

| Threshold | 0.5 | 0.3 | 0.2 | 0.2 | 0.3 | 0.5 |
| --- | --- | --- | --- | --- | --- | --- |
| Run | 1 | 2 | 3 | 4 | 5 | 6 |
| CER, total | 0.4227 | 0.4785 | 0.4708 | 0.4708 | 0.4785 | 0.4227 |
| Speech false-drop rate | 0.50 (3 of 6) | 0.33 (2 of 6) | 0.33 (2 of 6) | 0.33 (2 of 6) | 0.33 (2 of 6) | 0.50 (3 of 6) |
| Speech lines without any ASR text | 3 | 2 | 1 | 1 | 2 | 3 |
| Vocalization recall | 0.83 (5 of 6) | 0.67 (4 of 6) | 1.00 (6 of 6) | 1.00 (6 of 6) | 0.67 (4 of 6) | 0.83 (5 of 6) |
| Unmatched cues | 11 | 16 | 16 | 16 | 16 | 11 |
| `no_vad_span` | 7 | 6 | 5 | 5 | 6 | 7 |
| `empty_span` | 1 | 0 | 0 | 0 | 0 | 1 |
| `text_unmatched` | 3 | 10 | 11 | 11 | 10 | 3 |
| Segments dropped by the filter | 8 | 6 | 12 | 12 | 6 | 8 |
| Segments shortened by the filter | 3 | 1 | 1 | 1 | 1 | 3 |
| Decode s, total | 254.9 | 233.2 | 226.6 | 223.8 | 228.9 | 241.4 |
| Start deviation, mean / max (s) | 0.72 / 5.85 | 0.79 / 5.85 | 1.11 / 13.70 | 1.11 / 13.70 | 0.79 / 5.85 | 0.72 / 5.85 |
| End deviation, mean / max (s) | 0.73 / 5.09 | 0.85 / 5.09 | 0.84 / 7.80 | 0.84 / 7.80 | 0.85 / 5.09 | 0.73 / 5.09 |

No run dropped a span as silence or decoded one again.

### Per clip

CER, unmatched cues and filter counts were the same in both passes. Causes are `no_vad_span` / `empty_span` / `text_unmatched`.

| Clip | CER 0.5 | CER 0.3 | CER 0.2 | Causes 0.5 | Causes 0.3 | Causes 0.2 | Dropped / shortened 0.5 | 0.3 | 0.2 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| humanity-balloons-1937 | 0.4172 | 0.5030 | 0.5799 | 0 / 0 / 1 | 0 / 0 / 8 | 0 / 0 / 9 | 3 / 1 | 2 / 0 | 5 / 0 |
| mr-thank-you-1936 | 0.2470 | 0.2267 | 0.2065 | 0 / 0 / 1 | 0 / 0 / 1 | 0 / 0 / 1 | 1 / 0 | 0 / 0 | 1 / 0 |
| priest-of-darkness-fight-1936 | 1.4032 | 1.5484 | 1.2581 | 7 / 1 / 0 | 6 / 0 / 0 | 5 / 0 / 0 | 3 / 1 | 1 / 1 | 4 / 1 |
| sisters-gion-1936 | 0.3036 | 0.3065 | 0.2806 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 | 1 / 0 | 0 / 0 |
| sisters-gion-quiet-1936 | 0.8093 | 0.9873 | 1.0169 | 0 / 0 / 1 | 0 / 0 / 1 | 0 / 0 / 1 | 1 / 1 | 2 / 0 | 2 / 0 |

`asr_decode_seconds` (without model load), pass 1 / pass 2, and the [merged windows](#whisper-windows) with their summed length in seconds:

| Clip | Decode s, 0.5 | Decode s, 0.3 | Decode s, 0.2 | Windows 0.5 | Windows 0.3 | Windows 0.2 |
| --- | --- | --- | --- | --- | --- | --- |
| humanity-balloons-1937 | 51.7 / 48.9 | 37.6 / 36.5 | 42.3 / 41.7 | 11 (94.2) | 8 (107.2) | 9 (118.9) |
| mr-thank-you-1936 | 60.6 / 56.8 | 53.7 / 51.3 | 39.8 / 39.4 | 13 (61.7) | 12 (67.3) | 9 (82.2) |
| priest-of-darkness-fight-1936 | 39.8 / 36.6 | 37.1 / 36.4 | 47.9 / 47.2 | 8 (16.2) | 8 (24.7) | 10 (34.9) |
| sisters-gion-1936 | 47.5 / 45.4 | 42.5 / 41.9 | 33.4 / 33.3 | 10 (124.6) | 9 (135.6) | 7 (145.3) |
| sisters-gion-quiet-1936 | 55.4 / 53.8 | 62.3 / 62.6 | 63.2 / 62.3 | 12 (63.5) | 14 (66.6) | 14 (73.1) |
| TOTAL | 254.9 / 241.4 | 233.2 / 228.9 | 226.6 / 223.8 | 54 (360.2) | 51 (401.4) | 49 (454.4) |

### Reading these results

- **Total CER is higher at both lower thresholds.** `humanity-balloons-1937` and `sisters-gion-quiet-1936` get worse at both, `mr-thank-you-1936` gets better at both, and the other two differ in direction or barely.
- **The VAD loses fewer cues, but more cues end up without a segment** (11 at 0.5, 16 below). Most of the increase is in `humanity-balloons-1937`: at 0.3 and 0.2 there is no segment between about 51 and 75 s, where 0.5 has several, so 8 reference cues in that stretch are unmatched.
- **At 0.2 three segments are repeated runs of 228 characters:** `フ` from 29.4 to 44.6 s in `humanity-balloons-1937`, `お!` and `あ、` in the fight clip. They count as vocalizations (checked with a one-off script), so the CER leaves them out, while timing, unmatched cues and the vocalization scores include them. The recall of 1.00 and the fight clip CER at 0.2 should be read with this. Nobody has listened to these passages.
- **The lower false-drop is one line of six**, on one unchecked annotation.
- **Decode time did not rise** although the windows cover more audio; there are slightly fewer of them. The machine was shared.

### Decision: the default stays `vad_threshold = 0.5`

The rule: lower the threshold, to the better of 0.3 and 0.2, only if the speech-only CER does not rise in either pass and the `no_vad_span` cues fall. **Neither value meets it:**

| Against 0.5, both passes | 0.3 | 0.2 |
| --- | --- | --- |
| CER, speech only, total (0.5: 0.4227) | 0.4785, rises | 0.4708, rises |
| `no_vad_span` cues (0.5: 7) | 6, falls | 5, falls |

The VAD loses one or two cues less, but the total CER rises by about 0.05 and 5 more cues end up without a segment.

**The result is not too close to call, so no GPU run on the threshold is pending.** Both passes of each setting gave the same CER, and both lower values fail the same condition.

Limits of this evidence: only the `ctranslate2` backend on a CPU was run, not `transformers` (the default backend) or a GPU; `dbz-goku-vs-vegeta` was not run; the references are unchecked machine drafts ([clips.md](clips.md#open-points)); and not every clip is worse (`mr-thank-you-1936` improves at both values). `vad_pad_ms` was run end to end later: [the default stays 30](#decision-the-default-stays-vad_pad_ms--30).

## CPU int8: VAD padding

End-to-end ASR with `vad_pad_ms` 30 (the default), 200 and 400. **CPU int8 numbers from the `ctranslate2` backend, not comparable in absolute terms to the GPU baseline** ([GPU report block](bench_result.md), [presets.md](presets.md#results-gpu)). `dbz-goku-vs-vegeta` was not run: its local, copyrighted video is not in its clip folder ([clips.md](clips.md)).

| | |
| --- | --- |
| Date | 2026-12-05 |
| Commit | `3a3e983` |
| Machine | CPU only (Intel i5-14600KF, 14 cores, 20 threads), Linux 7.3.3; `CUDA_VISIBLE_DEVICES=""`; not an idle machine (1-minute load average 5.9 before the first run, 5.1 to 7.1 between the runs, 5.7 after the last) |
| Software | Python 3.12.16 (an existing virtual environment, not `uv run`), torch 2.15.0+cpu, faster-whisper 1.2.1, ctranslate2 4.9.1, silero-vad 6.3, transformers 5.24.1, ffmpeg 9.0.2 from imageio-ffmpeg 0.8.2 |
| Model | `fast` preset: Whisper large-v3-turbo, int8, beams 1, batch size 8 |
| Other settings | Defaults: threshold 0.5, minimum speech 250 ms, merge gap 1 s, no re-decoding, no splitting at silent gaps |
| Clips | The five [fetched clips](clips.md#clips), 750 s of audio, cut from an earlier download of their sources (checksums verified by the fetch command) |
| Runs | Six, two per value, in the order 30, 200, 400, 400, 200, 30 |

### Commands

Run from the repository root, with the clips and the model already fetched:

```bash
export PYTHONPATH=src CUDA_VISIBLE_DEVICES="" HF_HUB_DISABLE_XET=1 HF_HUB_OFFLINE=1
CLIPS="humanity-balloons-1937 mr-thank-you-1936 priest-of-darkness-fight-1936 sisters-gion-1936 sisters-gion-quiet-1936"
python -m pewpew_syncro.benchmarks.bench --vad-only --clips $CLIPS --vad-pad-ms 30 200 400 --vad-merge-gap-s 1 --output benchmarks/results/vad-pad/vad-only.json   # windows
N=0
for PAD in 30 200 400 400 200 30; do
  N=$((N + 1))
  python -m pewpew_syncro.benchmarks.bench --asr-only --asr-backend ctranslate2 --preset fast --clips $CLIPS --vad-pad-ms $PAD --output benchmarks/results/vad-pad/run$N-$PAD.json
done
```

Both passes of a value wrote identical subtitle files.

### Per run

All five clips, 138 reference cues. CER is the [speech-only](bench.md#cer) CER. The bench `TOTAL` leaves out the two clips [not comparable on CER](clips.md#not-comparable-on-cer). The CER over all five clips was computed with a one-off script, not part of the bench, from the saved subtitle files; the same script reproduced every per-clip CER and the bench `TOTAL` of all six runs. Timing deviations cover only the reference cues that a segment overlaps. False-drop and vocalization recall (source `asr`) come from `priest-of-darkness-fight-1936`.

| `vad_pad_ms` | 30 | 200 | 400 | 400 | 200 | 30 |
| --- | --- | --- | --- | --- | --- | --- |
| Run | 1 | 2 | 3 | 4 | 5 | 6 |
| CER, bench `TOTAL` (three clips) | 0.3203 | 0.3063 | 0.3102 | 0.3102 | 0.3063 | 0.3203 |
| CER, all five clips | 0.4227 | 0.4189 | 0.4309 | 0.4309 | 0.4189 | 0.4227 |
| Start deviation, mean / max (s) | 0.718 / 5.85 | 0.682 / 5.95 | 0.759 / 6.15 | 0.759 / 6.15 | 0.682 / 5.95 | 0.718 / 5.85 |
| End deviation, mean / max (s) | 0.730 / 5.09 | 0.736 / 4.91 | 0.754 / 4.97 | 0.754 / 4.97 | 0.736 / 4.91 | 0.730 / 5.09 |
| Cues without a segment (of 138) | 11 | 18 | 19 | 19 | 18 | 11 |
| `no_vad_span` | 7 | 7 | 7 | 7 | 7 | 7 |
| `empty_span` | 1 | 1 | 0 | 0 | 1 | 1 |
| `text_unmatched` | 3 | 10 | 12 | 12 | 10 | 3 |
| Decode s, total | 249.0 | 200.1 | 178.9 | 177.2 | 200.3 | 245.1 |
| Speech false-drop rate | 0.50 (3 of 6) | 0.50 (3 of 6) | 0.33 (2 of 6) | 0.33 (2 of 6) | 0.50 (3 of 6) | 0.50 (3 of 6) |
| Vocalization recall | 0.83 (5 of 6) | 1.00 (6 of 6) | 1.00 (6 of 6) | 1.00 (6 of 6) | 1.00 (6 of 6) | 0.83 (5 of 6) |
| Segments dropped / shortened by the filter | 8 / 3 | 8 / 7 | 2 / 1 | 2 / 1 | 8 / 7 | 8 / 3 |

No run dropped a span as silence or decoded one again.

### Per clip

CER, unmatched cues, deviations and filter counts were the same in both passes. Causes are `no_vad_span` / `empty_span` / `text_unmatched`; their sum is the number of cues without a segment.

| Clip | CER 30 | CER 200 | CER 400 | Causes 30 | Causes 200 | Causes 400 | Dropped / shortened 30 | 200 | 400 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| humanity-balloons-1937 | 0.4172 | 0.4615 | 0.4645 | 0 / 0 / 1 | 0 / 0 / 9 | 0 / 0 / 9 | 3 / 1 | 2 / 4 | 1 / 1 |
| mr-thank-you-1936 | 0.2470 | 0.2024 | 0.2348 | 0 / 0 / 1 | 0 / 0 / 0 | 0 / 0 / 2 | 1 / 0 | 2 / 1 | 1 / 0 |
| priest-of-darkness-fight-1936 | 1.4032 | 0.7903 | 1.5484 | 7 / 1 / 0 | 7 / 1 / 0 | 7 / 0 / 0 | 3 / 1 | 3 / 2 | 0 / 0 |
| sisters-gion-1936 | 0.3036 | 0.2719 | 0.2691 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| sisters-gion-quiet-1936 | 0.8093 | 0.9237 | 0.8475 | 0 / 0 / 1 | 0 / 0 / 1 | 0 / 0 / 1 | 1 / 1 | 1 / 0 | 0 / 0 |

| Mean deviation (s), start; end | 30 | 200 | 400 |
| --- | --- | --- | --- |
| humanity-balloons-1937 | 0.537; 0.439 | 0.640; 0.831 | 0.548; 0.747 |
| mr-thank-you-1936 | 0.856; 1.167 | 0.984; 1.155 | 1.115; 1.134 |
| priest-of-darkness-fight-1936 | 2.150; 0.800 | 1.800; 1.185 | 2.200; 0.620 |
| sisters-gion-1936 | 0.705; 0.718 | 0.545; 0.511 | 0.686; 0.738 |
| sisters-gion-quiet-1936 | 0.515; 0.602 | 0.494; 0.695 | 0.346; 0.362 |

`asr_decode_seconds` (without model load), pass 1 / pass 2, and the [merged windows](#whisper-windows) with their summed length in seconds:

| Clip | Decode s, 30 | Decode s, 200 | Decode s, 400 | Windows 30 | Windows 200 | Windows 400 |
| --- | --- | --- | --- | --- | --- | --- |
| humanity-balloons-1937 | 50.2 / 49.1 | 33.0 / 33.6 | 33.5 / 33.1 | 11 (94.2) | 7 (101.3) | 7 (103.9) |
| mr-thank-you-1936 | 58.5 / 57.4 | 52.6 / 52.4 | 40.6 / 39.9 | 13 (61.7) | 12 (66.8) | 9 (73.8) |
| priest-of-darkness-fight-1936 | 37.7 / 36.6 | 26.1 / 25.4 | 25.1 / 24.7 | 8 (16.2) | 5 (21.7) | 5 (23.7) |
| sisters-gion-1936 | 47.2 / 47.1 | 42.8 / 43.0 | 42.8 / 42.9 | 10 (124.6) | 9 (130.9) | 9 (133.6) |
| sisters-gion-quiet-1936 | 55.5 / 54.8 | 45.7 / 45.8 | 36.9 / 36.6 | 12 (63.5) | 10 (68.7) | 8 (74.3) |
| TOTAL | 249.0 / 245.1 | 200.1 / 200.3 | 178.9 / 177.2 | 54 (360.2) | 43 (389.4) | 38 (409.3) |

### Reading these results

- **The two CER totals disagree at 400.** At 200 both are slightly lower than at 30 (by 0.014 over three clips, 0.004 over five). At 400 the bench `TOTAL` is lower by 0.010, the CER over all five clips higher by 0.008.
- **Not every clip moves the same way:** `mr-thank-you-1936` and `sisters-gion-1936` improve at both values, `humanity-balloons-1937` and `sisters-gion-quiet-1936` get worse at both, and the fight clip improves at 200 and gets worse at 400.
- **Padding recovered no cue from the VAD** (`no_vad_span` stays 7, as in the [grid](#findings)), **but more cues end up without a segment.** Most of the increase is in `humanity-balloons-1937`: at 200 and 400 no segment covers the eight reference cues between about 54 and 75 s, where 30 has several. The [lower thresholds](#reading-these-results-2) lost text in this stretch too.
- **The mean deviations are therefore not like for like:** they leave out the 7 or 8 additional cues without a segment.
- **At 200 and 400 the fight clip has a repeated run `あ、` of 223 characters** at about 142 to 144 s. It counts as a vocalization, so the CER leaves it out, while timing, unmatched cues and the vocalization scores include it; the recall of 1.00 comes from this run, which alone overlaps the vocalization `ああああ`, where 30 has a speech segment. Its speech text has 69 (200), 101 (30) and 124 (400) characters after CER normalisation, against a reference of 62.
- **The lower false-drop at 400 is one line without its words:** `ここで消えた！` is overlapped by `どうもいいね`.
- **Decode time fell with fewer windows,** by about 19 % at 200 and 28 % at 400 (means of the two passes), although the windows cover more audio. The machine was shared.

### Decision: the default stays `vad_pad_ms = 30`

The rule: raise the value to 200 or 400 only if, in both passes, neither the bench `TOTAL` CER nor the speech-only CER over all five clips rises, and the mean start and end deviations do not get worse. If the two CER totals disagree, the CER counts as risen. **Neither value meets it:**

| Against 30, both passes | 200 | 400 |
| --- | --- | --- |
| CER, bench `TOTAL` (30: 0.3203) | 0.3063, falls | 0.3102, falls |
| CER, speech only, all five clips (30: 0.4227) | 0.4189, falls | 0.4309, rises |
| Start deviation, mean (30: 0.718 s) | 0.682, better | 0.759, worse |
| End deviation, mean (30: 0.730 s) | 0.736, worse | 0.754, worse |

- **400 fails** on the five-clip CER, which counts although the bench `TOTAL` falls, and on both deviations.
- **200 misses narrowly,** only on the mean end deviation, by 0.006 s. Its CER gains are small (0.004 over five clips) and two clips get worse.
- **Padding also did not do what it was tried for:** no cue is recovered from the VAD, and 18 (200) or 19 (400) instead of 11 cues end up without a segment. The deviations leave these cues out. The shorter decode time on this path is not part of the rule.

Because 200 missed so narrowly and only one backend on a CPU was run, it was run again on a GPU, see [below](#gpu-confirmation-200-against-30). `Config.vad_pad_ms` stays 30.

Limits of this evidence (CPU run): only the `ctranslate2` backend on a CPU was run, not `transformers` (the default backend) or a GPU; `dbz-goku-vs-vegeta` was not run; values between and above these were not run; the references are unchecked machine drafts ([clips.md](clips.md#open-points)) and nobody listened to the audio.

### GPU confirmation: 200 against 30

Run on the RX 9070 on 2026-12-07 (commit `31c6130`, `transformers`, `--asr-only`, all six clips, two passes of each value, `fast` and `best`, no allocator variable). Blocks: [30, pass 1](bench_vad-pad-30-run1_20261207.md), [200, pass 1](bench_vad-pad-200-run1_20261207.md), [30, pass 2](bench_vad-pad-30-run2_20261207.md), [200, pass 2](bench_vad-pad-200-run2_20261207.md), all `ok`. The CER, the deviations and the counts are the same in both passes; only the times differ.

| `TOTAL`, 30 against 200 | `fast` 30 | `fast` 200 | `best` 30 | `best` 200 |
| --- | --- | --- | --- | --- |
| CER, bench `TOTAL` | 0.333 | 0.347, rises | 0.345 | 0.313, falls |
| Mean start deviation (s) | 0.65 | 0.70, worse | 0.71 | 0.60, better |
| Mean end deviation (s) | 0.60 | 0.66, worse | 0.69 | 0.67, better |
| Speech false-drop (`asr`) | 0.227 | 0.227 | 0.227 | 0.227 |
| Vocalization recall (`asr`) | 0.786 | 0.786 | 0.929 | 0.857 |
| Unmatched cues | 18 | 16 | 19 | 18 |
| Windows decoded | 64 | 50 | 64 | 50 |
| ASR decode, pass 1 / pass 2 (s) | 26.4 / 28.8 | 24.0 / 30.7 | 44.6 / 47.1 | 43.6 / 47.5 |

**The rule is not met, so the default stays 30** (`Config.vad_pad_ms` is unchanged). `fast` fails it on the bench `TOTAL` CER (0.333 to 0.347) and on both mean deviations, in both passes. `best` passes the parts that the blocks show (CER 0.345 to 0.313, both deviations better), but `vad_pad_ms` is one value for both presets, and the speech-only CER over all clips that the rule also asks for cannot be computed: the subtitle files of the run are not committed.

- **The CPU run's picture does not carry over:** there 200 lowered both CER totals; here it lowers the CER of `best` by 0.032 and raises that of `fast` by 0.014. The same padding helps one model and hurts the other.
- **No decode gain either:** the windows fall from 64 to 50, but the decode times of the two passes overlap (`fast` 26.4 and 28.8 s against 24.0 and 30.7 s; the spread between passes is as large as the difference).
- **Limits:** one backend, one machine, the references are unchecked machine drafts. A `best`-only value would need a separate setting per preset and the speech-only CER from the subtitle files; no ticket is proposed for it, because the rule does not ask for one.

## VAD rescue pass (experimental)

The opt-in `--vad-rescue-threshold P` ([how it works](../usage.md#rescue-pass-experimental)) is the experimental option for the [lost lines](../known-limitations.md#missing-lines-in-fast-fight-heavy-scenes) that the first VAD pass does not find. The three single-setting sweeps above (threshold, minimum speech, padding) change the first pass for every clip and did not meet their rules; the rescue pass leaves the first pass alone and decodes only extra spans from a second pass at the lower threshold `P`, and keeps what it decodes only under the rescue keep rule: drop when `avg_logprob < -0.7` or `no_speech_prob > 0.3`, then the hallucination filter. The rule is the same on both backends; `ctranslate2` applies it per segment and also decodes with the tighter limits, `transformers` scores each rescued window once after decoding (a teacher-forced pass) and keeps or drops it as a whole, decoding with the normal guards ([details](../usage.md#rescue-pass-experimental)). It is off by default (`vad_rescue_threshold = None`).

**Expected effect (to check, not a result):** the speech false-drop of the two fight clips falls below 0.227 (5 of 22 lines lost, `best` on the RX 9070, [VAD on](bench_vad-on_20261207.md)); the CER stays no worse than the 0.345 of the bench `TOTAL` (and the speech-only CER over the clips does not rise); the ASR decode grows by a few seconds (44.2 s for the six clips at the defaults, [block](bench_vad-merge-gap-1_20261207.md)). The pass would become a default only if all three hold (a decision for a later task, with the [rule for CER](#decision-the-default-stays-vad_pad_ms--30)).

**CPU result on `priest-of-darkness-fight-1936`: not measured.** The planned run (`--asr-only --preset fast --clips priest-of-darkness-fight-1936`, once without the flag and once with `--vad-rescue-threshold 0.3`, on the CPU) stopped before decoding because the Whisper weights of the `fast` preset (`openai/whisper-large-v3-turbo`) were not in the cache and the sandbox did not allow their download. So lost lines, CER, decode time and the counts of rescued spans and kept segments have no value yet; nothing in this section is a measured figure.

**GPU confirmation: pending.** The part [`vad-rescue-gpu`](open-measurements.md#vad-rescue-gpu) of [`scripts/founder-measure.sh`](bench.md#founder-measurement-script) runs all clips, both fight clips included, `--asr-only --preset best` on the `transformers` backend, without the flag and with `--vad-rescue-threshold 0.3`. It measures the pass with the keep rule applied on the `transformers` path (per rescued window, scored after decoding); the `transformers` scores have so far only been checked on a tiny random-weight Whisper, never on the real model, so how they compare with the `ctranslate2` scores is open. Its two blocks are to be committed as `bench_vad-rescue-off_<date>.md` and `bench_vad-rescue-on_<date>.md`, and this section is then to be filled with their figures.

## Extra speech pass: FireRedVAD (experimental)

The opt-in `--vad-extra firered` ([how it works](../usage.md#extra-speech-pass-experimental)) is the second experimental option for the [lost lines](../known-limitations.md#missing-lines-in-fast-fight-heavy-scenes): FireRedVAD runs on the CPU over the audio, and the spans it finds outside the first-pass windows are decoded under the same keep rule as the rescue pass. It is off by default (`vad_extra = None`). The aim was the same as for the rescue pass: lost lines below 0.227 (5 of 22), a CER no worse than the 0.345 of [Baseline Stage 1](presets.md#baseline-stage-1), and the speech-only CER not rising.

**CPU run, 2026-12-08 (commit `ff2cc68`).** `best`, `transformers` backend on the CPU (no GPU), `--asr-only`, the settings of Baseline Stage 1, off against `--vad-extra firered`. **`dbz-goku-vs-vegeta` is local-only and was not in the worktree** (the blocks say `skipped`), so the run has five clips, and 4 of the 22 annotated speech lines (hence the 0.227 itself) cannot be formed from it. Blocks, all `ok`: [off, all five clips](bench_vad-extra-off-cpu_20261208.md); on, in two runs because one process could not finish five clips within the two-hour limit of a background command: [priest and both sisters clips](bench_vad-extra-on-cpu-a_20261208.md) and [balloons and mr-thank-you](bench_vad-extra-on-cpu-b_20261208.md). The `TOTAL` of each on block covers only its clips, so the two figures below that are marked *recomputed* come from the subtitle files of the five on-clips together. The two on runs ran at the same time, one beside a stale process, so **their seconds are inflated and not comparable with the off run**; the CER, the lines and the counts are not affected.

| Five clips, CPU | Off | `--vad-extra firered` |
| --- | --- | --- |
| CER, comparable `TOTAL` (balloons, mr-thank-you, `sisters-gion-1936`), *recomputed* | 0.343 | 0.348, rises |
| CER, speech only, all five clips, *recomputed* | 0.460 | 0.480, rises |
| CER per clip: balloons / mr-thank-you / sisters-gion | 0.550 / 0.219 / 0.293 | 0.556 / 0.219 / 0.293 |
| CER of the two clips that are not comparable: priest / sisters-gion-quiet | 1.403 / 0.869 | 1.452 / 0.945 |
| Speech false-drop (`asr`), `priest-of-darkness-fight-1936` | 0.333 (2 of 6) | 0.167 (1 of 6) |
| Unmatched cues, five clips | 9 | 8 |
| Spans found / extra windows decoded / segments kept | n/a | 205 / 38 / 8 (7 speech lines) |
| ASR decode, five clips (s) | 4647 | 8744, inflated (see above) |

Per clip, spans found / windows decoded / segments kept: priest 32 / 22 / 3, `sisters-gion-1936` 55 / 1 / 0, `sisters-gion-quiet-1936` 41 / 9 / 4, balloons 43 / 4 / 1, mr-thank-you 34 / 2 / 0.

**What the added lines are.** The pass added 7 speech lines and removed none. Two are real: `やろう!` at 50.8 s and 123.2 s of the priest clip overlap annotated cues, which is the one recovered line and the fall of the false-drop. The other 5 overlap no reference cue: `ただいま`, `古田 母は?` and `これが 母もんやはらへ` on `sisters-gion-quiet-1936`, `ほら` on `humanity-balloons-1937`, and `はい` within 1 s of a cue on the quiet clip. The three on the quiet clip read like text invented on noise, but the references of that clip are unreliable, so this is a reading, not a count of hallucinations. The `ほら` line is what raises the comparable CER (balloons 0.550 to 0.556).

**Verdict against the aim: not met, the default stays off.**

- **Lost lines below 0.227:** not confirmable, because the figure needs dbz. On the one annotated clip that was run, 1 of 6 lines was recovered (0.333 to 0.167), a single line.
- **CER no worse than Baseline Stage 1:** not met. The comparable `TOTAL` is 0.348 against 0.343 without the pass on the same clips (the GPU baseline of 0.345 has six clips, so it is a different set), and the speech-only CER of the five clips rises from 0.460 to 0.480. Both totals rise, so under the [rule for CER](#decision-the-default-stays-vad_pad_ms--30) it counts as risen.
- **Decode time:** not measured cleanly (see above). The pass decoded 38 extra windows.

**GPU confirmation: open, and nothing waits for it.** The part [`vad-extra-firered-gpu`](open-measurements.md#vad-extra-firered-gpu) of [`scripts/founder-measure.sh`](bench.md#founder-measurement-script) runs the pass off and on over all clips (dbz included, so it can give the 22-line figure) and the episode with the pass against the ~350 s of `best`. Its blocks are to be committed as `bench_vad-extra-off_<date>.md`, `bench_vad-extra-on_<date>.md` and `bench_vad-extra-episode_<date>.md`, and this section then gets the GPU figures next to the CPU ones.

## CPU: VAD on the separated voice stem

The [VAD-only](bench.md) counts of the two annotated clips on the original mix and on the voice stem that [BandIt Plus](../research/voice-separation-trial.md) separates from it. All runs at the default VAD settings (threshold 0.5, pad 30 ms, minimum speech 250 ms, merge gap 1 s).

| | `priest-of-darkness-fight-1936` | `dbz-goku-vs-vegeta` |
| --- | --- | --- |
| Date | 2026-12-05 | 2026-12-05 |
| Commit | `c3f13ee` | `c3f13ee` |
| Run by | agent | founder |
| VAD machine | CPU (Intel i5-14600KF, 14 cores, 20 threads), Linux 7.3.3; not an idle machine | CPU (Intel i5-14600KF, 14 cores, 20 threads), Linux 7.3.3 |
| Software | Python 3.12.16, `uv` with the extra `separation-cpu`: torch 2.11.0+cpu, msst 0.1.0, silero-vad 6.3, ffmpeg 9.0.2 (imageio-ffmpeg 0.8.2 in the bench and the separation, a system ffmpeg 9.0.2 for the wrapping) | `uv` with the extra `separation-rocm`: torch 2.11.0+rocm7.2; ffmpeg n9.0.2 from imageio-ffmpeg for the wrapping; other versions not reported |
| Separation | on the CPU, for this measurement | the earlier [GPU run](../research/voice-separation-trial.md#gpu-result) on the RX 9070 |
| Clip | 150 s, fetched with the command below (source verified) | 195.3 s, local video (SHA-256 checked) |
| Annotation ([unchecked](vocalizations.md#sources-of-the-current-annotation)) | 12 cues: 6 speech, 6 vocalization; 11 ambiguous | 24 cues: 16 speech, 8 vocalization; 13 ambiguous |
| Runs | One separation, one VAD run per input | One separation, one VAD run per input |

The stems of this section were separated with the old whole-file trial script, which is gone; the commands below use the step's worker (`separation_worker`, in parts of 300 s), which separates the same model but may differ slightly at the part seams. The recorded counts are those of the old script's stems.

### Commands: `priest-of-darkness-fight-1936`

From the repository root, after [downloading the weights and config](../research/voice-separation-trial.md#3-weights-and-config):

```bash
export HF_HUB_OFFLINE=1 CUDA_VISIBLE_DEVICES=""
CLIP=priest-of-darkness-fight-1936
uv run --extra separation-cpu pewpew-syncro-fetch-clips --only $CLIP
uv run --extra separation-cpu python -m pewpew_syncro.separation_worker \
  benchmarks/media/$CLIP/clip.mkv --language ja --ffmpeg "$(command -v ffmpeg)" --model-dir benchmarks/media/bandit-plus --cpu \
  --voice-out benchmarks/results/voice-separation/priest-cpu/voice.wav \
  --background-out benchmarks/results/voice-separation/priest-cpu/rest.wav
mkdir -p benchmarks/results/vad-stem/$CLIP
ffmpeg -i benchmarks/results/voice-separation/priest-cpu/voice.wav -c:a copy benchmarks/results/vad-stem/$CLIP/clip.mkv
# original mix
uv run --extra separation-cpu pewpew-syncro-bench --vad-only --clips $CLIP \
  --output benchmarks/results/vad-stem/vad-original.json
# voice stem
uv run --extra separation-cpu pewpew-syncro-bench --vad-only --clips $CLIP \
  --media benchmarks/results/vad-stem --output benchmarks/results/vad-stem/vad-stem.json
```

`--media` only changes where the bench looks for `<clip>/clip.mkv`. `ja.srt` and `vocalizations.tsv` come from `benchmarks/clips/<clip>/` in both runs.

### Commands: `dbz-goku-vs-vegeta`

From the repository root of the checkout that holds the [local video](../research/voice-separation-trial.md#input-clip) and the `voice.wav` of the GPU run:

```bash
STEMS=benchmarks/results/vad-stem
mkdir -p $STEMS/dbz-goku-vs-vegeta
FFMPEG=$(uv run --extra separation-rocm python -c "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())")
"$FFMPEG" -y -i benchmarks/results/voice-separation/dbz-gpu/voice.wav -c:a copy $STEMS/dbz-goku-vs-vegeta/clip.mkv
# original mix
uv run --extra separation-rocm pewpew-syncro-bench --vad-only --clips dbz-goku-vs-vegeta \
  --output $STEMS/dbz-original.json
# voice stem; without clip.mkv the bench would measure the original video instead
test -s $STEMS/dbz-goku-vs-vegeta/clip.mkv && \
  uv run --extra separation-rocm pewpew-syncro-bench --vad-only --clips dbz-goku-vs-vegeta \
  --media $STEMS --output $STEMS/dbz-stem.json
```

The checkout of the run had one untracked file in the clip folder, `clip.range`. The bench does not read it.

### Result: `priest-of-darkness-fight-1936`

| `priest-of-darkness-fight-1936` | Original mix (before) | Voice stem (after) |
| --- | --- | --- |
| Cues without VAD span (`no_vad_span`, of 12) | 7 | 9 |
| Speech false-drop rate (speech lines without a span) | 0.333 (2 of 6) | 0.500 (3 of 6) |
| Vocalizations lost (without a span) | 5 of 6 (0.833) | 6 of 6 (1.000) |
| Spans (after merging) | 8 | 2 |
| Span seconds (of 150 s) | 16.2 | 5.0 |

**On this clip the VAD finds less on the voice stem than on the original mix:** two more cues have no span (net one speech line and one vocalization), and the spans shrink from 16.2 to 5.0 s. The counts do not say which cues lost or gained a span.

- The original mix gives the same counts, spans and span seconds as the [250 ms row](#cpu-vad-minimum-speech-duration) at merge gap 1 s, measured with torch 2.15.0.
- The stem has as many samples as the original audio and is quieter: mean volume -41.5 dB against -27.0 dB, peak -6.4 dB against -2.4 dB (`ffmpeg -i FILE -vn -ac 1 -ar 16000 -af volumedetect -f null -`). Whether the level affects the counts was [tested afterwards](#level-normalised-stem-priest-of-darkness-fight-1936).
- The separation took 1047.5 s for the 150 s (`wall_seconds`, 419 s per audio minute), with a peak host RSS of 2.24 GiB and no error.

### Result: `dbz-goku-vs-vegeta`

From the founder's two report blocks, which are not kept in the repository.

| `dbz-goku-vs-vegeta` | Original mix (before) | Voice stem (after) |
| --- | --- | --- |
| Cues without VAD span (`no_vad_span`, of 24) | 9 | 7 |
| Speech false-drop rate (speech lines without a span) | 0.188 (3 of 16) | 0.062 (1 of 16) |
| Vocalizations lost (without a span) | 6 of 8 (0.750) | 6 of 8 (0.750) |
| Spans (after merging) | 10 | 12 |
| Span seconds (of 195.3 s) | 40.8 | 41.7 |

**On this clip the VAD loses fewer speech lines on the voice stem:** net two fewer have no span. The vocalization count is unchanged, and the spans grow by only 0.9 s. The counts do not say which cues lost or gained a span.

- The original mix has the same `no_vad_span` count and speech false-drop as the GPU [`best` baseline](bench_best_20261205.md).

### Conclusion

**VAD on the voice stem is not a fix path for the Phase 3 (dub) entry condition, as measured.** The condition is that speech lines dropped by the VAD are solved, because they would become silence once the original voice is removed. The two clips point in opposite directions:

| Without a VAD span, original mix → voice stem | `priest-of-darkness-fight-1936` | `dbz-goku-vs-vegeta` | Both, added by hand |
| --- | --- | --- | --- |
| Speech lines | 2 → 3 of 6 | 3 → 1 of 16 | 5 → 4 of 22 |
| Vocalizations | 5 → 6 of 6 | 6 → 6 of 8 | 11 → 12 of 14 |
| All cues | 7 → 9 of 12 | 9 → 7 of 24 | 16 → 16 of 36 |

- Over both clips the stem saves a net one speech line and no cue, and 4 of 22 speech lines still get no span.
- The numbers do not rule out the VAD as the place to fix the loss either: on `dbz-goku-vs-vegeta`, at the same settings, the stem as input left only 1 instead of 3 speech lines without a span. Why the other clip gets worse is not known.

Limits of this evidence: two clips with unchecked annotations, VAD only (a span does not mean that Whisper writes the line), default settings only, the two stems separated on different devices, and nobody listened to them for this measurement. No pipeline code, default or config changed.

### Level-normalised stem: `priest-of-darkness-fight-1936`

Whether the VAD finds more on the priest voice stem when the stem is raised to the mean level of the original mix. The stem was separated again, and the VAD ran at the default settings on it as it is (sanity run) and on a normalised copy.

| | |
| --- | --- |
| Date | 2026-12-05 |
| Commit | `9ec64c4` |
| Run by | agent |
| Machine and software | CPU (Intel i5-14600KF, 14 cores, 20 threads), Linux 7.3.3; Python 3.12.16, `uv` with the extra `separation-cpu`: torch 2.11.0+cpu, msst 0.1.0, silero-vad 6.3, imageio-ffmpeg 0.8.2 (ffmpeg 9.0.2) in the bench and the separation, a system ffmpeg 9.0.2 for wrapping, gain and levels |
| Separation | as [above](#commands-priest-of-darkness-fight-1936), on the CPU: 1079.6 s, peak host RSS 2.19 GiB, no error. The audio stream is identical to that of the first separation (same MD5) |
| Normalisation | one static gain over the whole stem, ffmpeg `volume=15.8dB`, written as 32-bit float |
| Runs | One separation, one VAD run per input |
| Report blocks | [not normalised](bench_vad-stem-priest_20261205.md), [normalised](bench_vad-stem-priest_normalised_20261205.md) |

From the repository root, with the clip fetched and the weights in place:

```bash
export HF_HUB_OFFLINE=1 CUDA_VISIBLE_DEVICES=""
CLIP=priest-of-darkness-fight-1936
STEM=benchmarks/results/voice-separation/priest-cpu-regen
OUT=benchmarks/results/vad-stem-norm
uv run --extra separation-cpu python -m pewpew_syncro.separation_worker \
  benchmarks/media/$CLIP/clip.mkv --language ja --ffmpeg "$(command -v ffmpeg)" --model-dir benchmarks/media/bandit-plus --cpu \
  --voice-out $STEM/voice.wav --background-out $STEM/rest.wav
mkdir -p $OUT/raw/$CLIP $OUT/normalised/$CLIP
ffmpeg -i $STEM/voice.wav -c:a copy $OUT/raw/$CLIP/clip.mkv
ffmpeg -i $STEM/voice.wav -af volume=15.8dB -c:a pcm_f32le $OUT/normalised/$CLIP/clip.mkv
for FILE in benchmarks/media/$CLIP/clip.mkv $OUT/raw/$CLIP/clip.mkv $OUT/normalised/$CLIP/clip.mkv; do
  # levels of the file
  ffmpeg -i $FILE -vn -ac 1 -ar 16000 -af volumedetect -f null -
  # levels of the audio as the bench extracts it
  ffmpeg -i $FILE -vn -af aresample=16000,aformat=sample_fmts=s16:channel_layouts=mono,volumedetect -f null -
done
for INPUT in raw normalised; do
  uv run --extra separation-cpu pewpew-syncro-bench --vad-only --clips $CLIP \
    --media $OUT/$INPUT --output $OUT/vad-stem-$INPUT.json
done
```

Levels in dB from `volumedetect`, mean / peak:

| Input | Of the file | As the bench extracts it (16 kHz mono, 16 bit) |
| --- | --- | --- |
| Original mix | -27.0 / -2.4 | -27.0 / -2.6 |
| Voice stem before normalising | -41.5 / -6.4 | -41.5 / -6.4 |
| Voice stem after normalising | -27.0 / 0.0 | -27.1 / 0.0 |

The first command measures before its `-ac` and `-ar` conversion, on the 44.1 kHz stereo samples. The gain is larger than the 14.5 dB between the two mean levels because the stem's loudest peaks then exceed full scale and are clipped in the 16-bit conversion, which lowers the mean (with 14.5 dB it reads -27.9 dB). In the extracted audio 2163 of 2400015 samples of the normalised stem are at full scale.

| `priest-of-darkness-fight-1936` | Cues without VAD span (`no_vad_span`, of 12) | Speech false-drop rate (speech lines without a span) | Vocalizations lost (without a span) | Spans (after merging) | Span seconds (of 150 s) |
| --- | --- | --- | --- | --- | --- |
| Voice stem, separated again, not normalised (sanity run) | 9 | 0.500 (3 of 6) | 6 of 6 (1.000) | 2 | 5.0 |
| Voice stem, level-normalised | 9 | 0.500 (3 of 6) | 6 of 6 (1.000) | 2 | 5.1 |

**Level-normalising the stem is not a fix path for the lost speech lines (Phase 3 entry) and can be dropped, as far as a static gain goes.** The sanity run reproduces the recorded 9 of 12 cues without a span and 5.0 s of spans. Raising the stem to the mean level of the original mix changes none of the counts and adds 0.1 s of spans, still far from the 7 of 12 and 16.2 s on the [original mix](#result-priest-of-darkness-fight-1936), so the lower overall level does not explain why the VAD finds less on this stem. This rests on one clip with an unchecked annotation, VAD only at default settings and one method: time-varying normalisation such as ffmpeg's `loudnorm` was not run, the clipping of the peaks was not separated from the effect of the gain, and nobody listened to the audio.
