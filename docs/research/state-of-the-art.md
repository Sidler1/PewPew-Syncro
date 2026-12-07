# State of the art: Japanese ASR and VAD

A survey of newer Japanese speech recognition and voice activity detection (VAD) against what PewPew Syncro does today. Research only: no code, bench, GPU or founder run was part of it, and nothing here changes a default. State as of 2026-12-07; every source was accessed that day (see [Sources](#sources)). A number is marked by who produced it: **author** (the model's own card or repository), **vendor**, **independent** or **search summary** (see [Not reachable](#not-reachable-and-not-checked)). No number was re-measured here, and none is comparable with the project's own CER (machine-made references, [metrics](../benchmarks/metrics.md)).

## What PewPew Syncro does today

| Stage | Today | Where |
| --- | --- | --- |
| Audio | ffmpeg, 16 kHz mono; the audio track of the source language | [usage.md](../usage.md#audio-track) |
| VAD | Silero VAD `silero-vad==6.3` [26] (released 2026-11-23): threshold 0.5, pad 30 ms, minimum speech 250 ms; spans at most 1 s apart are merged into windows of at most 30 s | [usage.md](../usage.md#voice-activity-detection), [vad-sweep.md](../benchmarks/vad-sweep.md) |
| ASR | Whisper through `transformers`, greedy (1 beam): `best` is `openai/whisper-large-v3` (batch 4), `fast` is `openai/whisper-large-v3-turbo` (batch 8). Guards: no conditioning on previous text, compression ratio 1.35, log-prob -1.0, no-speech 0.6, temperature fallback. Optional `ctranslate2` backend (not on ROCm) | [usage.md](../usage.md#presets) |
| Timestamps | Whisper segment timestamps on VAD windows, snapped back to the speech spans. Word timestamps exist but are off by default | [usage.md](../usage.md#word-timestamps) |
| Clean-up | Hallucination filter (repeats, outro phrases); a text-only rule marks shouts and laughs as vocalizations, which are neither translated nor subtitled | [usage.md](../usage.md#hallucination-filter), [vocalizations](../usage.md#vocalizations) |
| Voice separation | Opt-in `--separate-voice` (BandIt Plus). The stems do not feed ASR or VAD | [usage.md](../usage.md#voice-separation) |

Measured baselines (RX 9070, one run each, so read small differences with care):

| Item | Value | Source |
| --- | --- | --- |
| Episode of 1422.1 s | `best` 346.0 s total (ASR 286.8 s), `fast` 178.3 s (ASR 143.6 s); peak VRAM of the ASR 6.68 GiB (`best`), 3.78 GiB (`fast`); no Ollama offload | [presets.md](../benchmarks/presets.md#alpha-acceptance-run) |
| CER on the clips (machine references, observation clips left out) | `best` 0.345, `fast` 0.354 | [presets.md](../benchmarks/presets.md#baseline-stage-1) |
| Lost spoken lines in fight clips | 0.227 (5 of 22 annotated lines get no subtitle, both presets); the references are unchecked machine drafts | [presets.md](../benchmarks/presets.md#observation-clips), [known-limitations.md](../known-limitations.md) |
| VAD windows of the episode | 136 windows, 556.5 s (39 % of the audio) | [episode-asr-analysis.md](../benchmarks/episode-asr-analysis.md#vad-windows-of-the-episode) |
| VAD on the BandIt Plus voice stem | Net one speech line fewer lost over two clips (4 of 22 still without a span); worse on one clip, better on the other; level normalising did not change it | [vad-sweep.md](../benchmarks/vad-sweep.md#cpu-vad-on-the-separated-voice-stem) |

Related research that this page does not repeat: [local-ai-stack.md](local-ai-stack.md#1-speech-recognition) (Whisper variants, an independent FLEURS CER table dated 2026-09-01, engine comparison), [voice-separation-trial.md](voice-separation-trial.md) and [speaker-diarization.md](speaker-diarization.md) (pyannote and other diarization models).

## (a) Japanese ASR

### Whisper variants and Japanese fine-tunes

| Model | What it is | Japanese evidence | Licence | Against today |
| --- | --- | --- | --- | --- |
| `whisper-large-v3` (today, `best`) | 1.55 B parameters, 128 mel bins; card: 10 % to 20 % fewer errors than large-v2 across languages [1] | Anime sets below: 16.5 average CER (table in Anime Whisper's card) [7]; ReazonSpeech held-out 14.9 CER, CommonVoice 8 8.5, JSUT 7.1 (Kotoba's card) [4] | Apache-2.0 [1] | Baseline |
| `whisper-large-v3-turbo` (today, `fast`) | 809 M parameters, decoder cut to 4 layers; "minor quality degradation" for speed (card) [2] | Anime sets: 16.9 average CER, 0.4 above large-v3 [7]. Independent FLEURS (2026-09-01): 4.81 against 4.49 normalised CER, about 1.6 times faster ([local-ai-stack.md](local-ai-stack.md#12-japanese-quality)) | MIT [2] | Baseline |
| Distil-Whisper `distil-large-v3` | Card calls it the English series and a drop-in for large-v3 "on English speech recognition" [3] | None for Japanese | MIT [3] | Not a candidate |
| Kotoba-Whisper v2.0 / v2.1 / v2.2 | Japanese distillation of large-v3; card: 6.3 times faster than large-v3. v2.1 adds `stable-ts` timestamps and punctuation; v2.2 adds diarization (needs the gated pyannote models) [4][5][6] | Author: ReazonSpeech held-out CER 11.6 against 14.9, but CommonVoice 8 9.2 against 8.5 and JSUT 8.4 against 7.1 [4]. Anime sets: 18.8, worse than large-v3 (16.5) [7] | Apache-2.0 [4] | Faster, domain-dependent; worse on anime speech in the one table that has both |
| Anime Whisper (`litagin/anime-whisper`) | Kotoba v2.0 fine-tuned on about 5,300 h (3.73 M files) of visual-novel voice acting [7][8] | Author: 13.0 average CER on five visual novels that were not in the training data, against 16.5 for large-v3, with `no_repeat_ngram_size=5` [7]. Card: fewer hallucinations; writes down laughs, shouts and breaths that other models skip [7] | Card: MIT. The training data card adds GPL-3.0 and a ban on any commercial use of "any model" trained on it [8] | Large gain on its own domain (game voice acting; whether the test audio has background music is not stated); licence unclear for us |
| `efwkjn/whisper-ja-anime-v0.3`, `whisper-ja-1.5B` | Turbo fine-tune with a Japanese tokenizer; large-v3 fine-tune [9][10] | Author's tables, five sets named after visual novels: turbo greedy 25.9 / 21.1 / 60.7 / 22.3 / 21.2 CER, v0.3 greedy 14.8 / 10.8 / 18.9 / 13.3 / 9.9, 1.5B greedy 14.4 / 11.5 / 18.6 / 12.7 / 9.2 [9][10]. The 1.5B card notes occasional repetition [10] | None stated in either card; the training sets named include OOPPEENN (the origin of the game dataset above), Reazon and Common Voice 20 [9] | Strong author numbers, no independent check found, licence not stated |
| `japanese-asr/distil-whisper-large-v3-ja-reazonspeech-*` | Distillations on ReazonSpeech | Card is a stub (77 bytes) | Not stated | Not assessed |

**Greedy decoding and repetition.** The Whisper paper reports that its long-form recipe uses 5 beams because repetition looping is more frequent in greedy decoding, plus temperature fallback at a compression rate above 2.4 or an average log-probability below -1 [23]. Today's presets use 1 beam. In the author's own tables on the anime sets, turbo at 1 beam has 11.1, 9.7, 41.3, 11.2 and 11.3 % insertions, and `no_repeat_ngram_size=5` brings them to 2.2, 1.3, 3.9, 2.2 and 2.4 % (CER 60.7 to 22.3 on the worst set) [9]; the file does not define its `sr`, `ir` and `dr` columns, read here as substitution, insertion and deletion rates. This is turbo and not large-v3, and it is not our data. Anime Whisper's own usage example sets `no_repeat_ngram_size` to 0, and its card warns against an initial prompt [7]. A repeat limit would also act on screams written as runs of `あ`, which the [vocalization rule](../usage.md#vocalizations) keeps on purpose.

### Japanese-specific models outside the Whisper family

| Model | What it is | Japanese evidence | Licence | Against today |
| --- | --- | --- | --- | --- |
| NVIDIA `parakeet-tdt_ctc-0.6b-ja` | 0.6 B FastConformer TDT-CTC with punctuation, trained on ReazonSpeech v2.0 (35 k h of TV speech); NeMo only [13] | Author, greedy CER: JSUT 6.4, MCV 8 7.1, MCV 16.1 test 13.2, TEDxJP-10k 9.0 [13]. Anime sets: 18.6, above large-v3 (16.5) [7]. FLEURS (independent, 2026-09-01): 5.94 against 4.49 for large-v3, about 19 times the throughput ([local-ai-stack.md](local-ai-stack.md#12-japanese-quality)) | CC-BY-4.0 [13] | Much faster and lighter, a little worse; a NeMo toolchain that does not install through `uv` on both vendors |
| ReazonSpeech `nemo-v2`, `k2-v2` | 619 M RNN-T Conformer; 159 M Zipformer (30 s clips) [11][12] | Anime sets: 23.6, the highest of the models in that table [7] | Apache-2.0 [11] | Not a candidate for anime |
| SenseVoice-Small | ASR, language ID, emotion and audio events in one model; tags such as laughter, cough, applause, BGM [15] | No Japanese CER read. Used once to pre-annotate the fight clips ([vocalizations.md](../benchmarks/vocalizations.md#sources-of-the-current-annotation)) | FunASR model licence: attribution, "for reference and learning" [15] | Event tags are the interesting part for the lost-lines problem (see (b)) |

### Newer multilingual models (2026)

All of these list Japanese. None had a Japanese-only figure that I could read except where stated, and none was run here.

| Model | Facts from its card or report | Licence | Against today |
| --- | --- | --- | --- |
| Qwen3-ASR-1.7B / 0.6B (cards created 2026-01-28) | 30 languages plus 22 dialects, input up to 1200 s, speech, singing and songs with background music [16]. Report (vendor): FLEURS over 12 languages including Japanese, 4.90 for 1.7B against 5.27 for Whisper large-v3; CommonVoice 9.18 against 10.77; the 30-language FLEURS average is worse than Whisper's [16]. No Japanese-only table | Apache-2.0 [16] | Possible quality gain, not shown for Japanese or anime; heavier (1.7 B) |
| Qwen3-ForcedAligner-0.6B | Non-autoregressive timestamp model for 11 languages including Japanese, inputs up to 300 s [16]. Vendor: Japanese accumulated average shift 42.4 ms (raw) and 81.3 ms (concatenated 300 s), trained on pseudo-labels from the Montreal Forced Aligner; WhisperX and NeMo aligner have no Japanese entry in the table [16] | Apache-2.0 [16] | See [word timestamps](#word-timestamps-and-forced-alignment) |
| Fun-ASR-Nano-2512 (Alibaba) | 800 M; Chinese, English and Japanese with lyric and rap recognition; a separate 31-language `MLT` checkpoint [17] | Apache-2.0 [17] | No Japanese figure read |
| Voxtral Mini 4B Realtime 2602 (Mistral) | Streaming model; FLEURS Japanese 9.59 at 480 ms delay and 4.14 for the offline `Voxtral Mini Transcribe 2.0` in the same table (metric not named on the card) [18] | Apache-2.0 [18] | Built for streaming, not for this use |
| Granite Speech 5.0 2B (IBM, 2026-10-07) | English, French, German, Spanish, Portuguese and Japanese; trained on 390 k h, including data made for Japanese ASR [19] | Apache-2.0 [19] | No Japanese figure read |
| VibeVoice-ASR (Microsoft, 2026-01) | 60 min in one pass, output with speaker, timestamps and text, 50+ languages including Japanese [20] | MIT [20] | No Japanese figure read; one pass over a whole episode is a different design from VAD windows |
| Omnilingual ASR v2 (Meta) | 1,600+ languages, Japanese in the list [21] | Apache-2.0 [21] | No Japanese figure read |
| Cohere Transcribe 03-2026 | Its own card is gated (HTTP 401); only a Japanese fine-tune by `efwkjn` is described, in a GGUF card, without numbers [22] | Not read | Not assessed |

### Word timestamps and forced alignment

| Option | Facts | Against today |
| --- | --- | --- |
| Whisper cross-attention word timestamps | The `transformers` pipeline offers `return_timestamps="word"` [2]; the project can use it (`--asr-split-at-gaps`), but it needed far more host memory on the CPU and stays off ([usage.md](../usage.md#word-timestamps)) | Today's option |
| `stable-ts` | Cross-attention timestamps with silence-based adjustment; MIT; the repository is archived (last push 2026-05-30) [25] | Used inside Kotoba v2.1's pipeline [5]; archived |
| WhisperX | VAD cut and merge, then forced phoneme alignment; the paper reports state-of-the-art word segmentation and a twelve-fold batched speed-up [24]. Code: BSD-2-Clause, release v3.8.6 (2026-05-25); the Japanese alignment model is `jonatasgrosman/wav2vec2-large-xlsr-53-japanese` and "ja" is listed as a language without spaces [24] | A separate pass with its own model; Japanese alignment quality not verified |
| Qwen3-ForcedAligner | See the table above | The only aligner with a published Japanese figure, and it is the vendor's |

Japanese has no spaces, so "words" are token groups for every method here; this is why [local-ai-stack.md](local-ai-stack.md#13-engine-comparison) already advises against fine splits. Whisper's segment timestamps are what the subtitle times use today, and the measured timing questions are in [vad-sweep.md](../benchmarks/vad-sweep.md#subtitle-timing).

### Commercial references

The vendor sites could not be opened (see [Not reachable](#not-reachable-and-not-checked)); the figures below are what the search tool summarised, and are vendor or competitor claims.

| Service | Japanese figure | Note |
| --- | --- | --- |
| ElevenLabs Scribe | 3.1 % WER on FLEURS, 5.5 % on Common Voice (vendor page) [S1]; Scribe v3 claims 27 % fewer word errors than v2 over 102 languages, no Japanese figure [S1] | Vendor claim |
| Deepgram | Nova-2: 10.3 % WER on FLEURS Japanese, as listed on ElevenLabs' page [S1]. Nova-3 announcement has no Japanese breakdown [S2] | Competitor's table |
| Google Chirp 3 | One independent blog: 13.5 % average CER over four scenarios, compared with a Whisper service and not with the others [S3]. Chirp 2: 6.85 % WER on FLEURS in Speechmatics' table [S4] | Different data per source |
| Soniox | 1.25 % against 3.16 % for Scribe v2 Realtime on its own 2026 streaming benchmark [S5] | Competitor's claim |
| Mistral Voxtral Mini Transcribe 2.0 | FLEURS Japanese 4.14, from the Voxtral card [18] | Vendor |

No source compares these services on anime or on fight scenes. The project is local-first, so the use of this table is as a ceiling: a vendor FLEURS figure of 3 to 5 % is read speech and says nothing about shouted, music-covered lines. Qwen3-ASR's report claims parity with commercial APIs on English and Chinese only [16].

### Reading for PewPew Syncro

- **Kept as is by the evidence found:** large-v3 and turbo remain strong, general and permissively licensed. The independent FLEURS table has them ahead of Kotoba, Parakeet and Reazon on clean read speech.
- **Largest possible gain, for the anime domain:** a Japanese fine-tune for voice acting (Anime Whisper or the `efwkjn` models). The numbers are the authors' own on visual-novel audio; none was measured on TV anime with music and effects. Licences block adoption today: Anime Whisper's data terms forbid commercial use of models trained on it, and the `efwkjn` cards state no licence. This page does not settle either; it needs a licence check before any test, as for the [BandIt Plus weights](voice-separation-trial.md#licences).
- **Cheapest thing to look at first:** decoding settings. The author's tables and the Whisper paper both point at repetition in greedy decoding. The project's CER on clips is 0.345 with machine references, so the effect cannot be read off other people's sets.
- **Candidates for a later measurement, not run here:** Qwen3-ASR-1.7B (permissive, Japanese listed, 2026) and one Japanese fine-tune, on the two annotated fight clips and one episode. By the project's rules this belongs in the one collected founder script, not in a run of its own.

## (b) VAD and lost spoken lines

The measured problem: about one in five annotated lines in two fight clips gets no subtitle, and the VAD is the cause of most of them (7 of 12 cues of `priest-of-darkness-fight-1936` have no span with the default settings, [vad-sweep.md](../benchmarks/vad-sweep.md#grid-priest-of-darkness-fight-1936)). Three tuning attempts (threshold, minimum duration, padding) did not change a default.

### VAD models

| Model | Facts | Licence | Against today |
| --- | --- | --- | --- |
| Silero VAD 6.3 (today) | Release 2026-11-23: "short pauses and short speech segments detected much better" (160 to 256 ms pauses found 91 % of the time against 82 %), fewer false positives, "slightly stricter" at the same threshold, so a tuned threshold should be re-checked [27]. v6.0 listed "very high pitched voices (artificial, cartoons, small children)" and music with voice-like instruments as persisting issues; v6.2 lists cartoon voices among the improved edge cases [27]. Author's wiki, ROC-AUC on its multi-domain set: v6 0.97, FireRed 0.94, TEN 0.93; on noise-only audio v6 0.87 and 0.71, TEN 0.42 and 0.47 [28] | MIT [27] | Already the newest. The README says it was trained on over 6000 languages [29]. The threshold sweep of 0.2 to 0.5 also ran with 6.3 |
| TEN VAD (Agora) | 16 kHz, hop 10 or 16 ms; README (author) says it has better precision than Silero and WebRTC and a faster end-of-speech [30]. An independent preprint on LibriSpeech with noise: TEN F1 0.913 at a 16 ms hop; Silero matches it only near 32 ms and falls to AUC 0.63 at 20 ms, which the authors attribute to their fixed-frame protocol; babble noise at low SNR stays near chance for TEN [34]. Silero's own wiki has TEN below v5 and v6 [28] | Apache-2.0 with extra conditions that forbid deployments that compete with Agora [30] | Rival claims; no Japanese or anime data; licence not clean |
| FireRedVAD (2026-02) | 0.6 M parameters, DFSMN; streaming, non-streaming and multi-label output for speech, singing and music in 100+ languages. Author: 97.57 % F1 on its FLEURS-VAD-102 set against 95.95 % for Silero and 95.19 % for TEN [31] | Apache-2.0 [31] | Its music and singing labels are the first VAD output that says why audio is not speech. Authors' benchmark; not run on Japanese anime |
| FunASR `fsmn-vad` | FSMN; streaming and offline; card lists Chinese and English [33] | Apache-2.0 [33] | No Japanese claim |
| pyannote `segmentation-3.0` and `community-1` | 10 s window, 7 powerset classes (non-speech and up to 3 overlapping speakers); trained on AISHELL, AliMeeting, AMI, AVA-AVD, DIHARD, Ego4D, MSDWild, REPERE and VoxConverse [32]. Paper: the powerset loss removes the detection threshold and helps most on overlapping speech [32]. `segmentation-3.0` is MIT, `community-1` CC-BY-4.0; both are gated (login) [32] | MIT, CC-BY-4.0 | No Japanese or anime in the training list; overlapping speakers in a fight are what it is built for. The model cards are gated, so only the public page was read; diarization models are compared in [speaker-diarization.md](speaker-diarization.md) |
| WebRTC VAD | Energy and pitch based; 0.73 ROC-AUC on Silero's multi-domain set [28] | Not checked | Weaker than all of the above in every table found |

**Evidence limits.** Every VAD comparison found is on read or meeting speech, with the authors' own test sets. No source found tests a VAD on Japanese anime, on cartoon voices or on shouts. The sweep in [vad-sweep.md](../benchmarks/vad-sweep.md) is the only such data, and it rests on one fully run clip with an unchecked annotation.

### The ASR's own segmentation

- Whisper is trained with no-speech segments and a `<|nospeech|>` token on 30 s segments, and transcribes long audio by shifting a 30 s window [23]. The paper found the no-speech probability alone not sufficient and combines it with the average log-probability, which is the guard today's code uses [23].
- Without a VAD, Whisper hallucinates on non-speech. A 2025 study builds a bag of frequent hallucinations from non-speech audio and removes them in post-processing, which lowers WER [35]. Calm-Whisper fine-tunes three of twenty decoder heads and reports over 80 % less hallucination on non-speech for under 0.1 % WER loss on LibriSpeech, noting that a VAD cannot remove all non-speech and citing 61 % utterance accuracy of Silero v5 on ESC-50 [36]. Whisper-AT shows that Whisper's encoder features follow the type of background sound, so it can tag audio events with under 1 % extra compute [37].
- Dropping the VAD (`--no-vad`) already exists as an option, with a measured CPU comparison in [vad-sweep.md](../benchmarks/vad-sweep.md#cpu-int8-asr-with-and-without-vad). The newer evidence changes one thing: the hallucination fixes are model-side (fine-tuned heads, filters), so a run without VAD would need more than the current repeat filter.
- Fine-tunes trained on voice acting claim the opposite behaviour from stock Whisper: Anime Whisper "writes down laughs, shouts and breaths" and hallucinates less on them [7]. If that holds on TV anime, it moves part of the lost-lines problem from the VAD to the ASR model. It was not measured on our clips.

### VAD on a separated voice stem

Research on front-end processing for ASR points the same way as the project's own run:

- Enhancement artifacts, more than leftover noise, are the main cause of lost ASR accuracy [38a][38b].
- A 2026 study of a separation model in front of Whisper (English and Bengali noisy speech) found higher signal quality and worse WER and CER in every model and data set [38c].
- None of these studies uses film mixes or Divide and Remaster-style stems, and none tests a VAD instead of an ASR. The project's [measurement](../benchmarks/vad-sweep.md#cpu-vad-on-the-separated-voice-stem) shows the same mixed picture: two clips, opposite signs.

### Non-speech vocalizations, shouts and quiet lines

| Source | What it says | Use here |
| --- | --- | --- |
| BERSt (2025) | About 4 h of shouted and emotional English speech from 98 actors; ASR degrades with distance and with shout level [39] | Direct evidence that shouted speech is harder, for English; no Japanese |
| NonVerbalSpeech-38K, NonverbalTTS, MNV-17 (2025) | Datasets of 10 to 17 classes of non-verbal sounds (laughter, sighs, coughs) with detection models; MNV-17 states that mainstream ASR "largely fails" to recognise them [40] | Tag-in-transcript approach; none covers screams or Japanese anime |
| SenseVoice-Small | Audio-event output for BGM, laughter, cough and others, next to the text [15] | A model that already outputs the tags the vocalization rule guesses from text |
| FireRedVAD | Speech, singing and music as separate labels [31] | Could separate "music" from "speech" in a window |
| Whisper-AT | Audio tags from Whisper's own encoder in one pass [37] | Same, without a second model |
| Anime Whisper | Transcribes non-verbal sounds as text [7] | The output would then be a vocalization by [our rule](../usage.md#vocalizations), not a lost line |

No source found measures the loss of quiet or shouted lines at the VAD stage on anime, or gives a recall figure for it; the figures above are about other targets.

### Reading for PewPew Syncro

- **Silero is already current.** The only newer open VAD with a better published number is FireRedVAD, and that number is on read speech by its authors.
- **Cause on these clips: the VAD.** The 5 lost speech lines are the 5 speech lines without a VAD span (2 of 6 and 3 of 16, [vad-sweep.md](../benchmarks/vad-sweep.md)), so the VAD is the whole cause there. Two things are unknown: whether those lines are speech at all (the references are unchecked machine drafts), and whether Whisper would write them if a span reached it (a span can still end up empty, see the [bench report](../benchmarks/bench.md)).
- **Possible directions, none run:**
  1. A second opinion on the 16 cues without a span (5 speech lines and 11 vocalizations), from a model with audio-event tags (SenseVoice, FireRedVAD, Whisper-AT), to see whether they are speech at all. This also answers the annotation doubt: 11 of 12 cues on one clip and 13 of 24 on the other are flagged ambiguous.
  2. A listening check of the annotated lines ([vocalizations.md](../benchmarks/vocalizations.md#listening-check)), which is prepared and is the cheapest way to turn the 0.227 from an observation into a measurement.
  3. A Japanese voice-acting ASR fine-tune, with a licence check first (see (a)).
- **Not supported by the evidence found:** raising the stem level or running VAD on the separated stem as a fix (measured, mixed), or trusting a vendor's VAD claim on anime.

## Not reachable and not checked

Hosts tested from the sandbox on 2026-12-07. Reachable: `huggingface.co`, `arxiv.org`, `github.com`, `api.github.com`, `raw.githubusercontent.com`, `pypi.org`, `zenodo.org`. Denied: `elevenlabs.io`, `deepgram.com`, `docs.deepgram.com`, `assemblyai.com`, `www.speechmatics.com`, `docs.speechmatics.com`, `soniox.com`, `cloud.google.com`, `aws.amazon.com`, `learn.microsoft.com`, `platform.openai.com`, `openai.com`, `ai.google.dev`, `paulkuo-tw.pages.dev`, `reazonspeech.github.io`, `research.reazon.jp`, `www.modelscope.cn`, `modelscope.cn`, `pyannote.ai`, `pytorch.org`, `docs.pytorch.org`, `techcrunch.com`, `www.alibabacloud.com`, `docs.vllm.ai`, `export.arxiv.org`, `openreview.net`, `aclanthology.org`, `www.isca-archive.org`, `ieeexplore.ieee.org`, `www.semanticscholar.org`, `api.semanticscholar.org`, `developer.nvidia.com`.

- **Commercial services:** the vendor pages of the table above were not opened. The figures marked [S1] to [S5] are the search tool's summaries of those pages, and may be wrong or out of date; no vendor result can be checked from here. No conclusion above depends on them.
- **Not read:** the card of `CohereLabs/cohere-transcribe-03-2026` and the model cards of pyannote (gated; the public page of `segmentation-3.0` and `community-1` was read); the full text of the Qwen3-ASR Japanese results beyond the tables quoted; the PDFs of the VAD preprint beyond its abstract; the SenseVoice, Fun-ASR, Granite, VibeVoice and Omnilingual evaluations for Japanese.
- **Not found:** an independent comparison of Japanese ASR models on TV anime with music and effects; a VAD test on Japanese anime or on shouts; an independent test of the `efwkjn` models or of FireRedVAD.
- **Torchaudio and MMS forced alignment, the Montreal Forced Aligner and the NeMo aligner** were not checked; their documentation hosts are among the denied ones or were not searched.

## Sources

All accessed 2026-12-07. Hugging Face cards were read through `huggingface.co/<id>/raw/main/README.md` and the model API; GitHub through `api.github.com` and `raw.githubusercontent.com`; arXiv through `arxiv.org/abs` and `arxiv.org/html`.

1. [openai/whisper-large-v3](https://huggingface.co/openai/whisper-large-v3) (card)
2. [openai/whisper-large-v3-turbo](https://huggingface.co/openai/whisper-large-v3-turbo) (card)
3. [distil-whisper/distil-large-v3](https://huggingface.co/distil-whisper/distil-large-v3) (card)
4. [kotoba-tech/kotoba-whisper-v2.0](https://huggingface.co/kotoba-tech/kotoba-whisper-v2.0) (card)
5. [kotoba-tech/kotoba-whisper-v2.1](https://huggingface.co/kotoba-tech/kotoba-whisper-v2.1) (card)
6. [kotoba-tech/kotoba-whisper-v2.2](https://huggingface.co/kotoba-tech/kotoba-whisper-v2.2) (card)
7. [litagin/anime-whisper](https://huggingface.co/litagin/anime-whisper) (card, Japanese)
8. [litagin/Galgame_Speech_ASR_16kHz](https://huggingface.co/datasets/litagin/Galgame_Speech_ASR_16kHz) (dataset card)
9. [efwkjn/whisper-ja-anime-v0.3](https://huggingface.co/efwkjn/whisper-ja-anime-v0.3) (card and `BENCH.md`)
10. [efwkjn/whisper-ja-1.5B](https://huggingface.co/efwkjn/whisper-ja-1.5B) (card and `BENCH.md`)
11. [reazon-research/reazonspeech-nemo-v2](https://huggingface.co/reazon-research/reazonspeech-nemo-v2) (card)
12. [reazon-research/reazonspeech-k2-v2](https://huggingface.co/reazon-research/reazonspeech-k2-v2) (card)
13. [nvidia/parakeet-tdt_ctc-0.6b-ja](https://huggingface.co/nvidia/parakeet-tdt_ctc-0.6b-ja) (card)
14. [nvidia/parakeet-tdt-0.6b-v3](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3) (card; European languages, no Japanese)
15. [FunAudioLLM/SenseVoiceSmall](https://huggingface.co/FunAudioLLM/SenseVoiceSmall) (card) and [FunASR MODEL_LICENSE](https://raw.githubusercontent.com/modelscope/FunASR/main/MODEL_LICENSE)
16. [Qwen3-ASR Technical Report, arXiv 2601.21337](https://arxiv.org/html/2601.21337) and [Qwen/Qwen3-ASR-1.7B](https://huggingface.co/Qwen/Qwen3-ASR-1.7B) (card, licence and dates)
17. [FunAudioLLM/Fun-ASR-Nano-2512-hf](https://huggingface.co/FunAudioLLM/Fun-ASR-Nano-2512-hf) and [Fun-ASR-MLT-Nano-2512](https://huggingface.co/FunAudioLLM/Fun-ASR-MLT-Nano-2512) (cards)
18. [mistralai/Voxtral-Mini-4B-Realtime-2602](https://huggingface.co/mistralai/Voxtral-Mini-4B-Realtime-2602) (card)
19. [ibm-granite/granite-speech-5.0-2b](https://huggingface.co/ibm-granite/granite-speech-5.0-2b) (card)
20. [microsoft/VibeVoice-ASR](https://huggingface.co/microsoft/VibeVoice-ASR) (card)
21. [hf-audio/omniasr-llm-300m-v2](https://huggingface.co/hf-audio/omniasr-llm-300m-v2) (card)
22. [TransWithAI/cohere-transcribe-ja-v0.1-GGUF](https://huggingface.co/TransWithAI/cohere-transcribe-ja-v0.1-GGUF) (card); [CohereLabs/cohere-transcribe-03-2026](https://huggingface.co/CohereLabs/cohere-transcribe-03-2026) answered HTTP 401
23. [Robust Speech Recognition via Large-Scale Weak Supervision, arXiv 2212.04356](https://arxiv.org/pdf/2212.04356) (PDF text: long-form strategy, appendix)
24. [WhisperX, arXiv 2303.00747](https://arxiv.org/abs/2303.00747); [m-bain/whisperX](https://github.com/m-bain/whisperX) (`whisperx/alignment.py`, GitHub API for licence and release)
25. [jianfch/stable-ts](https://github.com/jianfch/stable-ts) (README, GitHub API: MIT, archived)
26. `pyproject.toml` of this repository (`silero-vad==6.3`)
27. [snakers4/silero-vad releases v6.0, v6.2, v6.3](https://github.com/snakers4/silero-vad/releases) (GitHub API) and [README](https://github.com/snakers4/silero-vad)
28. [Silero VAD quality metrics wiki](https://github.com/snakers4/silero-vad/wiki/Quality-Metrics)
29. [snakers4/silero-vad README](https://raw.githubusercontent.com/snakers4/silero-vad/master/README.md)
30. [TEN-framework/ten-vad](https://github.com/TEN-framework/ten-vad) (README and `LICENSE`)
31. [FireRedTeam/FireRedVAD](https://huggingface.co/FireRedTeam/FireRedVAD) (card) and [FireRedASR2S, arXiv 2603.10420](https://arxiv.org/abs/2603.10420)
32. [pyannote/segmentation-3.0](https://huggingface.co/pyannote/segmentation-3.0) and [pyannote/speaker-diarization-community-1](https://huggingface.co/pyannote/speaker-diarization-community-1) (public pages, gated models); [Powerset multi-class cross entropy loss, arXiv 2310.13025](https://arxiv.org/abs/2310.13025)
33. [funasr/fsmn-vad](https://huggingface.co/funasr/fsmn-vad) (card)
34. [Window Size Matters: Benchmarking Voice Activity Detectors in Noise, arXiv 2610.14607](https://arxiv.org/abs/2610.14607) (abstract only)
35. [Investigation of Whisper ASR Hallucinations Induced by Non-Speech Audio, arXiv 2501.11378](https://arxiv.org/abs/2501.11378)
36. [Calm-Whisper, arXiv 2505.12969](https://arxiv.org/abs/2505.12969) (abstract and [HTML text](https://arxiv.org/html/2505.12969) for the Silero v5 figure)
37. [Whisper-AT, arXiv 2307.03183](https://arxiv.org/abs/2307.03183)
38. (a) [How Bad Are Artifacts?, arXiv 2201.06685](https://arxiv.org/abs/2201.06685); (b) [Rethinking Processing Distortions, arXiv 2404.14860](https://arxiv.org/abs/2404.14860); (c) [When Audio Separation Hurts Zero-Shot ASR, arXiv 2603.04710](https://arxiv.org/abs/2603.04710)
39. [BERSting at the Screams, arXiv 2505.00059](https://arxiv.org/abs/2505.00059)
40. [NonVerbalSpeech-38K, arXiv 2508.05385](https://arxiv.org/abs/2508.05385); [NonverbalTTS, arXiv 2507.13155](https://arxiv.org/abs/2507.13155); [MNV-17, arXiv 2509.18196](https://arxiv.org/abs/2509.18196)

Search summaries, vendor pages not opened (host denied): S1 [elevenlabs.io/speech-to-text/japanese](https://elevenlabs.io/speech-to-text/japanese) and [Scribe v3](https://elevenlabs.io/ja/blog/scribe-v3); S2 [Deepgram Nova-3](https://deepgram.com/learn/introducing-nova-3-speech-to-text-api); S3 [Chirp 3 blog](https://paulkuo-tw.pages.dev/en/articles/google-chirp3-japanese-stt-benchmark); S4 [Speechmatics Japanese](https://www.speechmatics.com/speech-to-text/japanese); S5 [Soniox against ElevenLabs](https://soniox.com/compare-stt/soniox-vs-elevenlabs/japanese). Each was returned by a web search on 2026-12-07.
