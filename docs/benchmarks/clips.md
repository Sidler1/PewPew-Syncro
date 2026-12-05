# Benchmark clips

Five short, freely usable Japanese clips for benchmarking the pipeline (ASR, translation, subtitles), and one local clip. No media is tracked in the repository: each of the five is described in `benchmarks/clips/<name>/metadata.json` and fetched by a script. The local clip, `dbz-goku-vs-vegeta`, is a copyrighted file for local testing only (`"local_only": true` in its metadata, so the fetch command skips it). It is not in git and cannot be fetched: put your own copy of `Vegeta-Vs-Goku.mp4` (size and SHA-256 are in its `metadata.json`) into `benchmarks/clips/dbz-goku-vs-vegeta/`. The `.gitignore` entries `benchmarks/clips/*/*.mp4`, `*.mkv` and `*.webm` keep such a file out of commits; the bench finds a single video in a clip's folder when no fetched cut exists. Without the file the clip is skipped by the bench.

## Fetch

```bash
uv run --extra rocm pewpew-syncro-fetch-clips   # or --extra cuda
```

For each clip the command downloads the source in chunks into `benchmarks/media/sources/` (temp file, atomic rename), checks size, SHA-1 and a pinned SHA-256, then cuts the time range to `benchmarks/media/<name>/clip.mkv` (480p H.264, AAC; re-encoded, not stream-copied, so the start is exact). Both folders are git-ignored. A clip whose cut already exists is skipped without touching the source or the network, so after one run everything works offline. A failed clip is reported and the command exits non-zero after trying the rest; a source that fails verification is deleted.

| Option | Meaning |
| --- | --- |
| `--dest DIR` | Folder for the cut clips (default `benchmarks/media`) |
| `--cache DIR` | Folder for the downloaded sources (default `DEST/sources`) |
| `--only NAME ...` | Fetch only these clips |
| `--pin` | Write the SHA-256 of the source into `metadata.json` when it is still `null` |
| `--probe` | Print the silent share and number of pauses of each cut, to check the range |

The sources are large (about 3.6 GB in total, mostly the two 1936 films); `--only` fetches a subset. The command also runs as `python -m pewpew_syncro.benchmarks.fetch`.

## Checksums

The SHA-1 in `metadata.json` is the value published by the host (Wikimedia Commons) and is always verified, together with the size. The SHA-256 is pinned for all five clips and verified too; a new clip starts with `null`, and `--pin` fills it after the first successful download. The cut clip is not checksummed: re-encoding depends on the ffmpeg version.

A mismatch (`size ... differs`, `SHA-1 ... differs` or `SHA-256 ... differs` in the error) means the file is not the one the metadata describes: an interrupted or corrupted download, or a source that changed upstream. The file is deleted so that no bad data stays in the cache; run the command again to download it anew. If the mismatch repeats, the host changed the file: check the clip's `source_page_url`, then update `size_bytes`, `sha1` and `sha256` in `metadata.json`.

## References

The reference subtitles of a clip belong in its folder next to the metadata: `benchmarks/clips/<name>/ja.srt` (Japanese) and `de.srt` (German). They are committed, unlike the media. An optional `glossary.txt` there lists names and recurring terms in the [glossary format](../features/glossary.md), with the German side taken from `de.srt`; `pewpew-syncro-bench --glossary` uses it ([bench.md](bench.md)).

To run the pipeline on the fetched clips and score it against these references, see [bench.md](bench.md).

## Not comparable on CER

`"cer_comparable": false` in a clip's `metadata.json` keeps the clip out of the bench [TOTAL CER](bench.md#cer); its own CER is still measured and marked with `*`. A missing key means `true`.

| Clip | Why |
| --- | --- |
| `sisters-gion-quiet-1936` | Most of the analysed errors lie on the reference side: mainly text the reference probably lacks, and some differences of writing only |
| `priest-of-darkness-fight-1936` | The reference is an unchecked draft of 62 characters with 11 of 12 cues flagged uncertain, so a few segments move the CER far; no error class dominates |

