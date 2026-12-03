# VAD sweep

Which speech lines the Silero VAD loses before Whisper sees them, for a grid of `vad_threshold` and `vad_pad_ms` ([Voice activity detection](../usage.md#voice-activity-detection)). Measured with `pewpew-syncro-bench --vad-only`, which runs ffmpeg and the VAD on the CPU, without Whisper or Ollama.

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
