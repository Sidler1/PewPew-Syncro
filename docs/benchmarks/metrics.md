# Benchmark metrics

`pewpew_syncro.benchmarks.metrics` scores a pipeline result against the reference subtitles of a [benchmark clip](clips.md). It uses the standard library only.

| Function | Result |
| --- | --- |
| `parse_srt(text)` | List of cues (`Segment` with `start`, `end` in seconds, and `text`). Accepts a BOM, CRLF, `,` or `.` before the milliseconds. |
| `cer(reference, hypothesis)` | Character edit distance divided by reference length; can exceed 1. |
| `chrf(reference, hypothesis)` | chrF score from 0 to 100. |
| `timing_deviation(ref_cues, hyp_segments)` | Dict with `mean_start`, `max_start`, `mean_end`, `max_end` (seconds), `matched` and `unmatched`. |

## CER

Both texts are normalised with Unicode NFKC and casefolding, then whitespace, control characters and punctuation (including `、。！？「」…`) are dropped. An empty reference gives 0.0 for an empty hypothesis and 1.0 otherwise. Use it for Japanese ASR output against `ja.srt`.

## chrF

Character n-grams of order 1 to 6, beta 2, whitespace removed, as in Popović 2015 and the sacrebleu defaults (precision and recall are averaged over the orders, then combined). Punctuation is kept. Pass the concatenated text of all cues for a corpus-level score; n-grams then also span cue boundaries. Two empty texts give 100, one empty text gives 0. Use it for German output against `de.srt`.

## Timing

Each reference cue is aligned to the hypothesis segment with the largest time overlap. A cue without any overlap (touching boundaries do not count) is unmatched and left out of the means and maxima. Several cues may share one segment. With no matched cue the four deviation values are `None`.
