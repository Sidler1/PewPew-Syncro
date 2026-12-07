# Known limitations (alpha)

The measurements are in the [Baseline Stage 1](benchmarks/presets.md#baseline-stage-1).

## Missing lines in fast, fight-heavy scenes

In such scenes, about one in five spoken lines was observed to get no subtitle: 5 of 22 annotated lines (0.227) in two [fight clips](benchmarks/presets.md#observation-clips), with both presets. **This is an observation, not an exact measurement:** the references are unchecked machine drafts, so some of these lines may not be in the audio.

The cause is the voice activity detection (VAD), which does not find these lines ([finding 1](benchmarks/presets.md#findings-and-next-steps)). Three tuning attempts did not help enough to change a default: a lower speech threshold, a shorter minimum speech duration and more padding ([VAD measurements](benchmarks/vad-sweep.md), run on the CPU with only one of the two fight clips). A GPU run of the padding (200 against 30 ms, all six clips) did not fix it either: it helped `best` (CER 0.345 to 0.313) and hurt `fast` (0.333 to 0.347), and the lost lines stayed at 0.227 ([figures](benchmarks/vad-sweep.md#gpu-confirmation-200-against-30)).

Turning the VAD off (`--no-vad`) recovers most of them but is not a fix. On the RX 9070 with `best`, on the same two fight clips ([VAD on](benchmarks/bench_vad-on_20261207.md), [VAD off](benchmarks/bench_vad-off_20261207.md)), the lost lines fell from 0.227 (5 of 22) to 0.091 (2 of 22). In exchange the CER of `dbz-goku-vs-vegeta` rose from 0.347 to 0.531, the vocalization recall fell from 0.929 to 0.571 and the speech recognition took 7.7 times as long (147.8 s against 19.1 s). The default stays VAD on ([details](benchmarks/bench.md#vad-on-and-off-gpu-comparison)).

There is an **experimental, opt-in** option for these lines: `--vad-rescue-threshold P` (for example `0.3`, [usage](usage.md#rescue-pass-experimental)) runs a second, more sensitive VAD pass and decodes only the speech it finds outside the first-pass windows. What it decodes is kept only if `avg_logprob` is at least -0.7 and `no_speech_prob` at most 0.3, and it passes the hallucination filter. The rule is the same on `ctranslate2` and `transformers`; the difference is that `ctranslate2` judges each segment (and also decodes with the tighter limits), while `transformers` scores each rescued window once after decoding and keeps or drops it as a whole. It is off by default. The expected effect is lost lines below 0.227, a total CER no worse than 0.345 and a few seconds more decode; that is the aim, not a result. The CPU check on `priest-of-darkness-fight-1936` could not be run (the Whisper weights were not available to it), so there are no numbers yet. The GPU confirmation is pending in the founder-measure part [`vad-rescue-gpu`](benchmarks/open-measurements.md#vad-rescue-gpu); until it is run, the default stays off ([details](benchmarks/vad-sweep.md#vad-rescue-pass-experimental)).

The output video keeps the original audio, so you can hear a missing line and add it to the `.srt` file by hand.

## Files whose audio starts after the video

Some files hold an audio track that starts after the video (for example 0.5 s in). The audio extraction reads both start times from the first frames and pads the start of the extracted audio with silence by that difference, in whole milliseconds, both for the 16 kHz audio that the recognition reads and for the [voice separation](usage.md#voice-separation). So the subtitles and the stems share the time base of the video, as the skip ranges and chapter times do. Audio that starts with the video or earlier is not changed (no negative shift), and a start that ffmpeg cannot report counts as 0. Subtitles written for such a file before this change show up early by the offset (the recognition counted from the start of the audio, not of the video) and need a new run.

## NVIDIA (CUDA) is untested

The pipeline has not been tested on an NVIDIA GPU. Feedback on [installing](install-cuda.md) and running it there is welcome.

## 8 GB graphics cards

The target of 8 GB VRAM was only checked on a 16 GB card (AMD Radeon RX 9070). There the pipeline peak was 6.12 GiB with the `best` preset and 3.68 GiB with `fast` ([Baseline Stage 1](benchmarks/presets.md#baseline-stage-1)); an [earlier run](benchmarks/presets.md#batch-size-gpu) of `best` at the same batch size measured 6.46 GiB. Feedback from real 8 GB cards is welcome.
