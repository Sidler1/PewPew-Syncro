# Speaker diarization and voice embeddings for anime

State as of 2026-12-02. All sources were accessed on 2026-12-02 (see [Sources](#sources)).
Items marked **unverified** could not be confirmed from a primary source or were not run on the target hardware. Target: AMD RX 9070 (gfx1201, ROCm 7.x) and NVIDIA CUDA, under 8 GB VRAM, Python 3.12 and `uv`, as in [local-ai-stack.md](local-ai-stack.md); code is licensed GPL-3.0.

Two different jobs are covered:

- **Diarization:** who speaks when inside one clip, with anonymous labels (`speaker1`, `speaker2`).
- **Voice embeddings:** a vector per voice, so the same character can be recognised across scenes, episodes and a bank of reference samples.

## Summary

| Job | First choice | Fallback | Why |
| --- | --- | --- | --- |
| Diarization | **Nemotron-3-Diarization** (100M parameters, OpenMDW-1.1, not gated, runs in `transformers`) | **pyannote `community-1`** (CC-BY-4.0, VBx clustering, no speaker limit) | Lowest DER on the benchmarks its own card reports (self-published, not yet independently compared); installs with the existing `transformers`/`torch` pins. Limits: 8 speakers per window, no ROCm report, no anime data |
| CPU-only floor | **sherpa-onnx** 2.0.3 with pyannote-segmentation-3.0 and an ONNX embedder | - | One 4 MB PyPI wheel, models from GitHub releases, runs without any GPU stack |
| Voice embedding | **Anime ECAPA-TDNN `char`** (MIT card); store the model name with every print | sherpa-onnx with WeSpeaker ResNet34-LM (CN-Celeb) or 3D-Speaker CAM++ | Only the anime model is trained on Japanese acted voices; on the benchmark clips (not anime) it was in the leading group, while the VoxCeleb-trained embedders were clearly worse (section 7.5) |
| Vocal separation first? | **No by default.** Diarize and embed the original mix | - | Enhancement and separation often hurt speaker embeddings (section 5); on a CPU the separator ran at about 16 times real time and an 8-segment test was inconclusive (section 7.7) |

Sections 1 to 6 rest on published numbers for other data. Section 7 adds a small measurement on the four benchmark clips (CPU only, live-action films from 1936 and 1937, no speaker labels, so no DER); section 8 gives the recommendation, section 9 the character workflow, section 10 the open risks and section 11 the verdict (NOT SUFFICIENT: DER and purity were not measurable).

## 1. Versions

| Package | Version | Released | Note |
| --- | --- | --- | --- |
| `pyannote-audio` | 4.1.1 | 2026-11-19 | Needs `torch>=2.8`, `torchaudio>=2.8`, `torchcodec>=0.7`, `lightning>=2.4`, Python >= 3.11 [1] |
| `nemo-toolkit` | 3.0.0 | 2026-08-07 | Apache-2.0; hard dependencies include `torch>=2.6` and `cuda-bindings` (non-macOS) [1] |
| `transformers` | 5.24.1 | 2026-11-24 | Contains `nemotron3_diarization` (added 2026-09-23) [2][3] |
| `speechbrain` | 1.1.2 | 2026-10-14 | Apache-2.0; `torch>=2.7.1` [1] |
| `sherpa-onnx` | 2.0.3 | 2026-11-22 | Apache-2.0; cp312 manylinux x86_64 wheel about 4 MB [1][4] |
| `senko` | 0.2.2 | 2026-10-25 | MIT; `torch>=2.8` [1] |
| `anime-speaker-embedding` | 0.2.1 | 2025-06-22 | MIT; needs `speechbrain>=1.0.0`, `librosa` [1] |
| `torchcodec` | 0.17.0 | 2026-09-30 | Pairs with `torch>=2.11`; CPU and CUDA builds, needs FFmpeg shared libraries [5] |
| `funasr` | 1.4.29 | 2026-11-23 | MIT; can run CAM++ speaker models via ModelScope [1] |
| `onnxruntime` | 1.32.0 | 2026-11-13 | ROCm provider removed in 1.23 (see local-ai-stack.md section 5) [1] |
| WeSpeaker, 3D-Speaker, DiariZen | not on PyPI | - | Installed from Git (conda recipe for DiariZen); `wespeakerruntime` 1.0.1 is stale (2023-02-27) [1] |

Models (Hugging Face metadata) [6]: Nemotron-3-Diarization created 2026-09-01, release date 2026-09-23; pyannote `community-1` 2025-09-29; `speaker-diarization-3.1` 2024-05-10; Sortformer v1 2024-12-09; streaming Sortformer v2.1 2025-10-22; DiariZen-large-s80-v2 2025-12-09; TitaNet-Large 2022-07-15; SpeechBrain ECAPA 2022-03-02; anime ECAPA `char` 2025-05-17, `va` 2025-06-22.

## 2. Diarization options

DER is the diarization error rate in %, lower is better, overlapped speech included unless noted. Every number below is a value published by the model's authors unless the source column says otherwise. **None of these test sets contains anime or dubbed acted speech with music and effects.** The nearest published data are film audio (AVA-AVD) and in-the-wild video (MSDWild, Ego4D).

| Option | Published DER (dataset, date) | VRAM | Licence: code / weights | Access |
| --- | --- | --- | --- | --- |
| **Nemotron-3-Diarization** [7] | DIHARD III full 12.73, CALLHOME-part2 9.10, AMI MHM 9.25, AMI SDM 11.14, AliMeeting far 10.47, NOTSOFAR1 single-channel 11.00 (30.4 s latency; 13.18 on DIHARD at 1.04 s). Model card, 2026-09; paper 2026-11 [7][8] | 100M parameters; `model.safetensors` 388 MB (fp32), GGUF q8_0 105 MB. No VRAM figure published; weights under 0.5 GB, so far below 8 GB (derived) | Apache-2.0 (`transformers`) / OpenMDW-1.1, commercial use allowed | Not gated, ungated ONNX, GGUF and CoreML ports exist [6] |
| Sortformer 4spk v2 / v2.1 [9] | v2, 30.4 s, post-processing tuned: DIHARD III full 18.85, CALLHOME-part2 9.54; DIHARD >= 5 speakers 40.74 [9]. v2.1: DIHARD 19.09 [7] | 117M parameters (v2.1 `.nemo` 460 MB); four speakers maximum | Apache-2.0 (NeMo) / CC-BY-4.0 (v2); `other` (v2.1) | Not gated |
| Sortformer 4spk v1 [10] | DIHARD III eval 16.28, CALLHOME-part2 6.49 to 14.14 (2 to 4 speakers) [10] | 123M parameters. Offline mode: whole recording at once, about 12 minutes on a 48 GB card, so far less on 16 GB without chunking [10] | CC-BY-NC-4.0 weights | Not gated; not usable commercially |
| **pyannote `community-1`** [11] | AMI IHM 17.0, AMI SDM 19.9, AVA-AVD 44.6, DIHARD 3 20.2, Ego4D 46.8, MSDWild 22.8, VoxConverse 11.2, REPERE 8.9 (benchmark updated 2025-09). Legacy 3.1: AVA-AVD 49.7, MSDWild 25.4 [11] | Segmentation file 5.8 MB, embedding file 26 MB. No VRAM figure; memory scales with the batch of 10 s windows; far below 8 GB expected, **unverified** [6] | MIT / CC-BY-4.0 | Gated (accept conditions, token); ungated mirror `pyannote-community/...` [6]; air-gapped use after `git clone` [12] |
| DiariZen large-s80-v2 [13] | AMI SDM 13.9, AISHELL-4 10.1, AliMeeting far 10.8, NOTSOFAR-1 16.7, MSDWild 15.8, DIHARD3 14.5, RAMC 11.0, VoxConverse 9.1 (no collar, README updated 2025-12-09) | Pruned WavLM-large, checkpoint 272 MB; no VRAM figure | MIT / **CC-BY-NC-4.0** | Not gated; non-commercial only |
| sherpa-onnx pipeline [4][14] | No table in the sources read. Same pyannote-segmentation-3.0 as `3.1`; a third party measured 10.65 strict DER on VoxConverse dev for the same segmentation plus WeSpeaker ResNet34-LM exported to ONNX, against 11.24 for pyannote 3.1 (self-reported, RX 9070 with a patched ONNX Runtime) [15] | CPU, small models (segmentation tarball 6 MB, embedders 22 to 210 MB) | Apache-2.0 / MIT (segmentation), embedder licences differ | GitHub release assets, no token [14] |
| 3D-Speaker pipeline [16] | AISHELL-4 10.30, AliMeeting 19.73, AMI SDM 21.76, VoxConverse 11.75 (README, 2024-12) | Not stated | Apache-2.0 / ModelScope model terms **unverified** | Source install, models on ModelScope |
| Senko [17] | VoxConverse 13.5, AISHELL-4 13.3, AMI IHM 26.5 (self-reported). One speaker at a time, no overlap output | Not stated | MIT / models from pyannote (MIT) and 3D-Speaker | PyPI; CUDA or CPU, AMD GPU listed as future work |
| NeMo clustering diarizer with TitaNet [18] | AMI 1.7 to 2.0, CALLHOME NIST 2000 5.4 to 6.7, but with **oracle VAD**, so not comparable with the rows above | TitaNet-Large 23M parameters | Apache-2.0 / CC-BY-4.0 | Not gated |

Independent comparison (ETH Zurich, 2025-09-30, CALLHOME telephone speech) [19]:

| Model | Japanese | English | Mandarin | German | Spanish |
| --- | --- | --- | --- | --- | --- |
| Sortformer v2 | **12.7** | 15.3 | **9.2** | 9.6 | 21.1 |
| DiariZen | 15.6 | **7.0** | 10.1 | 11.6 | 19.1 |
| Sortformer v1 | 16.5 | 15.5 | 13.1 | 11.1 | 21.9 |
| pyannote 3.1 | 28.8 | 11.5 | 19.8 | 19.0 | 27.3 |
| pyannoteAI (commercial) | 13.8 | 6.6 | 10.0 | 8.3 | 14.3 |

Reading: no open model wins everywhere. For Japanese telephone speech, the Sortformer family was clearly better than pyannote 3.1 in that test; `community-1` was not part of it. On speaker counts of 5 or more, pyannote and DiariZen hold up and the 4-speaker Sortformer models degrade (v2: 22.7) [19]; Nemotron-3-Diarization raises the limit to 8 (DIHARD 5 to 9 speakers: 27.58 against 40.21 for v2.1) [7]. On very short speech (reference turns up to 1.0 s) a separate test on VoxConverse found Sortformer v1 at 16.87 against 20.21 for pyannote 3.1 [20].

What anime changes: acted speech with exaggerated pitch and emotion, overlapping lines, non-verbal sounds, and music and effects under the voice are all absent from training and test data above. The only published animation result found is the CMD-AM study of animated films (it names Sing and Ice Age), which reports 40.3 DER including overlap for an audio-only pipeline, and 35.8 with visual character cues [21]; the pipeline differs from the options above, but it indicates the range. Expect DER well above the table values.

## 3. Embedding options

EER is the equal error rate on the VoxCeleb1-O (cleaned) trial list, English celebrity interviews. It is the standard comparison but a weak proxy for acted anime voices (see below).

| Model | EER Vox1-O | Parameters | Licence (code / weights) | Notes |
| --- | --- | --- | --- | --- |
| WeSpeaker ResNet34-LM [22] | 0.867 cosine, 0.723 with large-margin tuning and AS-Norm; ResNet293 0.447 | 6.6M | Apache-2.0 / CC-BY-4.0 (VoxCeleb licence) | The pyannote `community-1` embedder is this ResNet34-LM; ONNX in sherpa-onnx |
| WeSpeaker CAM++ [22] | 0.803, 0.718 with AS-Norm | 7.2M | Apache-2.0 / CC-BY-4.0 | ONNX 27 MB in sherpa-onnx [14] |
| 3D-Speaker CAM++ / ERes2Net-large / ERes2NetV2 [16] | 0.65 / 0.52 / 0.61 (their own recipe) | 7.2M / 22.5M / 17.8M | Apache-2.0 / ModelScope terms **unverified** | Harder CN-Celeb EER 6.1 to 6.8 for the same models, which is the better proxy for entertainment audio |
| WeSpeaker SimAM-ResNet100, VoxBlink2 pretrained [22] | 0.229 | 50M | Apache-2.0 / VoxBlink2 data terms **unverified** | Multilingual pretraining; best number, largest model |
| SpeechBrain ECAPA-TDNN [23] | 0.80 (card, 2021-03) | about 20M (checkpoint 81 MB) | Apache-2.0 / Apache-2.0 | Pure PyTorch, 192-dim |
| NeMo TitaNet-Large [18] | 0.66 | 23M | Apache-2.0 / CC-BY-4.0 | `.nemo` format needs NeMo; ONNX export in sherpa-onnx |
| **Anime ECAPA-TDNN** `char` and `va` [24] | **no EER published** | checkpoint 81 MB (192-dim) | MIT / MIT (card) | Trained on about 7 million visual-novel voice files (7,357 characters, 989 voice actors); Japanese acted voices and non-verbal sounds; same-speaker cosine is lower than other models, so thresholds must be recalibrated; ONNX conversion exists [24] |

Points from the literature on acted Japanese voices:

- A 2026 study on 1,168 Japanese voice actors (about 63 h) found a misidentification floor of about 2.6 % for the best ensemble and 13.0 % with session-disjoint enrolment, because trained voices crowd the embedding space and each actor performs many styles. A domain-matched encoder reduced errors but did not remove the floor [25].
- The `char` anime model separates characters, even with the same voice actor; the `va` model groups by actor. Pick by the product need: separate characters (`char`) or keep an actor's roles together (`va`) [24].
- The training data of the anime models is game audio whose redistribution rights are not documented (the dataset is gated and its name is obfuscated). The MIT weights licence is the author's statement; the training-data legality is **unverified**. This matters for shipping the weights in a GPL-3.0 project.
- Models trained on Vox data are not designed for this domain; a diarization pipeline that fine-tunes or replaces the embedder is possible but was not found published for anime.

## 4. Hardware, installation, licence and access

### 4.1 AMD ROCm (RX 9070, gfx1201) and NVIDIA CUDA

| Option | AMD ROCm 7.x | NVIDIA CUDA | CPU / ONNX fallback |
| --- | --- | --- | --- |
| Nemotron-3-Diarization | Plain PyTorch transformer, so the torch ROCm wheel should run it; the card lists only NVIDIA GPUs (Ampere to Blackwell, Linux). **Unverified on gfx1201** [7] | Supported; benchmarked in bf16 on an RTX PRO 5000 (RTFx 1340 offline, 38 at 1.04 s latency, eager) [7] | GGUF q8_0 for the C++ runtime NeMo-Speech.cpp; ONNX port exists, its card says "How to use: coming soon" [6] |
| NeMo (Sortformer, TitaNet, MSDD) | Open ROCm/XPU fixes in the NeMo repository (autocast and tensor placement pull request 2026-07-17; decoder crash without `libcuda` on ROCm builds 2026-07-11); `cuda-bindings` is a hard dependency [1][26] | Supported | None; run via `transformers` where possible |
| pyannote `community-1` | Pure PyTorch, but a reported failure on AMD: LSTM dropout in the segmentation model makes MIOpen fail to compile (RX 6900 XT, ROCm 6.x, workaround: set LSTM dropout to 0.0 after loading; issue open, marked stale 2026-10-17). **No report for RDNA 4 or ROCm 7.x** [27] | Supported | CPU works; ONNX export of segmentation and embedding runs on CPU or a patched MIGraphX build (third party, self-reported) [15] |
| DiariZen | Pinned to torch 2.1.1 and CUDA 12.1 in its install recipe; ROCm not addressed [13] | Supported there | - |
| sherpa-onnx | PyPI wheel is CPU. ROCm and Vulkan execution providers are open pull requests, not released [28] | GPU builds exist; the instructions are on a site that is not reachable from the sandbox, **unverified** | Primary mode |
| SpeechBrain ECAPA, anime ECAPA | Pure PyTorch; no gfx1201 report found (one closed note on cuDNN benchmark defaults for ROCm) [29] | Supported | CPU is fast (about 20M parameters); anime model also as ONNX [24] |
| Senko | Listed as future work; CUDA or CPU only [17] | Supported (CUDA 12 driver) | CPU: 1 h of audio in 42 s on a Ryzen 9 9950X [17] |

All candidates are small. The largest weights file in the table is 460 MB, so **8 GB VRAM is not a constraint for any of them**; the real limit is the audio length held at once (Sortformer v1 offline) or the number of speakers (4 or 8).

### 4.2 Installation with `uv` and conflicts with the existing stack

The existing stack pins `torch` 2.15.0, `torchaudio` 2.11.1, `transformers` 5.24.1 and Python 3.12 (local-ai-stack.md section 6).

| Option | Install | Conflicts |
| --- | --- | --- |
| Nemotron-3-Diarization | `transformers` only; no new package | None; `AutoModelForAudioFrameClassification` and an audio processor [3] |
| pyannote-audio 4.1.1 | PyPI wheel; pulls `lightning`, `pytorch-metric-learning`, `torchcodec`, `torch-audiomentations`, OpenTelemetry, `pyannoteai-sdk` [1] | Version ranges accept torch 2.15 and torchaudio 2.11.1. `torchcodec` 0.17 pairs with torch >= 2.11 but needs system FFmpeg shared libraries; the `imageio-ffmpeg` binary is not one. pyannote tolerates a missing torchcodec and accepts an in-memory `{"waveform", "sample_rate"}` dictionary, which fits the project rule of file I/O via `soundfile` [30][5]. Telemetry is optional and can be switched off [11] |
| NeMo | `nemo-toolkit[asr]` 3.0.0; the `cu12`/`cu13` extras pin `torch==2.12.0`, the extras also pin `lightning<=2.4.0`, which meets pyannote's `lightning>=2.4` only at exactly 2.4.0 [1] | Heavy and tightly pinned; avoid, use the `transformers` route |
| DiariZen | Conda, Python 3.10, torch 2.1.1, a vendored `pyannote-audio` fork, a Git submodule [13] | Incompatible with the stack; would need its own environment |
| sherpa-onnx | `pip install sherpa-onnx`; models downloaded from GitHub release assets [4][14] | None (no torch); needs a fetch step for the models |
| SpeechBrain | PyPI; `torch>=2.7.1`, `torchaudio>=2.7.1` [1] | None |
| Anime ECAPA | PyPI; depends on `speechbrain`, `librosa`; weights from Hugging Face [1][24] | Adds `librosa`; ONNX file avoids SpeechBrain at runtime |
| WeSpeaker, 3D-Speaker | Git install only; for use inside the project prefer the ONNX exports of sherpa-onnx [14] | Not installable by `uv` from an index |

### 4.3 Licences and GPL-3.0

This is the project's reading of the licence texts, not legal advice. GPL-3.0 governs the project's code. Weights are data files that the program loads; they are not linked code, but the project must be able to state its terms and, if it ships them, must not add restrictions.

- **Code:** MIT (pyannote, DiariZen, Senko, funasr, anime embedding), Apache-2.0 (`transformers`, NeMo, SpeechBrain, sherpa-onnx, WeSpeaker, 3D-Speaker). Apache-2.0 code can be combined into a GPL-3.0 work (one direction); MIT is a lax permissive licence [31][32].
- **Weights, usable with attribution:** CC-BY-4.0 (pyannote `community-1`, WeSpeaker, TitaNet), MIT (pyannote segmentation 3.0, anime ECAPA per card), Apache-2.0 (SpeechBrain), OpenMDW-1.1 (Nemotron-3-Diarization; permissive, requires the licence text and notices to be passed on, and ends the grants if you sue over a patent or copyright claim about the materials) [33]. Compatibility of CC-BY-4.0 and OpenMDW-1.1 weights with shipping inside a GPL-3.0 repository was **not confirmed from a primary source**; downloading them at setup time from the original host avoids the question.
- **Weights, non-commercial:** CC-BY-NC-4.0 (DiariZen, Sortformer v1) conflicts with GPL-3.0's rule against further restrictions if redistributed with the project; usable only as a user-side download for private use. Avoid as defaults.
- **Unclear:** the 3D-Speaker/ModelScope model terms, the VoxBlink2 data terms and the training data of the anime embedder. Reverb diarization (`Revai`) is gated with licence `other`; not read, not recommended.

### 4.4 Model access and offline use

| Option | Access | Offline after one fetch |
| --- | --- | --- |
| Nemotron-3-Diarization | Not gated | Yes: cache the files, set `HF_HUB_OFFLINE=1` |
| pyannote `community-1` | Gated: accept the conditions with a Hugging Face token; the `pyannote-community` mirror reports no gating (**download without a token unverified**) [6] | Yes: `git clone` the pipeline repository and load from the directory (documented since 4.0) [12] |
| Anime ECAPA, SpeechBrain, TitaNet, DiariZen | Not gated | Yes |
| sherpa-onnx models | GitHub releases (`speaker-segmentation-models`, `speaker-recongition-models`), no token | Yes |

Sandbox: `huggingface.co` pages and the API answer, but the weight CDNs (`cas-server.xethub.hf.co`, `us.aws.cdn.hf.co`) were blocked at first and were later opened by the founder in the sandbox network settings; the sherpa-onnx assets come from GitHub and `pip install sherpa-onnx` works there. `modelscope.cn`, `k2-fsa.github.io`, `openmdw.ai`, `gnu.org` and `apache.org` were not reachable, so models only on ModelScope are out of reach for tests.

## 5. Prior vocal separation

Evidence found, all for other data than anime:

- **No direct measurement** of DER with and without a music or vocals-stem front end on a shared benchmark was found.
- **Enhancement often hurts speaker embeddings.** Enhancement aims at noise suppression, not at keeping speaker identity, and its artifacts can lower verification accuracy [34][35]. In a sub-second benchmark, adding a denoiser raised the EER for every strong embedder except one case (ECAPA-TDNN with DTLN, 29.78 to 29.33); DeepFilterNet worsened it by 2.03 to 4.89 points [36]. Generative enhancement can alter distinctive speaker traits [34].
- **Separation is unstable on mismatched data.** A separation-guided diarization system on DIHARD-III found separation unstable on realistic conversational speech, worse than clustering alone, and needed guards [37].
- **What helped in practice.** The BUT VoxConverse system found an LSTM speech enhancer beneficial and weighted-prediction-error dereverberation harmful for close-talk recordings [38]. A data pipeline built for speech models ran Demucs only on segments with a high music probability, because music removal degrades speech quality, and fed it two-minute chunks, since short snippets separated worse [20].
- **Models are already trained with noise.** Nemotron-3-Diarization used MUSAN noise augmentation [7]; the `community-1` card does not describe its augmentation in the part read.

Recommendation for the project: the first diarization and embedding run uses the original mix (or the dialogue track if the file has one). Compare against a vocals-stem variant (Roformer or BandIt, section 5 of local-ai-stack.md) on the three benchmark clips with music or loud effects. Use the vocals stem only for segments with music, on long context windows, and compare embeddings of the original and the separated version before trusting them. Sung passages end up in the vocals stem, so they need a separate rule. Separation for later voice cloning is a different decision: clean reference speech is needed there regardless of the diarization result.

## 6. Matching characters: several samples, short, shouted and whispered lines

### Several samples per character

- A character bank of several samples is standard in the animated-film study: it builds a voice bank of multiple speech segments per character, clusters the film's speech segments, averages the cluster's ECAPA-TDNN embeddings into a centroid, scores the centroid against every exemplar by cosine and averages the top-k similarities per character, then assigns the highest score [21]. Low-confidence segments were corrected with visual cues, which lowered DER from 40.3 to 35.8 (overlap included) [21]. The study also notes that music and environmental sound hurt audio-only recognition and that the bank can contain noisy exemplars [21].
- **Centroid or multi-sample.** Averaging the enrolment embeddings is the common default; scoring every exemplar and averaging or taking the maximum is the alternative. Papers report that both are reasonable, that cosine scoring is poorly calibrated when the number of enrolment utterances varies, and that PLDA or an attention back end does better than heuristic cosine averaging [39][40]. No head-to-head result on acted voices was found.
- **Practical rule:** keep every exemplar (cheap: 192 to 256 floats each), score with top-k mean over exemplars and also the centroid, and compare on labelled clips. Use the `char` model when the same actor plays several characters, `va` when roles should merge [24]. Calibrate thresholds per model: the anime model's same-speaker cosine is lower than that of Vox-trained models [24]. A single character is voiced in many styles, which is why exemplars from different emotions and loudness are more useful than more samples of the same line [25].

### Short lines

- Verification accuracy falls sharply with duration: in an older study the EER grew by 46 % relative when test length went from 3.59 s to 2.05 s [41]; below one second the best model in a recent benchmark still reached 28.69 % EER (CAM++), against 29.6 % for TitaNet-Large and about 29 to 30 % for ECAPA-TDNN [36]. These are verification numbers on telephone-style data, not diarization limits.
- Diarization models cope better than embedders with short turns, but errors concentrate there: on the VoxConverse subset with up to four speakers, turns up to 1.0 s gave 20.21 DER for pyannote 3.1 and 16.87 for Sortformer v1 [20]; in the multilingual benchmark, segments under 0.5 s are under 5 % of errors, with boundary precision of longer segments the main error [19].
- pyannote embeds each speaker inside fixed windows of the segmentation model (10 s for `segmentation-3.0` is assumed, not read; the default step is 10 % of the window) and skips an embedding below a minimum number of samples [30]; sherpa-onnx drops turns shorter than `min_duration_on` (0.3 s in its example) and joins gaps shorter than `min_duration_off` (0.5 s) [14]. The exact pyannote minimum was not read.
- Practical rule: do not assign a character to a line under about 1 s from its own embedding; inherit the label from the neighbouring turn or from the diarization model, or merge the line with adjacent speech of the same speaker before embedding. This threshold is a working assumption, **not a published value**.

### Shouting and whispering

- Vocal effort mismatch (shouted or whispered speech against normal enrolment) degrades verification for x-vector and ECAPA-type systems; compensation recovered 13.8 % relative EER for shouted speech in a 2020 study [42] and up to 19 % (shouted) in the journal version [44]; a 2023 ECAPA-TDNN with a WavLM front end beat the earlier method on shouted speech and was competitive on whispered speech [43]. A 2026 study of whispered speech reports 13.72 % EER for ECAPA-TDNN and 29.93 % for an x-vector system on all-versus-all trials, with normal-versus-whisper the hardest case [45].
- No result for diarization models on shouting or whispering was found. Whispering has no voicing, so pitch-based cues vanish and an embedding is likely to land far from the character's normal cluster.
- Practical rule: add shouted and whispered exemplars to the character bank where the film has them, keep per-line confidence, and send low-confidence lines to the neighbouring-turn rule or to manual review instead of forcing a label.

## 7. Measurement on the benchmark clips

Measured on 2026-12-02 on the four clips of [clips.md](../benchmarks/clips.md). Everything in this section is a value measured in this run unless marked otherwise; sections 1 to 6 stay published values.

### 7.1 What was and was not measurable

| Wanted | Result |
| --- | --- |
| DER, true speaker count, character accuracy | **Not measurable.** No clip has speaker labels (`ja.srt` has timing and text only, and nobody has listened to the clips). "Two sisters and visitors" in the metadata of the Sisters clips is an expectation, not a label. All "accuracy" below is agreement with another system or with Nemotron's labels, never with the truth. |
| Anime audio | **Not measurable.** The clips are live-action films from 1936 and 1937 with narrow-band optical sound. The set has no licensed anime with speech. The results show how the tools behave on old, noisy, acted Japanese speech; they say nothing about modern anime sound. |
| GPU, ROCm, CUDA | **Not measurable.** `rocm-smi` in the sandbox lists a gfx1201 card, but `/dev/kfd` and `/dev/dri` are not accessible, so no GPU work could run. Everything ran on the CPU. |
| pyannote `community-1` | **Not run.** The model is gated (token needed) and the sandbox has no token; the ungated mirror was not tried. Its segmentation model is the one inside the sherpa-onnx pipeline below; its VBx clustering and ResNet34 embedder were not measured. |
| Same speaker across clips | Only a proxy: the two Sisters clips come from one film (same cast, same recording channel); the other two clips come from other films. A cast member may appear in two films; this was not checked. |
| Vocal stem | One 30 s excerpt only (7.7): the separator needs about 16 times the audio length on this CPU, so the full clips were not separated. |

### 7.2 Environment and commands

- Host: Intel Core i5-14600KF (20 threads), 62 GB RAM, Linux 7.3.3, Python 3.12.16, no GPU access. The host is shared and the load average was 7 to 34 during the runs, so runtimes are indicative.
- Packages: `sherpa-onnx` 2.0.3, `torch` 2.15.0+cpu, `torchaudio` 2.11.1+cpu, `transformers` 5.24.1, `numpy` 2.5.5, `soundfile` 0.14.0; `anime-speaker-embedding` 0.2.1 with `speechbrain` 1.1.2 (same torch); separator `msst` 0.1.0 with `torch` 2.11.0+cpu (it requires `torch<2.12`).
- Models: `sherpa-onnx-pyannote-segmentation-3-0` (release `speaker-segmentation-models`); embedders from the release `speaker-recongition-models`: `wespeaker_en_voxceleb_resnet34_LM.onnx` (SHA-256 starts `e984856`), `wespeaker_en_voxceleb_CAM++.onnx` (`7acd352`), `3dspeaker_speech_campplus_sv_zh_en_16k-common_advanced.onnx` (`53cab20`), `wespeaker_zh_cnceleb_resnet34_LM.onnx` (`87d1d50`); `nvidia/Nemotron-3-Diarization` revision `52a4326`; `litagin/anime_speaker_embedding_ecapa_tdnn_groupnorm` (`char`, revision `a2c81c4`) and `litagin/anime_speaker_embedding_by_va_ecapa_tdnn_groupnorm` (`va`, revision `1677c97`); BandIt Plus `model_bandit_plus_dnr_sdr_11.47.chpt` with its config from the MSST release `v.1.0.3` [46].
- Clips: fetched with the documented module. `uv run --extra rocm pewpew-syncro-fetch-clips` would install the ROCm torch wheel, which is useless without a GPU, so `python -m pewpew_syncro.benchmarks.fetch --dest DIR` ran with `PYTHONPATH=src` in a venv holding `imageio-ffmpeg==0.8.2`. All four sources passed the size, SHA-1 and SHA-256 checks. Audio for the tools: `ffmpeg -i clip.mkv -vn -ac 1 -ar 16000 clip.wav`.
- Hugging Face weights were loaded with `HF_HUB_DISABLE_XET=1`: the Xet host `cas-server.xethub.hf.co` is not allowed in the sandbox, the plain CDN is.

```text
# sherpa-onnx: segmentation 3.0 + embedder + clustering without a fixed count (num_clusters=-1), 4 threads
OfflineSpeakerDiarizationConfig(
  segmentation=...Pyannote(model="sherpa-onnx-pyannote-segmentation-3-0/model.onnx", window_shift_ratio=0.1),
  embedding=SpeakerEmbeddingExtractorConfig(model=EMBEDDER),
  clustering=FastClusteringConfig(num_clusters=-1, threshold=T), min_duration_on=0.3, min_duration_off=0.5)
# Nemotron: offline mode, whole 150 s clip at once, fp32 on the CPU
model = AutoModelForAudioFrameClassification.from_pretrained("nvidia/Nemotron-3-Diarization")
inputs = processor(audio, sampling_rate=16000)
segments = processor.extract_speaker_dict(model(**inputs).logits, inputs.attention_mask)[0]
# separator, CPU, 44.1 kHz stereo input
msst-inference --model_type bandit --config_path config_dnr_bandit_bsrnn_multi_mus64.yaml \
  --start_check_point model_bandit_plus_dnr_sdr_11.47.chpt --input_folder IN --store_dir OUT --force_cpu
```

The measurement scripts are not part of the repository. Segment embeddings come from the clean parts of Nemotron's turns: at least 1.0 s long, at least 80 % of the frames with only that speaker, cut at 10 s. That gave 118 segments: 30 (`humanity-balloons-1937`), 19 (`mr-thank-you-1936`), 48 (`sisters-gion-1936`) and 21 (`sisters-gion-quiet-1936`).

### 7.3 Detected speakers

Number of speakers found per clip, in the order humanity / mr-thank-you / sisters / sisters-quiet, for the cluster threshold of the sherpa-onnx pipeline (column). Nemotron needs no threshold.

| System | 0.4 | 0.5 | 0.6 | 0.7 |
| --- | --- | --- | --- | --- |
| Nemotron-3-Diarization | 4 / 3 / 2 / 5 | same | same | same |
| sherpa-onnx + WeSpeaker ResNet34-LM (VoxCeleb) | 3 / 4 / 4 / 4 | 2 / 2 / 3 / 2 | 2 / 2 / 1 / 2 | 1 / 1 / 1 / 1 |
| sherpa-onnx + WeSpeaker CAM++ (VoxCeleb) | 5 / 6 / 4 / 3 | 3 / 3 / 2 / 2 | 1 / 3 / 2 / 2 | 1 / 2 / 1 / 1 |
| sherpa-onnx + 3D-Speaker CAM++ (zh_en) | 17 / 12 / 14 / 7 | 12 / 11 / 9 / 7 | 9 / 7 / 5 / 4 | 6 / 6 / 2 / 4 |
| sherpa-onnx + WeSpeaker ResNet34-LM (CN-Celeb) | 11 / 11 / 11 / 4 | 7 / 9 / 7 / 4 | 6 / 7 / 5 / 3 | 5 / 5 / 3 / 3 |

The cluster threshold decides the count more than the clip does, and the same threshold means something different for each embedder: at 0.5 the 3D-Speaker model finds 7 to 12 speakers where the VoxCeleb models find 2 or 3. A default threshold cannot be shared between embedders. Which count is right is unknown (7.1).

### 7.4 Consistency and agreement

Two checks that need no speaker labels:

1. **One cue, one speaker.** The cues of `ja.srt` are one per utterance, so a cue should be dominated by one label. A cue counts as single-speaker when the other labels cover less than 0.3 s of it (cues with less than 0.5 s of detected speech are not scored). Over the four clips: Nemotron 114 of 121 cues (94 %); sherpa-onnx at 0.5 or 0.6 with the four embedders 113 to 114 of 121 to 122 (93 to 94 %). The check does not tell the systems apart: all of them rarely split a cue. It is weak evidence, because `ja.srt` is machine-made and unchecked.
2. **Agreement between systems.** Frames where both systems have exactly one active speaker; labels are matched by the best one-to-one mapping. "Matched" is the share of those frames where the mapped labels agree; ARI is the adjusted Rand index (1.0 identical, 0 chance level). Nemotron against sherpa-onnx at threshold 0.5 (VoxCeleb models) or 0.6 (CN-Celeb and zh_en):

| Clip (frames compared) | ResNet34-LM Vox | CAM++ Vox | ResNet34-LM CN-Celeb | CAM++ zh_en |
| --- | --- | --- | --- | --- |
| humanity-balloons-1937 (about 71 s) | 81 % / ARI 0.47 | 76 % / 0.53 | 71 % / 0.50 | 56 % / 0.29 |
| mr-thank-you-1936 (about 36 s) | 69 % / 0.21 | 55 % / 0.14 | 60 % / 0.48 | 45 % / 0.30 |
| sisters-gion-1936 (about 94 s) | 70 % / 0.51 | **100 % / 1.00** | 60 % / 0.49 | 61 % / 0.52 |
| sisters-gion-quiet-1936 (about 47 s) | 42 % / 0.11 | 53 % / 0.36 | 60 % / 0.50 | 60 % / 0.50 |

Nemotron and the sherpa-onnx pipeline with CAM++ (VoxCeleb) give the same two-speaker segmentation of `sisters-gion-1936`; in the other clips the systems disagree on the number of speakers and on many frames. Two independent systems agreeing is consistent with a correct result but does not prove it.

### 7.5 Same-speaker against different-speaker similarity

Cosine similarity of the embeddings of the 118 segments, six embedders on the same segments. "Same" pairs have the same Nemotron label in the same clip (917 pairs), "different" pairs have different labels in the same clip (1,027). Nemotron's labels are not ground truth, so a wrong label counts against the embedder. AUC is the chance that a random same pair scores higher than a random different pair; the equal error rate (EER) and its threshold come from these pairs. "Cross-film" are 3,951 pairs from different films, almost certainly different people; the column shows how many of them score above the EER threshold. "Other clip, same film" are 1,008 pairs between the two Sisters clips (same cast, same channel).

| Embedder | Same: mean | Different: mean | AUC | EER (threshold) | Cross-film: mean, share above threshold | Other clip, same film: mean |
| --- | --- | --- | --- | --- | --- | --- |
| WeSpeaker ResNet34-LM (VoxCeleb) | 0.715 | 0.626 | 0.713 | 34.9 % (0.678) | 0.625, 32.9 % | 0.643 |
| WeSpeaker CAM++ (VoxCeleb) | 0.758 | 0.622 | 0.755 | 30.7 % (0.701) | 0.631, 33.8 % | 0.689 |
| 3D-Speaker CAM++ (zh_en) | 0.463 | 0.227 | 0.907 | 15.5 % (0.319) | 0.254, 26.2 % | 0.284 |
| WeSpeaker ResNet34-LM (CN-Celeb) | 0.552 | 0.290 | **0.917** | **15.0 %** (0.410) | 0.292, 13.9 % | 0.396 |
| Anime ECAPA `char` | 0.349 | 0.141 | 0.874 | 19.6 % (0.223) | 0.149, 25.6 % | 0.166 |
| Anime ECAPA `va` | 0.279 | 0.067 | 0.896 | 17.2 % (0.152) | 0.094, 28.5 % | 0.115 |

- The two VoxCeleb-trained embedders separate poorly on this audio (EER 31 to 35 %); the other four are close together (EER 15 to 20 %). With 118 segments and unverified labels the differences inside the second group are not significant. The ranking of the published VoxCeleb EERs (section 3) does not carry over to old acted Japanese speech.
- The scores sit on different scales (same-speaker means from 0.28 to 0.76), so thresholds are per model. The anime models give the lowest cosines, as their card says.
- Even the best embedder scores 14 % of the cross-film pairs above the within-clip EER threshold. The recording channel adds similarity: pairs from the other Sisters clip score above the cross-film mean for every embedder (CN-Celeb ResNet34-LM: 0.396 against 0.292). Part of a same-speaker score inside one series comes from the shared channel, not from the voice.

### 7.6 Matching against a bank (leave-one-out, centroids)

The matching step of the workflow in section 9, simulated inside each clip: each segment is scored against the centroid of the other segments of every Nemotron label (the segment itself left out), the best label wins, and the **margin** is the best cosine minus the second best. 117 segments from clips with at least two labels. Agreement with Nemotron's label:

| Embedder | Top-1 agrees | Upper half of the margins (n=59) | Lower half (n=58) | Median margin |
| --- | --- | --- | --- | --- |
| ResNet34-LM Vox | 86.3 % | 96.6 % | 75.9 % | 0.113 |
| CAM++ Vox | 82.1 % | 96.6 % | 67.2 % | 0.138 |
| CAM++ zh_en | 96.6 % | 100 % | 93.1 % | 0.303 |
| ResNet34-LM CN-Celeb | 94.0 % | 100 % | 87.9 % | 0.309 |
| Anime `char` | 94.0 % | 100 % | 87.9 % | 0.293 |
| Anime `va` | 92.3 % | 100 % | 84.5 % | 0.333 |

The margin predicts agreement for every embedder: the half of the segments with the larger margin agrees in 97 to 100 % of the cases, the lower half in 67 to 93 %. This supports a margin rule for "ask the founder" (section 9). The test is optimistic: the segments of one clip share the channel, and neighbouring segments are similar.

Across the two Sisters clips, cosine of the label centroids (labels with at least three segments; `sisters-gion-1936` has labels of 21 and 27 segments, `sisters-gion-quiet-1936` of 5, 8 and 5):

| | quiet label 0 | quiet label 1 | quiet label 2 |
| --- | --- | --- | --- |
| ResNet34-LM CN-Celeb, label 0 of the long clip | 0.74 | 0.67 | 0.50 |
| ResNet34-LM CN-Celeb, label 1 of the long clip | 0.41 | 0.58 | **0.82** |
| Anime `char`, label 0 of the long clip | 0.41 | 0.46 | 0.32 |
| Anime `char`, label 1 of the long clip | 0.26 | 0.21 | **0.72** |

Quiet label 2 matches label 1 of the long clip clearly with both models (the highest values of the matrix); quiet labels 0 and 1 lean to label 0 with a smaller gap. This is the shape expected for the same characters in a later scene. For comparison, the highest centroid similarity between different films in the full matrix is 0.71 (CN-Celeb) and 0.62 (anime `char`). Without ground truth the table shows the shape of the data, not accuracy.

### 7.7 With and without a vocal stem

The BandIt Plus checkpoint (speech, music and effects stems) ran on the CPU on one 30 s excerpt (20 s to 50 s) of `mr-thank-you-1936`, the clip with music under speech: 479 s wall time and 1.9 GB peak memory for 30 s of 44.1 kHz stereo, about 16 times the audio length. Two attempts on a full 150 s clip were stopped by the time limit after 28 to 30 minutes without a result. No GPU was available, so full clips and a larger comparison were not made; a CPU separator is no option for whole episodes.

On the excerpt, Nemotron and sherpa-onnx ran on the original and on the speech stem (resampled to 16 kHz mono). Eight clean segments of the original (Nemotron labels 0, 1 and 2 with 4, 1 and 3 segments) were embedded in both versions.

| Speakers found | Original | Speech stem |
| --- | --- | --- |
| Nemotron | 3 | 2 |
| sherpa-onnx CAM++ Vox (0.5 and 0.6) | 1 | 2 |
| sherpa-onnx ResNet34-LM CN-Celeb (0.5 and 0.6) | 3 | 2 |

| Embedder | Cosine of the same segment in original and stem (mean, minimum) | Same minus different mean, original | Same minus different mean, stem |
| --- | --- | --- | --- |
| ResNet34-LM Vox | 0.82, 0.59 | 0.159 | 0.308 |
| CAM++ Vox | 0.63, 0.17 | 0.097 | 0.415 |
| CAM++ zh_en | 0.85, 0.70 | 0.285 | 0.242 |
| ResNet34-LM CN-Celeb | 0.84, 0.64 | 0.399 | 0.368 |
| Anime `char` | 0.71, 0.55 | 0.270 | 0.325 |
| Anime `va` | 0.74, 0.60 | 0.230 | 0.258 |

Eight segments (9 same pairs, 19 different pairs) show only that the stem changes the embedding noticeably (the same segment scores 0.63 to 0.85 against itself on average, down to 0.17) and that the effect on the same/different gap points in different directions for different embedders. No conclusion on whether a stem helps can be drawn, and none is drawn: the default of section 5 (original mix first) stands.

### 7.8 Runtime and memory (CPU)

Per clip of 150 s, one process per run:

| Step | Time | Peak memory |
| --- | --- | --- |
| Nemotron-3-Diarization, fp32, 20 threads, whole clip at once (99.2M parameters, load 0.2 s) | 3.1 s (3.0 to 3.3 s on the four clips) | 905 MB (includes the torch import) |
| sherpa-onnx, CAM++ Vox, 4 threads | 9.3 s in a run at load average 7 to 8 (6.5 to 15.3 s over the 16 runs of the grid, load up to 34) | 199 MB |
| sherpa-onnx, ResNet34-LM CN-Celeb, 4 threads | 14.0 s in the same conditions (8.9 to 29.1 s over the grid) | 226 MB |
| Embeddings of the 118 segments (1 to 10 s), one sherpa-onnx model, 4 threads | 3.5 to 6.1 s | - |
| BandIt Plus separator, CPU, 30 s of stereo | 479 s | 1.9 GB |

Except for the separator, everything runs far faster than real time (Nemotron about 48 times, sherpa-onnx about 10 to 16 times on these clips). Whole episodes (about 24 minutes) were not measured: offline mode on one long input, memory growth and Nemotron's streaming mode are untested. The GPU speed is unknown.

### 7.9 What the measurement supports

- A diarizer plus a per-segment embedder runs on a CPU in a few seconds per 150 s of audio; only the separator needs a GPU.
- VoxCeleb-trained embedders are the weak part on this audio; the CN-Celeb, 3D-Speaker and anime models are far better on the proxy and cannot be told apart with 118 segments.
- Cosine scores, thresholds and the number of speakers depend on the embedder, the recording channel and the clustering threshold. Neither a default threshold nor a speaker count can be fixed without labelled anime.
- Nothing here establishes accuracy on anime or the true speaker count; that needs a few labelled episodes (section 10).

## 8. Recommendation

One setup with a documented fallback:

| Part | Choice | Version / source | Licence | GPU notes |
| --- | --- | --- | --- | --- |
| Turns (who speaks when) | **Nemotron-3-Diarization** through `transformers` | `transformers` 5.24.1 (already pinned); weights `nvidia/Nemotron-3-Diarization` revision `52a4326` | Code Apache-2.0, weights OpenMDW-1.1 (section 4.3) | Plain PyTorch. CUDA is the card's target. ROCm on gfx1201 was not tested; on the CPU it needed 3.1 s per 150 s clip, so the CPU is an acceptable default until a smoke test on the RX 9070 passes |
| Voice print | **Anime ECAPA-TDNN `char`**, one 192-dimension embedding per segment | `anime-speaker-embedding` 0.2.1 (adds `speechbrain` 1.1.2 and `librosa`); weights `litagin/anime_speaker_embedding_ecapa_tdnn_groupnorm` | Code MIT, weights MIT per the card; training data rights undocumented (section 3) | Small model (about 20M parameters), run on the CPU; its own timing was not measured; no ROCm dependency |
| Fallback | **sherpa-onnx 2.0.3 pipeline** (pyannote segmentation 3.0 plus an ONNX embedder), embedder WeSpeaker ResNet34-LM (CN-Celeb) or 3D-Speaker CAM++ (zh_en) | PyPI wheel and GitHub release assets | Apache-2.0 code; embedder weight terms (CN-Celeb, ModelScope) **unverified** | CPU only, no torch; it keeps working if the Nemotron or SpeechBrain stack breaks on AMD |

Why this choice, and what it is not: the anime model is the only candidate trained on acted Japanese voices and non-verbal sounds, and on the proxy it belongs to the leading group (AUC 0.874 for `char`, 0.896 for `va`, against 0.917 and 0.907 for the best two) and far ahead of the VoxCeleb models. The measurement cannot show an advantage for it, because the clips are not anime; the decision gate is the labelled-episode test of section 10. Until then every voice print stores the model name and version, so that prints can be recomputed and the CN-Celeb model can run in parallel on the same segments. Use `char`, not `va`, when two characters share an actor; use `va` only if the product wants merged roles. Do not separate vocals by default (sections 5 and 7.7).

Weights are fetched at setup time into a cache directory, not shipped in the repository, and the setup step checks that the files exist and fails early if one is missing; this keeps the GPL-3.0 question of section 4.3 out of the repository.

## 9. Workflow: name a voice once, match later episodes

Speakers stay **internal**: they are stored per job and never written into the subtitle files. They feed the translation (gender, register and name of the character as hints in the prompt) and, later, the choice of a reference clip for TTS.

1. **Diarize each episode.** Nemotron returns turns with local labels (`speaker_0`, `speaker_1`, ...), up to eight speakers per window; long episodes are processed in chunks or in streaming mode with its speaker cache (untested, section 10). Each ASR segment takes the label of the turn with the largest overlap; segments over overlapping turns keep both labels and a flag.
2. **Build one profile per local label.** Cut the clean parts of its turns (at least 1 s, at most 10 s, overlap below 20 %), embed them, drop outliers (a segment far from the centroid) and keep a few diverse exemplars plus the centroid. Lines shorter than 1 s get no embedding of their own; they inherit the label of the neighbouring turn (working assumption of section 6).
3. **Episode 1, the founder names clusters once.** The UI lists the clusters, each with three or four playable sample clips (longest and cleanest, with the transcript line) and the number of lines. The founder enters a character name per cluster, optionally gender and register (polite, rough, child, ...), can merge two clusters of one character, split a mixed one, or mark a cluster as "not a character" (crowd, narrator, effects).
4. **Voice-print store, several samples per character.** Per character: the exemplar embeddings (192 floats each, with episode, time range, model name and version, quality score) and the centroid per model. Several samples from different emotions and loudness are better than many of one line (sections 3 and 6); shouted and whispered samples are added when the founder confirms them.
5. **Later episodes, automatic matching.** For each local cluster of the new episode compute a score per character: the mean of the top-k cosine similarities between the cluster's exemplars and the character's exemplars (the centroid similarity as second score). Then:
   - **Accept** when the best score is above the accept threshold **and** the margin to the second-best character is above the margin threshold. The cluster takes the character without a question.
   - **Ask** when the best score lies between the new-character threshold and the accept threshold, or the margin is small: one question per cluster (not per line), with sample clips, the two or three best candidates and "new character". The answer adds the exemplars to the confirmed character.
   - **New character** when even the best score is below the new-character threshold: the cluster is offered for naming as in step 3.
   - A cluster that mixes two characters (large spread of its segment embeddings, or two groups after re-clustering) is split first and the parts are matched separately.
6. **Keep the bank clean.** Only high-confidence or founder-confirmed matches add exemplars, with a cap per character and a diversity rule (no near-duplicates), so that one wrong auto-match cannot drift a character. A founder correction removes the exemplars of the wrong assignment. Lines below a confidence floor keep the cluster label with a flag and are never used as exemplars.
7. **Outputs.** Per segment: character, confidence, flag for overlap or short line. Translation reads the character profile (name, gender, register). TTS later picks for each character a clean reference clip (no music, a vocal-stem segment if available, long enough, close to the character's centroid, shouted or whispered only on purpose).

**Thresholds, conceptually.** Three numbers per embedder model: the accept threshold on the best score, the new-character threshold, and the minimum margin. They are not portable between models: the measured same-speaker means range from 0.28 to 0.76 (7.5), and the same embedder scores higher inside one film than across films (channel effect). Therefore:

- **Calibrate on the project's own data.** Once the founder has named episode 1, every confirmed episode yields labelled trials: same-character pairs (a cluster against the bank of its own character) and different-character pairs (against the other characters). Choose the accept threshold so that the share of wrong accepts among the different-character trials stays under a target (for example 1 to 2 %), the new-character threshold at a high percentile of the best scores of clusters confirmed as new, and the margin so that in a leave-one-out test on the bank the accepted matches are almost all correct. The test of 7.6 is the template: split by margin and check the agreement in each half.
- **Start conservative** (many questions) and relax as confirmed data accumulates; recompute the three numbers whenever the model, the number of characters or the number of exemplars changes.
- **Per-episode score normalisation** (subtract the mean similarity of the episode's clusters to the non-matching characters) may reduce the channel effect; it needs testing on real anime, not on these clips.
- **Anime-specific effects** to calibrate separately: one actor playing several characters (the `char` model keeps them apart), characters whose voice changes (age, transformation), and non-verbal sounds, which must not become exemplars.

## 10. Open risks and points

1. **No ground truth.** Neither speaker counts nor accuracy could be measured (7.1). The recommendation rests on a proxy (1930s live action) and on published numbers for other data. Decision gate: label speakers by hand in two or three real anime episodes (one with music over speech, one with many speakers, one with shouting or whispering) and measure DER, character accuracy of the matching and the share of questions asked, for Nemotron against sherpa-onnx and `community-1`, and for `char`, `va` and the CN-Celeb ResNet34-LM.
2. **Episode length.** Only 150 s clips were run. A 24-minute episode in Nemotron's offline mode, its memory growth, its chunked or streaming mode and the stability of local labels across chunks are untested; the limit of eight speakers may be reached in crowd scenes.
3. **No GPU test.** Nemotron-3-Diarization and the ECAPA models are plain PyTorch but untested on gfx1201 (ROCm 7.x); `community-1` has a reported MIOpen LSTM failure on AMD (section 4.1). The CPU path is fast enough for these two stages; the separator is not.
4. **Separation is expensive and unproven.** About 16 times real time on the CPU (7.7), no GPU measurement, no evidence that it helps speaker embeddings; sung passages and effects need rules.
5. **Domain gap.** Old live-action films are not anime: stylised voices, non-verbal sounds, overlapping lines and loud effects are missing. The shared channel inflates same-film similarity (7.5), so thresholds from these clips must not be reused.
6. **Voice-actor limits.** Trained actors playing several roles confuse embeddings (section 3); `char` and `va` pull in different directions, and the right one depends on what the product calls a character. Characters with several voices (child and adult, transformed) may need two voice prints under one name.
7. **Short, shouted, whispered and overlapped lines** are the weakest cases (section 6); the workflow gives them cluster labels with a flag and never enrols them.
8. **Licences.** The training data of the anime model has an undocumented origin, the CN-Celeb and ModelScope terms are unverified, and the compatibility of CC-BY-4.0 and OpenMDW-1.1 weights with shipping inside a GPL-3.0 repository is unconfirmed (section 4.3). Mitigation: download at setup time, keep the model behind an interface, store model name and version in every voice print.
9. **Privacy and consent.** Voice prints are biometric data of voice actors. Keep them local and deletable; later TTS from a reference clip needs the consent considerations already listed in local-ai-stack.md.
10. **Wrong merges drift the bank.** One wrong auto-accept adds a wrong exemplar; the rules of step 6 limit this, but the rate of founder corrections in the first real episodes must be watched.
11. **Carried over from the research:** the exact pyannote minimum segment length, and whether the `pyannote-community` mirror downloads without a token, remain unchecked.

## 11. Verdict

**NOT SUFFICIENT.** The measurement cannot show that within-episode speaker separation is reliable enough to build per-character voice profiles on. This is a lack of evidence, not a measured failure: the numbers that decide the question were not measured.

**Threshold.** Separation counts as reliable when, on labelled material from one episode, the DER is at most 25 % and the speaker-cluster purity (share of a cluster's speech time that belongs to its majority true speaker) is at least 85 %. A voice profile is the centroid of a cluster's segments, and the bank in section 9 only gets cleaner exemplars through founder confirmation. These values are chosen by this project, not taken from a source: with up to 15 % foreign speech in a cluster the centroid still follows the majority voice, and the founder's one-time naming and the margin rule can correct the rest; a DER above 25 % means that more than a quarter of the speech time is missing, false or misassigned. Both values need the truth labels that do not exist for these clips.

**What was measured, against the threshold:**

| Needed | Measured | Where | Counts as evidence? |
| --- | --- | --- | --- |
| DER | Not measurable: no clip has speaker labels | `docs/research/speaker-diarization.md:183` | No |
| Cluster purity | Not measurable, same reason; every "accuracy" is agreement with another system or with Nemotron's labels | `docs/research/speaker-diarization.md:183` | No |
| True speaker count | Unknown; Nemotron finds 4 / 3 / 2 / 5 speakers on the four clips, sherpa-onnx finds 1 to 17 depending on embedder and threshold | `docs/research/speaker-diarization.md:221-227` | No |
| One cue, one speaker | Nemotron 114 of 121 cues (94 %), sherpa-onnx 93 to 94 %; it does not tell the systems apart and the cues come from an unchecked `ja.srt` | `docs/research/speaker-diarization.md:233` | Weak; not purity |
| Agreement between systems | 42 % to 100 % of the compared frames; 100 % (ARI 1.00) on one clip with CAM++ (VoxCeleb), 42 % to 81 % with ResNet34-LM (VoxCeleb) | `docs/research/speaker-diarization.md:236-243` | No: two systems can agree and be wrong |
| Same against different speaker | Best AUC 0.917 and EER 15.0 % (ResNet34-LM CN-Celeb); anime `char` AUC 0.874, EER 19.6 %; the "truth" is Nemotron's labels | `docs/research/speaker-diarization.md:254-255` | No: it measures the embedder against the diarizer's own labels |
| Top-1 match against the label centroids | 94.0 % for `char` and ResNet34-LM CN-Celeb; the test is circular and optimistic (same clip, same channel, labels from Nemotron) | `docs/research/speaker-diarization.md:268-275` | No |

The 15.0 % EER and the 94 % values look like they pass the threshold, but they are not DER or purity: they are computed against the labels of the system under test, so a wrong cluster counts as right whenever the embedder follows it.

**Limits of the measurement:**

- **No labels.** Nobody has labelled speakers in any clip (`:183`).
- **No anime.** The four clips are live-action films from 1936 and 1937 with narrow-band optical sound; there is no licensed anime with speech in the set (`:184`). They do not show stylised voices, non-verbal sounds or modern anime mixing.
- **Few and short clips.** Four clips of 150 s, 118 segments (`:213`); no whole episode of about 24 minutes, so the offline mode, memory growth, chunked processing and label stability over a long episode are untested (`:323`, section 10 point 2).
- **CPU only.** No GPU access (`:185`); ROCm on gfx1201 and CUDA were not run.
- **pyannote `community-1` not run** (`:186`); the fallback has no measured quality.
- **Shared recording channel.** Same-film similarity is inflated by the channel (`:260`), so thresholds from these clips do not carry over.
- **Vocal stem inconclusive** (eight segments, `:309`).
- **Machine-made references.** `ja.srt` is unchecked (`:233`).

**What is missing before the verdict can change.** Speaker labels by hand for two or three real anime episodes (one with music over speech, one with many speakers, one with shouting or whispering), as already named in section 10 point 1. On them: DER and purity per episode for Nemotron, sherpa-onnx and `community-1`, character accuracy of the matching with a leave-one-out test against the labels (not against a system), and the share of questions asked. The verdict is SUFFICIENT only if DER is at most 25 % and purity at least 85 % in every one of those episodes; a licensed anime with speech must first be found for that.

## Sources

All accessed 2026-12-02.

1. PyPI JSON API: [pyannote-audio](https://pypi.org/pypi/pyannote-audio/json), [nemo-toolkit](https://pypi.org/pypi/nemo-toolkit/json), [speechbrain](https://pypi.org/pypi/speechbrain/json), [sherpa-onnx](https://pypi.org/pypi/sherpa-onnx/json), [senko](https://pypi.org/pypi/senko/json), [anime-speaker-embedding](https://pypi.org/pypi/anime-speaker-embedding/json), [funasr](https://pypi.org/pypi/funasr/json), [onnxruntime](https://pypi.org/pypi/onnxruntime/json), [wespeakerruntime](https://pypi.org/pypi/wespeakerruntime/json); `wespeaker`, `3d-speaker` and `diarizen` return 404
2. [Hugging Face Transformers v5.24.1 documentation source: Nemotron 3 Diarization](https://github.com/huggingface/transformers/blob/v5.24.1/docs/source/en/model_doc/nemotron3_diarization.md)
3. [transformers v5.24.1 model directory](https://github.com/huggingface/transformers/tree/v5.24.1/src/transformers/models/nemotron3_diarization)
4. [sherpa-onnx repository](https://github.com/k2-fsa/sherpa-onnx) and [diarization example](https://github.com/k2-fsa/sherpa-onnx/blob/master/python-api-examples/offline-speaker-diarization.py)
5. [torchcodec README](https://github.com/meta-pytorch/torchcodec) (compatibility table) and [PyPI](https://pypi.org/pypi/torchcodec/json)
6. Hugging Face API metadata: [Nemotron-3-Diarization](https://huggingface.co/nvidia/Nemotron-3-Diarization), [ONNX port](https://huggingface.co/onnx-community/Nemotron-3-Diarization-ONNX), [community-1](https://huggingface.co/pyannote/speaker-diarization-community-1), [mirror](https://huggingface.co/pyannote-community/speaker-diarization-community-1), [3.1](https://huggingface.co/pyannote/speaker-diarization-3.1), [segmentation-3.0](https://huggingface.co/pyannote/segmentation-3.0), [WeSpeaker ResNet34-LM](https://huggingface.co/pyannote/wespeaker-voxceleb-resnet34-LM), [Reverb v2](https://huggingface.co/Revai/reverb-diarization-v2), [DiariZen](https://huggingface.co/BUT-FIT/diarizen-wavlm-large-s80-md-v2)
7. [Nemotron-3-Diarization model card](https://huggingface.co/nvidia/Nemotron-3-Diarization/blob/main/README.md)
8. [Nemotron 3 Diarization paper](https://arxiv.org/abs/2611.12246) (abstract not read separately; cited through the model card)
9. [Streaming Sortformer 4spk v2 card](https://huggingface.co/nvidia/diar_streaming_sortformer_4spk-v2) and [paper](https://arxiv.org/abs/2507.18446)
10. [Sortformer 4spk v1 card](https://huggingface.co/nvidia/diar_sortformer_4spk-v1) and [paper](https://arxiv.org/abs/2409.06656)
11. [pyannote-audio README with benchmark](https://github.com/pyannote/pyannote-audio) (benchmark updated 2025-09)
12. [pyannote-audio CHANGELOG](https://github.com/pyannote/pyannote-audio/blob/develop/CHANGELOG.md) (4.0.0: VBx, exclusive diarization, offline use; 4.1.0 and 4.1.1 release notes)
13. [DiariZen README](https://github.com/BUTSpeechFIT/DiariZen)
14. [sherpa-onnx releases: speaker-segmentation-models](https://github.com/k2-fsa/sherpa-onnx/releases/tag/speaker-segmentation-models) and [speaker-recongition-models](https://github.com/k2-fsa/sherpa-onnx/releases/tag/speaker-recongition-models)
15. [pyannote-audio discussion: ROCm LSTM and ONNX/MIGraphX on gfx1201](https://github.com/pyannote/pyannote-audio/issues/1995) (comment of 2026-04-18, self-reported)
16. [3D-Speaker README](https://github.com/modelscope/3D-Speaker)
17. [Senko README](https://github.com/narcotic-sh/senko)
18. [TitaNet-Large card](https://huggingface.co/nvidia/speakerverification_en_titanet_large)
19. [Benchmarking Diarization Models, ETH Zurich, 2025-09-30](https://arxiv.org/abs/2509.26177)
20. [Sommelier: Scalable Open Multi-turn Audio Pre-processing for Full-duplex Speech Language Models](https://arxiv.org/abs/2603.25750)
21. [Character-Centric Understanding of Animated Movies (CMD-AM), 2025-09-15](https://arxiv.org/abs/2509.12204)
22. WeSpeaker: [README](https://github.com/wenet-e2e/wespeaker), [VoxCeleb results](https://github.com/wenet-e2e/wespeaker/blob/master/examples/voxceleb/v2/README.md), [pretrained models](https://github.com/wenet-e2e/wespeaker/blob/master/docs/pretrained.md)
23. [SpeechBrain ECAPA-TDNN card](https://huggingface.co/speechbrain/spkrec-ecapa-voxceleb)
24. [Anime speaker embedding card (`char`)](https://huggingface.co/litagin/anime_speaker_embedding_ecapa_tdnn_groupnorm), [`va` variant](https://huggingface.co/litagin/anime_speaker_embedding_by_va_ecapa_tdnn_groupnorm), [ONNX conversion](https://huggingface.co/aloxaf/anime-speaker-embedding-char-onnx) and [repository](https://github.com/litagin02/anime_speaker_embedding)
25. [A Geometry-Limited Identification Floor and Its Consequences for Voice-Clone Attribution in Professional Voice Actors, 2026-07-17](https://arxiv.org/abs/2607.15694)
26. NeMo Speech repository searches: [ROCm autocast pull request](https://github.com/NVIDIA-NeMo/Speech/pull/15921) and [TDT decoder without libcuda](https://github.com/NVIDIA-NeMo/Speech/issues/15905)
27. [pyannote-audio: ROCm/AMD GPU LSTM dropout MIOpen failure](https://github.com/pyannote/pyannote-audio/issues/1995)
28. sherpa-onnx pull requests: [ROCm execution provider](https://github.com/k2-fsa/sherpa-onnx/pull/2370), [earlier ROCm attempt](https://github.com/k2-fsa/sherpa-onnx/pull/1110), [Vulkan provider](https://github.com/k2-fsa/sherpa-onnx/pull/4261)
29. [SpeechBrain issue: cuDNN benchmark default on ROCm](https://github.com/speechbrain/speechbrain/issues/2552)
30. [pyannote-audio `core/io.py`](https://github.com/pyannote/pyannote-audio/blob/develop/src/pyannote/audio/core/io.py) and [`speaker_diarization.py`](https://github.com/pyannote/pyannote-audio/blob/develop/src/pyannote/audio/pipelines/speaker_diarization.py)
31. [Apache License v2.0 and GPL compatibility](https://www.apache.org/licenses/GPL-compatibility.html), seen in a search result only (page not fetched)
32. [GNU: license compatibility and relicensing](https://www.gnu.org/licenses/license-compatibility.en.html) and [license list](https://www.gnu.org/licenses/license-list.html), seen in search results only
33. [OpenMDW License Agreement 1.1](https://github.com/OpenMDW/OpenMDW/blob/main/1.1/LICENSE.OpenMDW-1.1) and [FAQ](https://github.com/OpenMDW/OpenMDW/blob/main/FAQ.md)
34. [A Framework for Robust Speaker Verification in Highly Noisy Environments Leveraging Both Noisy and Enhanced Audio, 2025-08-26](https://arxiv.org/abs/2508.18913)
35. [UNet-Based Fusion and EMA Adaptation for Noise-Robust Speaker Recognition, 2026-04-28](https://arxiv.org/abs/2604.25624)
36. [Benchmarking Speaker Embedders in the Sub-Second Regime for Real-Time Voice AI Agents, 2026-11-06](https://arxiv.org/abs/2611.09516)
37. [Separation Guided Speaker Diarization in Realistic Mismatched Conditions, 2021-07-06](https://arxiv.org/abs/2107.02357)
38. [Analysis of the BUT Diarization System for VoxConverse Challenge](https://arxiv.org/abs/2010.11718)
39. [Attention Back-end for Automatic Speaker Verification with Multiple Enrollment Utterances](https://arxiv.org/abs/2104.01541) and [Parameter-Free Attentive Scoring for Speaker Verification](https://arxiv.org/abs/2203.05642)
40. [The SJTU X-LANCE Lab System for CNSRC 2022](https://arxiv.org/abs/2206.11699) (embedding versus score averaging); statements on calibration were read in search summaries only
41. [Short utterance compensation in speaker verification via cosine-based teacher-student learning](https://arxiv.org/abs/1810.10884), figure from a search summary
42. [Shouted Speech Compensation for Speaker Verification Robust to Vocal Effort Conditions, 2020-08-06](https://arxiv.org/abs/2008.02487)
43. [Improved Vocal Effort Transfer Vector Estimation for Vocal Effort-Robust Speaker Verification, 2023-05-03](https://arxiv.org/abs/2305.02147)
44. Zaragoza University thesis on shouted and whispered speech, [full text](https://zaguan.unizar.es/record/148274/files/texto_completo.pdf), seen in a search result only
45. [Enhancing Speaker Verification with Whispered Speech via Post-Processing, 2026-04-22](https://arxiv.org/abs/2604.20229)
46. [Music-Source-Separation-Training release v.1.0.3 (BandIt Plus checkpoint and config)](https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/tag/v.1.0.3)
