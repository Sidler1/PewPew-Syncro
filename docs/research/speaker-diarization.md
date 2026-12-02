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
| Voice embedding | Evaluate three on the benchmark clips: **anime ECAPA-TDNN** (`char`/`va`, MIT), **CAM++** (3D-Speaker/WeSpeaker), **WeSpeaker ResNet34-LM** | SpeechBrain ECAPA-TDNN | Only the anime model is trained on Japanese acted voices, but it has no published metrics; the other two have the best open EER |
| Vocal separation first? | **No by default.** Diarize and embed the original mix, test the vocals stem as a variant | - | Enhancement and separation often hurt speaker embeddings (section 5) |

Nothing here was run on the target card or on anime audio. The ranking rests on published numbers for other data. Section 7 lists the check that decides it: label speakers in the benchmark clips and measure DER and character accuracy with each option.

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

- Vocal effort mismatch (shouted or whispered speech against normal enrolment) degrades verification for x-vector and ECAPA-type systems; compensation recovered 13.8 % relative EER for shouted speech in a 2020 study [42] and up to 19 % (shouted) and 52 % (second condition cut off in the summary read) in the journal version [44]; a 2023 ECAPA-TDNN with a WavLM front end beat the earlier method on shouted speech and was competitive on whispered speech [43]. A 2026 study of whispered speech reports 13.72 % EER for ECAPA-TDNN and 29.93 % for an x-vector system on all-versus-all trials, with normal-versus-whisper the hardest case [45].
- No result for diarization models on shouting or whispering was found. Whispering has no voicing, so pitch-based cues vanish and an embedding is likely to land far from the character's normal cluster.
- Practical rule: add shouted and whispered exemplars to the character bank where the film has them, keep per-line confidence, and send low-confidence lines to the neighbouring-turn rule or to manual review instead of forcing a label.

## 7. Recommendation and open points

1. **Diarization first choice:** Nemotron-3-Diarization through `transformers` 5.24.1, chunked for long files, because it needs no new dependency, has a permissive licence and the best published DER. Keep `community-1` behind the same interface for clips with more than 8 speakers and as the source of per-speaker embeddings; add the sherpa-onnx pipeline as the always-installable CPU path.
2. **Embedding:** choose between the anime ECAPA, CAM++ and WeSpeaker ResNet34-LM with a small labelled test; run all three as ONNX on CPU to avoid ROCm risk for this stage. The embedders are tiny, so CPU is enough.
3. **Check on the target card:** one smoke test per candidate on the RX 9070 (device arch, one 60 s clip), as for the other stages. `community-1` first needs the LSTM check described in 4.1.
4. **Build a small reference:** label speakers (who speaks when, character names) in the existing benchmark clips with Japanese speech. Without it nothing in this note can be tied to anime. Include one clip with music over speech, one with several speakers, and a shouting or whispering scene. The silent clip has no use here.
5. **Open points:** DER on anime for every option; Nemotron-3-Diarization on gfx1201; legality of the anime model's training data; licence compatibility of CC-BY-4.0 and OpenMDW weights with GPL-3.0; whether the `pyannote-community` mirror downloads without a token; the exact pyannote minimum segment length.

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
