# Voice separation trial: BandIt Plus

State as of 2026-12-05. Candidate and alternatives: [local-ai-stack.md, section 5](local-ai-stack.md#5-voice-separation-remove-speech-keep-music-and-effects).

## Purpose

A trial, not an integration: find out whether BandIt Plus removes Japanese speech and keeps music and effects well enough, and what it costs on the RX 9070. The app pipeline and the default install stay unchanged: the packages are two optional extras in `pyproject.toml` (`separation-rocm`, `separation-cpu`), and the pipeline never imports the trial script [`voice_separation.py`](../../src/pewpew_syncro/benchmarks/voice_separation.py).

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

The project's `rocm` extra cannot be reused: `msst` 0.1.0 requires `torch<2.12`, the project pins torch 2.15.0, and the `rocm7.14` index has no torch below 2.14 for Python 3.12. `separation-rocm` therefore uses torch 2.11.0 from the `rocm7.2` index. It conflicts with `rocm`, `rocm-gfx110x`, `cuda` and `separation-cpu`.

**Checked so far:** both extras are locked in `uv.lock` (uv 0.13.13). `separation-cpu` was installed and the script ran [on the CPU](#cpu-sandbox-check). Under `separation-rocm`, the one [run on the RX 9070](#first-attempt-setup-failure) saw the GPU but stopped before the separation. Support of torch 2.11.0+rocm7.2 for gfx1201 is **unverified**; the research only has reports for other torch versions on ROCm 7. [MSST's compatibility notes](https://github.com/ZFTurbo/Music-Source-Separation-Training/blob/main/docs/compatibility.md) mention CUDA, not ROCm.

Needed first:

- The amdgpu driver and GPU groups from [install-rocm.md, section 1](../install-rocm.md#1-kernel-driver), and uv.
- A C compiler, because the dependency `pesq` is built from source (Ubuntu: `sudo apt install build-essential`).
- Disk space and time: the ROCm torch wheel alone is 6.2 GB.
- The [hosts](#hosts-to-allow).

Run all commands in the repository root. Always pass the extra to `uv run`: it switches `.venv` to the trial packages, and the next `uv run --extra rocm` switches it back.

### 1. Packages

```bash
uv sync --extra separation-rocm
```

### 2. Verify the GPU

```bash
uv run --extra separation-rocm python -c "import torch; print(torch.__version__, torch.version.hip, torch.cuda.is_available(), torch.cuda.get_device_properties(0).gcnArchName)"
```

Expected: `2.11.0+rocm7.2`, a HIP version, `True` and `gfx1201`.

### 3. Weights and config

The checksums are those of the files downloaded on 2026-12-05; the release publishes none. The folder is git-ignored.

```bash
mkdir -p benchmarks/media/bandit-plus && (
cd benchmarks/media/bandit-plus
base=https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/download/v.1.0.3
curl -L --fail -O "$base/model_bandit_plus_dnr_sdr_11.47.chpt" -O "$base/config_dnr_bandit_bsrnn_multi_mus64.yaml"
sha256sum -c <<'EOF'
c48284779f7d1258a6527d3aaa18a532d45c1f506e2dcc25d5ab179a8c5e2573  model_bandit_plus_dnr_sdr_11.47.chpt
c62d316a8ac066b78120f648665b81d33b507d25e2d9096f048ccc1bd91b1a78  config_dnr_bandit_bsrnn_multi_mus64.yaml
EOF
)
```

### 4. Separate a clip

```bash
uv run --extra separation-rocm python -m pewpew_syncro.benchmarks.voice_separation INPUT OUTPUT_DIR --start 0 --length 45
```

`INPUT` is an existing video or audio file; the Japanese audio track is used, picked as the pipeline picks it. Without `--start` and `--length` (seconds) the whole file is separated. `--model-dir` names another folder with the weights and config. `--cpu`, with `--extra separation-cpu`, runs without a GPU, much slower.

`OUTPUT_DIR` then holds:

- `voice.wav`: the `speech` stem.
- `rest.wav`: `music` plus `effects`, the track without speech.
- `trial.json`, also printed:

| Field | Meaning |
| --- | --- |
| `audio_seconds`, `wall_seconds` | length of the excerpt; time of `msst inference`, including model loading and writing the stems, without audio extraction and mixing |
| `seconds_per_audio_minute`, `episode_24min_seconds` | that rate per audio minute and for a 24-minute episode; a short excerpt overstates it, because model loading counts |
| `device` | `cpu` or the GPU name |
| `peak_vram_reserved_gib`, `peak_vram_allocated_gib` | torch's `max_memory_reserved` and `max_memory_allocated`; `null` on the CPU. Memory outside torch's allocator is not counted ([Peak VRAM and the limit](../benchmarks/bench.md#peak-vram-and-the-limit)) |
| `vram_limit_gib`, `vram_within_limit` | the 8 GiB limit and whether the reserved peak is within it; `null` on the CPU |
| `peak_rss_gib` | peak host memory of the Python process (`ru_maxrss`), without ffmpeg |
| `error` | `null`, or the exception; the exit status is then 1. A process that the system kills writes no report |

The script sets no allocator variables.

## Hosts to allow

For the founder: Settings → Sandbox network.

| Needed for | Hosts | Step |
| --- | --- | --- |
| Python packages, including the `pesq` source | `pypi.org`, `files.pythonhosted.org` | 1 |
| torch, torchaudio, triton-rocm | `download.pytorch.org` (index), `download-r2.pytorch.org` (wheel files) | 1 |
| Weights and config | `github.com`, `release-assets.githubusercontent.com` (redirect target) | 3 |
| Python 3.12, only if uv has to download it | `releases.astral.sh`; with it blocked, uv 0.13.13 still got Python with the two GitHub hosts open | 1 |

Not needed for these steps: `repo.amd.com` (the trial extras take packages only from PyPI and the PyTorch index), `huggingface.co` and `zenodo.org`.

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

**CPU only: says nothing about the GPU or about separation quality.** Run on 2026-12-05 in the agent sandbox (20 logical CPUs, `separation-cpu`, torch 2.11.0+cpu). `dbz-goku-vs-vegeta` is only on the founder's machine, so the input was the first 45 s of the [bench clip](../benchmarks/clips.md) `humanity-balloons-1937`:

```bash
HF_HUB_OFFLINE=1 uv run --extra separation-cpu python -m pewpew_syncro.benchmarks.voice_separation \
  benchmarks/media/humanity-balloons-1937/clip.mkv benchmarks/results/voice-separation/cpu --start 0 --length 45 --cpu
```

| Value | Result (CPU only) |
| --- | --- |
| Audio | 44.98 s |
| Wall time | 365.35 s |
| Per audio minute | 487 s |
| Extrapolated to a 24-minute episode | 11,697 s (about 3 h 15 min) |
| Peak host RSS | 1.88 GiB |
| Peak VRAM | `null` (CPU) |
| Error | none |

`voice.wav` and `rest.wav` were written and neither is silent. Nobody listened to them.

## Founder GPU measurement

Pending: no run has reached the separation yet. On the RX 9070, after steps 1 to 3, with no allocator variable set:

```bash
unset PYTORCH_ALLOC_CONF PYTORCH_HIP_ALLOC_CONF PYTORCH_CUDA_ALLOC_CONF
```

### Input clip

The input is the local clip [`dbz-goku-vs-vegeta`](../benchmarks/clips.md). **No command fetches it:** it is not in git, and `pewpew-syncro-fetch-clips` skips it. Copy your own `Vegeta-Vs-Goku.mp4` to `benchmarks/clips/dbz-goku-vs-vegeta/Vegeta-Vs-Goku.mp4` in the checkout the commands run in; another checkout does not have it. Then check it against the size and SHA-256 in its [`metadata.json`](../../benchmarks/clips/dbz-goku-vs-vegeta/metadata.json) (11,712,620 bytes):

```bash
cp /path/to/Vegeta-Vs-Goku.mp4 benchmarks/clips/dbz-goku-vs-vegeta/
sha256sum -c <<'EOF'
69a4cabe7a1dda90c158bfbb7e34edb3336bee285c137438c5303cf9447f4259  benchmarks/clips/dbz-goku-vs-vegeta/Vegeta-Vs-Goku.mp4
EOF
```

Go on only if it prints `OK`.

### Measurement

On the full clip (195.3 s):

```bash
uv run --extra separation-rocm python -m pewpew_syncro.benchmarks.voice_separation \
  benchmarks/clips/dbz-goku-vs-vegeta/Vegeta-Vs-Goku.mp4 benchmarks/results/voice-separation/dbz-gpu
```

Hand over:

- The date of the run, the GPU and the output of [step 2](#2-verify-the-gpu).
- The printed JSON (also in `benchmarks/results/voice-separation/dbz-gpu/trial.json`), also after an error.
- Any crash or instability (traceback, GPU reset, driver messages, freeze, killed process with its terminal output), or "none", and the number of runs.
- The [listening rating](#founder-listening-rating).

### First attempt: setup failure

The founder ran the measurement command once on the RX 9070. It stopped before the separation because the input clip was missing. This is a **setup failure, not a BandIt Plus failure**, and gives no runtime, VRAM or quality result. The only GPU fact: torch saw a GPU under `separation-rocm`. No date, step 2 output or listening rating was handed over.

Lines from the output (traceback and ffmpeg banner left out; `FfmpegError`, raised in `extract_excerpt`):

```text
(null): No such file or directory
pewpew_syncro.steps.ffmpeg.FfmpegError: ffmpeg failed with exit code 254:
[in#0 @ 0x55bfabf6c900] Error opening input: No such file or directory
Error opening input file benchmarks/clips/dbz-goku-vs-vegeta/Vegeta-Vs-Goku.mp4.
Error opening input files: No such file or directory
```

The printed JSON, with the ffmpeg output in `error` shortened to `[...]`:

```json
{
  "input": "benchmarks/clips/dbz-goku-vs-vegeta/Vegeta-Vs-Goku.mp4",
  "start": null,
  "length": null,
  "device": "cuda:0 (AMD Radeon Graphics)",
  "audio_seconds": null,
  "wall_seconds": null,
  "seconds_per_audio_minute": null,
  "episode_24min_seconds": null,
  "peak_vram_reserved_gib": null,
  "peak_vram_allocated_gib": null,
  "vram_limit_gib": 8,
  "vram_within_limit": null,
  "peak_rss_gib": 0.72,
  "error": "FfmpegError: ffmpeg failed with exit code 254:\n[...]\nError opening input files: No such file or directory"
}
```

## Founder listening rating

Pending. After listening to `voice.wav` and `rest.wav`, rate each point from 1 to 5 (5 = best) with a short comment:

- **Voice clean:** is `voice.wav` free of music and effects?
- **Artefacts:** are both files free of distortion, warbling or dropouts? (5 = none)
- **Dialogue kept out of rest:** is `rest.wav` free of speech?
- **Overall:** good enough to continue with BandIt Plus? Does `rest.wav` keep music and effects well?

## Recommendation

Pending.
