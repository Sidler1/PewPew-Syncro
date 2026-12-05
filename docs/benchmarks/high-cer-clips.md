# High CER on the fight and quiet clips

Why the [bench CER](bench.md#cer) of `priest-of-darkness-fight-1936` and `sisters-gion-quiet-1936` is far above that of the other three fetched clips (0.30 to 0.42 in an [earlier CPU int8 run](vad-sweep.md#with-snapped-segment-edges) at merge gap 1 s): the ASR text of one run, compared with `ja.srt` cue by cue. **Nobody listened to the audio, and both references are machine-made** ([clips.md](clips.md#open-points)). The classes below are an AI model's hand labels and cannot prove what was said.

## Verdict

**A hallucination pattern does not dominate.** Of the 320 character errors of both clips, 8.4 % are identified as hallucinations, 39.7 % are text the reference probably lacks (34.4 %) or only writes differently (5.3 %), and the rest cannot be assigned to either side.

- **`sisters-gion-quiet-1936`: the reference side dominates** (55.9 %), mainly text where the reference has none. No hallucination was identified. Readings alone are small (8.3 %).
- **`priest-of-darkness-fight-1936`: neither dominates.** The largest class is reference text the ASR did not write (28.4 %), then hallucinations and differing words (23.3 % each). Hallucinations still weigh heavily on this CER, because the reference has only 62 characters: without the three segments concerned it falls from 1.403 to 1.000.

Neither CER says much about recognition quality until a Japanese speaker has checked the references, first at 24 to 27 s, 44.5 to 50.5 s and 98 to 100 s of the quiet clip.

## Action taken

Both clips are [not comparable on CER](clips.md#not-comparable-on-cer): the bench still measures them but leaves them out of the `TOTAL` CER. The hallucination filter is unchanged. The identified hallucinations are one stock thanks and one loop on one clip, judged without listening, and the bare thanks is also normal speech.

**Re-run of the two clips** with the marks (commit `42aa808`, the first command under [Run](#run), same machine and settings):

| CER | Before | After |
| --- | --- | --- |
| priest-of-darkness-fight-1936 | 1.403 | 1.403, marked `*` |
| sisters-gion-quiet-1936 | 0.809 | 0.809, marked `*` |
| TOTAL of this run | 0.929 | `n/a`: no comparable clip |

**`TOTAL` over the five fetched clips.** Before: 0.4227 ([CPU int8 run](vad-sweep.md#per-run) at `58bb3f6`; the ASR step has not changed up to the re-run). After, over the other three clips: **at most 0.323, derived and not measured.** It adds up the per-clip errors of that run (CER times reference characters: 141 of 338, 61 of 247 and 211 of 695, together 413 of 1280). The bench aligns the concatenated texts, which can only find as many errors or fewer. The three clips were not run again, because their sources (3.4 GB) downloaded too slowly. The fall comes from leaving clips out, not from better recognition.

## Run

| | |
| --- | --- |
| Date | 2026-12-05 |
| Commit | `28ae6f2` |
| Machine | CPU only (Intel i5-14600KF, 20 threads, 62.3 GiB RAM), Linux 7.3.3, `CUDA_VISIBLE_DEVICES=""`, shared machine |
| Software | Python 3.12.16 (a virtual environment outside the project), torch 2.15.0+cpu, faster-whisper 1.2.1, ctranslate2 4.9.1, silero-vad 6.3, transformers 5.24.1, imageio-ffmpeg 0.8.2 |
| Settings | `fast` preset (Whisper large-v3-turbo), int8, beams 1, batch size 8, VAD 0.5 / 30, merge gap 1 s |
| Clips | Cut anew from earlier downloads of their sources (checksums verified by the fetch command) |
| Runs | One per setting |

```bash
export PYTHONPATH=src CUDA_VISIBLE_DEVICES=""
RUN="python -m pewpew_syncro.benchmarks.bench --asr-only --asr-backend ctranslate2 --preset fast --clips priest-of-darkness-fight-1936 sisters-gion-quiet-1936"
$RUN --output benchmarks/results/high-cer.json                    # analysed; subtitles in benchmarks/results/high-cer-fast/
$RUN --vad-merge-gap-s 0 --output benchmarks/results/gap0.json    # second opinion
$RUN --no-vad --output benchmarks/results/novad.json              # second opinion
```

**CPU int8 numbers, not comparable in absolute terms to the GPU baseline.**

| Clip | CER | Edit distance | Reference characters | ASR characters | CER, merge gap 0 | CER, `--no-vad` |
| --- | --- | --- | --- | --- | --- | --- |
| priest-of-darkness-fight-1936 | 1.403 | 87 | 62 | 101 | 1.323 | 0.839 |
| sisters-gion-quiet-1936 | 0.809 | 191 | 236 | 350 | 0.953 | 0.890 |
| TOTAL | 0.929 | | 298 | 451 | 1.027 | 0.879 |

## Method

- Reference cues and ASR segments of the default run that overlap by at least 0.3 s (or by the whole cue, if shorter) form a group; a cue or segment without such a partner is a group of its own.
- Each group has its own edit distance, on text normalised as for the bench CER. The groups add up to **116 errors on the fight clip and 204 on the quiet clip**, more than the bench's 87 and 191: the bench aligns the whole text at once and also matches characters that are far apart in time. The shares below refer to the group errors.
- Each run of wrong characters was labelled by hand with one class.
- The `not_transcribed` ranges and the ellipses (`…`) of the cues count as places without readable reference text.
- The other two runs are a second opinion from **the same model** on differently cut audio, so they are weak evidence: Whisper may invent the same text twice.

| Class | Rule |
| --- | --- |
| Hallucination | A stock phrase in a segment too short to say it, or a repeating phrase that neither other run writes |
| Speech missing from the reference (probable) | ASR text where the reference has no readable text, and another run, on differently cut audio, shares words with it at that time (a stretch of at least 3 characters) |
| No readable reference text, undecided | The same without such support: hallucination or missing speech |
| Reference error | The reference is shown to be wrong. This cannot be shown without listening |
| Reading difference | The same sound written differently: kana or kanji, katakana, another kanji of the same reading |
| Different words | Reference and ASR both have words in a cue and they sound different: recognition or reference error |
| Missed | Reference text for which the ASR wrote nothing |

## Counts

| Class | Fight clip: errors | share | Quiet clip: errors | share | Both: errors | share |
| --- | --- | --- | --- | --- | --- | --- |
| Hallucination | 27 | 23.3 % | 0 | 0 % | 27 | 8.4 % |
| Speech missing from the reference (probable) | 13 | 11.2 % | 97 | 47.5 % | 110 | 34.4 % |
| No readable reference text, undecided | 16 | 13.8 % | 23 | 11.3 % | 39 | 12.2 % |
| Reference error (shown) | 0 | 0 % | 0 | 0 % | 0 | 0 % |
| Reading difference | 0 | 0 % | 17 | 8.3 % | 17 | 5.3 % |
| Different words | 27 | 23.3 % | 65 | 31.9 % | 92 | 28.8 % |
| Missed | 33 | 28.4 % | 2 | 1.0 % | 35 | 10.9 % |
| Total | 116 | 100 % | 204 | 100 % | 320 | 100 % |

Without the missed text, hallucinations are 27 of 83 errors (32.5 %) on the fight clip.

What dropping segments from the default run would do to the CER, computed as the bench does:

| Clip | As run | Without the hallucination segments | Without all segments that join no cue |
| --- | --- | --- | --- |
| priest-of-darkness-fight-1936 | 1.403 | 1.000 (3 segments, 27 characters) | 0.935 (6 segments, 41 characters) |
| sisters-gion-quiet-1936 | 0.809 | 0.809 (none) | 0.445 (9 segments, 95 characters) |

The last column is a bound on what a reference without those passages costs, not a corrected CER: it also removes whatever was invented there.

## Hallucinations

All are on the fight clip. "Other runs" is what merge gap 0 and `--no-vad` wrote there.

| Time (s) | ASR text | Errors | Why |
| --- | --- | --- | --- |
| 44.2 to 44.5 | ありがとうございました | 11 | Stock thanks, 11 characters in 0.3 s. The [hallucination filter](../usage.md#hallucination-filter) lists longer outro phrases only |
| 129.4 to 130.4 | いやぁ、早く行っちゃった! | 11 | `早く` loop in a `not_transcribed` range where the Whisper draft of the reference looped too; other runs: やっけ, a run of `あ`, お前は、お前は |
| 130.4 to 130.8 | いやぁ、早く! | 5 | Same loop |

No text sits in silence: every segment comes from a VAD span, and the level of the passages without a cue lies between 2.1 dB below and 6.6 dB above the mean of their clip. A level shows sound, not speech.

## Probably missing from the reference

| Clip, time (s) | ASR text without reference text | Other run | Errors |
| --- | --- | --- | --- |
| Quiet, 24.2 to 27.1 | この道じゃないか。久しぶりやったな。 | gap 0: やったなぁ | 16 |
| Quiet, 34.5 to 38.5 | a second あんた, and お国をお買い出したの (reference: `…`) | `--no-vad`: お国におかえりだしたのかな | 13 |
| Quiet, 44.5 to 46.5 | そうなら奥さんのお国にお帰りやるな。 | `--no-vad`: そうなら奥さんのお国におかえりだね。 | 17 |
| Quiet, 46.5 to 47.5 | そんなことはできんな。 | `--no-vad`: そんなことこったきんな。 | 10 |
| Quiet, 47.5 to 50.5 | 今晩はあるね。ちょっと散々しよう。 | `--no-vad`: 今晩あるね。ちょっと散々しよう。 | 15 |
| Quiet, 50.5 to 52.5 | バーッと | `--no-vad`: 敬意直しにパーッと行こう。 | 4 |
| Quiet, 98.1 to 100.4 | 嫌あるへんって、なんで? | `--no-vad`: いやはるへんって なんで? | 10 |
| Quiet, 128.7 to 133.1 | これだけの (before the cue starts) | gap 0: これだけのできあったら | 5 |
| Quiet, 133.6 to 137.5 | なあ, and a final な | `--no-vad`: なあ いい出来としちゃろ?; gap 0: お相談やな | 3 |
| Quiet, 137.8 to 138.7 | 相談なあ。 (`not_transcribed`) | `--no-vad`: 相談なあ | 4 |
| Fight, 126.3 to 128.2 | と思っておなりで戻るとこれ (reference: `…`) | gap 0: おなりで、おもとこへ | 13 |

## Example cue pairs of the other classes

| Clip, time (s) | Reference | ASR | Class, note |
| --- | --- | --- | --- |
| Quiet, 31.5 | 皆心配して捜しましたね。 | みんな心配して探しましたね。 | Reading |
| Quiet, 128.7 | …玄人にも… | …くろうとにも… | Reading |
| Quiet, 50.5 | 景気直しに行こう。 | ケーキ直しにバーッと行こう。 | Reading (ケーキ); バーッと is listed above |
| Quiet, 106.5 | 行ってしまはった | 言ってしまはった | Reading (same sound, other word) |
| Quiet, 55.4 | とにかく私のうちまで行って | 私のお気に入り | Different words; `--no-vad` writes とにかく、私のうちまで行ってもらう, so the reference is probably right |
| Quiet, 140.1 | いかにもええ品どすさかいに、まず | いかにも日などを互いに / まだ | Different words |
| Fight, 39.4 | …帰って、一緒に… | 舵が多いといいからな。よいしょ。 | Different words; `--no-vad` writes 旗が多いといいからな, so a reference error is possible (the cue is flagged uncertain) |
| Fight, 140.0 | ああああ (vocalization) | お前のほうがいいよ! | Different words |
| Fight, 112.3 | ここで消えた！ | (nothing) | Missed |
| Fight, 42.1 | (no cue) | 帰ってきてくれ。 | Undecided; may be the 帰って of the cue before |
| Quiet, 147.1 | (no cue) | 今までにどこがない | Undecided |

## Limits

- Two clips, one analysed run, one labeller, no listening. Another minimal alignment can move a few characters between classes.
- "Probable" rests on agreement of one model with itself. The shares of the quiet clip depend most on it.
- The fight reference is an [unchecked draft](vocalizations.md#sources-of-the-current-annotation) with 11 of 12 cues flagged uncertain; its vocalization cues count as reference text.
- Only the `ctranslate2` CPU run was analysed. The GPU `transformers` runs of [presets.md](presets.md) wrote other text, which was not inspected.
