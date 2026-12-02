# Install on NVIDIA (CUDA)

Versions as of 2026-12-01, from [research/local-ai-stack.md](research/local-ai-stack.md). For AMD see [install-rocm.md](install-rocm.md). Usage: [usage.md](usage.md).

| Part | Version | Provided by |
| --- | --- | --- |
| NVIDIA driver | recent, supporting CUDA 13.2 | system |
| PyTorch + CUDA libraries | torch 2.15.0, `cu132` wheels | `uv sync --extra cuda` |
| Python | 3.12 | uv downloads it |
| ffmpeg | `imageio-ffmpeg` 0.8.2 (bundled binary) | `uv sync` |
| Ollama | 0.40.19 or newer | system |
| Translation models | `qwen3.5:9b` (6.6 GB, preset `best`), `translategemma:4b` (3.3 GB, preset `fast`) | `ollama pull` |

16 GB of VRAM is enough: Whisper and the translation model run one after another and are unloaded in between.

## 1. Driver

Install the NVIDIA driver from your distribution or from nvidia.com. The CUDA toolkit is not needed, because the wheels bring their CUDA libraries. `nvidia-smi` should report `CUDA Version: 13.2` or newer. The exact minimum driver for the CUDA 13.2 wheels was not verified.

## 2. uv and the Python packages

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
uv sync --extra cuda
```

This installs Python 3.12, torch with CUDA 13.2 and the bundled ffmpeg. The `cuda` and `rocm` extras exclude each other.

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

Both fit an 8 GB card. `translategemma:12b` is the opt-in for larger cards: 8.1 GB of weights plus the KV cache at the configured context of 4096 tokens, so more than 8 GB. Pull it and select it with `--translation-model translategemma:12b`, see [usage.md](usage.md#larger-translation-model) and [translation-models.md](benchmarks/translation-models.md).

To use another model, see [usage.md](usage.md#models).

## 5. Verify

```bash
uv run --extra cuda python -c "import torch; print(torch.version.cuda, torch.cuda.is_available(), torch.cuda.get_device_name(0))"
ollama list
uv run --extra cuda pewpew-syncro --help
```

The first command must print a CUDA version, `True` and your GPU name. `ollama list` must show `qwen3.5:9b` and `translategemma:4b`. When you process a video, ffmpeg and Ollama are checked before any work starts; see [Troubleshooting](usage.md#troubleshooting).

The Whisper model (`openai/whisper-large-v3`, about 3 GB) is downloaded from Hugging Face on the first run.
