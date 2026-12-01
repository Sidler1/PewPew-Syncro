# Local AI stack: ASR, JA -> DE translation, TTS and voice separation

State as of 2026-12-01. All sources were accessed on 2026-12-01 (see [Sources](#sources)).
Items marked **unverified** could not be confirmed from a primary source.

## Summary

| Stage | Chosen | Version (release date) | AMD RX 9070 (gfx1201, Linux) | NVIDIA |
| --- | --- | --- | --- | --- |
| Audio decode/encode | ffmpeg binary from `imageio-ffmpeg` | 0.8.2 (2026-11-27) | CPU only | CPU only |
| ASR | `openai/whisper-large-v3` fp16 via `transformers`, Silero VAD first | transformers 5.24.1 (2026-11-24), torch 2.15.0 (2026-10-28), silero-vad 6.3 (2026-11-23) | PyTorch ROCm wheel (`rocm7.14` index), runtime from pip; gfx1201 is "release ready" upstream, **no hardware run yet** | cu132 wheels, driver only |
| Translation | Ollama `translategemma:12b` (alternatives `gemma4:12b`, `qwen3:14b`) | Ollama 0.40.19 (2026-11-26), client `ollama` 0.6.3 (2026-09-29) | gfx1200/gfx1201 officially listed; several open issues (3.3) | CUDA, no known issues for these tags |
| Voice removal (keep music and effects) | BandIt Plus (speech/music/effects) via `msst`; fallback Demucs `htdemucs_ft` | checkpoint 2023-12-18, `msst` 0.1.0 (2026-09-09), `demucs` 4.1.0 (2026-07-11) | Pure PyTorch, same wheel as ASR. Avoid ONNX models and `audio-separator` 0.49.1 (ROCm support unmerged) | Same PyTorch wheel |
| TTS (German, cloning) | Qwen3-TTS-12Hz-1.7B-Base in its own uv environment; fallback XTTS-v2 | `qwen-tts` 0.1.1 (2026-02-06), `coqui-tts` 0.28.0 (2026-10-19) | No RDNA4 run reported; use SDPA, not flash-attn | README documents CUDA only; flash-attn optional |

Install: `uv` with mutually exclusive `rocm`, `cuda` and `cpu` extras (section 6). The Ollama server and the model weights are not pip packages; section 7 defines the startup checks.

Why `transformers` and not the faster ASR engines: it is the only ASR option that installs on **both** vendors purely through `uv` (PyTorch wheel indexes). The faster engines need an out-of-band install on AMD (see 1.3).

## 1. Speech recognition

### 1.1 Versions

| Package | Version | Released | Note |
| --- | --- | --- | --- |
| `transformers` | 5.24.1 | 2026-11-24 | Python >= 3.11 [1] |
| `torch` | 2.15.0 | 2026-10-28 | ROCm wheels on `rocm7.14` and `rocm10.0` indexes, CUDA wheels on `cu132` (no 2.15.0 on `cu130`) [1][17][37] |
| `faster-whisper` | 1.2.1 | 2025-10-31 | No release for 13 months [1][2] |
| `ctranslate2` | 4.9.1 | 2026-11-22 | PyPI wheels are CUDA/CPU; ROCm wheels only on GitHub [1][3] |
| whisper.cpp | v1.9.6 | 2026-11-23 | C++ project, built from source [4] |
| `openai-whisper` | 20250625 | 2025-06-26 | Reference implementation, no release for 17 months [1][5] |
| `whisperx` | 3.8.6 | 2026-05-25 | faster-whisper + alignment + diarization [1][6] |
| `silero-vad` | 6.3 | 2026-11-23 | [1] |
| `pywhispercpp` | 1.5.1 | 2026-08-22 | Community binding for whisper.cpp [1] |

Models: `openai/whisper-large-v3` (1.55B params, released 2023-11-06 [11]) and `openai/whisper-large-v3-turbo` (809M params, decoder cut from 32 to 4 layers, MIT [12]). Kotoba-Whisper v2.2 is 0.8B params, Apache-2.0, distilled from large-v3 [13].

### 1.2 Japanese quality

Only one recent, runtime-controlled benchmark was found (FLEURS ja, 650 utterances, NVIDIA L40S, greedy decoding, normalized CER = NFKC, no whitespace or punctuation; article dated 2026-09-01) [14]:

| Model | Normalized CER | Raw CER | Max VRAM (batch 64) | Throughput (audio h / h) |
| --- | --- | --- | --- | --- |
| Whisper large-v3 | **4.49 %** | 7.51 % | 20.1 GiB | 129.6 |
| Whisper large-v3-turbo | 4.81 % | 8.15 % | 11.1 GiB | 210.3 |
| Parakeet TDT 0.6B Japanese | 5.94 % | 9.41 % | 5.5 GiB | 2482 |
| Kotoba-Whisper v2.2 | 6.92 % | 12.27 % | 6.5 GiB | 457 |
| ReazonSpeech K2 v2 | 9.40 % | 15.01 % | 22.1 GiB | 309 |

Large-v3 and turbo ran via faster-whisper 1.2.1 / CTranslate2 4.8.1; Kotoba ran via plain Transformers. FLEURS is clean read speech, so it says little about noisy or conversational audio.

- **large-v3 vs turbo:** turbo is 0.32 points worse and about 1.6x faster. Both fit 16 GB easily at small batch sizes (the 20 GiB peak above is for batch 64).
- **Kotoba-Whisper:** its own card claims lower CER than large-v3 on the ReazonSpeech held-out set (v2.0: 11.6 vs 14.9) but higher on CommonVoice 8 and JSUT (9.2 vs 8.5, 8.4 vs 7.1) [15]. Verdict: domain-dependent (TV/conversational Japanese), not a general default. It is a drop-in model id with the Transformers API, so it can be offered as a model option. v2.2 adds diarization and punctuation only through its custom pipeline (`pyannote` terms and a Hugging Face token needed) [13].
- **Parakeet:** much faster and VRAM-light, but NVIDIA NeMo-based; whisper.cpp added Parakeet support in v1.9.0 (2026-06-17) [4]. Not recommended now: worse CER than large-v3 here and a different tooling path. Revisit if speed matters more than accuracy.
- **Hallucination:** large-v3 hallucinates and repeats more than v2 on silence and music-only sections; Japanese reports concentrate there [16]. Mitigation that all engines share: cut silence with VAD first, disable conditioning on previous text, and use the compression-ratio / log-prob / no-speech thresholds with temperature fallback [9][10]. No Japanese-specific repetition rates were found in the sources (the benchmark tracks "unnatural repetition" but does not publish counts [14]).

### 1.3 Engine comparison

| Engine | Timestamps for .srt | Strengths | Weaknesses |
| --- | --- | --- | --- |
| **transformers Whisper** | Segment timestamps via `return_timestamps=True`; word timestamps via `return_timestamps="word"` in the ASR pipeline (cross-attention based; Whisper is accepted, only `"char"` is rejected in the pipeline source) [9][10] | One PyTorch stack for CUDA and ROCm via `uv` indexes; any HF Whisper checkpoint (large-v3, turbo, Kotoba); long-form temperature fallback and thresholds | Slower than CTranslate2; `chunk_length_s` is flagged "very experimental" for seq2seq, so use sequential long-form on VAD segments |
| faster-whisper + CTranslate2 | `word_timestamps=True`, built-in Silero VAD (`vad_filter`), `BatchedInferencePipeline` [7] | Fastest and most mature on NVIDIA (CUDA 12, cuDNN 9) | ROCm wheels not on PyPI/uv; gfx1201 crash reports (3.2) |
| whisper.cpp | `-osrt`, `-ml 1` word-level (experimental), `-sow`, `--vad`, `-dtw` [4][8] | Native CUDA, HIP and Vulkan; GGML quantization; large-v3-turbo supported | Source build (no GPU wheel on PyPI), so it conflicts with the uv-only install rule |
| openai-whisper | `word_timestamps=True` | Reference behaviour | Slowest; stale releases; no VAD |
| WhisperX | Forced alignment (wav2vec2) for tighter word times | Better word times, diarization | Built on faster-whisper (same ROCm limits); extra heavy dependencies; Japanese alignment model quality not verified |

**Recommendation: `transformers` 5.24.1 + `torch` 2.15.0, model `openai/whisper-large-v3`, fp16.**

1. **Installable with uv on both vendors.** PyTorch ROCm wheels pull the ROCm runtime as the `rocm` pip package and the CUDA wheels bring their CUDA libraries, so only the kernel driver is needed on the system [37][38]. CTranslate2 has no ROCm wheel on PyPI, and whisper.cpp needs a compiler toolchain.
2. **Best measured Japanese CER** of the practical choices [14]; the model id can be swapped to turbo or Kotoba without code changes.
3. **Timestamps sufficient for .srt:** segment timestamps for cues, word timestamps for re-splitting long cues. Japanese has no spaces, so "words" are token groups; do not rely on them for fine splits.
4. **Trade-off accepted:** lower throughput than faster-whisper. If NVIDIA speed becomes a requirement, add faster-whisper 1.2.1 + `ctranslate2` 4.9.1 behind the same interface; it needs `nvidia-cublas-cu12` and `nvidia-cudnn-cu12==9.*` [7].

Pipeline suggestion: run `silero-vad` 6.3 first, transcribe each speech span with `condition_on_prev_tokens=False`, `compression_ratio_threshold=1.35`, `logprob_threshold=-1.0`, `no_speech_threshold` and a temperature fallback list [10], then add the span offset to the timestamps. Weights in fp16 are about 3.1 GB for large-v3 (1.55B x 2 B, derived), so ASR and the LLM do not need to be resident at once.

## 2. Translation via Ollama (JA -> DE)

Ollama server: v0.40.19, 2026-11-26 (v0.40.20-rc0 is a pre-release of 2026-11-28) [18]. Python client `ollama` 0.6.3, 2026-09-29 [1]. The server is a separate binary and cannot be installed with `uv`; the install guide must cover it.

No head-to-head JA -> DE benchmark of these models was found (WMT25 has a ja-de direction, but the snippets reachable did not show per-pair results for 12-14B models [19]). The ranking below rests on general translation benchmarks, language coverage and fit. Run a small in-house JA -> DE check (a few hundred cues, human or MetricX-style review) before fixing the default.

Sizes are the Ollama library download sizes; the library page does not state the quantization, the sizes match 4-bit weights (check with `ollama show <model>`) [20]. Explicit Q5_K_M tags were not verified. KV cache figures are computed from the model configs (fp16 cache) unless noted.

| Model (Ollama tag) | Size | Context | Licence | Fit on 16 GB |
| --- | --- | --- | --- | --- |
| `translategemma:12b` | 8.1 GB | 128K listed (card says 2K input context, see below) | Gemma Terms of Use [21] | 8.1 GB + under about 1.5 GB KV at 4K (assumes Gemma 3 12B geometry, **unverified**: 48 layers, 8 KV heads, head dim 256; config is gated) |
| `gemma4:12b` | 7.7-8.0 GB | 256K | Apache-2.0 [22] | 40 sliding layers (window 1024, 8 KV heads, head dim 256) + 8 global layers (1 KV head, head dim 512): about 0.85 GiB KV at 32K |
| `qwen3:14b` | 9.3 GB | 40K on Ollama (32K native) | Apache-2.0 [23] | 40 layers, 8 KV heads, head dim 128 = 160 KiB/token: 0.6 GiB at 4K, 2.5 GiB at 16K, 5 GiB at 32K. About 12 GB at 16K context |

1. **`translategemma:12b` (primary).** Gemma 3 fine-tuned for translation with SFT + RL (technical report 2026-01-13 [21]); 55 languages including `ja` and `de`; WMT24++ MetricX 3.60 and COMET 83.5, WMT25 MQM 7.94 at 12B (4B: 5.32 / 81.6; 27B: 3.09 / 84.4 / 5.86) [21]. Purpose-built, short and consistent output. The HF card states 2K total input context, so keep each request under about 1.5K tokens although Ollama lists 128K. Gated licence: Gemma Terms of Use.
2. **`gemma4:12b`.** Newest general model that fits comfortably, with long context and a very small KV cache; Apache-2.0 (the least restrictive licence of the two Gemma options). Neither the Ollama page nor the card section read states Japanese or German coverage explicitly, so quality for JA -> DE is **unverified**. Ollama had a Gemma 4 + gfx1201 + high-context runner crash (closed 2026-04-07) [24]; keep `num_ctx` moderate.
3. **`qwen3:14b`.** Best-established general multilingual model at this size ("100+ languages and dialects" [23]); Apache-2.0; mature in Ollama. Largest weights and KV of the three. It is a thinking model: send `think: false` for translation. Watch-list: `qwen3.5:9b` (6.6 GB, 256K, Apache-2.0, 201 languages, hybrid attention so about 32 KiB KV/token [22][23]), but it had several Ollama ROCm/Vulkan failures on RDNA4 in 2026 (3.3).

Not recommended: `gemma4:26b` / `gemma4:31b` and `qwen3.5:27b` (16-20 GB, do not fit with KV cache), 4B models (weak on honorifics and word order).

### Prompting and chunking for subtitles

- **Unit:** translate whole sentences or short passages, not single cues. Japanese is verb-final and often drops subjects; German needs the subject and the verb position. Send a window of about 10-30 cues (under about 1.5K tokens) and re-split afterwards. Include the previous 2-3 cues as read-only context.
- **Structure:** number the cues and require the same count back. For models that follow JSON schemas (`gemma4`, `qwen3`) use Ollama's `format` field with a schema, for example an array of `{id, text}` [25]. For TranslateGemma use its fixed template with numbered lines and a parser.
- **TranslateGemma template** (one user message, no system role, the two blank lines are required) [25]:
  `You are a professional Japanese (ja) to German (de) translator. Your goal is to accurately convey the meaning and nuances of the original Japanese text while adhering to German grammar, vocabulary, and cultural sensitivities.` / `Produce only the German translation, without any additional explanations or commentary. Please translate the following Japanese text into German:` followed by two blank lines and the text. Use the exact wording from the Ollama page.
- **Settings:** `temperature` 0 to 0.2, `think: false`, explicit `options.num_ctx` (Ollama default is 4096 [26]), `OLLAMA_FLASH_ATTENTION=1` with `OLLAMA_KV_CACHE_TYPE=q8_0` to halve KV memory where longer windows are needed.
- **Style rules in the prompt:** fixed addressing form (du or Sie), keep names and a glossary, no explanations, keep line length (about 42 characters per line, two lines, reading speed) as a post-check, not a translation constraint.
- **Validation:** check cue count and non-empty text, retry once with a smaller window, then fall back to per-cue translation. ASR hallucinations (repeated phrases) should be dropped before translation.
- **Latency:** keep-alive is 5 minutes by default [26]; set `keep_alive` per request and unload the model before ASR if VRAM is tight.

## 3. GPU support

### 3.1 ROCm versions and AMD baseline

| ROCm release | Date |
| --- | --- |
| ROCm Core SDK 10.2.0 | 2026-11-18 |
| 10.1.0 | 2026-10-05 |
| 7.14.1 | 2026-08-31 |
| 10.0.0 | 2026-08-26 |
| 7.14.0 | 2026-07-15 |
| 7.2.4 (last 7.2.x) | 2026-05-29 |
| 7.2.0 | 2026-01-23 |

Source: [27]. RX 9070 / 9070 XT / 9070 GRE (gfx1201) are listed as supported in the ROCm 10.2 compatibility matrix and in the ROCm 7.2.1 Radeon matrix [28][29]. Supported Linux for Radeon in the 7.x pages: Ubuntu 24.04.4 (kernel 6.8 GA / 6.17 HWE), Ubuntu 22.04.5, RHEL 10.1, RHEL 9.7; the 10.2 matrix lists Ubuntu 26.04.1, 24.04.5 (HWE 7.0), 22.04.5, RHEL 10.3 and 9.9, amdgpu driver 31.70.0 / 31.60.0 [28]. Neither page names RDNA4-specific known issues in the portions read (the ROCm 10.2 known-issues section was only partly read). The system ROCm userland is only needed by the ROCm CTranslate2 wheel and whisper.cpp HIP builds; PyTorch ROCm wheels (2.14 and later) install the runtime as pip packages [37], and Ollama bundles its own.

### 3.2 ASR stage

| Engine | AMD ROCm (RX 9070, gfx1201, Linux) | NVIDIA CUDA |
| --- | --- | --- |
| **torch 2.15.0 + transformers 5.24.1** | `https://download.pytorch.org/whl/rocm7.14` carries torch 2.15.0, 2.14.1, 2.14.0 (cp312, manylinux_2_28); `rocm10.0` carries only 2.15.0; `rocm7.2` stops at 2.14.1 and `rocm10.1` has no 2.x wheels [17][37]. The wheel requires `rocm[device-all,libraries]==7.14.*` and `triton-rocm~=3.9.0` [37]. gfx1201 is "release ready" in TheRock's GPU table, which does not prove a working runtime [38]; the 2.15 release blog names no gfx targets [37]. **Unverified on hardware**: smoke-test `torch.cuda.get_device_properties(0).gcnArchName` and one Whisper run. AMD's own wheels (torch 2.9.1+rocm7.2.1, Python 3.12, `repo.radeon.com`) remain the vendor-tested fallback; AMD says pytorch.org ROCm wheels are "not tested extensively by AMD" [29]. | `cu132` carries torch 2.15.0 (cp312); `cu130` stops at 2.14.1 [37]. Needs only the NVIDIA driver; the minimum driver for CUDA 13.2 wheels was not found (**unverified**). |
| faster-whisper 1.2.1 + CTranslate2 4.9.1 | ROCm support since 4.7.0 (2026-02-03) [3]. Wheels only as GitHub release asset `rocm-python-wheels-Linux.zip` (277 MB, built against ROCm 7.2, system ROCm libs required), not installable by `uv` from an index [3]. The build script targets gfx1030-1035, 1100-1103, 1150/1151 and **gfx1200/gfx1201** [31]; the hardware doc still says "RDNA 2 and RDNA 3" [32]. Open issue: RX 9070 XT crash "Memory access fault" with 4.7.1 (ROCm 7.2.0), worked around by `CT2_CUDA_ALLOCATOR=cub_caching` [33]; that allocator is the HIP default since 4.8.4 (2026-10-25) [3], but a 4.8.2 user still needed the variable on another stack [34] and the crash report is still open. Root cause hypothesis: LLVM pass bug on gfx1201 [33], unconfirmed. | PyPI `ctranslate2` wheels need CUDA 12 + cuDNN 9 (`nvidia-cublas-cu12`, `nvidia-cudnn-cu12==9.*`) [7]. 4.9.1 added Blackwell targets to CUDA 12 builds [3]. |
| whisper.cpp v1.9.6 | `cmake -B build -DGGML_HIP=1 -DAMDGPU_TARGETS="gfx1201"` is the README example [4]; `main-rocm` Docker image added 2026-08-24 [4]. Vulkan: `-DGGML_VULKAN=1`. One RX 9070 XT Vulkan crash (Windows, `amdvlk`, flash attention) closed as stale 2026-09-06 [4]. Third-party benchmark: ROCm 6.2 / 6.4.4 hang after model load, ROCm 7.2+ advised (**secondary source**) [35]. Needs a source build. | `-DGGML_CUDA=1`, source build. |

### 3.3 Translation stage (Ollama)

| | AMD ROCm (RX 9070, gfx1201, Linux) | NVIDIA CUDA |
| --- | --- | --- |
| Support | The Ollama GPU doc lists RX 9070 XT, 9070, 9070 GRE, 9060 (XT) (targets gfx1200, gfx1201) on Linux with "AMD ROCm v7 driver"; ROCm was updated to 7.2 on 2026-03-09 [26][36]. The release asset `ollama-linux-amd64-rocm.tar.zst` (1010 MB) bundles the ROCm libraries [18]. | Supported through CUDA; known driver quirk: reload `nvidia_uvm` when GPU discovery falls back to CPU [26]. |
| Known issues | Open: partial-offload segfault on RX 9070 (opened 2026-05-21), ROCm performance regression on gfx1201 between 0.24 and 0.30.6 (reported on Windows, 2026-06-08), missing `TensileLibrary_lazy_gfx1200.dat` for a qwen3.x model (2026-08-15), MoE crash on mixed gfx1200 + gfx1201 cards (2026-09-01). Closed in 2026: ROCm init failure on RX 9070 XT, RDNA4 detected as CPU only, Gemma 4 high-context crash, qwen3.5 `invalid device function` [24]. Mitigation: dense 12-14B models, moderate `num_ctx`, test the exact tag on the target card, keep Vulkan as a fallback (Ollama has a Vulkan backend; qwen3.5 Vulkan failures were closed 2026-03-02 and 2026-07-03). | None specific to the recommended models found. |

AMD note: PyTorch (ROCm 7.14 or 10.0 runtime from pip) and Ollama (own bundled ROCm, 7.2 as of its 2026-03-09 update) each bring their own userland; only the amdgpu kernel driver is shared. Ollama's docs name only "ROCm v7", so compatibility with a ROCm 10.x driver stack is **unverified**. Pin the amdgpu driver/kernel to the versions in the compatibility matrix and re-test after an upgrade.

## 4. Text-to-speech (German, natural, voice cloning)

Later pipeline stage: the translated German text is spoken in a voice matched to the original speaker. No independent German naturalness benchmark (MOS or listening test) was found; the numbers below are the projects' own. The decision between the top candidates needs a listening test with a German native speaker on about 10 clips, including cross-lingual cloning (Japanese reference voice, German output), which may carry an accent over (stated for OmniVoice, not checked for the others [44]).

| Candidate | Version (date) | German | Cloning | Licence (code / weights) | Memory | Verdict |
| --- | --- | --- | --- | --- | --- | --- |
| **Qwen3-TTS 12Hz 1.7B-Base** (0.6B-Base is the light variant) | `qwen-tts` 0.1.1 (2026-02-06); models announced 2026-01-22 [42][53] | Yes (10 languages) | 3 s reference plus transcript (`x_vector_only_mode` without transcript, lower quality) | Apache-2.0 / Apache-2.0 | BF16, "2B params" card, about 4 GB weights (derived); no vendor VRAM figure | **Primary** |
| XTTS-v2 via `coqui-tts` | 0.28.0 (2026-10-19) [43][53] | Yes (17 languages) | 6 s clip | MPL-2.0 / Coqui Public Model License (check its terms before commercial use) | not stated | Fallback: maintained fork of an older model; the card gives no quality metric [43] |
| Voxtral-4B-TTS-2603 (Mistral) | 2026-03-26 [44] | Yes (9 languages) | 3-5 s | Weights CC BY-NC 4.0 | 4B BF16, about 8 GB (derived) | Only if non-commercial use is acceptable; runtime not checked; seen in search results only |
| Chatterbox Multilingual V3 (500M) | `chatterbox-tts` 0.1.7 (2026-03-26) [43][53] | Yes (23 languages) | reference clip | MIT | not stated | Rejected: "retired research, no longer maintained" since 2026-08; pins `torch==2.6.0`, `transformers==5.2.0`, `gradio==6.8.0` |
| F5-TTS | 1.2.0 (2026-11-26) [43][53] | Not documented | reference audio plus text | MIT / CC-BY-NC | not stated | Rejected: no German checkpoint documented |
| CosyVoice 3 (Fun-CosyVoice3-0.5B-2512) | model id suffix 2512 [45] | Yes (9 languages) | zero-shot, cross-lingual | Apache-2.0 | 0.5B | Watch-list: no PyPI package (conda, recursive clone, `requirements.txt`), conflicts with the uv rule; ROCm not stated |
| Fish Audio S2-Pro / Drama 3 | v3.0.0-beta (2026-10-13) [45] | not confirmed | 10-30 s | Fish Audio community/research licence | at least 24 GB / 48 GB | Rejected: does not fit 16 GB |
| OmniVoice | `omnivoice` 0.2.1 (2026-07-16) [44][53] | not verified | 3-10 s | Apache-2.0 / CC-BY-NC (per search result of the model card) | not stated | Rejected: German unverified, non-commercial weights |
| Kokoro 82M, Orpheus | 0.9.4 (2025-04-05), 0.1.0 (2025-03-17) [45][53] | not documented | none / not trained for it | Apache-2.0 | small | Rejected: no usable German cloning |

Qwen3-TTS own German results (project test set, not a standard benchmark) [42]: content-consistency WER 1.235 (1.7B-Base) and 1.089 (0.6B-Base) against ElevenLabs 0.572; speaker similarity 0.775 and 0.769 against ElevenLabs 0.614 and MiniMax 0.733. Reading: very good voice matching, intelligibility behind the commercial reference. The CustomVoice preset speakers have no German native speaker, so German output must come from cloning a reference.

**Recommendation:** Qwen3-TTS-12Hz-1.7B-Base in bf16 with `attn_implementation="sdpa"`, one reusable clone prompt per speaker (`create_voice_clone_prompt`), reference clips of 10-30 s with a transcript. Keep XTTS-v2 as the fallback behind the same interface. The only permissive-licence candidate with documented German and cloning that fits 16 GB is Qwen3-TTS; Voxtral is the stronger-sounding alternative only if its non-commercial weights are acceptable.

Dependency isolation: `qwen-tts` 0.1.1 pins `transformers==4.57.3` and `accelerate==1.12.0` and depends on `gradio` [43]; the ASR stage pins `transformers` 5.24.1. They cannot share one environment, so the TTS stage runs as a separate uv project (section 6).

**GPU status**

| | AMD ROCm (RX 9070, gfx1201, Linux) | NVIDIA CUDA |
| --- | --- | --- |
| Qwen3-TTS | README documents CUDA only. FlashAttention 2 is optional and CUDA-only; the fine-tuning script hard-codes it and fails on ROCm (open issue, 2026-09-20). AMD reports: MI300X segmentation fault (closed 2026-09-21), 0.6B not generating on AMD Linux (closed 2026-01-30); no reported RDNA4 run [42]. **Unverified on gfx1201.** | Supported; FlashAttention 2 optional (bf16/fp16 only) [42] |
| XTTS-v2 / `coqui-tts` | Torch is not installed by the package; pick the ROCm build yourself; no RDNA4 report [43] | `cuda` extra |
| F5-TTS (reference) | README states RDNA 3.5 and RDNA 4 need ROCm 7.x (`torch==2.9.1+rocm7.2`); ROCm 6.x gives "invalid device function" [43] | Standard |

## 5. Voice separation (remove speech, keep music and effects)

Vocal-separation models (Demucs, BS-Roformer, Mel-Band Roformer, MDX) are trained on music: stem "vocals" versus the rest. Speech lands in the vocals stem, but so does sung material (anime openings and endings), and no source measured music or effects leaking into the vocal stem on non-music content [47][48]. Cinematic models trained on Divide and Remaster (DnR; speech, music, effects stems, CC BY 4.0 dataset [49]) predict the speech stem directly. Background = music + effects stems (or mix minus speech; compare both).

| Candidate | Version (date) | Result / quality | Licence (code / weights) | Memory | Verdict |
| --- | --- | --- | --- | --- | --- |
| **BandIt Plus** (DnR) via MSST | checkpoint `model_bandit_plus_dnr_sdr_11.47.chpt` 148 MB (release 2023-12-18); `msst` 0.1.0 (2026-09-09), MSST v1.0.24 (2026-11-30) [48][53] | DnR test SDR avg 11.50 (speech 15.64, music 9.18, effects 9.69) [48] | MIT (MSST), Apache-2.0 (Bandit code) / **weights unverified** | not stated | **Primary candidate** |
| Bandit v2 | weights on Zenodo [49] | Repository title refers to a multilingual DnR remaster; languages not checked | Apache-2.0 code / weights unverified | not stated | Evaluate against BandIt Plus on Japanese dialogue |
| TIGER-DnR (HF `JusperLee/TIGER-DnR`) | updated 2025-01-22 [49] | 4.22M params, SDR not read | not shown | tiny | Evaluate (cheap) |
| Demucs `htdemucs_ft` | `demucs` 4.1.0 (2026-07-11) [47] | 9.00 dB MUSDB; stems drums, bass, vocals, other | MIT / "not clear" per README | at least 3 GB, about 7 GB default | Fallback: music-trained |
| BS-Roformer / Mel-Band Roformer via `audio-separator` | 0.49.1 (2026-12-01) [46][53] | Vocals SDR 10.87 (BS-Roformer viperx) and 10.98 (Mel-Band) on a music set [48] | MIT / community weights, not stated | not stated | Fallback; ROCm unmerged (below) |

No result on anime audio was found for any candidate; **choose by listening test** on three clips (dialogue over music, dialogue over loud effects, a song with lyrics). Whether sung lyrics should also be removed is a product decision.

**GPU status**

| | AMD ROCm (RX 9070, gfx1201, Linux) | NVIDIA CUDA |
| --- | --- | --- |
| BandIt Plus, Demucs | Pure PyTorch, so they run on the same torch ROCm wheel as ASR; no gfx1201 report found. Demucs README has no AMD statement [47][48] | Standard PyTorch |
| `audio-separator` | An AMD ROCm pull request (opened 2026-10-08) is **still open**; the author reports gfx1201, ROCm 7.2, torch 2.14.0+rocm7.2, Roformer 20 s clip in about 7 s, 525 tests passed (self-reported) [46]. ONNX Runtime's ROCm provider was removed in 1.23; its MIGraphX provider has repo.radeon.com wheels for Python 3.10 and 3.12 and no gfx1201 statement [50]. The `[gpu]` extra installs `onnxruntime-gpu` (CUDA). Avoid `.onnx` MDX-Net models on AMD | `audio-separator[gpu]`; README names CUDA 11.8 and 12.2, which does not match CUDA 13 wheels (**unverified**) [46] |

Model weights are downloaded at first use: `audio-separator` from GitHub releases and the UVR repository with SHA-256 checks (default directory `/tmp/audio-separator-models/`), Demucs from Hugging Face, BandIt Plus from a GitHub release [46][47][48]. Section 7 handles this.

## 6. uv installation strategy

uv 0.13.10 (2026-11-24) [53]. The PyTorch guide requires uv 0.5.3 or later; its extras example covers `cpu` and `cu130` only, and its ROCm example is marker-based, so the layout below combines both documented mechanisms [30][39].

**Indexes** (all `explicit = true`, so only the packages named in `[tool.uv.sources]` come from them):

| Extra | Index URL | Carries (cp312, linux x86_64) |
| --- | --- | --- |
| `rocm` | `https://download.pytorch.org/whl/rocm7.14` | torch 2.15.0, 2.14.1; torchaudio 2.11.1 (`py3-none`); `triton-rocm` 3.9.0; `rocm` 7.14.1 [37] |
| `rocm` (alternative) | `https://download.pytorch.org/whl/rocm10.0` | torch 2.15.0 only; `rocm` 10.0.0 and 10.1.0 [37] |
| `cuda` | `https://download.pytorch.org/whl/cu132` (default CUDA of torch 2.15) | torch 2.15.0, 2.14.1; torchaudio 2.11.1 (`py3-none`) [37] |
| `cpu` | `https://download.pytorch.org/whl/cpu` | torch 2.15.0 availability not checked |

Notes:
- The `rocm` package is an sdist whose dependencies are evaluated at install time; it selects the per-GPU `rocm-sdk-device-gfx1201` wheels, while `torch` itself asks for `rocm[device-all,libraries]`, so all device wheels (about 50 MB each, `rocm-sdk-core` about 700 MB, figures from a gfx1100 example) are downloaded [38]. The wheels are linked from `download.pytorch.org` but hosted at `repo.amd.com` [38].
- CUDA 13 wheels: `cu130` stops at torch 2.14.1, so use `cu132` (or pin 2.14.1 on both extras). Older NVIDIA architectures and driver minimums were not checked.
- `torchaudio` 2.11.1 works with every later torch but is in maintenance; `torchaudio.load/save` now call TorchCodec, which needs system FFmpeg shared libraries and has no documented ROCm support [40][41]. Do file I/O with `soundfile` and the bundled ffmpeg instead, and do not depend on `torchaudio` loading.
- Python 3.12 only (`requires-python = ">=3.12,<3.13"`): every wheel above exists for cp312, and the MIGraphX wheels exist only for 3.10 and 3.12.
- Make `torch` a member of the accelerator extras only. A plain `uv sync` then installs no torch, and the startup check (section 7) tells the user to pick an extra. A torch dependency in the base list would pull the PyPI default (CUDA 13.2) onto AMD machines.
- CPU fallback: the `cpu` extra keeps the tool usable without a GPU; Whisper large-v3 and the 4 GB TTS model run, slowly. Ollama then also runs on the CPU, much slower. Treat it as a test mode, not a supported target.
- Conflicting stages: `uv` resolves conflicting extras separately and refuses to install both [39]. The TTS stage (transformers pin) lives in its own uv project `stages/tts` with its own lock and the same three extras, called as `uv run --project stages/tts --extra rocm ...`. A uv workspace is not enough, because workspaces share one lock. Alternative to test: `override-dependencies = ["transformers==5.24.1"]` in one project, which risks breaking `qwen-tts`.

Example (`pyproject.toml` of the main project; **not executed here**, because the sandbox cannot reach the PyTorch indexes; the first task of the core goal is `uv lock` on it):

```toml
[project]
name = "pewpew-syncro"
requires-python = ">=3.12,<3.13"
dependencies = [
  "transformers==5.24.1",
  "silero-vad==6.3",
  "ollama==0.6.3",
  "imageio-ffmpeg==0.8.2",
  "soundfile==0.14.0",
]

[project.optional-dependencies]
rocm = ["torch==2.15.0", "torchaudio==2.11.1", "triton-rocm~=3.9.0", "rocm[libraries,device-gfx1201]==7.14.*"]
cuda = ["torch==2.15.0", "torchaudio==2.11.1"]
cpu  = ["torch==2.15.0", "torchaudio==2.11.1"]

[tool.uv]
conflicts = [[{ extra = "rocm" }, { extra = "cuda" }, { extra = "cpu" }]]

[tool.uv.sources]
torch       = [{ index = "pytorch-rocm", extra = "rocm" }, { index = "pytorch-cuda", extra = "cuda" }, { index = "pytorch-cpu", extra = "cpu" }]
torchaudio  = [{ index = "pytorch-rocm", extra = "rocm" }, { index = "pytorch-cuda", extra = "cuda" }, { index = "pytorch-cpu", extra = "cpu" }]
triton-rocm = { index = "pytorch-rocm", extra = "rocm" }
rocm        = { index = "pytorch-rocm", extra = "rocm" }

[[tool.uv.index]]
name = "pytorch-rocm"
url = "https://download.pytorch.org/whl/rocm7.14"
explicit = true

[[tool.uv.index]]
name = "pytorch-cuda"
url = "https://download.pytorch.org/whl/cu132"
explicit = true

[[tool.uv.index]]
name = "pytorch-cpu"
url = "https://download.pytorch.org/whl/cpu"
explicit = true
```

Usage: `uv sync --extra rocm`, `uv sync --extra cuda` or `uv sync --extra cpu`. If resolution cannot find the `rocm-sdk-*` wheels, add them to `[tool.uv.sources]` with the same index.

## 7. Provisioning and startup checks

Goal: nothing is first reported missing in the middle of a run. All checks run once at startup, name the missing piece and give the exact fix.

| Component | Provided by | Startup check | Error text names |
| --- | --- | --- | --- |
| Accelerator build of torch | uv extra | `torch.version.hip` or `torch.version.cuda` set, `torch.cuda.is_available()`, device name and `gcnArchName`; compare with the chosen device | which extra is installed, which is needed, `uv sync --extra ...` |
| ffmpeg | `imageio-ffmpeg` 0.8.2 (2026-11-27): wheel bundles a static ffmpeg (linux x86_64 wheel 68 MB, glibc 2.28+) [51] | `imageio_ffmpeg.get_ffmpeg_exe()` (order: `IMAGEIO_FFMPEG_EXE`, bundled binary, conda, system; raises `RuntimeError`), then run `ffmpeg -version` and check the encoders and decoders the pipeline uses | the resolved path, or the `RuntimeError` text plus the override variable |
| Ollama server | external service: install script, manual `tar.zst` (plus the ROCm archive on AMD), systemd unit [52] | `shutil.which("ollama")`, then `GET /api/version` on `OLLAMA_HOST` (default `http://localhost:11434`) | not installed, or installed but not reachable; how to start it (`ollama serve`, `systemctl start ollama`) |
| Ollama model | `ollama pull` | `GET /api/tags`, exact name incl. tag; optional `POST /api/show` for details | the missing tag and `ollama pull <tag>`; or pull via `POST /api/pull` when the user passes an explicit flag |
| Model weights (Whisper, TTS, separation, Silero) | not pip packages: Hugging Face, GitHub releases, Zenodo | explicit fetch command with pinned revisions into a cache directory; at runtime set `HF_HUB_OFFLINE=1` and check the files exist | which file is missing and the fetch command |

Details:
- **ffmpeg:** `static-ffmpeg` 3.0 is rejected: its wheel is 7.9 kB and the binaries are downloaded on first use [51]. `imageio-ffmpeg` states BSD-2-Clause for the package; the ffmpeg version and the binary's own licence (GPL or LGPL build) are **not on the page**, which matters only for redistribution. The page does not mention `ffprobe`; read stream info via `ffmpeg -i` output or `soundfile`. A system ffmpeg is supported through `IMAGEIO_FFMPEG_EXE`. TorchCodec needs separate FFmpeg shared libraries [41], another reason not to use `torchaudio` I/O.
- **Ollama API:** `GET /api/version` returns `{"version": ...}`, `GET /api/tags` returns `{"models": [{"name", "size", "details"...}]}`, `POST /api/show` takes `{"model": ...}`, a missing model is HTTP 404 with `{"error": ...}` [52]. Compare `/api/version` with the tested minimum (0.40.19) and warn, not fail, when older. Ollama's `OLLAMA_HOST` handling was not on the pages read; verify the client library reads it.
- **Weights:** `audio-separator` and Demucs download on first use [46][47]; the fetch command must pre-populate those caches (`AUDIO_SEPARATOR_MODEL_DIR`) and the check must fail early if they are empty.

## 8. Risks and open points

1. **No hardware validation on gfx1201.** Every AMD statement for PyTorch, Qwen3-TTS, BandIt/Demucs and Whisper is "listed or reported elsewhere", not run on an RX 9070. Plan one smoke test per stage on the real card (device arch, ASR on a 60 s clip, TTS on a short sentence, separation on a 30 s clip).
2. **ROCm packaging is moving.** The uv guide still shows `rocm7.2`; torch 2.15.0 is on `rocm7.14` and `rocm10.0`; the `rocm` sdist resolves at install time; TheRock's own indexes (`stable.repo.amd.com`) are an alternative [38]. `uv lock` on the example is untested; pins may need a revision. Download size of all device wheels is unknown for gfx1201.
3. **Dependency conflicts between stages** (`qwen-tts` pins `transformers==4.57.3`; Chatterbox pins `torch==2.6.0`). Separate uv projects per conflicting stage, file-based hand-over between stages.
4. **Licences.** Gemma Terms of Use (TranslateGemma), CC BY-NC weights (Voxtral, F5-TTS, OmniVoice), Coqui Public Model License (XTTS-v2), unclear Demucs weights, unverified BandIt weights. Decide commercial or private use before fixing defaults. Voice cloning of real people needs consent; Chatterbox adds a watermark, Qwen3-TTS documents none.
5. **Quality is unmeasured for the actual use case:** German naturalness, JA -> DE translation quality of the three LLMs, speech removal on anime. Each needs a short listening or reading test before the default is fixed.
6. **Cross-lingual cloning** (Japanese reference, German output) may keep the source accent; reference clips must be clean speech without music, which needs the separation stage first.
7. **VRAM sequencing.** Stages run one after another; unload ASR, Ollama model (`keep_alive: 0`), TTS and separator models between stages on 16 GB.
8. **Ollama on AMD** has open RDNA4 issues (3.3); keep Vulkan or CPU as a documented fallback and test the exact model tag.
9. **CUDA 13 wheels:** minimum NVIDIA driver and supported GPU generations were not checked; `cu130` has no torch 2.15.0.
10. **Upstream health:** faster-whisper has had no release for 13 months; Chatterbox is retired; Qwen3-TTS has had no repository commit since 2026-03-17 [42]; `torchaudio` is in maintenance [40].
11. **Model downloads at runtime** from Hugging Face, GitHub and Zenodo conflict with "nothing missing at runtime"; solved only by the explicit fetch step and offline mode (section 7).

## Sources

All accessed 2026-12-01.

1. PyPI JSON API: [transformers](https://pypi.org/pypi/transformers/json), [torch](https://pypi.org/pypi/torch/json), [faster-whisper](https://pypi.org/pypi/faster-whisper/json), [ctranslate2](https://pypi.org/pypi/ctranslate2/json), [openai-whisper](https://pypi.org/pypi/openai-whisper/json), [whisperx](https://pypi.org/pypi/whisperx/json), [silero-vad](https://pypi.org/pypi/silero-vad/json), [pywhispercpp](https://pypi.org/pypi/pywhispercpp/json), [ollama](https://pypi.org/pypi/ollama/json)
2. [faster-whisper releases](https://github.com/SYSTRAN/faster-whisper/releases)
3. [CTranslate2 releases](https://github.com/OpenNMT/CTranslate2/releases) (v4.7.0, v4.8.4, v4.9.0, v4.9.1 notes)
4. [whisper.cpp releases](https://github.com/ggml-org/whisper.cpp/releases) and [README](https://github.com/ggml-org/whisper.cpp)
5. [openai/whisper releases](https://github.com/openai/whisper/releases) and [README](https://github.com/openai/whisper)
6. [WhisperX releases](https://github.com/m-bain/whisperX/releases)
7. [faster-whisper README](https://github.com/SYSTRAN/faster-whisper)
8. [whisper.cpp cli.cpp v1.9.6](https://github.com/ggml-org/whisper.cpp/blob/v1.9.6/examples/cli/cli.cpp)
9. [transformers ASR pipeline source v5.24.1](https://github.com/huggingface/transformers/blob/v5.24.1/src/transformers/pipelines/automatic_speech_recognition.py)
10. [transformers Whisper docs](https://huggingface.co/docs/transformers/model_doc/whisper)
11. [openai/whisper discussion: large-v3 release and feedback](https://github.com/openai/whisper/discussions/1762)
12. [openai/whisper-large-v3-turbo](https://huggingface.co/openai/whisper-large-v3-turbo)
13. [kotoba-whisper-v2.2](https://huggingface.co/kotoba-tech/kotoba-whisper-v2.2)
14. [Classmethod: Japanese ASR benchmark on L40S (2026-09-01)](https://dev.classmethod.jp/articles/japanese-asr-l40s-fleurs-benchmark/)
15. [kotoba-whisper-v2.0](https://huggingface.co/kotoba-tech/kotoba-whisper-v2.0)
16. Same as 11 (hallucination reports; the Japanese-specific comments were read through a summary and are weaker evidence)
17. [PyTorch ROCm 7.2 index: torch](https://download.pytorch.org/whl/rocm7.2/torch/) (superseded by 37 for the newest wheels)
18. [Ollama releases](https://github.com/ollama/ollama/releases) and [v0.40.19](https://github.com/ollama/ollama/releases/tag/v0.40.19)
19. [WMT25 preliminary ranking](https://arxiv.org/abs/2508.14909)
20. Ollama library: [translategemma](https://ollama.com/library/translategemma), [gemma4](https://ollama.com/library/gemma4), [qwen3.5](https://ollama.com/library/qwen3.5), [qwen3](https://ollama.com/library/qwen3), [gemma3](https://ollama.com/library/gemma3)
21. [TranslateGemma technical report](https://arxiv.org/abs/2601.09012) and [translategemma-12b-it model card](https://huggingface.co/google/translategemma-12b-it)
22. [Qwen3.5-9B config](https://huggingface.co/Qwen/Qwen3.5-9B/raw/main/config.json) and [gemma-4-12B-it config](https://huggingface.co/google/gemma-4-12B-it/raw/main/config.json)
23. [Qwen3-14B config](https://huggingface.co/Qwen/Qwen3-14B/raw/main/config.json)
24. Ollama issues: [gfx1201](https://github.com/ollama/ollama/issues?q=gfx1201), [9070](https://github.com/ollama/ollama/issues?q=9070)
25. [Ollama generate API](https://docs.ollama.com/api/generate) and the prompt template on [translategemma](https://ollama.com/library/translategemma)
26. [Ollama GPU doc](https://github.com/ollama/ollama/blob/main/docs/gpu.mdx) and [FAQ](https://github.com/ollama/ollama/blob/main/docs/faq.mdx)
27. [ROCm releases (TheRock)](https://github.com/ROCm/TheRock/releases) and [ROCm release notes](https://rocm.docs.amd.com/en/latest/about/release-notes.html)
28. [ROCm compatibility matrix](https://rocm.docs.amd.com/en/latest/compatibility/compatibility-matrix.html) and [system requirements](https://rocm.docs.amd.com/projects/install-on-linux/en/latest/reference/system-requirements.html)
29. [Radeon native Linux compatibility](https://rocm.docs.amd.com/projects/radeon-ryzen/en/latest/docs/compatibility/compatibilityrad/native_linux/native_linux_compatibility.html) and [install PyTorch](https://rocm.docs.amd.com/projects/radeon-ryzen/en/latest/docs/install/installrad/native_linux/install-pytorch.html)
30. [uv PyTorch integration guide](https://docs.astral.sh/uv/guides/integration/pytorch/)
31. [CTranslate2 ROCm wheel build script](https://github.com/OpenNMT/CTranslate2/blob/master/python/tools/prepare_build_environment_linux_rocm.sh)
32. [CTranslate2 hardware support](https://github.com/OpenNMT/CTranslate2/blob/master/docs/hardware_support.md) and [installation](https://github.com/OpenNMT/CTranslate2/blob/master/docs/installation.md)
33. [CTranslate2: gfx1201 / RX 9070 XT faster-whisper crash report](https://github.com/OpenNMT/CTranslate2/issues/2021)
34. [WhisperX discussion: CTranslate2 on ROCm](https://github.com/m-bain/whisperX/discussions/1364)
35. [whisper.cpp benchmarks (third party)](https://whylucian.github.io/softab/docker/whisper-cpp/BENCHMARKS.html), seen only in a search summary
36. [Ollama pull request: update ROCm to 7.2](https://github.com/ollama/ollama/pull/14391)
37. PyTorch wheel indexes: [rocm7.14 torch](https://download.pytorch.org/whl/rocm7.14/torch/), [rocm7.14 rocm](https://download.pytorch.org/whl/rocm7.14/rocm/), [rocm10.0 torch](https://download.pytorch.org/whl/rocm10.0/torch/), [cu132 torch](https://download.pytorch.org/whl/cu132/torch/), [cu130 torch](https://download.pytorch.org/whl/cu130/torch/), [PyTorch releases](https://github.com/pytorch/pytorch/releases) and [2.15 release blog](https://pytorch.org/blog/pytorch-2-15-release-blog/); wheel metadata read from the `.metadata` files of `torch-2.15.0+rocm7.14` and `torch-2.15.0+rocm10.0`
38. TheRock: [RELEASES.md](https://github.com/ROCm/TheRock/blob/main/RELEASES.md), [SUPPORTED_GPUS.md](https://github.com/ROCm/TheRock/blob/main/SUPPORTED_GPUS.md), [python packaging](https://github.com/ROCm/TheRock/blob/main/docs/packaging/python_packaging.md)
39. uv: [project configuration (conflicts)](https://docs.astral.sh/uv/concepts/projects/config/) and [resolution](https://docs.astral.sh/uv/concepts/resolution/)
40. [torchaudio README](https://github.com/pytorch/audio) and [releases](https://github.com/pytorch/audio/releases)
41. [torchcodec README](https://github.com/pytorch/torchcodec) and [releases](https://github.com/meta-pytorch/torchcodec/releases)
42. Qwen3-TTS: [README](https://github.com/QwenLM/Qwen3-TTS), [1.7B-Base card](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-Base), [0.6B-Base card](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-Base), issue searches [rocm](https://github.com/QwenLM/Qwen3-TTS/issues?q=rocm) and [AMD](https://github.com/QwenLM/Qwen3-TTS/issues?q=AMD), [pyproject](https://github.com/QwenLM/Qwen3-TTS/blob/main/pyproject.toml)
43. [Chatterbox README](https://github.com/resemble-ai/chatterbox) and [pyproject](https://github.com/resemble-ai/chatterbox/blob/master/pyproject.toml); [coqui-ai-TTS README](https://github.com/idiap/coqui-ai-TTS), [pyproject](https://github.com/idiap/coqui-ai-TTS/blob/dev/pyproject.toml) and [XTTS-v2 card](https://huggingface.co/coqui/XTTS-v2); [F5-TTS README](https://github.com/SWivid/F5-TTS) and [pyproject](https://github.com/SWivid/F5-TTS/blob/main/pyproject.toml)
44. [Voxtral-4B-TTS-2603 card](https://huggingface.co/mistralai/Voxtral-4B-TTS-2603) and [Mistral announcement](https://mistral.ai/news/voxtral-tts/), seen in search results only; [OmniVoice card](https://huggingface.co/k2-fsa/OmniVoice), seen in search results only
45. [Fish Speech](https://github.com/fishaudio/fish-speech) ([install](https://speech.fish.audio/install/)), [CosyVoice](https://github.com/FunAudioLLM/CosyVoice), [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M), [Orpheus-TTS](https://github.com/canopyai/Orpheus-TTS)
46. [python-audio-separator README](https://github.com/nomadkaraoke/python-audio-separator), [pyproject](https://github.com/nomadkaraoke/python-audio-separator/blob/main/pyproject.toml) and [ROCm pull request](https://github.com/nomadkaraoke/python-audio-separator/pull/311) (read partly through a summary)
47. [Demucs README](https://github.com/adefossez/demucs)
48. [Music-Source-Separation-Training](https://github.com/ZFTurbo/Music-Source-Separation-Training), [pretrained models list](https://github.com/ZFTurbo/Music-Source-Separation-Training/blob/main/docs/pretrained_models.md) and [BandIt Plus release](https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/tag/v.1.0.3)
49. [bandit](https://github.com/kwatcharasupat/bandit), [bandit-v2](https://github.com/kwatcharasupat/bandit-v2), [Divide and Remaster dataset](https://zenodo.org/records/6949108), [Hugging Face search "dnr"](https://huggingface.co/models?search=dnr)
50. ONNX Runtime: [execution providers](https://onnxruntime.ai/docs/execution-providers/), [ROCm](https://onnxruntime.ai/docs/execution-providers/ROCm-ExecutionProvider.html), [MIGraphX](https://onnxruntime.ai/docs/execution-providers/MIGraphX-ExecutionProvider.html)
51. [imageio-ffmpeg on PyPI](https://pypi.org/project/imageio-ffmpeg/) and [GitHub](https://github.com/imageio/imageio-ffmpeg); [static-ffmpeg on PyPI](https://pypi.org/project/static-ffmpeg/)
52. Ollama docs: [Linux install](https://docs.ollama.com/linux), [version](https://docs.ollama.com/api-reference/get-version), [tags](https://docs.ollama.com/api/tags), [show](https://docs.ollama.com/api-reference/show-model-details), [pull](https://docs.ollama.com/api/pull), [errors](https://docs.ollama.com/api/errors)
53. PyPI JSON API for the added packages: [qwen-tts](https://pypi.org/pypi/qwen-tts/json), [coqui-tts](https://pypi.org/pypi/coqui-tts/json), [f5-tts](https://pypi.org/pypi/f5-tts/json), [chatterbox-tts](https://pypi.org/pypi/chatterbox-tts/json), [omnivoice](https://pypi.org/pypi/omnivoice/json), [kokoro](https://pypi.org/pypi/kokoro/json), [orpheus-speech](https://pypi.org/pypi/orpheus-speech/json), [audio-separator](https://pypi.org/pypi/audio-separator/json), [demucs](https://pypi.org/pypi/demucs/json), [msst](https://pypi.org/pypi/msst/json), [imageio-ffmpeg](https://pypi.org/pypi/imageio-ffmpeg/json), [soundfile](https://pypi.org/pypi/soundfile/json), [uv](https://pypi.org/pypi/uv/json)
