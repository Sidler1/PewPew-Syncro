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

## Caveats

- The annotation of the clip is pre-annotated with Whisper and SenseVoice and **not checked** by a person yet (`annotation_status: unchecked`). Numbers based on it show agreement with that draft, not the true rate. Say so when quoting them.
- The clip is copyrighted and kept for local testing only; do not publish it or results that quote it at length.
- The rule is conservative (only kana interjections and single-character runs; a question mark stays speech), so a low recall on mixed shouts or on shouts with kanji is expected. The speech false-drop rate is what must stay near 0.
