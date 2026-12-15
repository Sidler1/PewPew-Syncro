# Listening sheet

Listen to each excerpt (20 s) and fill in the three empty columns of its row. Nothing needs typing in a terminal:
open this file in any text editor, write into the table cells and save it under the same name.
Then send it back: paste the filled table into the chat or commit the saved file as it is.

- **speech audible in background (yes/no):** can you still hear a voice or words in the excerpt?
- **artefacts 1–5:** 1 = clean, 5 = very disturbing (swirls, pumping, holes where the music or effects should be).
- **seam audible (yes/no):** for the `seam` rows only: do you hear a jump or change where two parts meet, in the middle?

Rows of one excerpt for different models stand next to each other. The metrics are those of the result files:
`voice_leakage` and `leakage_floor` (share of time with speech in the background stem, 0 = none, inside and outside the
cues) and `voice_dB` (voice stem against the mix inside the cues). `absent` = the result file has no value, always for
`mix` rows (the mix is not a stem). `seam` rows of the clips show the metrics of the run in parts, the `seam` rows of an
episode those of the whole background stem against the episode's own ASR transcript. When two models have results of the
same episode, the same seam number is the same time in both: a seam that only one model's run has shows `missing` in the
excerpt cell of the other model's row (nothing to listen to there).

| clip or episode                | model           | kind   | excerpt                                                                                                       | voice_leakage | leakage_floor | voice_dB | speech audible in background (yes/no) | artefacts 1–5 | seam audible (yes/no) |
|--------------------------------|-----------------|--------|---------------------------------------------------------------------------------------------------------------|---------------|---------------|----------|---------------------------------------|---------------|-----------------------|
| Arifureta S01-E1 EngSub - Prox | bandit-plus     | seam 1 | `benchmarks/results/separation/20261215T110218Z/excerpts/Arifureta S01-E1 EngSub - Prox.background_seam1.wav` | 0.249         | 0.007         | -6.0     | yes                                   |               |                       |
| Arifureta S01-E1 EngSub - Prox | bandit-v2-multi | seam 1 | `benchmarks/results/separation/20261215T111332Z/excerpts/Arifureta S01-E1 EngSub - Prox.background_seam1.wav` | 0.046         | 0.001         | -5.0     | yes                                   |               |                       |
| Arifureta S01-E1 EngSub - Prox | bandit-plus     | seam 2 | `benchmarks/results/separation/20261215T110218Z/excerpts/Arifureta S01-E1 EngSub - Prox.background_seam2.wav` | 0.249         | 0.007         | -6.0     | yes (so ziemlich alles)               |               |                       |
| Arifureta S01-E1 EngSub - Prox | bandit-v2-multi | seam 2 | missing: this model's run has no such excerpt                                                                 | absent        | absent        | absent   |                                       |               |                       |
| Arifureta S01-E1 EngSub - Prox | bandit-plus     | seam 4 | missing: this model's run has no such excerpt                                                                 | absent        | absent        | absent   |                                       |               |                       |
| Arifureta S01-E1 EngSub - Prox | bandit-v2-multi | seam 4 | `benchmarks/results/separation/20261215T111332Z/excerpts/Arifureta S01-E1 EngSub - Prox.background_seam4.wav` | 0.046         | 0.001         | -5.0     | no                                    | 1             |                       |
