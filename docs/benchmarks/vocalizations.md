# Vocalization benchmark

How well the [vocalization rule](../usage.md) keeps shouts, gasps and laughs out of translation and subtitles, and how many real speech lines it loses by mistake. Two numbers per clip and in total:

| Number | JSON key | Meaning |
| --- | --- | --- |
| Vocalization recall | `vocalization_recall` | Share of the annotated vocalizations that are dropped (higher is better) |
| Speech false-drop rate | `speech_false_drop_rate` | Share of the annotated speech lines that are dropped (lower is better) |

## Annotation

A clip with a `vocalizations.tsv` next to its `metadata.json` is scored. The file is UTF-8 and tab-separated, one row per cue of the clip's `ja.srt`. Two clips have one: `benchmarks/clips/dbz-goku-vs-vegeta` (a local, copyrighted clip for local testing only; its video is git-ignored and must be placed in the folder by hand, see [clips.md](clips.md)) and the freely licensed `benchmarks/clips/priest-of-darkness-fight-1936` (fetched by `pewpew-syncro-fetch-clips`).

| Column | Meaning |
| --- | --- |
| `cue` | Index of the matching cue in `ja.srt`; the row and the cue have the same start, end and text |
| `start_s`, `end_s` | Clip-relative seconds (the whole file is the clip), the same span as the cue |
| `kind` | `speech` (words: a sentence, a name, a lexical interjection such as えっ) or `vocalization` (an inarticulate shout, scream, grunt, gasp or laugh) |
| `text` | The cue text; kana for a vocalization (a long run of あ stands for a sustained scream) |
| `ambiguous` | `1` when the label is doubtful, else `0` |
| `note` | Why, for an ambiguous row (empty otherwise); at most one sentence |

The bench reads `start_s`, `end_s`, `kind` and `text`; the other columns are for people. Every cue has a label: an ambiguous row still says `speech` or `vocalization`, the best guess, and the note gives the reason. Ambiguous means one or more of: the ASR models disagree, only one model produced the text, the kind depends on how the sound was spoken (a single mora such as ん or えっ, はぁ as a sigh against "Huh?!"), or loud music or an effect could be the source. A span nobody could read is not given a made-up label; it is left out of the file and listed under `references.ja.not_transcribed` in `metadata.json`, so it is not scored.

`references.annotation` in `metadata.json` records the labelling method, its limits, the date and `annotation_status` (`unchecked` until a person has listened to the clip and confirmed or corrected the labels).

### Sources of the current annotation

`benchmarks/clips/dbz-goku-vs-vegeta` (195 s, 24 cues: 8 vocalizations, 16 speech, 13 ambiguous). It was pre-annotated on 2026-12-02 from Whisper large-v3 and SenseVoice (both sherpa-onnx int8 exports from the k2-fsa/sherpa-onnx `asr-models` release, run on CPU) with Silero VAD for the spans; the exact models and the method are in `references.ja` of its `metadata.json`. Nobody has listened to it, so the labels and the screams in particular are unchecked: Whisper writes runs of あ for screams and also for loud noise, and it omits some shouts, so some are missing. `ja.srt` and the annotation are CC0; the clip itself is not.

`benchmarks/clips/priest-of-darkness-fight-1936` (150 s, 12 cues: 6 vocalizations, 6 speech, 11 ambiguous). Pre-annotated on 2026-12-02 with the same models (Whisper large-v3 on 4 s windows, SenseVoice on 3 s windows and VAD segments; method and `not_transcribed` spans in its `metadata.json`). The 1936 sound is noisy and narrow-band, so the models read little: most of the clip is not annotated, speech cues contain an ellipsis where words are audible but unreadable, and no laughter was found. Nobody has listened to it; both annotations are unchecked drafts and the freely licensed clip is the one to be checked first.

## Listening check

Both annotations (and the `ja.srt` files they match) are unchecked machine drafts. `scripts/check-lines.sh` prepares the check by ear: one short excerpt for every annotated line and a checklist to fill in. It changes no ASR, VAD, separation or translation code, runs no bench and no GPU, and writes nothing that is committed.

```bash
scripts/check-lines.sh
```

Run it in the repository root. It syncs the app environment (`uv sync`), fetches the public clip (`pewpew-syncro-fetch-clips`, skipped with `SKIP_FETCH=1`), checks the local-only clip and writes the files, then prints one last line with the location.

