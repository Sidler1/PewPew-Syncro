# Cue events

Lost cue: an annotated cue that overlaps none of the windows Silero's default settings give the ASR. Events are FireRedVAD's labels (speech, singing, music; `none` = none covers at least 50% of the cue); `n/a` = no stem. Silero max p: the largest speech probability of any 32 ms chunk in the cue on the mix.

## dbz-goku-vs-vegeta

9 of 24 annotated cues are lost.

| cue | text | kind | events (mix) | events (stem) | Silero max p |
| --- | --- | --- | --- | --- | --- |
| 3 | (text omitted) | vocalization | speech+singing+music | n/a | 0.00 |
| 4 | (text omitted) | vocalization | none | n/a | 0.03 |
| 5 | (text omitted) | speech | speech+music | n/a | 0.40 |
| 16 | (text omitted) | vocalization | singing+music | n/a | 0.00 |
| 17 | (text omitted) | vocalization | speech+music | n/a | 0.01 |
| 18 | (text omitted) | vocalization | speech+singing+music | n/a | 0.04 |
| 19 | (text omitted) | speech | singing+music | n/a | 0.00 |
| 20 | (text omitted) | vocalization | music | n/a | 0.15 |
| 21 | (text omitted) | speech | music | n/a | 0.45 |

## Summary

| kind | lost | mix: speech | mix: other | stem: speech | stem: other |
| --- | --- | --- | --- | --- | --- |
| speech | 3 | 1 | 2 | 0 | 0 |
| vocalization | 6 | 3 | 3 | 0 | 0 |

`speech` = FireRedVAD's speech label covers the cue (among others); `other` = it does not. Stem counts cover only the clips that have a stem.
