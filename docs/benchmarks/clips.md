# Benchmark clips

Five short, freely usable Japanese clips for benchmarking the pipeline (ASR, translation, subtitles), one [built clip](#built-clip-with-true-stems) with true speech and background stems, and one local clip. Each of the six is described in `benchmarks/clips/<name>/metadata.json` and fetched or built by a script. The five public clips are kept ready-cut in the repository (`clips-dist/`, 43 MB, [below](#fetch)); no film is tracked. The local clip, `dbz-goku-vs-vegeta`, is a copyrighted file for local testing only (`"local_only": true` in its metadata, so the fetch command skips it). It is not in git and cannot be fetched: put your own copy of `Vegeta-Vs-Goku.mp4` (size and SHA-256 are in its `metadata.json`) into `benchmarks/clips/dbz-goku-vs-vegeta/`. The `.gitignore` entries `benchmarks/clips/*/*.mp4`, `*.mkv` and `*.webm` keep such a file out of commits; the bench finds a single video in a clip's folder when no fetched cut exists. Without the file the clip is skipped by the bench.

## Fetch

```bash
uv run --extra rocm pewpew-syncro-fetch-clips   # or --extra cuda
```

By default the command copies each public clip from the checkout. The five ready-cut files are committed as `clips-dist/<name>/clip.mkv` (480p H.264, AAC, 150 s each, 43,284,681 bytes together, plain git, no LFS). Each file is copied to `benchmarks/media/<name>/clip.mkv.part`, checked against the `distribution` block of the clip's `metadata.json` (size, SHA-1, SHA-256) and only then renamed, so a damaged file never lands in the clips folder. A clip that is already there and matches (or is a cut from the film with the current time range) is skipped. A clip that fails is reported with the failed check, and the command exits non-zero after trying the rest. No download, no ffmpeg and no network are involved; the folder `benchmarks/media/` is git-ignored.

**Measured, clean state, default fetch of 2026-12-14** (the five public clips removed from `benchmarks/media/`, the films still in its `sources/` folder but not read; one run in the foreground, warm file cache):

```
$ time .venv/bin/python -m pewpew_syncro.benchmarks.fetch
built-inakura-terraces
  ok: skipped, build exists
humanity-balloons-1937
  ok: ready cut copied and verified
mr-thank-you-1936
  ok: ready cut copied and verified
priest-of-darkness-fight-1936
  ok: ready cut copied and verified
sisters-gion-1936
  ok: ready cut copied and verified
sisters-gion-quiet-1936
  ok: ready cut copied and verified

real	0m0,206s
user	0m1,565s
sys	0m0,034s
```

| Clip | Size on disk (bytes) |
| --- | --- |
| `humanity-balloons-1937` | 10,589,669 |
| `mr-thank-you-1936` | 10,373,102 |
| `priest-of-darkness-fight-1936` | 8,892,026 |
| `sisters-gion-1936` | 7,383,293 |
| `sisters-gion-quiet-1936` | 6,046,591 |
| Total of the five | 43,284,681 (41.3 MiB) |

**The target of under 2 minutes is met:** the fetch took 0.2 s for the five clips, 600 times faster than the target, where the film way needs about 3.6 GB of downloads (a `--from-films` run that cuts all five from films already on disk took 30.7 s). The time is for the copy and the three checks only; it does not include `git clone` (the repository is 43 MB larger because of `clips-dist/`) and a cold file cache would add a little read time. The built clip was left in place for this measurement; its build needs 5 MB of downloads and is skipped once built. The command also runs as `python -m pewpew_syncro.benchmarks.fetch`.

| Option | Meaning |
| --- | --- |
| `--dest DIR` | Folder for the clips (default `benchmarks/media`) |
| `--cache DIR` | Folder for downloaded sources: the films (`--from-films`) and the sources of the built clip (default `DEST/sources`) |
| `--only NAME ...` | Fetch only these clips |
| `--from-films` | The film way, see [below](#the-film-way-proof-of-origin) |
| `--pin` | With `--from-films`: write the SHA-256 of the film into `metadata.json` when it is still `null` |
| `--probe` | Print the silent share and number of pauses of each clip, to check the range |

The same command builds the [built clip](#built-clip-with-true-stems); `--from-films`, `--pin` and `--probe` do not apply to it. A clip without a `distribution` block in its `metadata.json` (a new clip, before its cut is committed) is cut from its film even without `--from-films`.

### The film way (proof of origin)

`--from-films` is the way the clips were made, kept as proof that each ready cut comes from the named film: for each clip the command downloads the film in chunks into `benchmarks/media/sources/` (temp file, atomic rename), checks size, SHA-1 and the pinned SHA-256 of the film, then cuts the time range to `clip.mkv` (re-encoded, not stream-copied, so the start is exact; the ffmpeg arguments are in `distribution.cut` of each `metadata.json`). **The download is about 3.6 GB** (3,625,790,176 bytes for the four films; the two 1936 films are 1.4 and 1.7 GB; `sisters-gion-quiet-1936` uses the same film as `sisters-gion-1936`). A failed film is deleted. Use it when you doubt a ready cut, when a film changed upstream or when you add a clip:

```bash
uv run --extra rocm pewpew-syncro-fetch-clips --from-films --only priest-of-darkness-fight-1936
```

After each cut the command compares it with the ready cut and prints warnings on stderr (exit code stays 0): the file hash always differs (see [Match with the cuts from the films](#match-with-the-cuts-from-the-films)); the second line says whether the decoded audio is identical, which is the result that counts.

### Match with the cuts from the films

The claim: a bench on the committed files gives the same values as on the clips cut from the films. It was checked on 2026-12-14 on all five clips, with the films on disk, in three steps.

1. **Same decoded audio.** For each clip the decoded-audio SHA-256 of the fetched file, of a fresh cut from the film (`fetch --from-films`) and the value recorded in the manifest (`distribution.audio_pcm_sha256`) are equal:

   ```bash
   ffmpeg -v error -i clip.mkv -map 0:a:0 -f s16le - | sha256sum   # at the stream's own sample rate, 2 channels
   ```

   The decoded video is identical too (`ffmpeg -v error -i clip.mkv -map 0:v:0 -f md5 -`). The files are **not** byte-identical: the Matroska header carries random segment and track ids (about 58 bytes within the first 710 differ between two cuts of the same film), so the file hash of a new cut never equals the committed one. Everything that reads decoded audio or video is therefore identical by construction.
2. **Same bench values.** `pewpew-syncro-bench --vad-only --clips <the five> --media DIR --output FILE` (Silero VAD on the CPU, about 7 s for the five clips), once on the fetched files and once on the fresh film cuts, one run after the other. The two result JSON files are equal in `clips`, `total` and `skip`: no difference at all. The values also equal the committed gap-1 table of [vad-sweep.md](vad-sweep.md#whisper-windows):

   | Clip | Spans | Span seconds |
   | --- | --- | --- |
   | `humanity-balloons-1937` | 11 | 94.2 |
   | `mr-thank-you-1936` | 13 | 61.7 |
   | `priest-of-darkness-fight-1936` | 8 | 16.2 |
   | `sisters-gion-1936` | 10 | 124.6 |
   | `sisters-gion-quiet-1936` | 12 | 63.5 |
   | TOTAL (138 cues, 7 without a span) | 54 | 360.2 |

   The same run gives for `priest-of-darkness-fight-1936` 2 of 6 speech cues and 5 of 6 vocalization cues without a span.
3. **No difference** in the values; the only difference found is the container bytes of step 1. The other bench modes (ASR, translation, separation) were not repeated: they read the same decoded audio and video. No GPU or founder run was needed.

Check one clip yourself after a `--from-films` run: the warnings of the command say it, or compare the two `ffmpeg ... | sha256sum` values above.

## Checksums

**The size, SHA-1 and SHA-256 of a ready cut** are those of the committed file, kept in the `distribution` block of the clip's `metadata.json` and verified on every default fetch. They are the checksums of the cut, not of the film. The decoded-audio SHA-256 is the content reference: a cut made again from the film has other file hashes (see above) but the same decoded audio.

| Clip | Size (bytes) | SHA-1 | SHA-256 | Decoded-audio SHA-256 |
| --- | --- | --- | --- | --- |
| `humanity-balloons-1937` | 10589669 | `59f70918e72d1daa755e0e2ae53e2333ffe0819b` | `d8e6256081b99998f4144ec66079588d44a3fb097e8bad0d465880ecdae07bf6` | `8e74f3c7b944e544af8fc1e5b7905fc3beee604390e7b723db0aa32f1c3d9fe2` |
| `mr-thank-you-1936` | 10373102 | `395d5b33552462e70f38768d99b3151df6efff98` | `ebd88a9b9bd40b087b8b7090f1897cd0401857c99ca0a66e311fef39541e043a` | `2559b2c972b34675e503f4848871d36656e83e53637a0a05f1e028606037bb29` |
| `priest-of-darkness-fight-1936` | 8892026 | `ee780998fa30a4c88adfde936e6aa13011c0b1f0` | `02771867adbbe611e5818c0667e5f0742431401eeb22e30b3b2a6f2486632548` | `b3695a84aaa457197cfaa547e29eea32de89aa95b0196e5cdb23bc5f129127e2` |
| `sisters-gion-1936` | 7383293 | `61ef999aa3e9b0fc0bc04190e61eef358db5d718` | `a3730fc4195804d89b7f26fca0d0aeae5be5bc98977693994de97097fb456e90` | `88dc54b2099824c4661daa769c0484c60ab58b8636ae11051c0a76281141de8b` |
| `sisters-gion-quiet-1936` | 6046591 | `d5269288c0a7b53460c082916b11d6be4266b914` | `3a681f5ec8fbe2e1416c70da46c6b18159bc0c7dc003bff3ef47539b88794c8d` | `fe15109c05848ddb7187ef241f4873ce529ea32eff7e5b225a04cecd2ca642b3` |

**The film way** checks the films. The SHA-1 in `source` of `metadata.json` is the value published by the host (Wikimedia Commons) and is always verified, together with the size. The SHA-256 of the film is pinned for all five clips and verified too; a new clip starts with `null`, and `--pin` fills it after the first successful download.

| Film (clip) | Size (bytes) | SHA-1 of the film | SHA-256 of the film |
| --- | --- | --- | --- |
| `humanity-balloons-1937` | 241494215 | `867036e05fe3dfaf6e38e95f806263da026803f6` | `31689d1e183c22428167c6edf50548b3a2b6a14fecd055554149a55cbf5adb64` |
| `mr-thank-you-1936` | 1430319110 | `144813d2a471efd6efb0533fffcbb4b26f7bc598` | `906d6d907e6f57106e0a8cf285c5ef52a0d8f63403b5914f3ef95fd4f1900bb1` |
| `priest-of-darkness-fight-1936` | 211895188 | `4240f795dd7be6b494a6230305cb708f8d966f10` | `35a342992dc9e76a8032c6f87536618eabefbfa9091f0a1f0cd626fc263016e9` |
| `sisters-gion-1936` and `sisters-gion-quiet-1936` (one film) | 1742081663 | `44632da1d822c7db26beacc12c1199129fc2671e` | `ffa6064aa1943da0904a07cf7d7f69107cdbf05fa008e9fe0a1cfffee11b366e` |

A mismatch (`size ... differs`, `SHA-1 ... differs` or `SHA-256 ... differs` in the error) means the file is not the one the metadata describes. For a ready cut: a damaged or changed file in the checkout; nothing is written to the clips folder, so restore the file from git (`git checkout -- clips-dist`) or use `--from-films`. For a film: an interrupted or corrupted download, or a film that changed upstream; the film is deleted so that no bad data stays in the cache, and you run the command again. If the mismatch repeats, the host changed the file: check the clip's `source_page_url`, then update `size_bytes`, `sha1` and `sha256` in `metadata.json`.

## Origin and licence of the cuts

Each cut is the time range of one film, hosted on Wikimedia Commons, re-encoded as described above (`distribution.cut` in `metadata.json`). The cut contains no other material; `ja.srt` and `de.srt` are separate files with their own licence (CC0).

| Clip | Source film and page | Time range in the film |
| --- | --- | --- |
| `humanity-balloons-1937` | *Humanity and Paper Balloons* (1937), [Commons page](https://commons.wikimedia.org/wiki/File:Humanity_%26_Paper_Balloons_(1937).webm) | 00:10:00 to 00:12:30 |
| `mr-thank-you-1936` | *Mr. Thank You* (1936), [Commons page](https://commons.wikimedia.org/wiki/File:Mr._Thank_You_(1936)_by_Hiroshi_Shimizu.webm) | 00:06:00 to 00:08:30 |
| `priest-of-darkness-fight-1936` | *Priest of Darkness* (1936), [Commons page](https://commons.wikimedia.org/wiki/File:Priest_of_Darkness_(1936).webm) | 01:18:00 to 01:20:30 |
| `sisters-gion-1936` | *Sisters of the Gion* (1936), [Commons page](https://commons.wikimedia.org/wiki/File:Sisters_of_the_Gion_(1936)_by_Kenji_Mizoguchi.webm) | 00:15:00 to 00:17:30 |
| `sisters-gion-quiet-1936` | the same film and file | 00:31:00 to 00:33:30 |

The download URL of each film (`upload.wikimedia.org`) is `source.download_url` in its `metadata.json`.

**Why the cuts may be distributed.** All four films carry the Commons template PD-Japan-film on their page: "This pre-1953 Japanese film or image thereof, directed by a person who died more than 38 years ago, is now in the public domain." The quote and the date it was read are in `licence.proof` of each `metadata.json`. Per clip:

| Clip | Director (died) | Basis |
| --- | --- | --- |
| `sisters-gion-1936`, `sisters-gion-quiet-1936` | Kenji Mizoguchi (1956) | The clearest: the Commons page states public domain in Japan and, with PD-1996, in the United States. Only the film is covered; the file is a modern encode of a restored print |
| `humanity-balloons-1937` | Sadao Yamanaka (1938) | Japan: the Commons statement. United States: the page has none; the larger Commons copy of the same film carries an explicit US public-domain statement (project's reading) |
| `mr-thank-you-1936` | Hiroshi Shimizu (1966) | Japan: the Commons statement. United States: the page has no statement; the project reads it as public domain because the film left Japanese copyright before 1996 |
| `priest-of-darkness-fight-1936` | Sadao Yamanaka (1938) | Japan: the Commons statement. United States: the project's reading, as for `mr-thank-you-1936` |

The licence reasoning is the project's reading of the Commons statements, not legal advice. `built-inakura-terraces` and `dbz-goku-vs-vegeta` are not part of `clips-dist/`: the built clip is built from its sources and `dbz-goku-vs-vegeta` stays `local_only`, copyrighted and not distributed.

**Hosting.** The cuts are committed as plain git files (about 41 MiB, `.gitattributes` marks `clips-dist/**/*.mkv` binary). No release asset or other host is used, so no founder step is needed for the hosting.

## References

The reference subtitles of a clip belong in its folder next to the metadata: `benchmarks/clips/<name>/ja.srt` (Japanese) and `de.srt` (German). They are committed, unlike the media. An optional `glossary.txt` there lists names and recurring terms in the [glossary format](../features/glossary.md), with the German side taken from `de.srt`; `pewpew-syncro-bench --glossary` uses it ([bench.md](bench.md)).

To run the pipeline on the fetched clips and score it against these references, see [bench.md](bench.md).

## References with hearing-impaired markup

`"hearing_impaired_reference": true` in a clip's `metadata.json` says that `ja.srt` and `de.srt` come from hearing-impaired subtitles. The bench then removes sound hints and speaker names from both files before it scores CER and chrF (`src/pewpew_syncro/benchmarks/reference_clean.py`; its docstring lists the rules): bracket groups at the start of a line such as `（アインズ）`, `[Musik]` or `(lacht)`, lines with a music note, speaker labels such as `AINZ:` or `アインズ：`, and the leading dash of a two-speaker cue. A cue that is empty afterwards is dropped from the reference. Brackets and colons inside a sentence, `「」` and `《》` stay. A missing key means `false`: the references are scored as they are, and a test checks that the cleaner would not change any committed reference of a clip without the key. Known limit: a one-word label such as `Achtung:` at the start of a line is taken for a speaker.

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
| `built-inakura-terraces` | Built from a Wikipedia reading, a music bed and effects ([below](#built-clip-with-true-stems)) | 1:00 | One clean speaker with pauses over music and effects, with the exact true speech and background stems; no `de.srt`, so only the separation bench and the ASR-only runs use it |
| `dbz-goku-vs-vegeta` | Dragon Ball Z fight, provided by the founder (local file, git-ignored, not redistributable) | 3:15 | Anime fight with music and effects, spoken lines, screams, a laugh and grunts; `ja.srt` and `vocalizations.tsv` are unchecked machine drafts ([format](vocalizations.md)) |

The four local-only `overlord-*` clips with human references are described in [their own section](#overlord-clips-local-only-human-references); they are not in this table because they are local-only; their ranges are set since the founder run of 2026-12-15.

The five public clips are cuts of public domain films hosted on Wikimedia Commons (template PD-Japan-film; the proof quote is in each `metadata.json`); the film, time range and licence basis of each are in [Origin and licence of the cuts](#origin-and-licence-of-the-cuts). The licence reasoning is the project's reading of the Commons statement, not legal advice.

`sisters-gion-quiet-1936` is cut from the same source file as `sisters-gion-1936` (`source.cache_name` in its `metadata.json` makes both use one download) and does not overlap it. It was chosen by an audio probe of the whole film: 150 s windows with a low level (median -48 dB) and sparse speech.

## Built clip with true stems

`built-inakura-terraces` is not cut from a film. The recipe (`pewpew_syncro.benchmarks.built_clip`, the `build` section of its `metadata.json`) places eight sentences of a spoken Wikipedia article with pauses over 60 s, mixes a music bed and three effects under them at fixed levels and writes the mix together with the stems it is made of. The speech and the background are therefore known exactly, and the separation bench can score a model against them (`"references"` key, see [bench.md](bench.md#reference-based-values)). Build it with the fetch command:

```bash
uv run --extra rocm pewpew-syncro-fetch-clips --only built-inakura-terraces
```

It downloads the four sources (5 MB, checked by size, SHA-1 and SHA-256) into the same cache as the other clips, renders, and writes:

| File | What |
| --- | --- |
| `benchmarks/media/built-inakura-terraces/clip.mkv` | The mix as FLAC (lossless) with a black 640x360 picture, 60.0 s, 44.1 kHz stereo; what the bench reads like any other clip |
| `benchmarks/clips/built-inakura-terraces/reference-speech.wav` | True speech, 16-bit PCM, 44.1 kHz stereo, same length as the mix, sample 0 is sample 0 of the mix |
| `benchmarks/clips/built-inakura-terraces/reference-background.wav` | True background (music and effects), same format |

This clip is the first part of the [mini set](separation-mini-set.md) of the voice separation on the CPU (with one 30 s window of `sisters-gion-1936`). Its separation values: BandIt Plus on the CPU in [bench.md](bench.md#reference-based-values) and `bandit-v2-multi` on the GPU in [the block of 2026-12-15](bench_separation-bandit-v2_20261215.md) (SI-SDR voice 23.2 dB, SI-SDR background 17.5 dB, speech in background -42.2 dB; BandIt Plus 24.0, 18.3 and -47.1).

Both WAV files are git-ignored like the media. `metadata.json`, `ja.srt` and the recipe are committed. The command checks that the clip file holds exactly speech + background (the integer samples add up with no difference) and that the speech-to-background ratio equals the value in `metadata.json` within 0.05 dB. A second run is skipped without any network access; a changed `build` section rebuilds.

Sources (all on Wikimedia Commons; the files, URLs, checksums and used ranges are in `build.sources`):

| Role | Source | Author | Licence |
| --- | --- | --- | --- |
| Speech | *日本語版ウィキペディア 録音記事「稲倉の棚田」2026年11月11日10時18分*, 12.12 s to 58.81 s | 麦茶亭しげちー (reading); authors of the Wikipedia article (text) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| Music bed | *Superconnected sleep*, first 60 s | Soft and Furious | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| Effect | *Sound Effect - Door Bell*, twice | Amada44 | CC0 1.0 |
| Effect | *Windglockenspiel.Koshi*, first 6 s | Membeth | CC0 1.0 |

The mix is a derivative of the CC BY-SA speech, so the clip and its two stems are released under CC BY-SA 4.0 with the attribution text in `licence.attribution` of `metadata.json`. The licence reasoning is the project's reading, not legal advice. The JVS corpus was not used: its terms are not clear for redistributing a derived mix.

Levels are constants of the recipe (`build.levels` and the entries of `build.utterances`, `build.music` and `build.effects`), applied to the decoded source samples without any normalisation:

| Item | Gain |
| --- | --- |
| Speech | 0 dB |
| Music bed | -19 dB, 2 s fade in, 4 s fade out |
| Door bell (0.3 s and 50.5 s) | -6 dB |
| Wind chime (23.0 s) | +3 dB |
| Speech-to-background energy ratio over the whole clip | +5.21 dB |

The build is deterministic: no random numbers, no resampling (all sources are 44.1 kHz; the resampler settings are fixed anyway), 10 ms fades at the cut edges, background = mix minus speech after rounding to 16 bits. `build.output_sha256` holds the SHA-256 of the mix and the two stem files as written by the build; the command reports a difference (a decoder of another ffmpeg version may round a sample otherwise) but does not fail on it.

`ja.srt` has one cue per utterance, with the placement times of the recipe (so they are exact). The text is a Whisper large-v3 transcript of each utterance and is **not checked**: the article was not reachable to compare, nobody has listened to it, and cues 3, 7 and 8 contain words that look misrecognised. The separation bench uses only the cue times. `glossary.txt` has four place names and terms with a German side written by hand (nothing to compare with). There is no `de.srt`, so the normal bench skips the clip (it needs both files) and the translation totals do not change; `--asr-only` and `--separation` use it.

## Overlord clips (local only, human references)

**Why.** Every other reference of the bench is machine-made ([open points](#open-points)). These four clips are cut from an episode of the anime *Overlord* and are scored against **human-written** Japanese and German subtitles: the first human references of the project. They also test modern anime sound, which is easier to read than the noisy 1930s optical sound of the 1936 films (those films are harder, so their numbers say little about an anime).

**Local only.** The clips have `"local_only": true`. The video and the subtitles are copyrighted: they stay on the founder's machine, are never committed (git-ignored in the clip folders), never fetched (`pewpew-syncro-fetch-clips` only says why a clip is skipped) and no agent sees them. Only the `metadata.json` of each clip, the ranges file and the code are in the repository. The free clips of the table above therefore stay the workers' regression set. A clip is scored by the bench only when its video, `ja.srt` and `de.srt` are in its folder and its range is set; otherwise the bench skips it with the reason ([bench.md](bench.md#human-reference-clips)).

| Clip | Scene type | Length (s, audio of the bench) | Time range in the episode | Applied offset (s) and verdict of the check |
| --- | --- | --- | --- | --- |
| `overlord-dialogue` | Dialogue: two or more people talking, little else | 33.0 | 10:08 to 10:41 | +0.00, `ok` (best +0.26) |
| `overlord-fight` | Fight: shouts, effects and music under short spoken lines | 30.0 | 18:30 to 19:00 | +0.36, `ok` (best +0.00) |
| `overlord-quiet` | Quiet scene: soft speech or pauses, little music or noise | 32.0 | 15:50 to 16:22 | +0.00, `WEAK` (best -1.88, not applied) |
| `overlord-music` | Music under speech: spoken lines with background music throughout | 45.0 | 02:00 to 02:45 | +0.00, `WEAK` (best -2.36, not applied) |

**Source of the table (run of 2026-12-15).** The time ranges are those the founder entered in `benchmarks/clips/overlord-ranges.json` (committed with the run); the offsets are the four lines printed in front of [bench_overlord-human_20261215.md](bench_overlord-human_20261215.md) and are the ones written to that file; the lengths are the `audio s` of the clips in [bench_separation-overlord_20261215.md](bench_separation-overlord_20261215.md). The overlap share of the cue time with VAD speech, at the applied offset and at the best one, is 89 % and 92 % (`overlord-dialogue`), 88 % and 88 % (`overlord-fight`), 83 % and 85 % (`overlord-quiet`) and 58 % and 58 % (`overlord-music`). For `overlord-fight` the line reports an applied offset of +0.36 s and a best shift of +0.00 s with the same 88 % overlap at both, verdict `ok`.

**What this shows and what it does not.** The check is a VAD estimate, not a listening check. Two clips are `ok` (dialogue, fight). The other two are `WEAK`: the estimate is not reliable under music and noise, and the estimates for them (-1.88 s and -2.36 s) are far beyond the tolerance but are **not applied**, as the rule says; whether the subtitles of `overlord-quiet` and `overlord-music` are shifted is **open** until somebody checks by ear. A shift there would move every CER and chrF of those clips, so the human-reference baseline, which has no number yet (the bench step of the run crashed, [`overlord-human-reference`](open-measurements.md#overlord-human-reference)), should be read with this in mind once it exists. The clips are entered in one place only, `benchmarks/clips/overlord-ranges.json` (the episode label, the release name and per clip `start`, `end` and `offset`); the `metadata.json` of a clip does not repeat them. While a value there is `null` the clip counts as not set up. The separation of these clips is in [separation-parts-eval.md, section 9.4](separation-parts-eval.md#94-overlord-clips-with-human-timed-cues-local-only-both-models).

**Origin of the subtitles.** The founder downloads the human-written Japanese and German subtitles by hand from OpenSubtitles. The Overlord goal used no API: no tool of it downloads them and no URL is in its code. As an option, the separate command `pewpew-syncro-fetch-subtitles` can fetch them for the founder's own file with the founder's own OpenSubtitles account ([OpenSubtitles](../features/opensubtitles.md#the-command)); it saves them under `subtitles/` and picks the best hit and checks the offset on its own, but the part below does not call it and does not need it. They must be SRT files in UTF-8 and **must match the release of the video file** (same cut, frame rate and intro); a file of another release is shifted or has other lines. The release name is written to the ranges file (`--release`). Convert other formats to SRT first, for example with ffmpeg.

**What the founder must have ready**, exactly:

1. The Overlord episode video file (the release whose subtitles are used).
2. The Japanese subtitle file of that release, SRT.
3. The German subtitle file of that release, SRT.
4. The time ranges and the release name entered in `benchmarks/clips/overlord-ranges.json`: `start` and `end` of each of the four clips (seconds, `mm:ss` or `HH:MM:SS`, 30 to 45 s each) and `release`. The `offset` fields stay `null`.

**The one step** is one part of the founder script, with no further typing between its stages (cut, offset check, bench, saving):

```bash
scripts/founder-measure.sh --only overlord-human-reference --overlord-episode EPISODE.mkv --overlord-ja JA.srt --overlord-de DE.srt
```

If an option, a file or a range is missing, the part is skipped with that exact reason and the rest of the script runs. The part, the files it keeps and the baseline file are described in [open-measurements.md](open-measurements.md#overlord-human-reference) and [bench.md](bench.md#founder-measurement-script).

### Cutting the subtitles

The part cuts the subtitle files for you (`python -m pewpew_syncro.benchmarks.overlord_prepare EPISODE JA.srt DE.srt`, which also cuts the video clips and writes the offsets into the ranges file). The cut of one SRT file is also a command of its own, for a clip that starts at zero:

```bash
uv run python -m pewpew_syncro.benchmarks.subtitle_cut EPISODE.srt --start 00:04:10 --end 00:06:40 --output clip.srt [--offset -1.5]
```

Edge rules (also printed by `--help`): times are seconds, `mm:ss` or `HH:MM:SS`. `--offset` is added to every cue time before the cut (positive: later, negative: earlier). A cue fully outside the range is dropped; a cue that only touches an edge (ends exactly at the start or starts exactly at the end) is dropped; a cue that starts before the start is clipped to 0; a cue that ends after the end is clipped to the clip length; a cue exactly on the range is kept whole. The cues are renumbered from 1; text, line breaks and the UTF-8 encoding stay unchanged. An empty result is an error unless `--allow-empty` is given. Only SRT is read.

### Checking the subtitle offset

Subtitles of a release can be shifted against the video. `overlord_prepare` therefore estimates the shift per clip: it runs the Silero VAD on the cut clip audio, moves the Japanese cue intervals from -3 s to +3 s in steps of 0.02 s and measures at each step the share of the cue time that lies in speech. The best shift is the estimate, with the same sign as `--offset`. The line per clip names the applied offset, the best one, the overlap share at both and a verdict:

- `ok`: the best shift is within the tolerance of 0.3 s. The offset used for the cut (0 s unless set with `--offset`) is written to the ranges file.
- `WARNING`: the best shift is beyond 0.3 s. It is **not applied**: the offset field stays empty, the bench skips the clip, and the line names the `--offset NAME SECONDS` to run once, then the part again. An offset is never applied silently.
- `WEAK`: the estimate is not reliable (overlap share at the best shift below 50 %, a flat overlap curve, or a best shift at the edge of the search range). Under music or fight noise the VAD is less reliable, so this is expected for `overlord-fight` and `overlord-music`; check such a clip by ear. The offset used for the cut is kept.

### Cleaning the references

The subtitles of these clips are marked `"hearing_impaired_reference": true`, so the bench removes sound hints and speaker names before scoring ([References with hearing-impaired markup](#references-with-hearing-impaired-markup); the rules are in the docstring of `src/pewpew_syncro/benchmarks/reference_clean.py`). The rules, with made-up examples:

| Rule | Example before | After |
| --- | --- | --- |
| A line that starts or ends with a music note is dropped | `♪ la la la ♪` | (dropped) |
| A bracket group at the start of a line is removed (`（）`, `()`, `［］`, `[]`, `【】`, `〔〕`; it needs a letter and at most 30 characters) | `[Musik] Komm her.` | `Komm her.` |
| The same in Japanese | `（足音）行こう` | `行こう` |
| A speaker label at the start of a line is removed | `ANNA: Wo bist du?` | `Wo bist du?` |
| The same in Japanese | `ハナ：行こう` | `行こう` |
| A leading dash of a two-speaker cue is removed | `- Komm.` | `Komm.` |
| A cue that is empty afterwards is dropped | `(lacht)` | (dropped) |
| Brackets inside a sentence, `「」` and `《》` stay | `Er sagte (leise) nichts.` | unchanged |
| A colon inside a sentence stays | `Um 12:30 geht es los.` | unchanged |

Known limit: a one-word label such as `Achtung:` at the start of a line is taken for a speaker.

## Coverage

| Scenario | Clip |
| --- | --- |
| Several speakers | `humanity-balloons-1937`, `mr-thank-you-1936`, `sisters-gion-1936` |
| Fast dialogue, noisy sound | `humanity-balloons-1937` |
| Music and effects under speech | `mr-thank-you-1936` |
| Dense dialogue, restored sound | `sisters-gion-1936` |
| Quiet passage | `sisters-gion-quiet-1936` |
| Fight scene (impacts, calls under speech) | `priest-of-darkness-fight-1936` (references and annotation unchecked) |
| Separation scored against true stems | `built-inakura-terraces` (SI-SDR and speech leak, [bench.md](bench.md#reference-based-values)) |
| Anime fight with speech, music, effects and vocalizations | `dbz-goku-vs-vegeta` (local, copyrighted; references unchecked) |
| Human references: dialogue, fight, quiet scene, music under speech | `overlord-dialogue`, `overlord-fight`, `overlord-quiet`, `overlord-music` (local, copyrighted; [set up by the founder's run](#overlord-clips-local-only-human-references), ranges entered, offsets checked) |

## Separation results by clip group

The numbers of the founder GPU run of 2026-12-15 for the clips of this page, kept apart by group (no total across groups; the values are copied from the named blocks and read in [separation-parts-eval.md, section 9](separation-parts-eval.md#9-founder-gpu-run-of-2026-12-15-bandit-v2-and-overlord)):

| Group | Clips | Cues (reference) | Block | Voice leakage of `bandit-v2-multi` | Kind of reference |
| --- | --- | --- | --- | --- | --- |
| 1936 films (public clips) | `humanity-balloons-1937`, `mr-thank-you-1936`, `priest-of-darkness-fight-1936`, `sisters-gion-1936`, `sisters-gion-quiet-1936` | machine-drafted, unchecked | [bench_separation-bandit-v2_20261215.md](bench_separation-bandit-v2_20261215.md) | 0.231, 0.125, 0.072, 0.264, 0.602 (in that order) | no true stems; Silero is the judge |
| Built clip | `built-inakura-terraces` | exact (placement times of the recipe) | the same block | 0.000; SI-SDR voice 23.2 dB, SI-SDR background 17.5 dB, speech in background -42.2 dB | true speech and background stems |
| Overlord (local-only) | `overlord-dialogue`, `overlord-fight`, `overlord-quiet`, `overlord-music` | human-timed | [BandIt Plus](bench_separation-overlord_20261215.md), [`bandit-v2-multi`](bench_separation-overlord-bandit-v2_20261215.md) | in the order dialogue, fight, quiet, music: 0.000, 0.000, 0.000, 0.189; BandIt Plus 0.262, 0.074, 0.473, 0.546 | human cues, no stems |
| `dbz-goku-vs-vegeta` (local-only) | `dbz-goku-vs-vegeta` | machine-drafted, unchecked | [bench_separation-bandit-v2_20261215.md](bench_separation-bandit-v2_20261215.md) | 0.000; `mix_speech` 0.434; per cue kind `speech` 0.000 and `vocalization` 0.000 | no true stems; Silero does not hear shouts |

**Conclusion.** The four groups have four different kinds of reference, so their values are not one scale: the films and `dbz-goku-vs-vegeta` have machine-drafted, unchecked cues, the Overlord clips human-timed ones, and only the built clip has true stems against which the models can be scored without the Silero judge. Silero is the judge for everything else; it does not hear shouts and loses cues of `dbz-goku-vs-vegeta` in the mix ([cue events](bench_cue-events-dbz_20261215.md)). Nobody listened to any of the stems (the [listening sheet](listening-sheet_20261215.md) is empty), the run is one run per model and clip, and the human-reference baseline (CER and chrF of the Overlord clips) has no value because its bench step crashed. What the run does not change: the clips, their references and the clip list stay as they were.

## Open points

- **Fight clip.** `priest-of-darkness-fight-1936` was chosen because its whole range is the final brawl of the film (checked on frames every 5 s of the cut). It is a 1936 live-action film from a 496x360 YouTube-sourced encode, so the picture is dark and soft and the sound is noisy. Most of the 150 s is noise and impact sounds under voices that two ASR models could not read; only 12 cues (6 speech, 6 vocalization: gasps, short shouts, a startled cry, a scream-like run) could be written, and 11 of them are flagged ambiguous. No laughter was found. The `ja.srt` and `vocalizations.tsv` are **unchecked machine drafts**: nobody has listened to the clip, and the shouts, gasps and grunts are not confirmed. A person must listen before the clip is used as the vocalization benchmark. There is no `de.srt`, so the bench runs it without chrF. Rejected for this role: the Commons voice-actor video *Akibatoru* (CC BY 3.0, lots of calls and laughter, but a game contest, not a fight scene).
- **Time ranges.** The first four clips were checked with `--probe` and three ASR models (they contain Japanese speech); the fight clip with `--probe`, frames, an audio tagger and SenseVoice. Nobody has listened to any of them yet. The fetch of the fight clip was run end to end on 2026-12-02 (download, size, SHA-1 and SHA-256 check, cut).
- **No freely licensed anime clip.** The local `dbz-goku-vs-vegeta` covers anime speech and vocalizations for local runs only. No freely licensed anime with spoken Japanese, music and effects was found. The silent *Corporal Norakuro* (1934) was dropped because its sound track is digital silence. Rejected: *Momotaro: Sacred Sailors* (1945), because the Commons test (director dead more than 38 years) fails for its director (died 2010) and the archive.org public domain mark is the uploader's statement only; the modern CC BY 3.0 anime shorts on Commons (Tanuki Musume Ponko, Mimi-chan, Elegy) had their audio removed. A licensed clip is still wanted for anything that is published.
- **`ja.srt` is machine-reconciled, not human-checked.** No source has Japanese subtitles. Three ASR models (Whisper large-v3, ReazonSpeech zipformer, NeMo Parakeet-ja, run with sherpa-onnx) decoded each speech segment and the text was reconciled by comparing them. `references.ja` in each `metadata.json` records models, method, date, the cues the models disagreed on (`uncertain_cues`) and the passages left out (`not_transcribed`: music, singing, noise). A Japanese speaker should check the uncertain cues. Both files are released under CC0 next to `metadata.json`.
- **`de.srt` is machine-translated, not human-checked.** An AI model (Claude Sonnet 5.5) translated `ja.srt` cue by cue: same index and timestamps, at most 2 lines of 42 characters. It follows `ja.srt` as written, so a corrected Japanese cue needs a new German cue. `references.de` in each `metadata.json` records method, checks and notes (for example the probable misrecognition in cue 5 of `sisters-gion-1936`). A German speaker should review it.
- **Burned-in subtitles.** Some Commons files are modern encodes of restored prints. Check a frame of each cut for hard-coded subtitles before use.
- The 1930s optical sound is noisy and narrow-band; results are harder than for modern anime and should be compared only between pipeline versions.