- **Local-only clip:** `dbz-goku-vs-vegeta` is never fetched. If `benchmarks/clips/dbz-goku-vs-vegeta/Vegeta-Vs-Goku.mp4` (the name in its `metadata.json`) is missing, the script says where to copy it, with the expected SHA-256 for `sha256sum`, and goes on with the other clip. A file whose SHA-256 differs from `metadata.json` is refused.
- **Voice stem:** the voice excerpts need the separation environment (`.venv-separation` with `msst`, see [bench.md](bench.md#separation-quality)). If it exists, the existing separation worker runs once per clip (on the CPU unless `SEPARATION_EXTRA=rocm` or `cuda` is set) and the same excerpts are cut from the voice stem. If not, `excerpt_voice` stays empty and one note names the install command: `UV_PROJECT_ENVIRONMENT=.venv-separation uv sync --extra separation-cpu` (or `-rocm`, `-cuda`).

### Files

Everything lands in `benchmarks/results/check-lines/` (git-ignored, with the rest of `benchmarks/results/`):

| Path | Content |
| --- | --- |
| `checklist.tsv` | One row per annotated line of the clips that ran |
| `excerpts/<clip>/<cue>.mix.wav` | The line from the clip mix, from 1 s before its start to 1 s after its end, clamped to the clip (`[0, duration]`). The line begins 1 s into the excerpt, less at the very start of the clip |
| `excerpts/<clip>/<cue>.voice.wav` | The same part of the voice stem; only with the separation environment |
| `stems/<clip>.voice.wav` | The voice stem of the whole clip (written again on every run) |

`checklist.tsv` is UTF-8, tab-separated, in this column order:

| Column | Content |
| --- | --- |
| `clip`, `cue_id` | The clip and the cue (`cue` column of `vocalizations.tsv`; without it the matching cue of `ja.srt`, else the row number) |
| `start`, `end` | The clip-relative seconds of the line in the annotation (the excerpt is 1 s wider on both sides) |
| `label`, `text` | The draft label (`speech` or `vocalization`) and the draft text |
| `excerpt_mix`, `excerpt_voice` | Paths of the excerpts relative to the check folder; `excerpt_voice` is empty without the voice stem |
| `heard` | **To fill in.** `speech`, `vocalization` or `none` |
| `text_ok` | **To fill in.** `yes` when the draft text matches what is said, else the correct text; leave it empty when `heard` is `none` |

### Filling it in

Listen to each row, in the voice excerpt first where there is one, then in the mix. Write into `heard` what the line is in the audio: `speech` (words), `vocalization` (a shout, scream, grunt, gasp or laugh without words) or `none` (no voice at all in the span: music or an effect). Write into `text_ok` whether the draft text is right, or the correct text. Do not edit the other columns.

### What happens with the answers

The answers are applied in a follow-up, not by this script: it sets `annotation_status` to `checked` in the `metadata.json` of the clip, corrects `vocalizations.tsv` (and `ja.srt`) where `heard` or `text_ok` disagree, drops the lines that are `none`, and recomputes the speech false-drop rate from the existing [VAD-only reports](vad-sweep.md). That needs no new GPU run. Until then every number on these clips is agreement with the draft.

## How it is scored

Two scores are computed, both stored under `vocalization` in each clip entry and in `total` of the [report JSON](bench.md#json):

- **`reference`**: the classifier (`vocalization.classify`) runs on the annotated `text` directly. It needs no audio and no ASR, and shows what the rule can do at best.
- **`asr`**: the real run. Each annotated line is matched to the ASR segment that overlaps it most in time. The line is **dropped** when that segment is classified as a vocalization, or when no segment overlaps it at all (`*_without_text`: Whisper or its guards in `steps/asr.py` produced no text there). Every other line is kept. `null` with `--translate-only`, because no ASR runs.

The counts behind the rates (`vocalizations`, `vocalizations_dropped`, `vocalizations_without_text`, `speech`, `speech_dropped`, `speech_without_text`) are stored too. `vocalizations_without_text` is the part of the recall that is not the rule's work: the shout was never transcribed. A rate is `null` when the clip has no line of that kind.

## Commands

Reference numbers (no ASR, no media, no Ollama):

```bash
uv run python -m pewpew_syncro.benchmarks.vocal benchmarks/clips/dbz-goku-vs-vegeta/vocalizations.tsv
```

Real run with Whisper (also needs the fetched models and a running Ollama, because the bench runs the translation as well):

```bash
uv run --extra rocm pewpew-syncro-bench --clips dbz-goku-vs-vegeta --output benchmarks/results/vocalizations.json
# NVIDIA: --extra cuda
```

The bench finds the video of this clip in its folder (a single `.mp4`, `.mkv` or `.webm`) when no cut exists in `benchmarks/media`, and it runs without a `de.srt` when the clip has an annotation (`chrf` is then `null`).

## Results

Environment of the measurements below: 2026-12-02, CPU only (20 cores, no GPU), Python 3.14.

| What | Status |
| --- | --- |
| Rule on the annotated text of `dbz-goku-vs-vegeta` (`reference`) | 6 of 8 vocalizations dropped (recall 0.75), 0 of 16 speech lines dropped (false-drop 0.0), measured on the unchecked annotation with the command above (no ASR). The two misses are the single-mora `ん` and `ん？` (the rule keeps a single mora and a question mark as speech), both ambiguous rows |
| Rule on the annotated text of the fight clip (`priest-of-darkness-fight-1936`) | 4 of 6 vocalizations dropped (recall 0.6667), 0 of 6 speech lines dropped (false-drop 0.0), measured on the unchecked annotation (no ASR). The two misses are the single-mora `ん` and the call `よっ！`, both ambiguous rows |
| Whisper run (`asr`) | **pending**: the bench's own run needs the pipeline's model weights and a running Ollama, and was not made |
| Does Whisper transcribe the shouts, or do its guards drop them? | **pending**: after the run, compare `vocalizations_without_text` (no text: Whisper or its guards dropped it) with `vocalizations_dropped` minus that (text that the rule classified) in the `asr` entry of the report |

No number in this page is invented: the tests (`tests/test_bench_vocal.py`) check the scoring on synthetic segments and a synthetic annotation, not on this clip.

## Lost cues by audio event

Which of the annotated cues does the first VAD pass lose, and is the sound speech that Silero misses, or singing, music or noise? The [cue-events mode](bench.md#cue-events) answers it on the CPU: a lost cue is one that overlaps none of the windows the pipeline decodes (Silero at the default settings, merged). FireRedVAD's audio-event model then labels each lost cue as speech, singing or music, or `none` when no label covers at least half of the cue. No GPU, no ASR, no translation. The run of 2026-12-07 (CPU, `pewpew-syncro-cue-events`, commit of this page) is below; the raw report is not committed (`benchmarks/results/` is git-ignored).

**All kinds, texts and labels in these tables come from the [unchecked machine draft](#sources-of-the-current-annotation).** Nobody has listened to the cues, so a "vocalization" may be speech and the other way round, and the FireRedVAD labels are a second machine opinion, not the truth.

### `priest-of-darkness-fight-1936`

7 of 12 annotated cues are lost. No voice stem was used (the separation environment is not installed in this run), so there is no stem column; the Silero maximum is on the mix.

| cue | text (draft) | kind (draft) | FireRedVAD events on the mix | Silero max p |
| --- | --- | --- | --- | --- |
| 1 | はぁっ | vocalization | speech | 0.27 |
| 2 | ああ | vocalization | speech | 0.16 |
| 3 | おいおい！こいつ… | speech | none | 0.77 |
| 6 | やろう！ | speech | speech | 0.16 |
| 7 | ん | vocalization | speech | 0.02 |
| 8 | うわっ | vocalization | none | 0.13 |
| 12 | よっ！ | vocalization | speech | 0.44 |

| kind (draft) | lost | labelled speech | labelled none | labelled singing or music |
| --- | --- | --- | --- | --- |
| speech | 2 | 1 | 1 | 0 |
| vocalization | 5 | 4 | 1 | 0 |

### `dbz-goku-vs-vegeta`

**Answered by the founder run of 2026-12-15** for the mix (part `cue-events-dbz`, CPU only, status `ok`, [open-measurements.md](open-measurements.md#cue-events-dbz)); the voice-stem value is still open (last bullet). The video of this clip is local-only and copyrighted ([clips.md](clips.md)), so the kept block [bench_cue-events-dbz_20261215.md](bench_cue-events-dbz_20261215.md) has its text column omitted and none of the clip's text is quoted here; cues are named by their number in the block. The command is `uv run --extra rocm pewpew-syncro-cue-events --clips dbz-goku-vs-vegeta`; `fireredvad` is in the `rocm`, `rocm-gfx110x` and `cuda` extras, and `--extra cue-events` is for an environment without them. What the block shows (kinds are the unchecked draft's, the labels are FireRedVAD's):

- **9 of the 24 annotated cues are lost** (block, line 7): 3 speech cues and 6 vocalization cues (block, summary table, lines 25 and 26).
- **FireRedVAD's speech label covers 4 of the 9:** 1 of the 3 speech cues and 3 of the 6 vocalization cues. The other 5 are not covered by it (2 speech and 3 vocalization cues): cues 16, 19, 20 and 21 are labelled singing and/or music only, cue 4 `none` (block, table, lines 11 to 19).
- **Silero's largest probability on the mix:** from 0.00 to 0.45 per lost cue; cue 21 (0.45) and cue 5 (0.40) are the only two above 0.3, the other seven are at 0.15 or lower (block, column `Silero max p`).
- **Open: the voice-stem value.** The voice-stem columns of the block are `n/a`: no stem was given to the run (the summary's stem counts are 0 and cover only clips that have a stem). Still open is how many of the 9 lost cues (3 speech, 6 vocalization) Silero finds on the Bandit v2 voice stem, as `lost on the mix / recovered on the stem (speech): 3 / N` and `(vocalization): 6 / M`. The command, inputs and the source of the stem (a kept stem, or one made for this one clip at `--inference-batch-size 1`) are in [open-measurements.md](open-measurements.md#cue-events-dbz). The value decides whether an opt-in extra VAD pass on the voice stem is worth building for the Phase 3 entry condition. Two limits: it is one clip with few cues, and a found window is not yet a correctly transcribed line. This page predicts no result and recommends no default.

The reading is the same as for the other clip: the speech label is no proof of words, the labels are a second machine opinion, and Silero is the judge and does not hear shouts. Unlike on `priest-of-darkness-fight-1936`, more than half of the lost cues here carry no speech label, so this clip does not say that the loss is mostly voice that Silero misses. The rescue pass at 0.3 could reach at most the two cues named above, and only if a window forms around the chunk; this is a reading of one column, not a rescue result, which is the open [`vad-rescue-gpu`](open-measurements.md#vad-rescue-gpu) measurement (its run of 2026-12-15 crashed in the transcribe step with a `ModuleNotFoundError` from transformers, [separation-parts-eval.md, section 9.5](separation-parts-eval.md#95-parts-of-the-run-without-values-and-what-stays-open)).

### Reading

This is one clip, 7 lost cues, unchecked annotations: a hint, not a measurement.

- **No lost cue is labelled singing or music.** FireRedVAD finds speech in 5 of the 7 (4 of the 5 vocalization cues, 1 of the 2 speech cues), and nothing at all in 2 (cue 3, a speech cue, and cue 8, a short `うわっ`). On this clip the lost cues look like voice that Silero misses, not like music or singing that it rightly ignores. The speech label is no proof of words: FireRedVAD also calls a scream or a grunt speech, so for the 4 vocalization cues it says "a human voice is there", which is what the annotation says too.
- **Real speech lines lost:** only cue 6 (`やろう！`, Silero max 0.16) is a speech line that both the annotation and FireRedVAD call speech. Cue 3 is the other lost speech line; FireRedVAD finds nothing there although Silero reaches 0.77 on a chunk, so it is no clean case either way.
- **What it implies for the [rescue pass](../usage.md#rescue-pass-experimental) (`--vad-rescue-threshold`, e.g. 0.3):** the Silero maximum is the largest probability of any 32 ms chunk, and a window needs more than one chunk (`vad_min_speech_ms` is 250). Only cue 12 (0.44) and cue 3 (0.77) have a chunk above 0.3 (cue 1 reaches 0.27, the other four lie at 0.16 or lower), so a rescue at 0.3 can reach at most 2 of the 7 lost cues, and only if a window forms around the chunk. Most of the loss lies below any usable Silero threshold. Whether the pass recovers lines is the open [`vad-rescue-gpu`](open-measurements.md) measurement; this table does not replace it.
- **VAD swap:** FireRedVAD's speech label covers 5 of the 7 lost cues, where Silero covers none by definition. That makes a different first-pass VAD plausible, but this table does not show the price: the speech label of an audio-event model also covers screams and noise, so the number of false windows (extra decode time, hallucinated lines on noise) is unmeasured. A swap needs its own run over all clips, not this table.
- **Voice-stem VAD:** not tested here, because no stem was available (the stem column of the mode stays `n/a`; give `--stems DIR` with `<clip>.voice.wav` files to fill it). The earlier [VAD-on-stem result](vad-sweep.md#cpu-vad-on-the-separated-voice-stem) for this clip found less speech on the stem than on the mix at default settings, so the stem is not an obvious fix for the lost cues; this page adds no evidence either way.

## Caveats

- The annotation of the clip is pre-annotated with Whisper and SenseVoice and **not checked** by a person yet (`annotation_status: unchecked`). Numbers based on it show agreement with that draft, not the true rate. Say so when quoting them.
- The clip is copyrighted and kept for local testing only; do not publish it or results that quote it at length.
- The rule is conservative (only kana interjections and single-character runs; a question mark stays speech), so a low recall on mixed shouts or on shouts with kanji is expected. The speech false-drop rate is what must stay near 0.
