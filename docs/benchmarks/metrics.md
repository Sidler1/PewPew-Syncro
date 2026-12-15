# Benchmark metrics

`pewpew_syncro.benchmarks.metrics` scores a pipeline result against the reference subtitles of a [benchmark clip](clips.md). It uses the standard library only.

| Function | Result |
| --- | --- |
| `parse_srt(text)` | List of cues (`Segment` with `start`, `end` in seconds, and `text`). Accepts a BOM, CRLF, `,` or `.` before the milliseconds. |
| `cer(reference, hypothesis)` | Character edit distance divided by reference length; can exceed 1. |
| `chrf(reference, hypothesis)` | chrF score from 0 to 100. |
| `timing_deviation(ref_cues, hyp_segments)` | Dict with `mean_start`, `max_start`, `mean_end`, `max_end` (seconds), `matched` and `unmatched`. |

## CER

Both texts are normalised with Unicode NFKC and casefolding, then whitespace, control characters and punctuation (including `、。！？「」…`) are dropped. An empty reference gives 0.0 for an empty hypothesis and 1.0 otherwise. Use it for Japanese ASR output against `ja.srt`. Against the human subtitles of the local-only [Overlord clips](clips.md#overlord-clips-local-only-human-references) the bench reports CER in a [separate section](bench.md#human-reference-clips), not in the totals.

## chrF

Character n-grams of order 1 to 6, beta 2, whitespace removed, as in Popović 2015 and the sacrebleu defaults (precision and recall are averaged over the orders, then combined). Punctuation is kept. Pass the concatenated text of all cues for a corpus-level score; n-grams then also span cue boundaries. Two empty texts give 100, one empty text gives 0. Use it for German output against `de.srt`. The chrF against a human German translation is not comparable with the chrF against the machine-translated references (freer translation, different segmentation); see [bench.md](bench.md#human-reference-clips).

## Timing

Each reference cue is aligned to the hypothesis segment with the largest time overlap. A cue without any overlap (touching boundaries do not count) is unmatched and left out of the means and maxima. Several cues may share one segment. With no matched cue the four deviation values are `None`.

## Separation quality

`pewpew_syncro.benchmarks.separation_metrics` (numpy and the ASR step's Silero VAD, CPU) rates a voice separation against the `ja.srt` cues. The bench mode [`--separation`](bench.md#separation-quality) calls it; no real GPU separation has been scored yet. Signals are arrays of shape `(frames,)` or `(frames, channels)` at one sample rate; the mix and the background are compared over their common length. Results are floats or `None` (undefined, for example no cues), so they can go into JSON.

- **Cue intervals.** `cue_intervals(srt_text, duration)` parses the SRT with the parser above, then merges unsorted or overlapping cues and clips them to the track length. `complement_intervals` gives the time outside all cues.
- **`voice_leakage(background, sample_rate, cues, vad)`.** Seconds of VAD speech in the background stem inside the cues, divided by the cue seconds: 0 means no voice is left, 1 means speech in all cue time. Speech outside the cues does not count. `vad(signal, sample_rate)` returns speech spans in seconds and can be replaced (tests use a fake); the default `silero_speech_spans` mixes down to mono, resamples to 16 kHz and uses the ASR step's Silero VAD with the default settings.
- **`mix_speech_in_cues(mix, sample_rate, cues, vad)`.** `voice_leakage` applied to the original mix: the same judge, settings and resampling, so it is the share of the cue time in which Silero hears speech before any separation. It does not depend on the separation model and is computed once per clip.
- **`rms_ratio_db(background, mix, sample_rate, intervals)`.** RMS of the background relative to the RMS of the mix inside the cues, in dB: 0 dB is as loud as the mix, a strongly negative value means the speech was removed from the background.
- **`music_effects_loss_db(mix, background, sample_rate, intervals)`.** Energy of `mix - background` relative to the energy of the mix, in dB, meant for the time outside all cues where the background should equal the mix. 0 dB means all of it was lost.
- **`music_effects_loss_split(mix, background, sample_rate, cues, mix_speech_spans)`.** The same loss as `music_effects_loss_db` over the time outside all cues, but in two parts, split by where the judge hears speech in the **original mix** (not in the background). The judge is Silero with the default settings, the one of `mix_speech_in_cues`; its speech spans on the mix come from the caller, so the bench runs the judge on the mix once per clip (once per episode on the episode path) and uses the spans for `mix_speech_in_cues` and for this split. Out-of-cue time inside those spans is **speech time**, the rest of the out-of-cue time is **speech-free time**; the two lengths add up to the out-of-cue time. Each side has its loss in dB (energy of `mix - background` relative to the energy of the mix in that time, clamped like the other dB values) and its length in seconds. A side shorter than `MIN_SPLIT_SECONDS` (1 s) has no dB value (`None`, shown as `n/a`: a few chunks at the edge of a span are no measurement), but its real seconds are still given; a silent mix in that time gives `None` as well. The bench shows them as `loss out of cues, speech-free dB` with `speech-free s` and `loss out of cues, speech dB` with `speech s`, and as the JSON keys `loss_speech_free_db`, `loss_speech_free_seconds`, `loss_speech_db` and `loss_speech_seconds` ([columns and keys](bench.md#separation-quality)). In the TOTAL row each dB value is the mean over the clips that have a value for that side (clips with `n/a` are left out) and its seconds are the sum over those same clips; with no clip that counts the TOTAL value is `n/a` and its seconds 0. The overall `music_effects_loss_db` (`loss out of cues dB`) is unchanged: same definition, same value, still computed over all out-of-cue time and still the mean over clips in the TOTAL row; it is not the mean of the two split values.

  **Limit.** Silero does not hear shouts and may miss voices under music, so speech-free time can still hold voice that no cue covers (and that the judge missed); a loss there is not proof of a pure music and effects loss. In the same way the loss in speech time can include music and effects under the voice, which leave the background when the voice is taken out. The split says where the judge hears speech in the mix, not what was lost. It ranks no model and recommends no default.

Decibel values are clamped to `DB_FLOOR` (-120 dB) instead of -inf: equal signals (no loss) and a silent background give the floor. A silent mix, or intervals without samples, give `None`.
