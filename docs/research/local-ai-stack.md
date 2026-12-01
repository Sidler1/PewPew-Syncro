# Local AI stack: Japanese ASR and JA -> DE translation

State as of 2026-12-01. All sources were accessed on 2026-12-01 (see [Sources](#sources)).
Items marked **unverified** could not be confirmed from a primary source.

## Summary

| Stage | Recommendation |
| --- | --- |
| ASR | Hugging Face `transformers` Whisper (`openai/whisper-large-v3`, fp16) on PyTorch, with Silero VAD pre-segmentation. `large-v3-turbo` as the fast option. |
| Translation | Ollama: `translategemma:12b` (primary), `gemma4:12b`, `qwen3:14b`. |
| AMD | Ollama lists gfx1200/gfx1201 officially. PyTorch ROCm wheels (`rocm7.2` index) work on paper, but gfx1201 needs a hardware smoke test. |
| NVIDIA | PyTorch CUDA wheels and Ollama run on the stock driver, no extra system libraries. |

Why `transformers` and not the faster engines: it is the only ASR option that installs on **both** vendors purely through `uv` (PyTorch wheel indexes). The faster engines need an out-of-band install on AMD (see 1.3).

## 1. Speech recognition

### 1.1 Versions

| Package | Version | Released | Note |
| --- | --- | --- | --- |
| `transformers` | 5.24.1 | 2026-11-24 | Python >= 3.11 [1] |
| `torch` | 2.15.0 (PyPI), 2.14.1 (newest on the ROCm index) | 2026-10-28 (2.15.0) | see 3.1 [1][17] |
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

**Recommendation: `transformers` 5.24.1 + `torch` 2.14.1, model `openai/whisper-large-v3`, fp16.**

1. **Installable with uv on both vendors.** PyTorch ships its ROCm and CUDA runtime inside the wheels, so no system ROCm or CUDA toolkit is needed for ASR. CTranslate2 has no ROCm wheel on PyPI, and whisper.cpp needs a compiler toolchain.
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

Source: [27]. RX 9070 / 9070 XT / 9070 GRE (gfx1201) are listed as supported in the ROCm 10.2 compatibility matrix and in the ROCm 7.2.1 Radeon matrix [28][29]. Supported Linux for Radeon in the 7.x pages: Ubuntu 24.04.4 (kernel 6.8 GA / 6.17 HWE), Ubuntu 22.04.5, RHEL 10.1, RHEL 9.7; the 10.2 matrix lists Ubuntu 26.04.1, 24.04.5 (HWE 7.0), 22.04.5, RHEL 10.3 and 9.9, amdgpu driver 31.70.0 / 31.60.0 [28]. Neither page names RDNA4-specific known issues in the portions read (the ROCm 10.2 known-issues section was only partly read). The system ROCm userland is only needed by the ROCm CTranslate2 wheel and whisper.cpp HIP builds; PyTorch wheels and Ollama bundle their own.

### 3.2 ASR stage

| Engine | AMD ROCm (RX 9070, gfx1201, Linux) | NVIDIA CUDA |
| --- | --- | --- |
| **torch 2.14.1 + transformers 5.24.1** | `uv` index `https://download.pytorch.org/whl/rocm7.2` carries torch 2.14.1, 2.14.0, 2.13.0, 2.12.1, 2.12.0, 2.11.0 (no 2.15, no index newer than `rocm7.2` listed in the uv guide) [17][30]. AMD also publishes its own wheels (torch 2.9.1+rocm7.2.1, Python 3.12) at `repo.radeon.com` and says pytorch.org ROCm wheels are "not tested extensively by AMD" [29]. gfx1201 inside the pytorch.org wheel was **not verified**: smoke-test `torch.cuda.get_device_properties(0).gcnArchName` and one Whisper run on real hardware. Whether the ROCm 7.2 wheels run on a ROCm 10.x driver stack is **unverified**. | `uv` indexes `cu128` and `cu130` [30]. Needs only the NVIDIA driver. |
| faster-whisper 1.2.1 + CTranslate2 4.9.1 | ROCm support since 4.7.0 (2026-02-03) [3]. Wheels only as GitHub release asset `rocm-python-wheels-Linux.zip` (277 MB, built against ROCm 7.2, system ROCm libs required), not installable by `uv` from an index [3]. The build script targets gfx1030-1035, 1100-1103, 1150/1151 and **gfx1200/gfx1201** [31]; the hardware doc still says "RDNA 2 and RDNA 3" [32]. Open issue: RX 9070 XT crash "Memory access fault" with 4.7.1 (ROCm 7.2.0), worked around by `CT2_CUDA_ALLOCATOR=cub_caching` [33]; that allocator is the HIP default since 4.8.4 (2026-10-25) [3], but a 4.8.2 user still needed the variable on another stack [34] and the crash report is still open. Root cause hypothesis: LLVM pass bug on gfx1201 [33], unconfirmed. | PyPI `ctranslate2` wheels need CUDA 12 + cuDNN 9 (`nvidia-cublas-cu12`, `nvidia-cudnn-cu12==9.*`) [7]. 4.9.1 added Blackwell targets to CUDA 12 builds [3]. |
| whisper.cpp v1.9.6 | `cmake -B build -DGGML_HIP=1 -DAMDGPU_TARGETS="gfx1201"` is the README example [4]; `main-rocm` Docker image added 2026-08-24 [4]. Vulkan: `-DGGML_VULKAN=1`. One RX 9070 XT Vulkan crash (Windows, `amdvlk`, flash attention) closed as stale 2026-09-06 [4]. Third-party benchmark: ROCm 6.2 / 6.4.4 hang after model load, ROCm 7.2+ advised (**secondary source**) [35]. Needs a source build. | `-DGGML_CUDA=1`, source build. |

### 3.3 Translation stage (Ollama)

| | AMD ROCm (RX 9070, gfx1201, Linux) | NVIDIA CUDA |
| --- | --- | --- |
| Support | The Ollama GPU doc lists RX 9070 XT, 9070, 9070 GRE, 9060 (XT) (targets gfx1200, gfx1201) on Linux with "AMD ROCm v7 driver"; ROCm was updated to 7.2 on 2026-03-09 [26][36]. The release asset `ollama-linux-amd64-rocm.tar.zst` (1010 MB) bundles the ROCm libraries [18]. | Supported through CUDA; known driver quirk: reload `nvidia_uvm` when GPU discovery falls back to CPU [26]. |
| Known issues | Open: partial-offload segfault on RX 9070 (opened 2026-05-21), ROCm performance regression on gfx1201 between 0.24 and 0.30.6 (reported on Windows, 2026-06-08), missing `TensileLibrary_lazy_gfx1200.dat` for a qwen3.x model (2026-08-15), MoE crash on mixed gfx1200 + gfx1201 cards (2026-09-01). Closed in 2026: ROCm init failure on RX 9070 XT, RDNA4 detected as CPU only, Gemma 4 high-context crash, qwen3.5 `invalid device function` [24]. Mitigation: dense 12-14B models, moderate `num_ctx`, test the exact tag on the target card, keep Vulkan as a fallback (Ollama has a Vulkan backend; qwen3.5 Vulkan failures were closed 2026-03-02 and 2026-07-03). | None specific to the recommended models found. |

AMD note: the PyTorch ROCm index and Ollama both run ROCm 7.2 userland, while ROCm 10.2 is current. Ollama's docs name only "ROCm v7"; 10.x compatibility is **unverified**. Pin the amdgpu driver/kernel to the versions in the compatibility matrix and re-test after an upgrade.

## 4. Pinned input for the pipeline

`uv` project sketch (syntax from the uv PyTorch guide [30]; one accelerator extra at a time):

```toml
[project]
requires-python = ">=3.12,<3.14"
dependencies = ["transformers==5.24.1", "silero-vad==6.3", "ollama==0.6.3"]

[project.optional-dependencies]
rocm = ["torch==2.14.1"]
cuda = ["torch==2.14.1"]

[tool.uv]
conflicts = [[{ extra = "rocm" }, { extra = "cuda" }]]

[tool.uv.sources]
torch = [
  { index = "pytorch-rocm", extra = "rocm", marker = "sys_platform == 'linux'" },
  { index = "pytorch-cu130", extra = "cuda" },
]

[[tool.uv.index]]
name = "pytorch-rocm"
url = "https://download.pytorch.org/whl/rocm7.2"
explicit = true

[[tool.uv.index]]
name = "pytorch-cu130"
url = "https://download.pytorch.org/whl/cu130"
explicit = true
```

Open points for the core goal: confirm that `torch==2.14.1` also exists on the chosen CUDA index (expected, not checked) and which Python tags the `rocm7.2` wheels carry (AMD's own wheels are cp312); write SRT with the standard library instead of adding the `srt` package.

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
17. [PyTorch ROCm 7.2 index: torch](https://download.pytorch.org/whl/rocm7.2/torch/)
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
