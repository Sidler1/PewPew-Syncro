# Vocalization benchmark

How well the [vocalization rule](../usage.md) keeps shouts, gasps and laughs out of translation and subtitles, and how many real speech lines it loses by mistake. Two numbers per clip and in total:

| Number | JSON key | Meaning |
| --- | --- | --- |
| Vocalization recall | `vocalization_recall` | Share of the annotated vocalizations that are dropped (higher is better) |
| Speech false-drop rate | `speech_false_drop_rate` | Share of the annotated speech lines that are dropped (lower is better) |

## Annotation

A clip with a `vocalizations.tsv` next to its `metadata.json` is scored. The file is tab-separated with the header `start_s`, `end_s`, `kind` (`vocalization` or `speech`) and `text` (the spoken text; kana for a shout). The intended clip is `benchmarks/clips/dbz-goku-vs-vegeta` (a local, copyrighted clip for local testing only).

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
| Rule on the annotated text (`reference`) | **pending**: `benchmarks/clips/dbz-goku-vs-vegeta/vocalizations.tsv` is not in the repository yet; run the first command above once it is |
| Whisper run (`asr`) | **pending**, same reason, plus the model weights: the hosts `huggingface.co`, `us.aws.cdn.hf.co` and `cas-bridge.xethub.hf.co` answered from the sandbox, but no weights were downloaded and no Whisper run was made |
| Does Whisper transcribe the shouts, or do its guards drop them? | **pending**: after the run, compare `vocalizations_without_text` (no text: Whisper or its guards dropped it) with `vocalizations_dropped` minus that (text that the rule classified) in the `asr` entry of the report |

No number in this page is invented: the tests (`tests/test_bench_vocal.py`) check the scoring on synthetic segments and a synthetic annotation, not on this clip.

## Caveats

- The annotation of the clip is pre-annotated with Whisper and **not checked** by a person yet. Numbers based on it show agreement with that draft, not the true rate. Say so when quoting them.
- The clip is copyrighted and kept for local testing only; do not publish it or results that quote it at length.
- The rule is conservative (short, kana-only text; a question mark stays speech), so a low recall on longer shouts or on shouts with kanji is expected. The speech false-drop rate is what must stay near 0.
