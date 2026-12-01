# Benchmark clips

Four short, freely usable Japanese clips for benchmarking the pipeline (ASR, translation, subtitles). No media is stored in the repository: each clip is described in `benchmarks/clips/<name>/metadata.json` and fetched by a script.

## Fetch

```bash
uv run python benchmarks/fetch_clips.py
```

For each clip the script downloads the source into `benchmarks/clips/.media/sources/` (git-ignored), checks size and SHA-1, then cuts the time range to `benchmarks/clips/.media/<name>/clip.mkv` (480p H.264, AAC). Afterwards it needs no network: existing sources are re-verified, existing cuts are reused.

| Option | Meaning |
| --- | --- |
| `--only NAME ...` | Fetch only these clips |
| `--pin` | Write the SHA-256 of the source into `metadata.json` when it is still `null` |
| `--probe` | Print the silent share and number of pauses of each cut, to check the range |

The sources are large (about 3.4 GB in total, mostly the two 1936 films); `--only` fetches a subset.

## Checksums

The SHA-1 in `metadata.json` is the value published by the host (Wikimedia Commons) and is always verified. The SHA-256 is `null` until the first successful download: run `--pin` once and commit the result, after that it is verified too. The cut clip is not checksummed: re-encoding depends on the ffmpeg version.

## Clips

| Name | Source | Length | Role |
| --- | --- | --- | --- |
| `norakuro-1934` | Corporal Norakuro (1934), cartoon | 2:30 | Anime-style ancestor with music and effects (soundtrack not yet confirmed) |
| `humanity-balloons-1937` | Humanity and Paper Balloons (1937) | 2:30 | Several speakers, fast dialogue, noisy optical sound |
| `mr-thank-you-1936` | Mr. Thank You (1936) | 2:30 | Several speakers, music and effects under speech |
| `sisters-gion-1936` | Sisters of the Gion (1936) | 2:30 | Quiet passage, restored sound |

All four are public domain films hosted on Wikimedia Commons (template PD-Japan-film; the proof quote is in each `metadata.json`). The licence reasoning is the project's reading of the Commons statement, not legal advice.

## Open points

- **Time ranges are provisional.** They were chosen from the film lengths without listening, because the sandbox that prepared them had no media access. Run `--probe`, listen, and adjust `start` and `end` in `metadata.json` until each clip shows its scenario. Set `status` to `confirmed` afterwards.
- **No verified sound anime.** Nothing under a clearly free licence with Japanese speech, music and effects was found. `norakuro-1934` is the closest; if `--probe` reports no audio or no speech, replace it. Rejected: *Momotaro: Sacred Sailors* (1945), because the Commons test (director dead more than 38 years) fails for its director (died 2010) and the archive.org public domain mark is the uploader's statement only; the modern CC BY 3.0 anime shorts on Commons (Tanuki Musume Ponko, Mimi-chan, Elegy) had their audio removed.
- **References are not written yet.** No source has Japanese subtitles. `ja.srt` and `de.srt` are made by hand: ASR draft corrected by a Japanese speaker, then a German translation. They are released under CC0. Place them next to `metadata.json`.
- **Burned-in subtitles.** Some Commons files are modern encodes of restored prints. Check a frame of each cut for hard-coded subtitles before use.
- The 1930s optical sound is noisy and narrow-band; results are harder than for modern anime and should be compared only between pipeline versions.
