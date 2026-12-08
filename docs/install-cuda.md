# Install on NVIDIA (CUDA)

Versions as of 2026-12-01, from [research/local-ai-stack.md](research/local-ai-stack.md). For AMD see [install-rocm.md](install-rocm.md). Usage: [usage.md](usage.md).

| Part | Version | Provided by |
| --- | --- | --- |
| NVIDIA driver | recent, supporting CUDA 13.2 | system |
| PyTorch + CUDA libraries | torch 2.15.0, `cu132` wheels | `uv sync --extra cuda` |
| Python | 3.12 | uv downloads it |
| ffmpeg | `imageio-ffmpeg` 0.8.2 (bundled binary) | `uv sync` |
| faster-whisper, ctranslate2, cuBLAS, cuDNN | faster-whisper 1.2.1, ctranslate2 4.9.1, `nvidia-cublas-cu12` 12.x, `nvidia-cudnn-cu12` 9.x | `uv sync --extra cuda` |
| FireRedVAD (only for the opt-in [`--vad-extra firered`](usage.md#extra-speech-pass-experimental)) | `fireredvad` 0.0.2; its weights (about 2.4 MB) come from Hugging Face on first use, or ahead with `uv run pewpew-syncro-fetch-models --cue-events --only-cue-events` | `uv sync --extra cuda` |
| Ollama | 0.40.19 or newer | system |
| Translation models | `qwen3.5:9b` (6.6 GB, preset `best`), `translategemma:4b` (3.3 GB, preset `fast`) | `ollama pull` |

16 GB of VRAM is enough: Whisper and the translation model run one after another and are unloaded in between.

## Network access during setup

These hosts must be reachable while you set up (allow them in a firewall, proxy or sandbox):

| Needed for | Hosts | Step |
| --- | --- | --- |
| Python packages | `pypi.org`, `files.pythonhosted.org` | `uv sync` |
| PyTorch wheels | `download.pytorch.org` (index), `download-r2.pytorch.org` (the wheel files) | `uv sync` |
| Hugging Face weights | `huggingface.co`, `us.aws.cdn.hf.co`, `cas-bridge.xethub.hf.co` (the weights are redirected to the last two) | `pewpew-syncro-fetch-models` |
| Hugging Face Xet downloads | `cas-server.xethub.hf.co`, `transfer.xethub.hf.co` (EU: `cas-server.xethub-eu.hf.co`, `transfer.xethub-eu.hf.co`) | `pewpew-syncro-fetch-models` |
| Ollama models | `ollama.com`, `registry.ollama.ai`, `*.r2.cloudflarestorage.com` (the model blobs) | Ollama install, `ollama pull`, `pewpew-syncro-fetch-models` |

If your network denies the Xet hosts, set `HF_HUB_DISABLE_XET=1` for `pewpew-syncro-fetch-models`. It then downloads over plain HTTP from `huggingface.co`, which still redirects the weights to a CDN host such as `us.aws.cdn.hf.co`. The CDN hosts depend on the region; Hugging Face keeps the [current list](https://huggingface.co/docs/hub/models-downloading#downloading-behind-a-proxy-or-firewall).

After step 6 runs need no Hugging Face access: Whisper loads from the local cache. Ollama runs locally and needs no internet. If a firewall or sandbox blocks a host, the matching step fails, and `pewpew-syncro-fetch-models` names the model that failed.

## 1. Driver

Install the NVIDIA driver from your distribution or from nvidia.com. The CUDA toolkit is not needed, because the wheels bring their CUDA libraries. `nvidia-smi` should report `CUDA Version: 13.2` or newer. The exact minimum driver for the CUDA 13.2 wheels was not verified.

## 2. uv and the Python packages

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
uv sync --extra cuda
```

This installs Python 3.12, torch with CUDA 13.2 and the bundled ffmpeg. The `cuda`, `rocm`, `rocm-gfx110x`, `separation-rocm`, `separation-cuda` and `separation-cpu` extras exclude each other: only one of them can be installed in a `.venv` at a time.

Run every command with the extra: `uv run --extra cuda …`. A plain `uv run` re-syncs the environment without the extra and swaps torch. If that broke torch or triton, recreate the environment: `rm -rf .venv && uv sync --extra cuda`.

## 3. Ollama

```bash
curl -fsSL https://ollama.com/install.sh | sh
```

Start the server if the installer did not set up a service:

```bash
systemctl start ollama     # or: ollama serve
```

If Ollama falls back to the CPU after a driver update, reload the UVM module: `sudo rmmod nvidia_uvm && sudo modprobe nvidia_uvm`.

## 4. Translation model

```bash
ollama pull qwen3.5:9b
ollama pull translategemma:4b
```

Both fit an 8 GB card. `translategemma:12b` is an opt-in, not a preset: 8.1 GB of weights, measured at 7.50 GiB of VRAM at the configured context of 4096 tokens on a 15.9 GiB card (0.5 GiB under 8 GiB; a real 8 GB card is not measured), and a lower chrF than `qwen3.5:9b`. Pull it and select it with `--translation-model translategemma:12b`, see [usage.md](usage.md#larger-translation-model) and [translation-models.md](benchmarks/translation-models.md).

To use another model, see [usage.md](usage.md#models).

## 5. Verify

```bash
uv run --extra cuda python -c "import torch; print(torch.version.cuda, torch.cuda.is_available(), torch.cuda.get_device_name(0))"
ollama list
uv run --extra cuda pewpew-syncro --help
```

The first command must print a CUDA version, `True` and your GPU name. `ollama list` must show `qwen3.5:9b` and `translategemma:4b`. When you process a video, ffmpeg and Ollama are checked before any work starts; see [Troubleshooting](usage.md#troubleshooting).

## 6. Download the models

```bash
uv run --extra cuda pewpew-syncro-fetch-models
```

This downloads the Whisper models of both presets for both ASR backends (transformers and ctranslate2) from Hugging Face (whisper-large-v3: about 3.1 GB, whisper-large-v3-turbo: about 1.6 GB, and the same again for their ctranslate2 conversions) and runs `ollama pull` for both translation models. Runs load the models offline, so run this once before the first video; see [usage.md](usage.md#models).

## ASR backend (ctranslate2)

The `cuda` extra also installs faster-whisper, ctranslate2 and the CUDA 12 cuBLAS and cuDNN 9 libraries, so nothing else is needed. Enable the backend per run with `--asr-backend ctranslate2`; the values and compute types are in [usage.md](usage.md#asr-backend):

```bash
uv run --extra cuda pewpew-syncro video.mkv --asr-backend ctranslate2
```

With `--asr-batch-size` 2 or more (`best` uses 4, `fast` 8) the backend decodes the VAD spans in batches with faster-whisper's `BatchedInferencePipeline`; with 1 it transcribes span by span. The batched path applies the hallucination guards after the batch: silence is dropped, and with `--asr-redecode` (off by default) the spans that fail the other guards are decoded again with the temperature fallback, see [usage.md](usage.md#batch-size-on-ctranslate2).

**The default stays `transformers`**, because the comparison on an NVIDIA GPU is still to be done. To run it, fetch the clips and pull the translation model once (see [bench.md](benchmarks/bench.md)), then run the benchmark with each backend and both ctranslate2 paths. The preset batch size is above 1, so the first ctranslate2 command is the batched path and the second the span loop:

```bash
uv run --extra cuda pewpew-syncro-bench --asr-backend transformers --output benchmarks/results/asr-transformers.json
uv run --extra cuda pewpew-syncro-bench --asr-backend ctranslate2 --output benchmarks/results/asr-ctranslate2-batched.json
uv run --extra cuda pewpew-syncro-bench --asr-backend ctranslate2 --asr-batch-size 1 --output benchmarks/results/asr-ctranslate2-loop.json
```

Compare `total.cer`, `total.steps.transcribe.seconds` and `total.steps.transcribe.vram_gib` of the files (add `--preset fast` to all for the `fast` preset). `ctranslate2` may become the CUDA default if its CER stays within 0.5 points (0.005 in `total.cer`) of `transformers`.

### Pending CUDA measurements

Nothing below is measured yet; it needs an NVIDIA GPU. Fill the table from the three files above and keep the 8 GiB bar: `total.steps.transcribe.vram_gib` must stay below `--vram-limit-gb` (default 8).

| Run | Transcribe time (s) | CER | CER difference to the loop | Peak VRAM transcribe (GiB) |
| --- | --- | --- | --- | --- |
| `transformers`, preset batch size | pending | pending | pending | pending |
| `ctranslate2`, batch 1 (span loop) | pending | pending | 0 (reference) | pending |
| `ctranslate2`, preset batch size (batched) | pending | pending | pending | pending |

The question is whether the batched path is faster than the loop and by how much, whether its CER stays within the 0.5 points of the loop, and whether the peak VRAM stays under 8 GiB. `total.asr_guards` of the batched file shows how many spans the guards dropped or decoded again.

## Optional: voice separation

**The app does not need this, and steps 1 to 6 do not use it.** Install it only to use `--separate-voice`, which writes the voice and the background of the audio track as two WAV stems; what the step does and writes is in [usage.md](usage.md#voice-separation). The model package `msst` needs torch below 2.12, while the `cuda` extra uses torch 2.15.0, so the separation extra cannot be installed into the app's `.venv`. The step runs the model in its own environment, `.venv-separation` in the repository root:

```bash
UV_PROJECT_ENVIRONMENT=.venv-separation uv sync --extra separation-cuda
```

Run it in the repository root, once. Then process a video as before, with the app's extra:

```bash
uv run --extra cuda pewpew-syncro video.mkv --separate-voice
```

`separation-cuda` installs msst 0.1.0 with torch 2.11.0 and torchaudio 2.11.0 from PyPI, which is the CUDA build on Linux. It is **untested on an NVIDIA GPU**: the separation was run only on an AMD GPU and on the CPU, and the environment was only resolved, not installed and run, on the CUDA side. Feedback is welcome. Without a GPU, use `separation-cpu` (slow); the extra is taken from the torch of the app's environment, and `--separation-extra rocm|cuda|cpu` sets it.

On the first run the step downloads the model files (checkpoint and config) from GitHub into `~/.cache/pewpew-syncro/bandit-plus/` and checks their SHA-256; allow `github.com` and `release-assets.githubusercontent.com` for it. `pesq`, a dependency of `msst`, is built from source, so a C compiler is needed (Ubuntu: `sudo apt install build-essential`). Without the extra the run fails before any work with the command to run, see [Troubleshooting](usage.md#troubleshooting).
