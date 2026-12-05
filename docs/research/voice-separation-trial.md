# Voice separation trial: BandIt Plus

State as of 2026-12-05. Candidate and alternatives: [local-ai-stack.md, section 5](local-ai-stack.md#5-voice-separation-remove-speech-keep-music-and-effects).

## Purpose

A trial, not an integration: find out whether BandIt Plus removes Japanese speech and keeps music and effects well enough, and what it costs on the RX 9070. Nothing goes into the app pipeline, its `pyproject.toml`, `uv.lock` or default install. The trial lives in its own uv project outside the repository.

## Candidate

BandIt Plus has public code and public weights.

| Part | Source |
| --- | --- |
| Code | [`msst` 0.1.0](https://pypi.org/project/msst/0.1.0/) from PyPI ([Music-Source-Separation-Training](https://github.com/ZFTurbo/Music-Source-Separation-Training), MSST), extra `bandit`, model type `bandit` |
| Weights | [`model_bandit_plus_dnr_sdr_11.47.chpt`](https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/download/v.1.0.3/model_bandit_plus_dnr_sdr_11.47.chpt), 148,891,175 bytes, MSST release [`v.1.0.3`](https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/tag/v.1.0.3) (2023-12-18) |
| Config | [`config_dnr_bandit_bsrnn_multi_mus64.yaml`](https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/download/v.1.0.3/config_dnr_bandit_bsrnn_multi_mus64.yaml), same release: stems `speech`, `music`, `effects`; 44.1 kHz stereo; 6 s chunks, batch 1, overlap 4 |
| Quality (upstream) | DnR test SDR average 11.50: speech 15.64, music 9.18, effects 9.69 ([model list](https://github.com/ZFTurbo/Music-Source-Separation-Training/blob/main/docs/pretrained_models.md)). Not measured here, and not on anime |

If the trial fails, the fallback named in the research is Demucs `htdemucs_ft`; it also lists Bandit v2, TIGER-DnR and BS-Roformer / Mel-Band Roformer.

## Install on ROCm (RX 9070)

The project's `rocm` extra cannot be reused: `msst` 0.1.0 requires `torch<2.12`, the project pins torch 2.15.0, and the `rocm7.14` index has no torch below 2.14 for Python 3.12. The trial therefore uses torch 2.11.0 from the `rocm7.2` index.

**Checked so far:** the project file below resolves with uv 0.13.13. Its `cpu` extra was installed, and steps 4 and 5 (with `--force_cpu`) ran on a generated 3 s tone, which shows that the commands work, not how well the model separates. The `rocm` extra was resolved but not installed or run. Support of torch 2.11.0+rocm7.2 for gfx1201 is **unverified**; the research only has reports for other torch versions on ROCm 7. [MSST's compatibility notes](https://github.com/ZFTurbo/Music-Source-Separation-Training/blob/main/docs/compatibility.md) mention CUDA, not ROCm.

Needed first:

- The amdgpu driver and GPU groups from [install-rocm.md, section 1](../install-rocm.md#1-kernel-driver), and uv.
- A C compiler, because the dependency `pesq` is built from source (Ubuntu: `sudo apt install build-essential`).
- Disk space and time: the ROCm torch wheel alone is 6.2 GB.
- The [hosts](#hosts-to-allow).

### 1. Trial project

Create an empty folder outside the repository, for example `~/voice-separation-trial`, with this `pyproject.toml`:

```toml
[project]
name = "voice-separation-trial"
version = "0"
requires-python = ">=3.12,<3.13"
dependencies = ["imageio-ffmpeg==0.8.2"]

[project.optional-dependencies]
rocm = ["msst[bandit]==0.1.0", "torch==2.11.0", "torchaudio==2.11.0", "triton-rocm==3.6.0"]
cpu = ["msst[bandit]==0.1.0", "torch==2.11.0", "torchaudio==2.11.0"]

[tool.uv]
conflicts = [[{ extra = "rocm" }, { extra = "cpu" }]]
environments = ["sys_platform == 'linux' and platform_machine == 'x86_64'"]
exclude-newer = "2026-12-06T00:00:00Z"

[tool.uv.sources]
torch = [{ index = "pytorch-rocm72", extra = "rocm" }, { index = "pytorch-cpu", extra = "cpu" }]
torchaudio = [{ index = "pytorch-rocm72", extra = "rocm" }, { index = "pytorch-cpu", extra = "cpu" }]
triton-rocm = [{ index = "pytorch-rocm72", extra = "rocm" }]

[[tool.uv.index]]
name = "pytorch-rocm72"
url = "https://download.pytorch.org/whl/rocm7.2"
explicit = true

[[tool.uv.index]]
name = "pytorch-cpu"
url = "https://download.pytorch.org/whl/cpu"
explicit = true
```

Run all following commands in that folder. Always pass the extra to `uv run`.

### 2. Packages

```bash
uv sync --extra rocm
```

### 3. Verify the GPU

```bash
uv run --extra rocm python -c "import torch; print(torch.__version__, torch.version.hip, torch.cuda.is_available(), torch.cuda.get_device_properties(0).gcnArchName)"
```

Expected: `2.11.0+rocm7.2`, a HIP version, `True` and `gfx1201`.

### 4. Weights and config

The checksums are those of the files downloaded on 2026-12-05; the release publishes none.

```bash
base=https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/download/v.1.0.3
curl -L --fail -O "$base/model_bandit_plus_dnr_sdr_11.47.chpt" -O "$base/config_dnr_bandit_bsrnn_multi_mus64.yaml"
sha256sum -c <<'EOF'
c48284779f7d1258a6527d3aaa18a532d45c1f506e2dcc25d5ab179a8c5e2573  model_bandit_plus_dnr_sdr_11.47.chpt
c62d316a8ac066b78120f648665b81d33b507d25e2d9096f048ccc1bd91b1a78  config_dnr_bandit_bsrnn_multi_mus64.yaml
EOF
```

### 5. Separate a clip

```bash
mkdir -p in
ffmpeg=$(uv run --extra rocm python -c "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())")
"$ffmpeg" -i /path/to/clip.mkv -map 0:a:0 -vn -ac 2 -ar 44100 in/clip.wav   # pick the Japanese track
uv run --extra rocm msst inference --model_type bandit \
  --config_path config_dnr_bandit_bsrnn_multi_mus64.yaml \
  --start_check_point model_bandit_plus_dnr_sdr_11.47.chpt \
  --input_folder in --store_dir out --device_ids 0
"$ffmpeg" -i out/clip/music.wav -i out/clip/effects.wav \
  -filter_complex amix=inputs=2:normalize=0 -c:a pcm_f32le out/clip/background.wav
```

`out/clip/` then holds `speech.wav`, `music.wav`, `effects.wav` and `background.wav` (music plus effects, the track without speech). Without a GPU, use `--extra cpu` everywhere and replace `--device_ids 0` with `--force_cpu`; this is much slower ([earlier CPU run](speaker-diarization.md#78-runtime-and-memory-cpu)).

## Hosts to allow

For the founder: Settings → Sandbox network.

| Needed for | Hosts | Step |
| --- | --- | --- |
| Python packages, including the `pesq` source | `pypi.org`, `files.pythonhosted.org` | 2 |
| torch, torchaudio, triton-rocm | `download.pytorch.org` (index), `download-r2.pytorch.org` (wheel files) | 2 |
| Weights and config | `github.com`, `release-assets.githubusercontent.com` (redirect target) | 4 |
| Python 3.12, only if uv has to download it | `releases.astral.sh`; with it blocked, uv 0.13.13 still got Python with the two GitHub hosts open | 2 |

Not needed for these steps: `repo.amd.com` (the resolved packages come only from PyPI and the PyTorch index), `huggingface.co` and `zenodo.org`.

## Licences

| Item | Licence |
| --- | --- |
| `msst` 0.1.0 / MSST | MIT ([PyPI](https://pypi.org/project/msst/0.1.0/), [LICENSE](https://github.com/ZFTurbo/Music-Source-Separation-Training/blob/main/LICENSE)) |
| Original BandIt code ([kwatcharasupat/bandit](https://github.com/kwatcharasupat/bandit)) | Apache-2.0 ([LICENSE](https://github.com/kwatcharasupat/bandit/blob/main/LICENSE)) |
| BandIt Plus weights and config (release `v.1.0.3`) | **Not stated.** The release has no description and no licence file among its assets, and the [model list](https://github.com/ZFTurbo/Music-Source-Separation-Training/blob/main/docs/pretrained_models.md) names no licence |
| Authors' own checkpoints ([Zenodo record 10160698](https://zenodo.org/records/10160698), linked from the BandIt README) | **Not checked** (host not reachable). Nothing read says that the MSST checkpoint is one of them |
| Other dependencies | Not audited |

The code licences do not cover the weights. Use them for this local trial only, do not redistribute them, and clarify their licence before any integration.

## CPU sandbox check

Pending.

## Founder GPU measurement

Pending.

## Founder listening rating

Pending.

## Recommendation

Pending.
