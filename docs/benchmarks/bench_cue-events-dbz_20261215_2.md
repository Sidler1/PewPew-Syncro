# Cue events

Lost cue: an annotated cue that overlaps none of the windows Silero's default settings give the ASR. Events are FireRedVAD's labels (speech, singing, music; `none` = none covers at least 50% of the cue); `n/a` = no stem. Silero max p: the largest speech probability of any 32 ms chunk in the cue on the mix.

## dbz-goku-vs-vegeta

9 of 24 annotated cues are lost.

| cue | text | kind | events (mix) | events (stem) | Silero max p | Silero max p (stem) | window found (stem) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 3 | ああああ | vocalization | speech+singing+music | none | 0.00 | 0.82 | yes |
| 4 | ん？ | vocalization | none | none | 0.03 | 0.93 | no |
| 5 | どうしたカカロット！そんな程度じゃないだろ！ | speech | speech+music | speech | 0.40 | 1.00 | yes |
| 16 | ああああ | vocalization | singing+music | none | 0.00 | 0.00 | no |
| 17 | ああああ | vocalization | speech+music | none | 0.01 | 0.00 | no |
| 18 | ああああ | vocalization | speech+singing+music | none | 0.04 | 0.96 | yes |
| 19 | バカ！ | speech | singing+music | none | 0.00 | 0.00 | no |
| 20 | ああああ | vocalization | music | none | 0.15 | 0.00 | no |
| 21 | えっ | speech | music | none | 0.45 | 1.00 | yes |

## Summary

| kind | lost | mix: speech | mix: other | stem: speech | stem: other |
| --- | --- | --- | --- | --- | --- |
| speech | 3 | 1 | 2 | 1 | 2 |
| vocalization | 6 | 3 | 3 | 0 | 6 |

`speech` = FireRedVAD's speech label covers the cue (among others); `other` = it does not. Stem counts cover only the clips that have a stem.

lost on the mix / recovered on the stem (speech): 3 / 2
lost on the mix / recovered on the stem (vocalization): 6 / 2

Recovered: lost on the mix and a decode window overlaps the cue on the voice stem (same VAD settings). Clips without a stem are not counted; their stem values are `n/a`. When no lost cue of a kind has a stem result, the first number counts the cues lost on the mix and the recovery is `n/a` (not measured).
