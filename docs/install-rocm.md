# Install on AMD (ROCm)

Versions as of 2026-12-01, from [research/local-ai-stack.md](research/local-ai-stack.md). For NVIDIA see [install-cuda.md](install-cuda.md). Usage: [usage.md](usage.md).

| Part | Version | Provided by |
| --- | --- | --- |
| amdgpu kernel driver | 31.70.0 or 31.60.0 (ROCm 10.2 matrix) | system |
| PyTorch + ROCm runtime | torch 2.15.0, torchaudio 2.11.1, ROCm 7.14.1 (`rocm7.14` wheels) | `uv sync --extra rocm` |
| Python | 3.12 | uv downloads it |
| ffmpeg | `imageio-ffmpeg` 0.8.2 (bundled binary) | `uv sync` |
| Ollama | 0.40.19 or newer, with the ROCm archive | system |
| Translation model | `translategemma:12b` (8.1 GB) | `ollama pull` |

Tested target: RX 9070 / 9070 XT (gfx1201) on Ubuntu 24.04. gfx1201 is listed as supported upstream, but **no run on real hardware has been verified yet**.

## 1. Kernel driver

Install the amdgpu driver from the [ROCm compatibility matrix](https://rocm.docs.amd.com/en/latest/compatibility/compatibility-matrix.html) for your distribution. The ROCm userland is not needed: the PyTorch wheels install their own runtime and Ollama bundles its own. Add your user to the GPU groups and log in again:

```bash
sudo usermod -aG render,video "$USER"
```

## 2. uv and the Python packages

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
uv sync --extra rocm
```

This installs Python 3.12, torch with the ROCm 7.14.1 runtime and the bundled ffmpeg. The download is several GB. The torch, ROCm SDK and device wheels come from the PyTorch index `https://download.pytorch.org/whl/rocm7.14`, which links the ROCm wheels hosted at `repo.amd.com`. `uv.lock` is committed, so versions are reproducible.

The `rocm` extra targets the RDNA4 family (gfx1200/gfx1201, for example RX 9070 / 9070 XT). For RDNA3 (RX 7600 to RX 7900: gfx1100, gfx1101, gfx1102) use the `rocm-gfx110x` extra instead: `uv sync --extra rocm-gfx110x`, and `--extra rocm-gfx110x` in every `uv run`. The extras exclude each other and each one installs only the device wheels of its chips. For another AMD GPU, copy an extra in `pyproject.toml` with that chip's `rocm-sdk-device-gfx…` package, add its entry in `[tool.uv.sources]` and to the `conflicts` list, then run `uv lock`.

The `rocm` and `cuda` extras exclude each other.

Run every command with the extra: `uv run --extra rocm …`. A plain `uv run` re-syncs the environment without the extra and swaps torch. If that broke torch or triton, recreate the environment: `rm -rf .venv && uv sync --extra rocm`.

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
ollama pull translategemma:12b
```

To use another model, see [usage.md](usage.md#models).

## 5. Verify

```bash
uv run --extra rocm python -c "import torch; print(torch.version.hip, torch.cuda.is_available(), torch.cuda.get_device_properties(0).gcnArchName)"
ollama list
uv run --extra rocm pewpew-syncro --help
```

The first command must print a HIP version, `True` and your GPU architecture (`gfx1201`). `ollama list` must show `translategemma:12b`. When you process a video, ffmpeg and Ollama are checked before any work starts; see [Troubleshooting](usage.md#troubleshooting).

The Whisper model (`openai/whisper-large-v3`, about 3 GB) is downloaded from Hugging Face on the first run.
