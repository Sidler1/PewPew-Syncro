# Dub timing: German speaking time against the cue slot

The first number for [Phase 3](../research/state-of-the-art.md#ranked-candidate-improvements) (dubbing): how long the German reference text of a clip takes to speak, estimated from its syllables, against the time its cue slot gives. It is an offline text estimate on the CPU: no TTS, no model, no audio. It says how often a German line is **too long for its slot**, so a dub would need a faster voice, a duration-controlled TTS or a shorter translation. It is not a TTS measurement and says nothing about how a voice sounds.

## Method

Command (stdlib only, CPU, no GPU, no media; implementation `src/pewpew_syncro/benchmarks/dub_timing.py`, see [bench.md](bench.md#dub-timing)):

```bash
python -m pewpew_syncro.benchmarks.dub_timing --top 5 --output benchmarks/results/dub-timing.md --json benchmarks/results/dub-timing.json
```

With no path it reads `benchmarks/clips/*/de.srt`; any other `de.srt` (an episode's output) can be given as an argument. Raw output of the run below: `benchmarks/results/dub-timing.md` and `.json` (git-ignored, not in the repository).

- **Slot.** `end - start` of the cue in `de.srt`.
- **Syllables.** A vowel-group count for German: each of `a e i o u y ä ö ü` is a syllable; `ei ie au eu äu ai ay ey` and the long-vowel spellings `aa ee oo` count once; any other pair of vowels counts twice (Poet, Museum); `u` after `q` is not a vowel (Quelle). A run of digits counts as a number read aloud: one syllable for one digit, two per digit for longer numbers (23 gives 4, 1936 gives 8). Subtitle markup, punctuation, `♪` and other scripts count nothing.
- **Speaking time.** `syllables / SYLLABLES_PER_SECOND_DE`, with `SYLLABLES_PER_SECOND_DE = 5.97`.
- **Ratio.** Speaking time over slot. Above 1.0 the line does not fit its slot at that rate.
- **Skipped.** A cue with a slot of zero or less (`zero_length`) or without a syllable (`empty`) is counted separately and never enters a median or share. In this run none was skipped.
- **Shares** are strictly above 1.0, 1.2 and 1.5. A paired `ja.srt` only adds the Japanese text and slot of the most-overlapping cue to the tables.

### The rate and its source

5.97 syllables per second is the figure for German in Pellegrino, Coupé and Marsico, "A cross-language perspective on speech information rate", *Language* 87(3), 2011, pp. 539-558 ([doi:10.1353/lan.2011.0057](https://doi.org/10.1353/lan.2011.0057)); the same paper gives about 6.2 for English and 7.8 for Japanese. The task that wrote the module took the figure and the DOI from memory; they were **not re-read from the paper here** (the host is not reachable from the sandbox), so check them against the paper before the number is quoted anywhere else. The paper measures read-aloud texts without pauses; a TTS voice, an actor or a fast character can be slower or faster, so a share over 1.0 moves with the rate.

### Limits of the estimate

- **The reference is machine-made.** `de.srt` is an AI translation (Claude Sonnet 5.5) of `ja.srt`, one German cue per Japanese cue with the same index and timestamps ([clips.md](clips.md)), not human-checked. `ja.srt` is itself a machine-reconciled draft. The German text is therefore not an independent measurement of what a dub script would be.
- **The slot is the Japanese cue's time.** It comes from the Japanese cue, not from the original actor's pauses: a cue can include silence, or be cut short where the machine draft split a line. This is why the table shows the Japanese slot and text next to the German ones.
- **The heuristic counts letters, not sounds.** It can be off by one on a word (a final `ie` as in Familie, a vowel pair at a compound seam). Over a cue the errors mostly cancel, but a single cue's ratio is good to about one syllable, which is 10 to 20 % of a short cue.
- **One fixed rate** for all voices, characters and emotions; no pause, breath or lead-in is modelled.
- **Four clips, 126 cues, one translator.** Three are 1930s live-action films and one is a quiet scene of the same film as another; none is anime. The reading below is a baseline for the idea, not a statistic about anime dubbing.
- **There is no anime number yet, and no number for an episode.** It will come from the collected founder script, not from a separate run: the part [`dub-timing-episode`](open-measurements.md#dub-timing-episode) of `scripts/founder-measure.sh` runs this module on the episode's `de.srt` that the episode part [`separation-episode`](open-measurements.md#separation-episode) of the same run leaves behind. It is CPU only (no model, no GPU). Its report will be kept as `docs/benchmarks/bench_dub-timing-episode_<date>.md`. **Status: open**, until the collected script has run with `--episode FILE`; every number on this page is from the four clips.

## Clips

Four clips have a `de.srt` in the worktree and were run. Skipped because the folder has no `de.srt` (only `ja.srt`, or a machine annotation): `dbz-goku-vs-vegeta` and `priest-of-darkness-fight-1936` (their references hold Japanese and vocalization annotation only).

## Result

Run of the module on those four references, CPU, 5.97 syllables per second, no cue skipped:

| file | cues | skipped (zero length) | skipped (empty) | median ratio | > 1.0 | > 1.2 | > 1.5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| humanity-balloons-1937 | 27 | 0 | 0 | 0.63 | 14.8 % | 0.0 % | 0.0 % |
| mr-thank-you-1936 | 24 | 0 | 0 | 0.52 | 4.2 % | 0.0 % | 0.0 % |
| sisters-gion-1936 | 57 | 0 | 0 | 0.93 | 40.4 % | 17.5 % | 3.5 % |
| sisters-gion-quiet-1936 | 18 | 0 | 0 | 0.70 | 0.0 % | 0.0 % | 0.0 % |
| total | 126 | 0 | 0 | 0.72 | 22.2 % | 7.9 % | 1.6 % |

In cues: 28 of 126 are over 1.0 (4, 1, 23 and 0 per clip in the table's order), 10 over 1.2 (all in `sisters-gion-1936`) and 2 over 1.5 (both in `sisters-gion-1936`). All the clips together hold 246.3 s of slots against 177.4 s of estimated speech.

### Longest ratios

The five longest ratios of each clip (cue number in `de.srt`, slot and estimate in seconds, ja = the Japanese cue that overlaps most):

**humanity-balloons-1937**

| cue | text | slot s | syllables | estimate s | ratio | ja slot s | ja text |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 16 | Yoshichi, was bringt es, einem Blinden die Augen zu verbinden? | 2.65 | 18 | 3.02 | 1.14 | 2.65 | 与七、目くらに目隠しして何になるんだ |
| 24 | Das möchte ich gern hören. | 1.10 | 7 | 1.17 | 1.07 | 1.10 | 聞かせてもらいたいね |
| 4 | Sonst geht einem die Kraft aus. | 1.15 | 7 | 1.17 | 1.02 | 1.15 | 元気がなくなるよ |
| 11 | Du hast meins gegessen! | 1.00 | 6 | 1.01 | 1.01 | 1.00 | わしのを食ったな |
| 2 | Hat man denn kein schlechtes Gewissen gegenüber dem Toten? | 2.75 | 16 | 2.68 | 0.97 | 2.75 | 死んだ仏にすまないって 気が起こらないのかね |

**mr-thank-you-1936**

| cue | text | slot s | syllables | estimate s | ratio | ja slot s | ja text |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 3 | Entschuldigen Sie bitte die Wartezeit, meine Damen und Herren. | 2.94 | 18 | 3.02 | 1.03 | 2.94 | 皆さん、お待ち遠さまでした |
| 15 | Entschuldigen Sie die Mühe. | 1.35 | 8 | 1.34 | 0.99 | 1.35 | すみませんね |
| 18 | Auf Wiedersehen. | 0.90 | 5 | 0.84 | 0.93 | 0.90 | さようなら |
| 7 | Wenn es dir dort gut geht, lass es mich gleich wissen. | 2.65 | 12 | 2.01 | 0.76 | 2.65 | 気がよかったらすぐ知らしてね |
| 9 | Gute Orte gibt es sowieso nirgends. | 2.45 | 11 | 1.84 | 0.75 | 2.45 | どうせいいとこなんかあるもんか |

**sisters-gion-1936**

| cue | text | slot s | syllables | estimate s | ratio | ja slot s | ja text |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 34 | Ich habe es für bare Münze genommen. | 0.83 | 12 | 2.01 | 2.42 | 0.83 | 真に受けてから |
| 39 | Du brauchst nicht gleich wütend zu werden. | 0.86 | 9 | 1.51 | 1.75 | 0.86 | 怒らんでもええがな |
| 36 | Einen Gönner besorge ich mir schon richtig, das zeige ich dir. | 2.05 | 17 | 2.85 | 1.39 | 2.05 | 旦那はん、ちゃんとちゃんと こしらえてみせるがな |
| 6 | Wenn ihr euch nicht entscheiden könnt: Unser Laden ist es ja nicht. | 1.95 | 16 | 2.68 | 1.37 | 1.95 | 迷ったらうちの店ではないし |
| 26 | Wo soll es so einen Gönner geben? | 1.31 | 10 | 1.68 | 1.28 | 1.31 | そんな旦那はんがおすかいな |

**sisters-gion-quiet-1936**

| cue | text | slot s | syllables | estimate s | ratio | ja slot s | ja text |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 7 | Gehen wir zur Aufmunterung aus. | 1.71 | 9 | 1.51 | 0.88 | 1.71 | 景気直しに行こう。 |
| 3 | Alle haben sich Sorgen gemacht und Sie gesucht. | 2.48 | 13 | 2.18 | 0.88 | 2.48 | 皆心配して捜しましたね。 |
| 9 | kommen Sie erst mit zu mir nach Hause, | 1.91 | 10 | 1.68 | 0.88 | 1.91 | とにかく私のうちまで行って |
| 5 | Wo stecken Sie bloß? | 0.99 | 5 | 0.84 | 0.85 | 0.99 | どこにおいやす？ |
| 13 | Hat sie Sie nicht gefragt? | 1.22 | 6 | 1.01 | 0.82 | 1.22 | あんたに聞いてしまへん？ |

**Total, the five longest of all 126 cues** (all from `sisters-gion-1936`: cues 34, 39, 36, 6 and 26, as in its table above).

## Reading for Phase 3

These are readings of an estimate on four machine-translated clips, not findings about the final dub.

- **Most lines fit, a minority do not.** The median ratio is 0.72, so a typical German cue takes about three quarters of its slot at 5.97 syllables per second. 28 of 126 cues (22.2 %) are over 1.0, 10 (7.9 %) over 1.2 and 2 (1.6 %) over 1.5. A dub that speaks the German text as is, at that rate, would overrun about one cue in five.
- **It is not spread evenly.** 23 of the 28 overruns, and all cues over 1.2, lie in `sisters-gion-1936`: a Kansai-dialect exchange with many 1 to 2 s slots, where a short Japanese phrase became a longer German sentence (cue 34: 12 syllables in 0.83 s). The other three clips have 5 overruns in 69 cues, and the largest is 1.14. The ratio is high where the slot is short: 13 of the 26 cues with a slot under 1.5 s in that clip are over 1.0.
- **The overrun is small in syllables.** The median overrun of the 28 cues is about 1.4 syllables beyond the slot's capacity; most are below 3, the worst cue (cue 34) about 7. That is within reach of a faster voice or one shorter word, but not of silence: a 2.4 ratio needs the voice at 2.4 times the rate or the sentence cut to a third of its length.
- **TTS duration control.** A TTS has to meet the slot, not only sound right. For the 8 % of cues over 1.2 the voice would have to speak at least 20 % faster, which is likely to be noticeable (a hypothesis, not measured here), so a duration control in the voice model (the length-controlled comparator of [rank 8](../research/state-of-the-art.md#ranked-candidate-improvements): OmniVoice `duration`, F5-TTS `fix_duration`, test use only because of their weights' licence) is not enough on its own at the extreme end, and the text has to change for those. For cues at 1.0 to 1.2 (18 of 126) a mild speed-up of the voice, or the neighbouring pause, is probably enough; that is a hypothesis to test with a real voice, not a result.
- **Translation prompt.** The translation step has no length budget today: the prompt limits only the input size (`INPUT_LIMIT_CHARS` in `src/pewpew_syncro/steps/translate.py`), and the reference was made with a limit of 2 lines of 42 characters, which is a reading limit, not a speaking one. A dub would add a per-cue budget, `slot × 5.97` syllables (about 6 per second of slot), and ask for a shorter variant of the lines over it. The 28 cues are the first test set for that prompt: a shorter variant should bring these cues to a ratio of 1.0 or below at a chrF cost that is yet to be measured.
- **What to measure next.** (1) Run the same mode on the `de.srt` of a real episode to see whether 22 % holds on anime. This is the part [`dub-timing-episode`](open-measurements.md#dub-timing-episode) of `scripts/founder-measure.sh` (see [Open RX 9070 measurements](open-measurements.md#parts)): it runs `python -m pewpew_syncro.benchmarks.dub_timing` on the `<episode name>.de.srt` that `separation-episode` left in the episode run's output folder, on the CPU, and the report is kept as `docs/benchmarks/bench_dub-timing-episode_<date>.md`. **Status: open**; no number is stated here until the collected script has run, and then the episode's shares go next to the clip table. (2) Compare the estimate with the real duration of a TTS voice on the longest cues, which fixes how far 5.97 is from a given voice. (3) Have a German speaker judge the 28 cues' shorter variants. None of these needs its own founder run: step (1) is a CPU part of the one collected script, no separate run is asked for.
