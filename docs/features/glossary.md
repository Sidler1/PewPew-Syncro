# Glossary

A glossary pins how terms are translated, for example names that the model would otherwise render differently from line to line. It only affects the translation step.

## File format

A UTF-8 text file (a BOM is accepted) with one `japanese = german` pair per line. The line is split at the first `=`, so the translation may contain `=`. Both sides are stripped. Blank lines and lines starting with `#` are ignored; when a term appears twice the last entry wins.

```text
# names
桃太郎 = Momotaro
鬼ヶ島 = Onigashima
```

A missing file, invalid UTF-8, a line without `=` or an empty side stops the run before the first step, with the file and line number in the message. The left side is matched against the source text, the right side is given to the model as is, so it must be in the target language you chose.

## Command line

```bash
uv run --extra rocm pewpew-syncro video.mkv --glossary glossary.txt
```

## Web interface

Choose the glossary next to the video in the form (at most 1 MiB). It is stored as `glossary.txt` in the job directory next to the video and the results, and that job uses it. A malformed file fails the job before any step runs. See [web.md](../web.md) for the upload endpoints.

## How entries reach the prompt

The translation runs in batches of 15 lines. Only these lines are numbered and translated. With [`--translation-context N`](../usage.md#translation-context) above 0 (default 0) the N preceding lines go along as context in front of the register and glossary entries, by default with the translations they already got, one `japanese = translation` line each below `Previous lines (already translated, do not repeat):` ([`--translation-context-mode source`](../usage.md#translation-context) sends the Japanese lines only). For every request (including the retries when a batch answer cannot be parsed):

1. Only entries whose Japanese term occurs in the batch or in its preceding lines (3, or N when the translation context is larger) are selected, longer terms first. A term inside a longer matching term is still listed.
2. The selected entries are added to the prompt in front of the instruction as `Use these fixed translations for the terms:` followed by one `term = translation` line each.

TranslateGemma reads at most 2048 input tokens, so the whole prompt is kept within a budget of 2048 characters (one character counted as one token, which is more than the real rate for Japanese and German). The fixed text and the subtitle lines come first; the entries get what is left. An entry that does not fit is skipped (logged at debug level) and a shorter later entry may still be added. The previous lines only get the space the entries leave: the oldest are dropped first, and without room for any the block is left out. Neither a glossary nor the previous lines push the prompt over the limit, and when no entry is selected or fits the prompt is the same as without a glossary.

## Series

A series keeps a glossary, a character register and pending suggestions for the episodes of one show. It lives in one SQLite file, the series library. A series has a glossary entry per Japanese term (`ja`, `de`, optional `note`) and a register entry per character (`name_ja`, `name_de`, optional `variants` and `notes`); each Japanese side is unique within the series. The series are managed in the web interface ([web.md](../web.md#series-library)).

A job can carry a series. `pewpew-syncro video.mkv --series NAME [--library FILE]` looks the series up by name (default library `library.sqlite3` in the current directory); the web server uses `library.sqlite3` in its jobs directory. An unknown series, or a name used by several series, fails the run.

- The series glossary is used like a glossary file, with the same per-batch selection. With both a file and a series the entries are merged, and the series wins on a conflict. The `note` is not sent to the model.
- Register entries whose Japanese name or a spelling variant occurs in the batch (or its preceding lines) are added in front of the glossary as `Character names, spelling and form of address:` with one `ja = de (spelling: ...; notes)` line each, so notes such as du or Sie reach the model. Variants are separated by `|` or `,` (imported lists are stored with commas); surrounding spaces and empty parts are ignored. The entry with the longest matching name or variant comes first. They count against the same 2048 character budget, before the glossary entries.
- Without a series the prompt is unchanged.

Speakers and voices are not part of the series library yet: it holds no speaker, voice or per-line character assignment.

### Suggestions

A job with a series runs a `suggest` step right after `translate`, before the subtitle files in the target language are written. All source and translated lines (`ja | de`) are split into consecutive chunks of at most 2500 characters including the instruction (a longer line forms its own chunk). One Ollama call per chunk with the configured translation model answers a JSON list of `{kind: name|term, ja, de, context}`; of an entry found in several chunks (same `kind` and `ja`) the first is kept. New entries are stored as pending suggestions of the series; entries already in the glossary or register, already pending or rejected before are skipped. A chunk whose call fails or whose reply is not valid JSON is logged as a warning and skipped, the other chunks still count. Any other failure is logged as a warning and stores nothing. The job succeeds in both cases. A successful translation leaves the model loaded for this step, which unloads it from Ollama when it ends, also after a failure; a failed translation unloads it itself.

Suggestions are only stored. In the web interface you confirm or reject each one: a confirmed `name` goes into the register and a confirmed `term` into the glossary, with the German side as suggested or edited; a rejected one is remembered and not suggested again for the series. Nothing reaches the translation before it is confirmed.

### Character list import

A character list is a file you write yourself; the import reads that file only. It makes no network request, and there is no import from an online source.

**Format:** UTF-8, as TSV or CSV with a header row (tab-separated when the header has a tab, else comma), or as a `.json` file with a list of objects with the same keys. A byte order mark is accepted, empty rows are skipped.

| Column | Meaning |
|---|---|
| `name_ja` | Japanese name, required |
| `name_de` | German or romanized spelling; may be empty and entered when confirming |
| `variants` | Other spellings, separated by `\|` (in JSON also a list) |
| `voice_actor` | Voice actor, kept as a note |

[characters.example.tsv](characters.example.tsv) is a list for the `humanity-balloons-1937` [benchmark clip](../benchmarks/clips.md):

```
name_ja	name_de
与七	Yoshichi
市	Ichi
```

**Import:** `Library.import_characters(series_id, path)` adds each character as a pending `name` suggestion and returns how many were added; nothing reaches the register yet. A name that is already in the glossary or register, already pending or rejected before is skipped. An unknown column, an empty `name_ja` or a row with more fields than the header stops the import with `file:line` (JSON: `entry n`) and stores nothing. The command line (`--import-characters`, [usage.md](../usage.md#series)) and the web interface ([web.md](../web.md#series-library)) call it.

**Confirm:** imported characters are suggestions like the ones of the `suggest` step. Confirming one in the web interface (the German side can be edited; it must not be empty) creates the register entry with the variants and the note `Voice actor: <name>`, and from then on the name is used in translation as described under [Series](#series). Rejecting one removes it and it is not imported again for the series.

## Benchmark

Each [benchmark clip](../benchmarks/clips.md) has a `glossary.txt` with its names and recurring terms. `pewpew-syncro-bench` ignores them by default so runs stay comparable; `--glossary` turns them on for the whole run and stores `"glossary": true` in the JSON. See [bench.md](../benchmarks/bench.md#glossary-comparison).
