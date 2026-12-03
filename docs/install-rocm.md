# Install on AMD (ROCm)

Versions as of 2026-12-01, from [research/local-ai-stack.md](research/local-ai-stack.md). For NVIDIA see [install-cuda.md](install-cuda.md). Usage: [usage.md](usage.md).

| Part | Version | Provided by |
| --- | --- | --- |
| amdgpu kernel driver | 31.70.0 or 31.60.0 (ROCm 10.2 matrix) | system |
| PyTorch + ROCm runtime | torch 2.15.0, torchaudio 2.11.1, ROCm 7.14.1 (`rocm7.14` wheels) | `uv sync --extra <extra>` |
| Python | 3.12 | uv downloads it |
| ffmpeg | `imageio-ffmpeg` 0.8.2 (bundled binary) | `uv sync` |
| Ollama | 0.40.19 or newer, with the ROCm archive | system |
| Translation models | `qwen3.5:9b` (6.6 GB, preset `best`), `translategemma:4b` (3.3 GB, preset `fast`) | `ollama pull` |

The ctranslate2 ASR backend is NVIDIA-only; on ROCm, speech recognition always uses transformers (see [usage.md](usage.md#asr-backend)).

Target: Ubuntu 24.04. Choose `<extra>` from the table in [section 2](#2-uv-and-the-python-packages).

## Network access during setup

These hosts must be reachable while you set up (allow them in a firewall, proxy or sandbox):

| Needed for | Hosts | Step |
| --- | --- | --- |
| Python packages | `pypi.org`, `files.pythonhosted.org` | `uv sync` |
| PyTorch wheels | `download.pytorch.org` (index), `download-r2.pytorch.org` (the wheel files) | `uv sync` |
| ROCm wheels | `repo.amd.com` | `uv sync` |
| Hugging Face weights | `huggingface.co`, `us.aws.cdn.hf.co`, `cas-bridge.xethub.hf.co` (the weights are redirected to the last two) | `pewpew-syncro-fetch-models` |
| Hugging Face Xet downloads | `cas-server.xethub.hf.co`, `transfer.xethub.hf.co` (EU: `cas-server.xethub-eu.hf.co`, `transfer.xethub-eu.hf.co`) | `pewpew-syncro-fetch-models` |
| Ollama models | `ollama.com`, `registry.ollama.ai`, `*.r2.cloudflarestorage.com` (the model blobs) | Ollama install, `ollama pull`, `pewpew-syncro-fetch-models` |

If your network denies the Xet hosts, set `HF_HUB_DISABLE_XET=1` for `pewpew-syncro-fetch-models`. It then downloads over plain HTTP from `huggingface.co`, which still redirects the weights to a CDN host such as `us.aws.cdn.hf.co`. The CDN hosts depend on the region; Hugging Face keeps the [current list](https://huggingface.co/docs/hub/models-downloading#downloading-behind-a-proxy-or-firewall).

After step 6 runs need no Hugging Face access: Whisper loads from the local cache. Ollama runs locally and needs no internet. If a firewall or sandbox blocks a host, the matching step fails, and `pewpew-syncro-fetch-models` names the model that failed.

## Verified on hardware

- RDNA4 gfx1201 (`rocm`, RX 9070): runs both presets; the checked results are in [presets.md](benchmarks/presets.md).
- RDNA4 gfx1200 (`rocm`, RX 9060 / 9060 XT): the lock resolves. It has not been run on real hardware. It uses its own native device wheel, so `HSA_OVERRIDE_GFX_VERSION` is not needed.
- RDNA3 gfx1100, gfx1101, gfx1102 (`rocm-gfx110x`): the lock resolves. It has not been run on real hardware.

The 8 GB run of both presets (RX 9060 XT) is pending, see [presets.md](benchmarks/presets.md#pending); the command is `uv run --extra rocm pewpew-syncro-bench --preset fast best`.

## 1. Kernel driver

Install the amdgpu driver from the [ROCm compatibility matrix](https://rocm.docs.amd.com/en/latest/compatibility/compatibility-matrix.html) for your distribution. The ROCm userland is not needed: the PyTorch wheels install their own runtime and Ollama bundles its own. Add your user to the GPU groups and log in again:

```bash
sudo usermod -aG render,video "$USER"
```

## 2. uv and the Python packages

Pick the extra for your GPU. Use it in every `uv sync` and `uv run` below.

| GPU family | Chips | Extra |
| --- | --- | --- |
| RDNA4 | gfx1200 (RX 9060 / 9060 XT), gfx1201 (RX 9070 / 9070 XT) | `rocm` |
| RDNA3 | gfx1100, gfx1101, gfx1102 (RX 7600 to RX 7900 series) | `rocm-gfx110x` |

The `rocm`, `rocm-gfx110x` and `cuda` extras exclude each other. Each ROCm extra installs only the device wheels of its chips.

**Other AMD GPUs are not supported.** To request support, open an issue on the project repository with the GPU name and its gfx target (`rocminfo | grep gfx`).

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
uv sync --extra <extra>
```

This installs Python 3.12, torch with the ROCm 7.14.1 runtime and the bundled ffmpeg. The download is several GB. The torch, ROCm SDK and device wheels come from the PyTorch index `https://download.pytorch.org/whl/rocm7.14`, which links the ROCm wheels hosted at `repo.amd.com`. `uv.lock` is committed, so versions are reproducible.

Run every command with the extra, for example `uv run --extra <extra> …`. A plain `uv run` re-syncs the environment without the extra and swaps torch. If that broke torch or triton, recreate the environment: `rm -rf .venv && uv sync --extra <extra>`.

## 3. Ollama

```bash
curl -fsSL https://ollama.com/install.sh | sh
```

If Ollama then runs on the CPU, install the ROCm archive `ollama-linux-amd64-rocm.tar.zst` from the [releases page](https://github.com/ollama/ollama/releases) the same way as the main archive (see the [Linux install guide](https://docs.ollama.com/linux)). Start the server if the installer did not set up a service:

```bash
systemctl start ollama     # or: ollama serve
```

Ollama has open RDNA4 issues (partial-offload crashes). If the model crashes, keep the context small, update Ollama, or run it with Vulkan or on the CPU.

## 4. Translation model

```bash
ollama pull qwen3.5:9b
ollama pull translategemma:4b
```

Both fit an 8 GB card. `translategemma:12b` is the opt-in for larger cards: 8.1 GB of weights plus the KV cache at the configured context of 4096 tokens, so more than 8 GB. Pull it and select it with `--translation-model translategemma:12b`, see [usage.md](usage.md#larger-translation-model) and [translation-models.md](benchmarks/translation-models.md).

To use another model, see [usage.md](usage.md#models).

## 5. Verify

```bash
uv run --extra <extra> python -c "import torch; print(torch.version.hip, torch.cuda.is_available(), torch.cuda.get_device_properties(0).gcnArchName)"
ollama list
uv run --extra <extra> pewpew-syncro --help
```

The first command must print a HIP version, `True` and your GPU architecture (for example `gfx1201`). `ollama list` must show `qwen3.5:9b` and `translategemma:4b`. When you process a video, ffmpeg and Ollama are checked before any work starts; see [Troubleshooting](usage.md#troubleshooting).

## 6. Download the models

```bash
uv run --extra <extra> pewpew-syncro-fetch-models
```

This downloads the Whisper models of both presets from Hugging Face (whisper-large-v3: about 3.1 GB, whisper-large-v3-turbo: about 1.6 GB; the ctranslate2 models are skipped because faster-whisper is not installed on ROCm) and runs `ollama pull` for both translation models. Runs load the models offline, so run this once before the first video; see [usage.md](usage.md#models).
