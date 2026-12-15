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
episode those of the whole background stem against the episode's own ASR transcript.

| clip or episode | model | kind | excerpt | voice_leakage | leakage_floor | voice_dB | speech audible in background (yes/no) | artefacts 1–5 | seam audible (yes/no) |
|---|---|---|---|---|---|---|---|---|---|
| built-inakura-terraces | bandit-v2-multi | mix | `benchmarks/results/separation/20261215T011549Z/excerpts/built-inakura-terraces.mix.wav` | absent | absent | absent |  |  |  |
| built-inakura-terraces | bandit-v2-multi | background | `benchmarks/results/separation/20261215T011549Z/excerpts/built-inakura-terraces.background.wav` | 0.000 | 0.000 | -0.9 |  |  |  |
| built-inakura-terraces | bandit-v2-multi | seam 1 | `benchmarks/results/separation/20261215T011549Z/excerpts/built-inakura-terraces.background_seam1.wav` | 0.000 | 0.000 | -0.9 |  |  |  |
| dbz-goku-vs-vegeta | bandit-v2-multi | mix | `benchmarks/results/separation/20261215T011549Z/excerpts/dbz-goku-vs-vegeta.mix.wav` | absent | absent | absent |  |  |  |
| dbz-goku-vs-vegeta | bandit-v2-multi | background | `benchmarks/results/separation/20261215T011549Z/excerpts/dbz-goku-vs-vegeta.background.wav` | 0.000 | 0.000 | -4.7 |  |  |  |
| dbz-goku-vs-vegeta | bandit-v2-multi | seam 1 | `benchmarks/results/separation/20261215T011549Z/excerpts/dbz-goku-vs-vegeta.background_seam1.wav` | 0.000 | 0.000 | -4.7 |  |  |  |
| dbz-goku-vs-vegeta | bandit-v2-multi | seam max | `benchmarks/results/separation/20261215T011549Z/excerpts/dbz-goku-vs-vegeta.background_seam_max.wav` | 0.000 | 0.000 | -4.7 |  |  |  |
| humanity-balloons-1937 | bandit-v2-multi | mix | `benchmarks/results/separation/20261215T011549Z/excerpts/humanity-balloons-1937.mix.wav` | absent | absent | absent |  |  |  |
| humanity-balloons-1937 | bandit-v2-multi | background | `benchmarks/results/separation/20261215T011549Z/excerpts/humanity-balloons-1937.background.wav` | 0.231 | 0.273 | -1.7 |  |  |  |
| humanity-balloons-1937 | bandit-v2-multi | seam 1 | `benchmarks/results/separation/20261215T011549Z/excerpts/humanity-balloons-1937.background_seam1.wav` | 0.231 | 0.273 | -1.7 |  |  |  |
| mr-thank-you-1936 | bandit-v2-multi | mix | `benchmarks/results/separation/20261215T011549Z/excerpts/mr-thank-you-1936.mix.wav` | absent | absent | absent |  |  |  |
| mr-thank-you-1936 | bandit-v2-multi | background | `benchmarks/results/separation/20261215T011549Z/excerpts/mr-thank-you-1936.background.wav` | 0.125 | 0.015 | -1.9 |  |  |  |
| mr-thank-you-1936 | bandit-v2-multi | seam 1 | `benchmarks/results/separation/20261215T011549Z/excerpts/mr-thank-you-1936.background_seam1.wav` | 0.125 | 0.015 | -1.9 |  |  |  |
| overlord-dialogue | bandit-plus | mix | `benchmarks/results/separation/20261215T013354Z/excerpts-human/overlord-dialogue.mix.wav` | absent | absent | absent |  |  |  |
| overlord-dialogue | bandit-v2-multi | mix | `benchmarks/results/separation/20261215T013519Z/excerpts-human/overlord-dialogue.mix.wav` | absent | absent | absent |  |  |  |
| overlord-dialogue | bandit-plus | background | `benchmarks/results/separation/20261215T013354Z/excerpts-human/overlord-dialogue.background.wav` | 0.262 | 0.137 | -1.1 |  |  |  |
| overlord-dialogue | bandit-v2-multi | background | `benchmarks/results/separation/20261215T013519Z/excerpts-human/overlord-dialogue.background.wav` | 0.000 | 0.054 | -0.2 |  |  |  |
| overlord-fight | bandit-plus | mix | `benchmarks/results/separation/20261215T013354Z/excerpts-human/overlord-fight.mix.wav` | absent | absent | absent |  |  |  |
| overlord-fight | bandit-v2-multi | mix | `benchmarks/results/separation/20261215T013519Z/excerpts-human/overlord-fight.mix.wav` | absent | absent | absent |  |  |  |
| overlord-fight | bandit-plus | background | `benchmarks/results/separation/20261215T013354Z/excerpts-human/overlord-fight.background.wav` | 0.074 | 0.004 | -1.8 |  |  |  |
| overlord-fight | bandit-v2-multi | background | `benchmarks/results/separation/20261215T013519Z/excerpts-human/overlord-fight.background.wav` | 0.000 | 0.000 | -1.7 |  |  |  |
| overlord-music | bandit-plus | mix | `benchmarks/results/separation/20261215T013354Z/excerpts-human/overlord-music.mix.wav` | absent | absent | absent |  |  |  |
| overlord-music | bandit-v2-multi | mix | `benchmarks/results/separation/20261215T013519Z/excerpts-human/overlord-music.mix.wav` | absent | absent | absent |  |  |  |
| overlord-music | bandit-plus | background | `benchmarks/results/separation/20261215T013354Z/excerpts-human/overlord-music.background.wav` | 0.546 | 0.184 | -47.9 |  |  |  |
| overlord-music | bandit-v2-multi | background | `benchmarks/results/separation/20261215T013519Z/excerpts-human/overlord-music.background.wav` | 0.189 | 0.024 | -15.7 |  |  |  |
| overlord-quiet | bandit-plus | mix | `benchmarks/results/separation/20261215T013354Z/excerpts-human/overlord-quiet.mix.wav` | absent | absent | absent |  |  |  |
| overlord-quiet | bandit-v2-multi | mix | `benchmarks/results/separation/20261215T013519Z/excerpts-human/overlord-quiet.mix.wav` | absent | absent | absent |  |  |  |
| overlord-quiet | bandit-plus | background | `benchmarks/results/separation/20261215T013354Z/excerpts-human/overlord-quiet.background.wav` | 0.473 | 0.413 | -4.8 |  |  |  |
| overlord-quiet | bandit-v2-multi | background | `benchmarks/results/separation/20261215T013519Z/excerpts-human/overlord-quiet.background.wav` | 0.000 | 0.058 | -0.9 |  |  |  |
| priest-of-darkness-fight-1936 | bandit-v2-multi | mix | `benchmarks/results/separation/20261215T011549Z/excerpts/priest-of-darkness-fight-1936.mix.wav` | absent | absent | absent |  |  |  |
| priest-of-darkness-fight-1936 | bandit-v2-multi | background | `benchmarks/results/separation/20261215T011549Z/excerpts/priest-of-darkness-fight-1936.background.wav` | 0.072 | 0.017 | -10.9 |  |  |  |
| priest-of-darkness-fight-1936 | bandit-v2-multi | seam 1 | `benchmarks/results/separation/20261215T011549Z/excerpts/priest-of-darkness-fight-1936.background_seam1.wav` | 0.072 | 0.017 | -10.9 |  |  |  |
| priest-of-darkness-fight-1936 | bandit-v2-multi | seam max | `benchmarks/results/separation/20261215T011549Z/excerpts/priest-of-darkness-fight-1936.background_seam_max.wav` | 0.072 | 0.017 | -10.9 |  |  |  |
| sisters-gion-1936 | bandit-v2-multi | mix | `benchmarks/results/separation/20261215T011549Z/excerpts/sisters-gion-1936.mix.wav` | absent | absent | absent |  |  |  |
| sisters-gion-1936 | bandit-v2-multi | background | `benchmarks/results/separation/20261215T011549Z/excerpts/sisters-gion-1936.background.wav` | 0.264 | 0.062 | -1.7 |  |  |  |
| sisters-gion-1936 | bandit-v2-multi | seam 1 | `benchmarks/results/separation/20261215T011549Z/excerpts/sisters-gion-1936.background_seam1.wav` | 0.264 | 0.062 | -1.7 |  |  |  |
| sisters-gion-1936 | bandit-v2-multi | seam max | `benchmarks/results/separation/20261215T011549Z/excerpts/sisters-gion-1936.background_seam_max.wav` | 0.264 | 0.062 | -1.7 |  |  |  |
| sisters-gion-quiet-1936 | bandit-v2-multi | mix | `benchmarks/results/separation/20261215T011549Z/excerpts/sisters-gion-quiet-1936.mix.wav` | absent | absent | absent |  |  |  |
| sisters-gion-quiet-1936 | bandit-v2-multi | background | `benchmarks/results/separation/20261215T011549Z/excerpts/sisters-gion-quiet-1936.background.wav` | 0.602 | 0.123 | -7.0 |  |  |  |
| sisters-gion-quiet-1936 | bandit-v2-multi | seam 1 | `benchmarks/results/separation/20261215T011549Z/excerpts/sisters-gion-quiet-1936.background_seam1.wav` | 0.602 | 0.123 | -7.0 |  |  |  |
