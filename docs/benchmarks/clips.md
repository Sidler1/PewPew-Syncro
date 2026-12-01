# Benchmark clips

Four short, freely usable Japanese clips for benchmarking the pipeline (ASR, translation, subtitles). No media is stored in the repository: each clip is described in `benchmarks/clips/<name>/metadata.json` and fetched by a script.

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

The sources are large (about 3.4 GB in total, mostly the two 1936 films); `--only` fetches a subset. The command also runs as `python -m pewpew_syncro.benchmarks.fetch`.

## Checksums

The SHA-1 in `metadata.json` is the value published by the host (Wikimedia Commons) and is always verified, together with the size. The SHA-256 is pinned for all four clips and verified too; a new clip starts with `null`, and `--pin` fills it after the first successful download. The cut clip is not checksummed: re-encoding depends on the ffmpeg version.

A mismatch (`size ... differs`, `SHA-1 ... differs` or `SHA-256 ... differs` in the error) means the file is not the one the metadata describes: an interrupted or corrupted download, or a source that changed upstream. The file is deleted so that no bad data stays in the cache; run the command again to download it anew. If the mismatch repeats, the host changed the file: check the clip's `source_page_url`, then update `size_bytes`, `sha1` and `sha256` in `metadata.json`.

## References

The reference subtitles of a clip belong in its folder next to the metadata: `benchmarks/clips/<name>/ja.srt` (Japanese) and `de.srt` (German). They are committed, unlike the media.

## Clips

| Name | Source | Length | Role |
| --- | --- | --- | --- |
| `norakuro-1934` | Corporal Norakuro (1934), cartoon | 2:30 | Anime-style ancestor; **silent** (audio track is digital silence), must be replaced |
| `humanity-balloons-1937` | Humanity and Paper Balloons (1937) | 2:30 | Several speakers, fast dialogue, noisy optical sound |
| `mr-thank-you-1936` | Mr. Thank You (1936) | 2:30 | Several speakers, music and effects under speech |
| `sisters-gion-1936` | Sisters of the Gion (1936) | 2:30 | Quiet passage, restored sound |

All four are public domain films hosted on Wikimedia Commons (template PD-Japan-film; the proof quote is in each `metadata.json`). The licence reasoning is the project's reading of the Commons statement, not legal advice.

## Open points

- **Time ranges.** The three clips with sound were checked with `--probe` and three ASR models (contain Japanese speech); nobody has listened to them yet. `sisters-gion-1936` is dense dialogue, not the quiet scene planned.
- **`norakuro-1934` has no sound.** The whole source audio track is digital silence (-91 dB), so the clip cannot benchmark ASR and its `ja.srt` is empty. It has to be replaced; no free sound anime has been found. Rejected: *Momotaro: Sacred Sailors* (1945), because the Commons test (director dead more than 38 years) fails for its director (died 2010) and the archive.org public domain mark is the uploader's statement only; the modern CC BY 3.0 anime shorts on Commons (Tanuki Musume Ponko, Mimi-chan, Elegy) had their audio removed.
- **`ja.srt` is machine-reconciled, not human-checked.** No source has Japanese subtitles. Three ASR models (Whisper large-v3, ReazonSpeech zipformer, NeMo Parakeet-ja, run with sherpa-onnx) decoded each speech segment and the text was reconciled by comparing them. `references.ja` in each `metadata.json` records models, method, date, the cues the models disagreed on (`uncertain_cues`) and the passages left out (`not_transcribed`: music, singing, noise). A Japanese speaker should check the uncertain cues. Both files are released under CC0 next to `metadata.json`.
- **`de.srt` is machine-translated, not human-checked.** An AI model (Claude Sonnet 5.5) translated `ja.srt` cue by cue: same index and timestamps, at most 2 lines of 42 characters; `norakuro-1934` has an empty `de.srt` like its `ja.srt`. It follows `ja.srt` as written, so a corrected Japanese cue needs a new German cue. `references.de` in each `metadata.json` records method, checks and notes (for example the probable misrecognition in cue 5 of `sisters-gion-1936`). A German speaker should review it.
- **Burned-in subtitles.** Some Commons files are modern encodes of restored prints. Check a frame of each cut for hard-coded subtitles before use.
- The 1930s optical sound is noisy and narrow-band; results are harder than for modern anime and should be compared only between pipeline versions.
