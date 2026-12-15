# Founder measurement run summary 20261215

Written by scripts/founder-measure.sh (run at 20261215T011544Z UTC, separation extra rocm, episode file: given).

| part | status | exit code | detail or reason | last error line |
|---|---|---|---|---|
| separation-clips | not run | - | done: use --only ID to repeat | - |
| separation-clips-bandit-v2 | ok | - | 1 run | - |
| separation-episode | failed | 1 | separation-episode: Error: the episode run exited with 1 (a step failed or the run crashed) (0 of 1 runs ok) | Error: the episode run exited with 1 (a step failed or the run crashed) |
| regression-baseline | not run | - | done: use --only ID to repeat | - |
| vad-on-off-gpu | not run | - | backlog: pass --include-backlog | - |
| vad-merge-gap-gpu | not run | - | backlog: pass --include-backlog | - |
| vad-pad-gpu | not run | - | backlog: pass --include-backlog | - |
| translation-vram-gpu | not run | - | backlog: pass --include-backlog | - |
| translation-12b-quants | not run | - | backlog: pass --include-backlog | - |
| translation-context-gpu | not run | - | backlog: pass --include-backlog | - |
| translation-swap | not run | - | backlog: pass --include-backlog | - |
| asr-beams-batch1 | not run | - | backlog: pass --include-backlog | - |
| batch-spread | not run | - | backlog: pass --include-backlog | - |
| episode-merge-gap-3 | not run | - | hold: pass --include-hold | - |
| vad-extra-episode | not run | - | hold: pass --include-hold | - |
| asr-split-gaps-gpu | failed | 1 | split-off-run1: built-inakura-terraces: peak RSS after transcribe 840.2 MiB (0 of 4 runs ok) | built-inakura-terraces: peak RSS after transcribe 840.2 MiB |
| vad-rescue-gpu | failed | 1 | vad-rescue-off: built-inakura-terraces: peak RSS after transcribe 840.2 MiB (0 of 2 runs ok), reused from asr-split-gaps-gpu (split-off-run1) | built-inakura-terraces: peak RSS after transcribe 840.2 MiB |
| vad-extra-firered-gpu | failed | 1 | vad-extra-off: built-inakura-terraces: peak RSS after transcribe 840.2 MiB (0 of 2 runs ok), reused from asr-split-gaps-gpu (split-off-run1) | built-inakura-terraces: peak RSS after transcribe 840.2 MiB |
| cue-events-dbz | ok | - | 1 run, the table is kept as bench_cue-events-dbz_20261215.md | - |
| dub-timing-episode | skipped | - | no episode part of this run succeeded, so there is no episode de.srt (separation-episode, or an episode part on hold such as vad-extra-episode, must run and succeed first) | - |
| overlord-human-reference | failed | 1 | overlord-human: overlord-dialogue: peak RSS after transcribe 843.4 MiB (0 of 1 runs ok) | overlord-dialogue: peak RSS after transcribe 843.4 MiB |
| overlord-separation | ok | - | 2 runs | - |