Both have an unchecked machine reference and are observation only, not in the `TOTAL` CER; the `TOTAL` chrF still covers `sisters-gion-quiet-1936`, which has a `de.srt` ([Baseline Stage 1](presets.md#observation-clips)).

The evidence is in [high-cer-clips.md](high-cer-clips.md); nobody has listened to the audio. Remove the key once a Japanese speaker has checked and corrected the clip's `ja.srt`.

## Clips

| Name | Source | Length | Role |
| --- | --- | --- | --- |
| `humanity-balloons-1937` | Humanity and Paper Balloons (1937) | 2:30 | Several speakers, fast dialogue, noisy optical sound |
| `mr-thank-you-1936` | Mr. Thank You (1936) | 2:30 | Several speakers, music and effects under speech |
| `sisters-gion-1936` | Sisters of the Gion (1936) | 2:30 | Dense dialogue, restored sound |
| `sisters-gion-quiet-1936` | Sisters of the Gion (1936), 31:00 to 33:30 | 2:30 | Quiet passage: low level, sparse low-voiced speech, long pauses (18 cues) |
| `priest-of-darkness-fight-1936` | Priest of Darkness (1936), 1:18:00 to 1:20:30 | 2:30 | Fight scene: brawl in a dark house and alley, impact sounds under speech; `ja.srt` and `vocalizations.tsv` are unchecked machine drafts, vocalizations not confirmed ([format](vocalizations.md)) |
| `dbz-goku-vs-vegeta` | Dragon Ball Z fight, provided by the founder (local file, git-ignored, not redistributable) | 3:15 | Anime fight with music and effects, spoken lines, screams, a laugh and grunts; `ja.srt` and `vocalizations.tsv` are unchecked machine drafts ([format](vocalizations.md)) |

The five fetched clips are public domain films hosted on Wikimedia Commons (template PD-Japan-film; the proof quote is in each `metadata.json`). The licence reasoning is the project's reading of the Commons statement, not legal advice.

`sisters-gion-quiet-1936` is cut from the same source file as `sisters-gion-1936` (`source.cache_name` in its `metadata.json` makes both use one download) and does not overlap it. It was chosen by an audio probe of the whole film: 150 s windows with a low level (median -48 dB) and sparse speech.

## Coverage

| Scenario | Clip |
| --- | --- |
| Several speakers | `humanity-balloons-1937`, `mr-thank-you-1936`, `sisters-gion-1936` |
| Fast dialogue, noisy sound | `humanity-balloons-1937` |
| Music and effects under speech | `mr-thank-you-1936` |
| Dense dialogue, restored sound | `sisters-gion-1936` |
| Quiet passage | `sisters-gion-quiet-1936` |
| Fight scene (impacts, calls under speech) | `priest-of-darkness-fight-1936` (references and annotation unchecked) |
| Anime fight with speech, music, effects and vocalizations | `dbz-goku-vs-vegeta` (local, copyrighted; references unchecked) |

## Open points

- **Fight clip.** `priest-of-darkness-fight-1936` was chosen because its whole range is the final brawl of the film (checked on frames every 5 s of the cut). It is a 1936 live-action film from a 496x360 YouTube-sourced encode, so the picture is dark and soft and the sound is noisy. Most of the 150 s is noise and impact sounds under voices that two ASR models could not read; only 12 cues (6 speech, 6 vocalization: gasps, short shouts, a startled cry, a scream-like run) could be written, and 11 of them are flagged ambiguous. No laughter was found. The `ja.srt` and `vocalizations.tsv` are **unchecked machine drafts**: nobody has listened to the clip, and the shouts, gasps and grunts are not confirmed. A person must listen before the clip is used as the vocalization benchmark. There is no `de.srt`, so the bench runs it without chrF. Rejected for this role: the Commons voice-actor video *Akibatoru* (CC BY 3.0, lots of calls and laughter, but a game contest, not a fight scene).
- **Time ranges.** The first four clips were checked with `--probe` and three ASR models (they contain Japanese speech); the fight clip with `--probe`, frames, an audio tagger and SenseVoice. Nobody has listened to any of them yet. The fetch of the fight clip was run end to end on 2026-12-02 (download, size, SHA-1 and SHA-256 check, cut).
- **No freely licensed anime clip.** The local `dbz-goku-vs-vegeta` covers anime speech and vocalizations for local runs only. No freely licensed anime with spoken Japanese, music and effects was found. The silent *Corporal Norakuro* (1934) was dropped because its sound track is digital silence. Rejected: *Momotaro: Sacred Sailors* (1945), because the Commons test (director dead more than 38 years) fails for its director (died 2010) and the archive.org public domain mark is the uploader's statement only; the modern CC BY 3.0 anime shorts on Commons (Tanuki Musume Ponko, Mimi-chan, Elegy) had their audio removed. A licensed clip is still wanted for anything that is published.
- **`ja.srt` is machine-reconciled, not human-checked.** No source has Japanese subtitles. Three ASR models (Whisper large-v3, ReazonSpeech zipformer, NeMo Parakeet-ja, run with sherpa-onnx) decoded each speech segment and the text was reconciled by comparing them. `references.ja` in each `metadata.json` records models, method, date, the cues the models disagreed on (`uncertain_cues`) and the passages left out (`not_transcribed`: music, singing, noise). A Japanese speaker should check the uncertain cues. Both files are released under CC0 next to `metadata.json`.
- **`de.srt` is machine-translated, not human-checked.** An AI model (Claude Sonnet 5.5) translated `ja.srt` cue by cue: same index and timestamps, at most 2 lines of 42 characters. It follows `ja.srt` as written, so a corrected Japanese cue needs a new German cue. `references.de` in each `metadata.json` records method, checks and notes (for example the probable misrecognition in cue 5 of `sisters-gion-1936`). A German speaker should review it.
- **Burned-in subtitles.** Some Commons files are modern encodes of restored prints. Check a frame of each cut for hard-coded subtitles before use.
- The 1930s optical sound is noisy and narrow-band; results are harder than for modern anime and should be compared only between pipeline versions.
