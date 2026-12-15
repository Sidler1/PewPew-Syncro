# Founder measurement run summary 20261215

Written by scripts/founder-measure.sh (run at 20261215T110215Z UTC, separation extra rocm, episode file: given).

| part | status | exit code | detail or reason | last error line |
|---|---|---|---|---|
| separation-clips | not run | - | not selected | - |
| separation-clips-bandit-v2 | not run | - | not selected | - |
| separation-episode | ok | - | 1 run | - |
| separation-episode-bandit-v2 | ok | - | 1 run | - |
| regression-baseline | not run | - | not selected | - |
| vad-on-off-gpu | not run | - | not selected | - |
| vad-merge-gap-gpu | not run | - | not selected | - |
| vad-pad-gpu | not run | - | not selected | - |
| translation-vram-gpu | not run | - | not selected | - |
| translation-12b-quants | not run | - | not selected | - |
| translation-context-gpu | not run | - | not selected | - |
| translation-swap | not run | - | not selected | - |
| asr-beams-batch1 | not run | - | not selected | - |
| batch-spread | not run | - | not selected | - |
| episode-merge-gap-3 | not run | - | not selected | - |
| vad-extra-episode | not run | - | not selected | - |
| asr-split-gaps-gpu | ok | - | 4 runs | - |
| vad-rescue-gpu | ok | - | 2 runs, reused from asr-split-gaps-gpu (split-off-run1) | - |
| vad-extra-firered-gpu | ok | - | 2 runs, reused from asr-split-gaps-gpu (split-off-run1) | - |
| cue-events-dbz | ok | - | 1 run, the table is kept as bench_cue-events-dbz_20261215_2.md; voice stem made (bandit-v2-multi, batch size 1, benchmarks/results/cue-events-stems/dbz-goku-vs-vegeta.voice.wav) | - |
| dub-timing-episode | ok | - | 1 run on benchmarks/results/separation/20261215T110218Z/episode-best/Arifureta S01-E1 EngSub - Prox.de.srt, the report is kept as bench_dub-timing-episode_20261215.md | - |
| overlord-human-reference | ok | - | 1 run, the block is kept as bench_overlord-human_20261215_2.md, the baseline as bench_human-reference-baseline_20261215.md | - |
| overlord-separation | not run | - | not selected | - |
