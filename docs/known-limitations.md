# Known limitations (alpha)

The measurements are in the [Baseline Stage 1](benchmarks/presets.md#baseline-stage-1).

## Missing lines in fast, fight-heavy scenes

In such scenes, about one in five spoken lines was observed to get no subtitle: 5 of 22 annotated lines (0.227) in two [fight clips](benchmarks/presets.md#observation-clips), with both presets. **This is an observation, not an exact measurement:** the references are unchecked machine drafts, so some of these lines may not be in the audio.

The cause is the voice activity detection (VAD), which does not find these lines ([finding 1](benchmarks/presets.md#findings-and-next-steps)). Three tuning attempts did not help enough to change a default: a lower speech threshold, a shorter minimum speech duration and more padding ([VAD measurements](benchmarks/vad-sweep.md), run on the CPU with only one of the two fight clips).

The output video keeps the original audio, so you can hear a missing line and add it to the `.srt` file by hand.

## NVIDIA (CUDA) is untested

The pipeline has not been tested on an NVIDIA GPU. Feedback on [installing](install-cuda.md) and running it there is welcome.

## 8 GB graphics cards

The target of 8 GB VRAM was only checked on a 16 GB card (AMD Radeon RX 9070). There the pipeline peak was 6.12 GiB with the `best` preset and 3.68 GiB with `fast` ([Baseline Stage 1](benchmarks/presets.md#baseline-stage-1)); an [earlier run](benchmarks/presets.md#batch-size-gpu) of `best` at the same batch size measured 6.46 GiB. Feedback from real 8 GB cards is welcome.
