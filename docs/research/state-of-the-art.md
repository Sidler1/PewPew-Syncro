# State of the art: Japanese ASR, VAD, voice separation and translation

A survey of newer Japanese speech recognition (a), voice activity detection (VAD, b), voice separation (c) and context-aware translation with local models (d) against what PewPew Syncro does today. Research only: no code, bench, GPU or founder run was part of it, and nothing here changes a default. State as of 2026-12-07; every source was accessed that day (see [Sources](#sources)). A number is marked by who produced it: **author** (the model's own card or repository), **vendor**, **independent** or **search summary** (see [Not reachable](#not-reachable-and-not-checked)). No number was re-measured here, and none is comparable with the project's own CER or chrF (machine-made references, [metrics](../benchmarks/metrics.md)). Licences of code and weights are listed separately where they differ.

## What PewPew Syncro does today

| Stage | Today | Where |
| --- | --- | --- |
| Audio | ffmpeg, 16 kHz mono; the audio track of the source language | [usage.md](../usage.md#audio-track) |
| VAD | Silero VAD `silero-vad==6.3` [26] (released 2026-11-23): threshold 0.5, pad 30 ms, minimum speech 250 ms; spans at most 1 s apart are merged into windows of at most 30 s | [usage.md](../usage.md#voice-activity-detection), [vad-sweep.md](../benchmarks/vad-sweep.md) |
| ASR | Whisper through `transformers`, greedy (1 beam): `best` is `openai/whisper-large-v3` (batch 4), `fast` is `openai/whisper-large-v3-turbo` (batch 8). Guards: no conditioning on previous text, compression ratio 1.35, log-prob -1.0, no-speech 0.6, temperature fallback. Optional `ctranslate2` backend (not on ROCm) | [usage.md](../usage.md#presets) |
| Timestamps | Whisper segment timestamps on VAD windows, snapped back to the speech spans. Word timestamps exist but are off by default | [usage.md](../usage.md#word-timestamps) |
| Clean-up | Hallucination filter (repeats, outro phrases); a text-only rule marks shouts and laughs as vocalizations, which are neither translated nor subtitled | [usage.md](../usage.md#hallucination-filter), [vocalizations](../usage.md#vocalizations) |
| Voice separation | Opt-in `--separate-voice` (BandIt Plus). The stems do not feed ASR or VAD | [usage.md](../usage.md#voice-separation) |
| Translation | Ollama, `think` off, temperature 0, `num_ctx` 4096. `best` is `qwen3.5:9b`, `fast` is `translategemma:4b`. Batches of 15 numbered lines; no earlier lines as context by default (`--translation-context 0`); glossary and series register entries selected per batch within a 2048-character budget; retry in halves, then line by line | [usage.md](../usage.md#models), [glossary.md](../features/glossary.md#how-entries-reach-the-prompt) |

Measured baselines (RX 9070 unless a row says CPU; one run each, so read small differences with care):

| Item | Value | Source |
| --- | --- | --- |
| Episode of 1422.1 s | `best` 346.0 s total (ASR 286.8 s), `fast` 178.3 s (ASR 143.6 s); peak VRAM of the ASR 6.68 GiB (`best`), 3.78 GiB (`fast`); no Ollama offload | [presets.md](../benchmarks/presets.md#alpha-acceptance-run) |
| CER on the clips (machine references, observation clips left out) | `best` 0.345, `fast` 0.354 | [presets.md](../benchmarks/presets.md#baseline-stage-1) |
| Lost spoken lines in fight clips | 0.227 (5 of 22 annotated lines get no subtitle, both presets); the references are unchecked machine drafts | [presets.md](../benchmarks/presets.md#observation-clips), [known-limitations.md](../known-limitations.md) |
| VAD windows of the episode | 136 windows, 556.5 s (39 % of the audio) | [episode-asr-analysis.md](../benchmarks/episode-asr-analysis.md#vad-windows-of-the-episode) |
| VAD on the BandIt Plus voice stem | Net one speech line fewer lost over two clips (4 of 22 still without a span); worse on one clip, better on the other; level normalising did not change it | [vad-sweep.md](../benchmarks/vad-sweep.md#cpu-vad-on-the-separated-voice-stem) |
| Voice separation, cost | Whole episode (1422.14 s) in 394.62 s on the RX 9070, 0.97 GiB VRAM reserved; measured with the old whole-file script, history. Quality never rated: the listening rating is open | [voice-separation-trial.md](voice-separation-trial.md#whole-episode-run), [recommendation](voice-separation-trial.md#recommendation) |
| Translation, quality (CPU) | chrF `TOTAL` over 126 cues of four clips, no context, no glossary: `best` 55.90, `fast` 51.90 (56.82 and 51.65 with the earlier code). The reference `de.srt` is machine-made and no German speaker judged the output. No COMET-type score, no GPU run | [translation-models.md](../benchmarks/translation-models.md), [translation-context.md](../benchmarks/translation-context.md) |
| Translation, context (CPU) | 3 earlier lines: `best` 54.61 (with German) and 55.58 (Japanese only) against 55.90 without; one visible error ("Augenschmuck" for a blind person) with either | [translation-context.md](../benchmarks/translation-context.md#reading) |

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

## (c) Voice separation beyond BandIt Plus

What BandIt Plus costs and how it was run is in [voice-separation-trial.md](voice-separation-trial.md); its licence analysis ([Licences](voice-separation-trial.md#licences)) and the research table of [local-ai-stack.md](local-ai-stack.md#5-voice-separation-remove-speech-keep-music-and-effects) are not repeated. Two facts from them frame this section: the BandIt Plus weights are non-commercial (CC BY-NC 4.0, inherited from the authors' checkpoint), and nobody has rated its quality yet. A dB value below is only comparable inside one row's test set: the sources use SDR, SI-SDR and median SNR on four different test sets.

### Cinematic models (speech, music, effects)

| Model | What it is and the evidence | Code licence | Weights licence | Against today |
| --- | --- | --- | --- | --- |
| BandIt Plus (today) | Band-split network with a shared encoder and three decoders; author: DnR test SDR 11.50 (speech 15.64, music 9.18, effects 9.69) [44][47]. Trained before DnR v3 existed (2024), so on DnR v2 or earlier, whose speech is read LibriSpeech audio ([trial](voice-separation-trial.md#licences)) [47] | MIT (MSST), Apache-2.0 (Bandit) | CC BY-NC 4.0, see the trial | Baseline |
| Bandit v2 checkpoints (trained on DnR v3) | Same architecture; DnR v3 has speech in 30+ languages, Japanese from the JVNV emotional-speech corpus and the PJS corpus [48]. Zenodo record with seven checkpoints of 447 MB: `multi`, `eng`, `deu`, `fra`, `spa`, `cmn`, `fao` [48]. Author, median SNR on the DnR v3 Japanese test set (not SDR): `multi` dialogue 14.9, music 10.2, effects 9.5 dB; the `eng` checkpoint 9.0, 10.0, 5.5; `deu` 8.9, 10.1, 5.9 [48]. The paper says DnR v2 models struggle with non-English dialogue, confusing unseen phonemes and linguistic tones with music or effects [48] | Apache-2.0 [48] | **CC BY-SA 4.0** (Zenodo record); the DnR v3 dataset is CC BY-SA 4.0 and built only from sources that allow commercial use [48] | The only candidate with a permissive weights licence, Japanese speech in training and a Japanese test figure. Not run. Whether MSST's `bandit` loader reads these files was not checked. Whether CC BY-SA 4.0 weights may be used with GPL-3.0 code was not checked (host denied, see [Not reachable](#not-reachable-and-not-checked)); the app would download them, as it does today |
| DnR-nonverbal | A dataset, not a model (LY Corporation, 2025). Author: models trained on reading-style DnR put laughter and screams into the effects stem; adding such sounds to the speech stem raised the speech and effects SDR on its own test set and won an A/B test on 20 six-second movie clips with 13 raters; a side effect is that animal voices are taken for screams [49] | not applicable | Dataset CC-BY-4.0, 22.7 GB; **no weights found** [49] | Names the failure shouted lines would meet in BandIt Plus. Nothing to download but data |
| TIGER-DnR, DBS-TIGER-DnR | 1.0 M parameters (DBS-TIGER); author, on the DnR v2 test set (973 tracks, SI-SDR): speech 15.90, music 7.78, effects 6.70, average 10.13 [52]. The TIGER-DnR card shows its results only as an image [51] | Apache-2.0 [51][52] | Apache-2.0 per the model cards [51][52] | Tiny and permissive, but trained on DnR v2, the data the DnR v3 paper blames for non-English errors [48]. SI-SDR is not the SDR of 15.64 above |
| SAM Audio (Meta, 2025-12) | Text, visual and time-span prompted separation with a flow-matching diffusion transformer; small, base and large checkpoints of 5.1, 7.7 and 14.9 GB, plus `-tv` variants [53]. The paper claims state of the art over a wide set of benchmarks; no comparison with DnR models and no Japanese result turned up in its text [53]. Long audio goes through multi-diffusion; its speed was not read | SAM License | SAM License (custom, gated by manual approval on Hugging Face): a non-exclusive, non-transferable, royalty-free limited licence with a trade-controls clause [53] | Heavy for an 8 GiB budget (large) and a different kind of tool: it needs a prompt per sound. No evidence for dialogue in anime |

### Music-trained models (vocals against the rest)

These split vocals from the rest. Speech lands in the vocals stem together with singing, and no source measured music or effects leaking into the vocals on non-music content ([local-ai-stack.md](local-ai-stack.md#5-voice-separation-remove-speech-keep-music-and-effects)). The MSST list of pretrained models has exactly one speech, music and effects model, BandIt Plus [44]; every other entry is music-trained. In the cinematic track of the Sound Demixing Challenge 2023, one team built its dialogue extractor from two Ultimate Vocal Remover MDX models and a fine-tuned HT Demucs [50], so such models are usable for dialogue, but that team's data and score were not read.

| Model | Evidence (author unless said) | Code licence | Weights licence | Against today |
| --- | --- | --- | --- | --- |
| BS-RoFormer, Mel-Band RoFormer | BS-RoFormer: 9.80 dB average SDR on MUSDB18-HQ for a small version without extra data; first place in the music track of SDX23 [42]. Mel-Band is reported better on vocals, drums and other [41]. MSST's own list, vocals SDR on its Multisong set: BS-RoFormer (viperx) 10.87, Mel-Band (viperx) 9.67, Mel-Band (Kimberley Jensen) 10.98 [44] | MIT (`lucidrains/BS-RoFormer`, MSST) [42][44] | Per file: Kimberley Jensen's Mel-Band card MIT; a dereverb Mel-Band GPL-3.0; an aspiration Mel-Band CC-BY-NC-SA 4.0; the viperx weights state none in the sources read [45] | Best music vocals numbers, no dialogue evidence. Pure PyTorch, so the same ROCm wheel as BandIt Plus in principle; not run |
| SCNet | 9.0 dB SDR on MUSDB18-HQ without extra data, CPU time 48 % of HT Demucs [43]. MSST list, MUSDB test average: Large 9.32, XL IHF 10.08 [44] | MIT [43] | The authors link a Google Drive file and state no licence; MSST weights: none stated [43][44] | Cheaper than HT Demucs; same music-only data |
| MDX23C | MSST list, vocals SDR 10.17 on Multisong [44]; code from the SDX23 submission of kuielab | MIT (MSST, `kuielab/sdx23`) [44] | None stated in the list [44] | Older, below the Roformers on vocals |
| `htdemucs_ft` | 9.00 dB SDR on MUSDB HQ; a fine-tuned `htdemucs` whose separation "will take 4 times more time"; at least 3 GB GPU memory, about 7 GB with defaults; hybrid transformer segments at most 7.8 s [46]. Fallback named in the trial | MIT; repository archived and unmaintained (author fork `adefossez/demucs`) [46] | The README names a licence for the repository only; training data not checked (see the trial) | Fits the budget; music-trained, four stems, no dialogue evidence |
| SubRoformer (2026-11) | 10.63 dB average SDR on MUSDB18-HQ without extra data, 11.59 with 500 extra songs [54]. Listed in MSST [44] | not read | No licence tag on the model card [54] | Music research, newest; nothing for dialogue |

### Commercial and cloud services

The vendor sites could not be opened; what follows is what web search returned, and every line is a vendor claim. None gives a Japanese or anime figure or the terms for using the output.

| Service | What the search summaries say | Note |
| --- | --- | --- |
| AudioShake | Separates dialogue, music and effects from one mixed track for production studios and dubbing services; enterprise access, no public terms [S6]. Its team is listed second on leaderboard B (any training data) of the SDX23 cinematic track, mean SDR 8.077 against 8.181 for the first [50] | Closest commercial match; the challenge entry is the only independent figure |
| ElevenLabs Voice Isolator | Marketed for dialogue extraction from film and TV; files up to 500 MB or one hour [S7] | Cloud |
| LALAL.AI | API and a sales path for video production teams [S8] | Cloud |
| Audionamix | Enterprise licensing of its separation algorithms [S9] | Cloud |

The SDX23 report is the best evidence about film audio: the best system trained on DnR only gained 1.8 dB mean SDR over the cocktail-fork baseline, the best system with any training data 5.7 dB, and the largest gaps between the two came in animation and action movies [50]. That is the genre of this project's clips, so DnR-trained models should be expected to be at their weakest there.

### Reading for PewPew Syncro

- **The licence is the sharpest gap, and the DnR family has the two permissive options:** Bandit v2 (CC BY-SA 4.0 weights) and the TIGER family (Apache-2.0; DnR v2 training per the DBS-TIGER card). `htdemucs_ft` is MIT but music-trained and unmaintained. The music models mix licences file by file.
- **Language is the second gap.** DnR v2-style training is named by its own successor paper as the weak point for non-English speech; Bandit v2 `multi` is the only candidate with a Japanese result, 14.9 against 9.0 dB for the English checkpoint (author, median SNR, not comparable with BandIt Plus's SDR).
- **Acted voice is the third.** Models trained on read speech move screams and laughs into the effects stem [49]. For this project that would leave the actors' shouts in the background track, and it could be one reason for the mixed [VAD result on the voice stem](../benchmarks/vad-sweep.md#cpu-vad-on-the-separated-voice-stem). That is a hypothesis; nobody listened to the stems.
- **Nothing was measured on anime by anyone.** All figures above are on music, read speech or live-action film; the choice stays a listening test, as in the trial.
- **A measurement to prepare, not run here:** Bandit v2 `multi` next to BandIt Plus on the two fight clips with `pewpew-syncro-bench --separation` (its three metrics and listening excerpts). Two things have to be settled first: that the worker or the Bandit v2 code can load the checkpoint, and what CC BY-SA 4.0 means for the app's licence page. By the project's rules it belongs in the one collected founder script.
- **Not worth testing now:** Roformer, SCNet and MDX23C (music-trained, mixed weights licences), SAM Audio (heavy, gated, custom licence), and the commercial services (cloud, not local).

## (d) Context-aware translation with local LLMs

The question: Japanese subtitle lines into German cues with a local model, within the 8 GiB of the [bench limit](../benchmarks/bench.md#peak-vram-and-the-limit) (the 12B-class models are for 16 GB cards), and whether more context, a glossary and character register help. Today's setup and its two measurements are in the table at the top; the earlier model comparison is [translation-models.md](../benchmarks/translation-models.md) and the prompt design is in [local-ai-stack.md](local-ai-stack.md#prompting-and-chunking-for-subtitles).

### Models of 8 to 14 B

| Model (Ollama tag unless noted) | Size and window | Evidence for Japanese to German | Licence | Against today |
| --- | --- | --- | --- | --- |
| `qwen3.5:9b` (today, `best`) | 6.6 GB listed, 5.76 GiB loaded (measured); 262,144 tokens native; 201 languages [55][56] | Card: WMT24++ averaged over 55 languages with XCOMET-XXL, English as source [56]. Own chrF: 55.90 | Apache-2.0 [56] | Baseline. Thinks by default; the app sends `think` off |
| `translategemma:4b` (today, `fast`), `12b` | 3.3 and 8.1 GB [55]; the card allows 2K input tokens ([local-ai-stack.md](local-ai-stack.md#2-translation-via-ollama-ja---de)) | Author, WMT24++ (English source): MetricX 3.60 and COMET-22 83.5 for 12B, 5.32 and 81.6 for 4B ([local-ai-stack.md](local-ai-stack.md#2-translation-via-ollama-ja---de)). Its WMT25 human evaluation has 10 pairs and **no Japanese to German**: English to German is on par with Gemma 3, Japanese to English is worse, from mistranslated named entities [57] | Gemma Terms of Use | 12B does not fit 8 GiB (measured) |
| `gemma4:12b` | 7.7 GB, 256K window, sliding window 1024; 35+ languages supported, 140+ in pre-training [55][56] | None found for Japanese to German | Apache-2.0 [56] | Newest general model that nearly fits: 7.7 GB leaves under 1 GiB for the cache in 8 GiB. Not measured; Ollama crash history on this GPU is in [local-ai-stack.md](local-ai-stack.md#2-translation-via-ollama-ja---de) |
| `qwen3:14b`, `ministral-3:14b` | 9.3 GB (40K) and 9.1 GB (256K; Japanese and German listed) [55] | None found | Apache-2.0 both [55] | Do not fit 8 GiB; `qwen3:8b` scored lowest of the four models measured |
| Hy-MT3-7B, Hy-MT2-7B (Tencent, 2026-11 and 2026-05; Hugging Face) | Translation models for 102 languages (Hy-MT3) and 33 or 38 (Hy-MT2; its card and the Hy-MT3 card differ), Japanese and German among them; about 7.5 B parameters; GGUF Q4_K_M 5.15 GB (Hy-MT3) and 4.62 GB (Hy-MT2); maximum context 8192 [58]. Cards document prompt templates for terminology ("Reference the following translations: a translates to b"), for style and, in the earlier cards, for context ("do not translate the above") [58] | Vendor charts, scored by the vendor's own judge (TransRubric) over sets that include Mandarin and minority languages; no readable Japanese to German figure [58] | Apache-2.0 (card metadata) [58] | The only family with documented glossary, context and style prompts. Not in the Ollama library; whether Ollama runs the GGUF was not checked; `hf.co` pulls are denied in the sandbox |
| HY-MT1.5-7B, Hunyuan-MT-7B (Tencent, 2025) | Earlier releases of the same family [58] | Vendor claim: first in 30 of 31 WMT25 pairs (Hunyuan-MT report, abstract as returned by search) [58] | Tencent licence that **"does not apply in the European Union, United Kingdom and South Korea"** [58] | Cannot be used for a German-language app |
| Tower+ 9B (Unbabel, 2025-06) | 22 languages including Japanese and German; 8192 tokens [59] | None found for this pair | CC-BY-NC-SA 4.0 in the metadata, CC-BY-NC-4.0 in the card text; non-commercial, like the BandIt Plus weights [59] | Licence rules it out as a default |
| GemmaX2-28-9B, Seed-X-7B | 28 languages each, Japanese listed; Gemma 2 base and OpenMDW licence respectively [59] | None found | Gemma licence; OpenMDW (text not read) | Older and no better evidence |

Not in the class (do not fit 8 GiB): `translategemma:27b` 17 GB, `qwen3.5:27b` 17 GB, `gemma4:26b` 16 GB [55]. EuroLLM-9B-Instruct has a gated card that was not read.

**No source compares these models for Japanese to German.** WMT24++ and TranslateGemma's tables have English as the source. The WMT25 task page reached through search lists Japanese to Chinese, not to German [S10]; [local-ai-stack.md](local-ai-stack.md#2-translation-via-ollama-ja---de) says the opposite and neither could be checked (host denied). The model choice therefore rests on the project's own chrF.

### Scene and episode context

- **The window is not the limit.** The listed windows (256K) are far above what 15 to 30 cues need; the 8K models still fit a batch with its glossary. The limit is behaviour: translation quality falls with input length and later sentences are worse than early ones [60]; in a book-length test of seven open models from 8 to 72 B (among them Qwen2.5-14B, Llama-3.1-8B, Aya-Expanse-8B and EuroLLM-9B) most degraded sharply at segments of 4k or 8k tokens, with under- and over-translation, and EuroLLM summarised instead of translating at 4k [60]. These are books, not subtitles.
- **Whether earlier lines help is disputed.** A Sony paper (EMNLP 2025 Findings, search summary) reports gains in metrics and in formality, pronoun and cohesion when prior source lines, the model's own output or references are given, on English to Japanese, French and German with TED talks and OpenSubtitles [S11]. A 2026 study on post-editing found that the proprietary LLMs it tested largely fail to use document context [60]. The project's own result is a null: 3 earlier lines did not raise chrF in either mode ([translation-context.md](../benchmarks/translation-context.md)). That result is not in conflict with the Sony paper: chrF against a machine reference cannot see a pronoun or a register, the source language differs, and three Japanese lines do not say who is speaking.
- **Memory instead of raw lines.** DelTA keeps proper-noun records, a bilingual summary and long- and short-term memory, and translates sentence by sentence; author figures: consistency up to 4.58 points and COMET up to 3.16 points better on two document datasets, not subtitles [61]. The series library covers the first part (confirmed names and terms, [glossary.md](../features/glossary.md#series)); a running summary or scene note is what it lacks.
- **Earlier episodes.** A WAT 2026 paper on Japanese to Chinese anime (search summary) retrieves from earlier episodes of the same series, and reports up to 3.80 chrF above a fine-tuned baseline [S12]. The app has no memory of translated lines of earlier episodes.

### Glossary and character register

- **Terms.** The Hy-MT templates [58] and Hermes [62] work as the app does: a list of fixed term translations in the prompt. Hermes finds the terms with a fine-tuned Qwen2.5-14B before translating [62]; the app's `suggest` step is the afterwards version, for the next episode.
- **Register.** CoCoA-MT is a contrastive dataset for formality (German du or Sie, Japanese keigo) from English, six target languages [67]; an English to Japanese study found prompting a workable way to control formality [S13]; the Sony paper measures keigo and the German T-V choice [S11]. All are English source. Japanese carries the register in the speech level and the pronouns of the source line, but which German form fits depends on the pair of speakers, which the line does not show. The series register can hold a note per character; **speaker per line is missing** ("Speakers and voices are not part of the series library yet", [glossary.md](../features/glossary.md#series)), and diarization is surveyed in [speaker-diarization.md](speaker-diarization.md).
- **Speakers as structure.** Hermes uses speaker turns to group lines for its terminology step, adds a speaker diarization module, and scores pronoun and terminology accuracy with an LLM judge; its pairs are English to German and French, English and Korean to Chinese, Chinese to English and Thai, with no Japanese source [62].

### Subtitle-specific approaches

| Source | What it does | Use here |
| --- | --- | --- |
| SubER (AppTek, 2022) | One edit-distance metric over text, line breaks and timing; strong correlation with post-editing effort [64]. Package `subtitle-edit-rate`, Apache-2.0, also gives chrF, BLEU and TER on SRT files [64] | Fits the SRT output; needs a reference |
| Context-aware subtitles on CPU (2026) | English to Traditional Chinese with 0.6 B and 1.7 B models; because subtitle references are unreliable it judges by pairwise LLM comparison against a fixed baseline; prefilling the known prompt part while waiting for the next line cut mean latency by 31 % [63] | Same reference problem as `de.srt`; different language and size |
| WMT26 Video Subtitle Translation | Chinese into English, Thai, Indonesian, Malay and Traditional Chinese; constrained track; 2,198 team-language-video units scored by repeated LLM assessment, then human checking [S14] | No Japanese pair; shows the field moving to LLM judging |
| Movie metadata in prompts (ACL SRW 2025), reference-guided augmentation for film subtitles (Findings of ACL 2026) | English to Spanish, and four movies and four pairs [S15] | Not Japanese; not read beyond the summaries |

### Quality metrics against chrF

| Metric | What it needs | Licence | Cost and limits | Against today |
| --- | --- | --- | --- | --- |
| chrF (today) | A reference | n/a | Cheap; measures closeness to one reference | The reference is a machine translation, so a model that translates like it is favoured ([bench.md](../benchmarks/bench.md#reading-the-numbers)) |
| COMET-22 (`Unbabel/wmt22-comet-da`) | Source, hypothesis, reference | Apache-2.0 (card and repository) [65] | 2.32 GB checkpoint; at most 512 tokens per input [60][65] | What TranslateGemma and others report; tolerant to paraphrase, but still scored against the machine reference |
| xCOMET-XL, CometKiwi (`wmt22-cometkiwi-da`) | Error spans; the Kiwi model needs no reference | CC-BY-NC-SA 4.0 (gated) [65] | 2.26 GB (Kiwi) | Non-commercial: fine for a developer's bench, not for shipping |
| MetricX-24 hybrid | Reference-based and reference-free in one model; mT5; scores 0 to 25, lower is better | Apache-2.0 [65] | Checkpoint files of 4.9 GB (Large) and 15 GB (XL); 1,536 tokens combined [60][65] | The permissive reference-free option. Not validated on subtitle speech or Japanese to German |
| SubER | SRT reference | Apache-2.0 [64] | Cheap | Adds line breaks and timing, which chrF ignores |
| LLM judge, MQM style | Source and output, or a pair | n/a | Costs a model run; Hermes, JP-TL-Bench (Japanese and English, pairwise against an anchor set with Bradley-Terry) and WMT26 use it [62][66][S14] | Closest to what a reader wants; the judge's own quality for German is the open question |
| A German speaker | The 126 cues | n/a | Hours | The only check of the claim "the German is good" that every row above shares |

Sentence-level metrics score each cue alone, so they cannot see what context was meant to fix. Document-level scores exist (Vernikos et al. extend COMET with prior sentences; SEGALE aligns long outputs, [60]) but none was tested on subtitles.

### Reading for PewPew Syncro

- **`qwen3.5:9b` stays on the evidence found.** Every published figure is English source, vendor-judged or Chinese-centred; none is Japanese to German at 8 to 14 B. The project's chrF is the only comparison for this pair.
- **Candidates for a later measurement, not run here:** `gemma4:12b` (Apache-2.0, nearly fits 8 GiB) and Hy-MT3-7B (Apache-2.0, 5.15 GB, translation-trained, documented glossary and context prompts; first check that Ollama can load it and that 8192 tokens suffice). Excluded by licence: Hunyuan-MT-7B and HY-MT1.5-7B (not valid in the EU) and Tower+ (non-commercial).
- **Context stays off.** The next thing to try is not more lines but who speaks and to whom (a speaker per line and the register note) and a scene summary; each needs a check of pronoun and register, which chrF cannot give.
- **Metrics:** add MetricX-24 hybrid in its reference-free mode (Apache-2.0) and COMET-22 beside chrF, and have a German speaker read the 126 cues once. This changes what a run can show, not which model wins. By the project's rules a run belongs in the one collected founder script; this page asks for none.

## Not reachable and not checked

Hosts tested from the sandbox on 2026-12-07. Reachable: `huggingface.co`, `arxiv.org`, `github.com`, `api.github.com`, `raw.githubusercontent.com`, `pypi.org`, `zenodo.org`, `ollama.com`. Denied: `creativecommons.org`, `www.gnu.org`, `www.audioshake.ai`, `audioshake.ai`, `www.lalal.ai`, `moises.ai`, `www.izotope.com`, `mvsep.com`, `blog.google`, `ai.meta.com`, `www.statmt.org`, `machinetranslate.org`, `elevenlabs.io`, `deepgram.com`, `docs.deepgram.com`, `assemblyai.com`, `www.speechmatics.com`, `docs.speechmatics.com`, `soniox.com`, `cloud.google.com`, `aws.amazon.com`, `learn.microsoft.com`, `platform.openai.com`, `openai.com`, `ai.google.dev`, `paulkuo-tw.pages.dev`, `reazonspeech.github.io`, `research.reazon.jp`, `www.modelscope.cn`, `modelscope.cn`, `pyannote.ai`, `pytorch.org`, `docs.pytorch.org`, `techcrunch.com`, `www.alibabacloud.com`, `docs.vllm.ai`, `export.arxiv.org`, `openreview.net`, `aclanthology.org`, `www.isca-archive.org`, `ieeexplore.ieee.org`, `www.semanticscholar.org`, `api.semanticscholar.org`, `developer.nvidia.com`.

- **Needed for (c) and (d), and not reachable:** `creativecommons.org` and `www.gnu.org` (so whether CC BY-SA 4.0 weights can be combined with GPL-3.0 code was not checked against the one-way compatibility statements); the vendor sites of AudioShake, LALAL.AI, ElevenLabs, Moises, iZotope and MVSep; `aclanthology.org` and `www.statmt.org` (the Sony paper, the WAT 2026 and ACL papers, the WMT25 and WMT26 task pages and findings were only seen as search summaries, [S10] to [S15]). No conclusion rests on a claim that only one of those summaries makes: where one does, the text says "search summary".
- **Not read, (c) and (d):** the SAM Audio README's rating table and the paper beyond its text search; the MSST benchmarks paper (TISMIR 2026); the licence texts of the Seed-X (OpenMDW) and Gemma 2 based models and the gated EuroLLM card; the numbers of Hy-MT2 and Hy-MT3, which are images on the cards; the TIGER-DnR results image; the full text of the Bandit v2 repository's instructions (whether MSST loads the checkpoints); which DnR version BandIt Plus was trained on.
- **Not found, (c) and (d):** any separation test on anime or on Japanese film audio; weights trained on DnR-nonverbal; a Japanese to German comparison of any 8 to 14 B model; a Japanese source subtitle study with German as target; a COMET-type score validated on subtitle speech.
- **Commercial services:** the vendor pages of the table above were not opened. The figures marked [S1] to [S5] are the search tool's summaries of those pages, and may be wrong or out of date; no vendor result can be checked from here. No conclusion above depends on them.
- **Not read:** the card of `CohereLabs/cohere-transcribe-03-2026` and the model cards of pyannote (gated; the public page of `segmentation-3.0` and `community-1` was read); the full text of the Qwen3-ASR Japanese results beyond the tables quoted; the PDFs of the VAD preprint beyond its abstract; the SenseVoice, Fun-ASR, Granite, VibeVoice and Omnilingual evaluations for Japanese.
- **Not found:** an independent comparison of Japanese ASR models on TV anime with music and effects; a VAD test on Japanese anime or on shouts; an independent test of the `efwkjn` models or of FireRedVAD.
- **Torchaudio and MMS forced alignment, the Montreal Forced Aligner and the NeMo aligner** were not checked; their documentation hosts are among the denied ones or were not searched.

## Sources

All accessed 2026-12-07. Hugging Face cards were read through `huggingface.co/<id>/raw/main/README.md` and the model API; GitHub through `api.github.com` and `raw.githubusercontent.com`; arXiv through `arxiv.org/abs`, `arxiv.org/html` and `arxiv.org/pdf`; Zenodo through its record API; Ollama through `ollama.com/library/<name>`.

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
41. [Mel-Band RoFormer, arXiv 2310.01809](https://arxiv.org/abs/2310.01809)
42. [BS-RoFormer, arXiv 2309.02612](https://arxiv.org/abs/2309.02612); [lucidrains/BS-RoFormer](https://github.com/lucidrains/BS-RoFormer) (GitHub API: MIT)
43. [SCNet, arXiv 2401.13276](https://arxiv.org/abs/2401.13276); [starrytong/SCNet](https://github.com/starrytong/SCNet) (README, GitHub API: MIT)
44. [Music-Source-Separation-Training](https://github.com/ZFTurbo/Music-Source-Separation-Training): [README](https://github.com/ZFTurbo/Music-Source-Separation-Training/blob/main/README.md), [pretrained_models.md](https://github.com/ZFTurbo/Music-Source-Separation-Training/blob/main/docs/pretrained_models.md) (GitHub API: MIT); [kuielab/sdx23](https://github.com/kuielab/sdx23) (MIT)
45. Weights cards: [KimberleyJSN/melbandroformer](https://huggingface.co/KimberleyJSN/melbandroformer) (MIT), [anvuew/dereverb_mel_band_roformer](https://huggingface.co/anvuew/dereverb_mel_band_roformer) (GPL-3.0), [Sucial/Aspiration_Mel_Band_Roformer](https://huggingface.co/Sucial/Aspiration_Mel_Band_Roformer) (CC-BY-NC-SA 4.0)
46. [facebookresearch/demucs](https://github.com/facebookresearch/demucs) (README read again for `htdemucs_ft`, memory and maintenance; GitHub API: MIT, archived)
47. [A Generalized Bandsplit Neural Network for Cinematic Audio Source Separation, arXiv 2309.02539](https://arxiv.org/abs/2309.02539); [kwatcharasupat/bandit](https://github.com/kwatcharasupat/bandit) (Apache-2.0)
48. [Remastering Divide and Remaster, arXiv 2407.07275](https://arxiv.org/abs/2407.07275) (v2 HTML, Table IV and the data sections); [divide-and-remaster-v3](https://github.com/kwatcharasupat/divide-and-remaster-v3) (README); [bandit-v2](https://github.com/kwatcharasupat/bandit-v2) (Apache-2.0, README); [Zenodo record 12701995](https://zenodo.org/records/12701995) (record API: CC-BY-SA-4.0, seven checkpoints)
49. [DnR-nonverbal, arXiv 2506.02499](https://arxiv.org/abs/2506.02499) (HTML); [Zenodo record 15470640](https://zenodo.org/records/15470640) (record API: CC-BY-4.0, 22.7 GB)
50. [The Sound Demixing Challenge 2023, Cinematic Demixing Track, arXiv 2308.06981](https://arxiv.org/abs/2308.06981) (PDF text: leaderboards, team reports)
51. [TIGER, arXiv 2410.01469](https://arxiv.org/abs/2410.01469); [JusperLee/TIGER-DnR](https://huggingface.co/JusperLee/TIGER-DnR) (card, Apache-2.0); [JusperLee/TIGER](https://github.com/JusperLee/TIGER) (Apache-2.0)
52. [Dynamic Band Splitting, arXiv 2610.14993](https://arxiv.org/abs/2610.14993); [JusperLee/DBS-TIGER-DnR](https://huggingface.co/JusperLee/DBS-TIGER-DnR) (card, Apache-2.0); [JusperLee/Dynamic-Band-Splitting](https://github.com/JusperLee/Dynamic-Band-Splitting) (Apache-2.0)
53. [SAM Audio, arXiv 2512.18099](https://arxiv.org/abs/2512.18099) (HTML text search); [facebookresearch/sam-audio](https://github.com/facebookresearch/sam-audio) (README, `LICENSE`); [facebook/sam-audio-base](https://huggingface.co/facebook/sam-audio-base) and the small and large repositories (model API: gated manually, licence "other", file sizes)
54. [SubRoformer, arXiv 2611.08130](https://arxiv.org/abs/2611.08130); [archimickey/SubRoformer](https://huggingface.co/archimickey/SubRoformer) (model API)
55. Ollama library pages [qwen3.5](https://ollama.com/library/qwen3.5), [gemma4](https://ollama.com/library/gemma4), [translategemma](https://ollama.com/library/translategemma), [qwen3](https://ollama.com/library/qwen3), [ministral-3](https://ollama.com/library/ministral-3) (sizes, windows, licence line)
56. [Qwen/Qwen3.5-9B](https://huggingface.co/Qwen/Qwen3.5-9B) and [google/gemma-4-12b-it](https://huggingface.co/google/gemma-4-12b-it) (cards)
57. [TranslateGemma Technical Report, arXiv 2601.09012](https://arxiv.org/abs/2601.09012) (PDF text: Tables 1 and 3, the human-evaluation pairs)
58. [tencent/Hy-MT3-7B](https://huggingface.co/tencent/Hy-MT3-7B), [Hy-MT3-7B-GGUF](https://huggingface.co/tencent/Hy-MT3-7B-GGUF), [Hy-MT2-7B](https://huggingface.co/tencent/Hy-MT2-7B), [Hy-MT2-7B-GGUF](https://huggingface.co/tencent/Hy-MT2-7B-GGUF), [HY-MT1.5-7B](https://huggingface.co/tencent/HY-MT1.5-7B) and [Hunyuan-MT-7B](https://huggingface.co/tencent/Hunyuan-MT-7B) (cards, model API, `License.txt`); [HY-MT1.5 report, arXiv 2512.24092](https://arxiv.org/abs/2512.24092); [Hunyuan-MT report, arXiv 2509.05209](https://arxiv.org/abs/2509.05209) (abstract as returned by search)
59. [Unbabel/Tower-Plus-9B](https://huggingface.co/Unbabel/Tower-Plus-9B), [ModelSpace/GemmaX2-28-9B-v0.1](https://huggingface.co/ModelSpace/GemmaX2-28-9B-v0.1), [ByteDance-Seed/Seed-X-Instruct-7B](https://huggingface.co/ByteDance-Seed/Seed-X-Instruct-7B) (cards; Seed-X `LICENSE.openmdw` opened, not read in full)
60. [Investigating Length Issues in Document-level MT, arXiv 2412.17592](https://arxiv.org/abs/2412.17592); [SEGALE, Extending Automatic MT Evaluation to Book-Length Documents, arXiv 2509.17249](https://arxiv.org/abs/2509.17249) (HTML: context-length figure, metric input limits); [Do LLMs Truly Benefit from Longer Context in Automatic Post-Editing?, arXiv 2601.19410](https://arxiv.org/abs/2601.19410)
61. [DelTA, arXiv 2410.08143](https://arxiv.org/abs/2410.08143) (abstract)
62. [Hermes the Polyglot, arXiv 2602.00597](https://arxiv.org/abs/2602.00597) (HTML)
63. [Context-Aware Subtitle Translation on CPU, arXiv 2607.09957](https://arxiv.org/abs/2607.09957) (abstract)
64. [SubER, arXiv 2205.05805](https://arxiv.org/abs/2205.05805); [apptek/SubER](https://github.com/apptek/SubER) (GitHub API: Apache-2.0) and [subtitle-edit-rate on PyPI](https://pypi.org/project/subtitle-edit-rate/) (description)
65. [Unbabel/wmt22-comet-da](https://huggingface.co/Unbabel/wmt22-comet-da) (Apache-2.0), [Unbabel/XCOMET-XL](https://huggingface.co/Unbabel/XCOMET-XL) and [Unbabel/wmt22-cometkiwi-da](https://huggingface.co/Unbabel/wmt22-cometkiwi-da) (CC-BY-NC-SA 4.0, gated), [google/metricx-24-hybrid-large-v2p6](https://huggingface.co/google/metricx-24-hybrid-large-v2p6) and the XL model (Apache-2.0; model API for file sizes); [xCOMET, arXiv 2310.10482](https://arxiv.org/abs/2310.10482); [MetricX-24, arXiv 2410.03983](https://arxiv.org/abs/2410.03983); [Unbabel/COMET](https://github.com/Unbabel/COMET) (GitHub API: Apache-2.0)
66. [JP-TL-Bench, arXiv 2601.00223](https://arxiv.org/abs/2601.00223) (abstract)
67. [CoCoA-MT, arXiv 2205.04022](https://arxiv.org/abs/2205.04022) (abstract)

Search summaries, vendor pages not opened (host denied): S1 [elevenlabs.io/speech-to-text/japanese](https://elevenlabs.io/speech-to-text/japanese) and [Scribe v3](https://elevenlabs.io/ja/blog/scribe-v3); S2 [Deepgram Nova-3](https://deepgram.com/learn/introducing-nova-3-speech-to-text-api); S3 [Chirp 3 blog](https://paulkuo-tw.pages.dev/en/articles/google-chirp3-japanese-stt-benchmark); S4 [Speechmatics Japanese](https://www.speechmatics.com/speech-to-text/japanese); S5 [Soniox against ElevenLabs](https://soniox.com/compare-stt/soniox-vs-elevenlabs/japanese). Each was returned by a web search on 2026-12-07.

Further search summaries for (c) and (d), pages not opened (host denied or not fetched); each was returned by a web search on 2026-12-07 and is a claim of the page's author: S6 AudioShake, [dialogue, music and effects separation](https://audioshake.ai/post/audioshake-expands-into-dialogue-music-and-effects-separation-for-production-studios-and-dubbing-services); S7 ElevenLabs, [extracting dialogue from movies and TV](https://elevenlabs.io/blog/how-to-extract-dialogue-from-movies-and-tv); S8 [LALAL.AI for video production](https://www.lalal.ai/enterprise-solutions/video-production/); S9 [Audionamix enterprise licensing](https://www.mixonline.com/the-wire/audionamix-professional-services-rolls-out-custom-enterprise-licensing-solution); S10 [WMT25 general task, preliminary ranking, arXiv 2508.14909](https://arxiv.org/html/2508.14909v2) (search summary of the language-pair list); S11 [Exploring Context Strategies in LLMs for Discourse-Aware Machine Translation, Findings of EMNLP 2025](https://aclanthology.org/2025.findings-emnlp.1324); S12 [SerialDistill, WAT 2026](https://aclanthology.org/2026.wat-1.5.pdf); S13 [Towards Better Evaluation for Formality-Controlled English-Japanese MT, WMT 2023](https://aclanthology.org/2023.wmt-1.49); S14 [WMT26 Video Subtitle Translation](https://www2.statmt.org/wmt26/video-subtitle-translation.html) and its findings paper [2026.wmt-main.58](https://aclanthology.org/2026.wmt-main.58/); S15 [Translating Movie Subtitles by LLMs using Movie-meta Information, ACL SRW 2025](https://aclanthology.org/2025.acl-srw.22) and [Ito et al., Findings of ACL 2026](https://aclanthology.org/2026.findings-acl.2059/).
