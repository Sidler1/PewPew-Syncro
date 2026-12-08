# Install on AMD (ROCm)

Versions as of 2026-12-05. The source column says where each comes from; entries from [research/local-ai-stack.md](research/local-ai-stack.md) date from 2026-12-01 and were not checked again. For NVIDIA see [install-cuda.md](install-cuda.md). Usage: [usage.md](usage.md).

| Part | Version | Provided by | Source |
| --- | --- | --- | --- |
| amdgpu kernel driver | 31.70.0 or 31.60.0 (ROCm 10.2 matrix) | system | research, section 3.1 |
| PyTorch | torch `2.15.0+rocm7.14`, torchaudio `2.11.1+rocm7.14`, triton-rocm 3.9.0 | `uv sync --extra rocm` | `uv.lock` |
| ROCm runtime | 7.14.1 (`rocm`, `rocm-sdk-core`, `rocm-sdk-libraries` and device wheels) | `uv sync --extra rocm` | `uv.lock` |
| Python | 3.12, any patch release | uv, which downloads it if needed | `requires-python` in `pyproject.toml` and `uv.lock` |
| uv | no version pinned | its installer (step 2) | neither `pyproject.toml` nor `uv.lock` requires one |
| ffmpeg | `imageio-ffmpeg` 0.8.2 (bundled binary) | `uv sync --extra rocm` | `uv.lock` |
| FireRedVAD (only for the opt-in [`--vad-extra firered`](usage.md#extra-speech-pass-experimental)) | `fireredvad` 0.0.2; its weights (about 2.4 MB) come from Hugging Face on first use, or ahead with `uv run pewpew-syncro-fetch-models --cue-events --only-cue-events` | `uv sync --extra rocm` | `pyproject.toml`, `uv.lock` |
| Ollama | 0.40.19 or newer, with the ROCm archive | system | research, section 2 |
| Translation models | `qwen3.5:9b` (6.6 GB, preset `best`), `translategemma:4b` (3.3 GB, preset `fast`) | `ollama pull` | research, section 2 (`qwen3.5:9b`); [translation-models.md](benchmarks/translation-models.md) (`translategemma:4b`) |

The `rocm-gfx110x` extra pins the same versions with the device wheels of its chips.

The ctranslate2 ASR backend is NVIDIA-only; on ROCm, speech recognition always uses transformers (see [usage.md](usage.md#asr-backend)).

Target: Ubuntu 24.04. Choose `rocm` from the table in [section 2](#2-uv-and-the-python-packages).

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

### Fresh-install check 2026-12-05

The founder ran steps 2-6 and then one episode. No guide step failed. The entries come from the founder's answer and terminal output.

| Item | Record |
| --- | --- |
| Date | 2026-12-05 |
| Commit | `c1741dae3f4e78f3ffc6490007240698e9ca5345` (`main`, fresh clone from GitHub) |
| uv | 0.13.13 (x86_64-unknown-linux-gnu), from the step 2 installer |
| GPU | RX 9070 (`gfx1201`) |
| Linux distribution | not stated (CachyOS per [earlier reports](benchmarks/presets.md#baseline-stage-1)) |
| Setup | new clone, new empty uv cache (`UV_CACHE_DIR`), new `.venv` |
| Step 2 | passed with `--extra rocm`: CPython 3.12.13, 162 packages resolved and 54 installed into the empty cache, among them torch `2.15.0+rocm7.14`, torchaudio `2.11.1+rocm7.14`, triton-rocm 3.9.0, `rocm` 7.14.1 (from `repo.amd.com`), `transformers` 5.24.1, `imageio-ffmpeg` 0.8.2 |
| Step 3 | passed: the installer replaced an existing Ollama install, downloaded the ROCm archive itself, set up and started the service and reported `AMD GPU ready` |
| Step 4 | passed: both pulls succeeded |
| Step 5 | passed: `7.14.60850 True gfx1201`; `ollama list` showed both models; `--help` printed the usage |
| Step 6 | passed: `All 4 models are ready.` (the ctranslate2 models skipped) |
| Episode | a real episode (Arifureta S01-E1, `.mkv`) with `pewpew-syncro` and only `--output-dir` (preset `best`, `ja` to `de`): all six steps, exit 0, about 6 min 17 s wall time (shell timer), episode length not given. `.ja.srt`, `.de.srt`, `.de.mkv` and `.wav` written. Only warnings (`torch.jit.load`; `transformers` `generation_config` and `clean_up_tokenization_spaces`) |

Deviations and limits:

- The clone's copy of this guide had older text. The founder was given the commands of the current steps 2-6, which are the same.
- Step 1 (kernel driver) was not part of the check.
- uv and Ollama were already installed; the installers of steps 2 and 3 updated them.
- `HF_HOME` was not set, so the usual Hugging Face store was used. Step 6 reported 0 B downloaded for Whisper: **the weight download was not tested from empty**.
- The usual Ollama store was used and the models were already partly present. It also held other models, and both pulls of step 4 finished within seconds, so a model download from empty is not shown either.
- `systemctl start ollama` and the manual ROCm archive of step 3 were not needed.
- When copying the episode for the run, a first attempt failed on a mistyped path (a quoted `~`); the copy with `$HOME` worked. This is not a guide step.
- The output names are `*.de.de.srt` and `*.de.de.mkv` because the input name already ended in `.de`.

## 1. Kernel driver

Install the amdgpu driver from the [ROCm compatibility matrix](https://rocm.docs.amd.com/en/latest/compatibility/compatibility-matrix.html) for your distribution. The ROCm userland is not needed: the PyTorch wheels install their own runtime and Ollama bundles its own. Add your user to the GPU groups and log in again:

```bash
sudo usermod -aG render,video "$USER"
```

## 2. uv and the Python packages

Pick the extra for your GPU. Use it in every `uv sync` and `uv run` below, and run them in the repository root.

| GPU family | Chips | Extra |
| --- | --- | --- |
| RDNA4 | gfx1200 (RX 9060 / 9060 XT), gfx1201 (RX 9070 / 9070 XT) | `rocm` |
| RDNA3 | gfx1100, gfx1101, gfx1102 (RX 7600 to RX 7900 series) | `rocm-gfx110x` |

`rocm` and `rocm-gfx110x` each install only the device wheels of their chips. These two, `cuda` and the three [separation extras](#optional-voice-separation) all exclude each other (`[tool.uv] conflicts` in `pyproject.toml`).

**Other AMD GPUs are not supported.** To request support, open an issue on the project repository with the GPU name and its gfx target (`rocminfo | grep gfx`).

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
uv sync --extra rocm
```

This installs torch with the ROCm 7.14.1 runtime and the bundled ffmpeg into a Python 3.12 environment. The download is several GB. torch, torchaudio, triton-rocm and the ROCm SDK and device wheels come from the index `pytorch-rocm` (`https://download.pytorch.org/whl/rocm7.14`), which links the ROCm SDK wheels hosted at `repo.amd.com`; the `rocm` package is pinned to a source archive there. `uv.lock` is committed, so versions are reproducible.

Run every command with the extra, for example `uv run --extra rocm …`. A plain `uv run` re-syncs the environment without the extra and swaps torch. If that broke torch or triton, recreate the environment: `rm -rf .venv && uv sync --extra rocm`.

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

Both fit an 8 GB card. `translategemma:12b` is an opt-in, not a preset: 8.1 GB of weights, measured at 7.50 GiB of VRAM at the configured context of 4096 tokens on a 15.9 GiB card (0.5 GiB under 8 GiB; a real 8 GB card is not measured), and a lower chrF than `qwen3.5:9b`. Pull it and select it with `--translation-model translategemma:12b`, see [usage.md](usage.md#larger-translation-model) and [translation-models.md](benchmarks/translation-models.md).

To use another model, see [usage.md](usage.md#models).

## 5. Verify

```bash
uv run --extra rocm python -c "import torch; print(torch.version.hip, torch.cuda.is_available(), torch.cuda.get_device_properties(0).gcnArchName)"
ollama list
uv run --extra rocm pewpew-syncro --help
```

The first command must print a HIP version, `True` and your GPU architecture (for example `gfx1201`). `ollama list` must show `qwen3.5:9b` and `translategemma:4b`. When you process a video, ffmpeg and Ollama are checked before any work starts; see [Troubleshooting](usage.md#troubleshooting).

## 6. Download the models

```bash
uv run --extra rocm pewpew-syncro-fetch-models
```

This downloads the Whisper models of both presets from Hugging Face (whisper-large-v3: about 3.1 GB, whisper-large-v3-turbo: about 1.6 GB; the ctranslate2 models are skipped because faster-whisper is not installed on ROCm) and runs `ollama pull` for both translation models. Runs load the models offline, so run this once before the first video; see [usage.md](usage.md#models).

## Optional: voice separation

**The app does not need this, and steps 1 to 6 do not use it.** Install it only to use `--separate-voice`, which writes the voice and the background of the audio track as two WAV stems; what the step does and writes is in [usage.md](usage.md#voice-separation). The model package `msst` needs torch below 2.12, so the separation extras pin an older torch than the app and cannot be installed into the app's `.venv`. The step runs the model in its own environment, `.venv-separation` in the repository root:

```bash
UV_PROJECT_ENVIRONMENT=.venv-separation uv sync --extra separation-rocm
```

Run it in the repository root, once. Then process a video as before, with the app's extra:

```bash
uv run --extra rocm pewpew-syncro video.mkv --separate-voice
```

| Extra | For | Versions in `uv.lock` | Index of torch packages |
| --- | --- | --- | --- |
| `separation-rocm` | separation on an AMD GPU; run only on an RX 9070 | msst 0.1.0, torch `2.11.0+rocm7.2`, torchaudio `2.11.0+rocm7.2`, triton-rocm 3.6.0 | `pytorch-rocm72` (`https://download.pytorch.org/whl/rocm7.2`), also for triton-rocm |
| `separation-cpu` | separation without a GPU, slow (`--separation-extra cpu`) | msst 0.1.0, torch `2.11.0+cpu`, torchaudio `2.11.0+cpu` (Linux) | `pytorch-cpu` (`https://download.pytorch.org/whl/cpu`) |

Neither installs the ROCm SDK packages of the `rocm` extras. The extra is taken from the torch of the app's environment; `--separation-extra` sets it. `[tool.uv] conflicts` declares `rocm`, `rocm-gfx110x`, `cuda`, `separation-rocm`, `separation-cuda` and `separation-cpu` mutually exclusive, so a command takes only one of them: that is why the separation has its own environment. The same extras also serve the [voice separation trial](research/voice-separation-trial.md#install-on-rocm-rx-9070), which syncs `separation-rocm` into `.venv` instead; `uv sync --extra rocm` (or your extra) switches `.venv` back.

On the first run the step downloads the model files (checkpoint and config) from GitHub into `~/.cache/pewpew-syncro/bandit-plus/` and checks their SHA-256; allow `github.com` and `release-assets.githubusercontent.com` for it. `pesq`, a dependency of `msst`, is built from source, so a C compiler is needed (Ubuntu: `sudo apt install build-essential`). Without the extra the run fails before any work with the command to run, see [Troubleshooting](usage.md#troubleshooting).
