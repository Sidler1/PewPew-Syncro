# Voice separation trial: BandIt Plus

State as of 2026-12-06. Candidate and alternatives: [local-ai-stack.md, section 5](local-ai-stack.md#5-voice-separation-remove-speech-keep-music-and-effects). Outcome: BandIt Plus ran on the RX 9070, the separation quality is not rated yet ([recommendation](#recommendation)).

## Purpose

The app now has an opt-in step built from this trial: [Voice separation in usage.md](../usage.md#voice-separation) (`--separate-voice`, off by default). The sections below are the trial itself.

A trial, not an integration: find out whether BandIt Plus removes Japanese speech and keeps music and effects well enough, and what it costs on the RX 9070. The app pipeline and the default install stay unchanged: the packages are optional extras in `pyproject.toml` (`separation-rocm`, `separation-cuda`, `separation-cpu`), and the trial ran through a script, `benchmarks/voice_separation.py`, that is **gone**: it handed the whole file to one `msst inference` call (`run_msst`), a second code path next to the step's worker. The only path now is `separate()` in [`separation_worker.py`](../../src/pewpew_syncro/separation_worker.py), which the step runs and `pewpew-syncro-bench --separation` measures (runtime and peak VRAM and RAM as `SeparationStats`). The figures below were **measured with the old whole-file script** and stay as history, unless a section says otherwise; their commands are given for the remaining path under [Separate a clip](#4-separate-a-clip).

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

The project's `rocm` extra cannot be reused: `msst` 0.1.0 requires `torch<2.12`, the project pins torch 2.15.0, and the `rocm7.14` index has no torch below 2.14 for Python 3.12. `separation-rocm` therefore uses torch 2.11.0 from the `rocm7.2` index. It conflicts with `rocm`, `rocm-gfx110x`, `cuda`, `separation-cuda` and `separation-cpu`.

**Checked so far:** both extras are locked in `uv.lock` (uv 0.13.13). `separation-cpu` was installed and the old trial script ran [on the CPU](#cpu-sandbox-check). Under `separation-rocm`, one [run on the RX 9070](#gpu-result) separated a full clip without error. That is the only evidence for torch 2.11.0+rocm7.2 on this card (gfx1201); [MSST's compatibility notes](https://github.com/ZFTurbo/Music-Source-Separation-Training/blob/main/docs/compatibility.md) mention CUDA, not ROCm.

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
uv run --extra separation-rocm python -m pewpew_syncro.separation_worker INPUT --language ja \
  --ffmpeg "$(command -v ffmpeg)" --model-dir benchmarks/media/bandit-plus \
  --voice-out OUTPUT_DIR/voice.wav --background-out OUTPUT_DIR/rest.wav
```

`INPUT` is an existing video or audio file; the audio track of `--language` is used, picked as the pipeline picks it. The whole file is separated, in parts of 300 s with 5 s of overlap ([usage.md](../usage.md#voice-separation)); an excerpt is not cut by the worker, so cut it first with ffmpeg if you need one. `--model-dir` names the folder with the weights and config (step 3; the step itself uses `~/.cache/pewpew-syncro/bandit-plus/`). `--cpu`, with `--extra separation-cpu`, runs without a GPU, much slower. To measure the step on the public clips and score the stems, use `pewpew-syncro-bench --separation` ([bench.md](../benchmarks/bench.md#separation-quality)).

The worker writes `voice.wav` (the `speech` stem) and `rest.wav` (`music` plus `effects`, the track without speech), and prints one JSON line as the last line of stdout, the `SeparationStats`:

| Field | Meaning |
| --- | --- |
| `wall_seconds` | the whole call, including audio extraction, model loading and the stems |
| `extract_seconds`, `model_seconds`, `mix_seconds` | extraction of the track; the model, with its loading; summing the background and writing the stems |
| `peak_vram_reserved_gib`, `peak_vram_allocated_gib` | torch's `max_memory_reserved` and `max_memory_allocated`; `null` on the CPU. Memory outside torch's allocator is not counted ([Peak VRAM and the limit](../benchmarks/bench.md#peak-vram-and-the-limit)) |
| `peak_rss_gib` | peak host memory of the worker process (`ru_maxrss`), without ffmpeg |

The worker sets no allocator variables.

**History: the old script.** The runs below were made with `python -m pewpew_syncro.benchmarks.voice_separation INPUT OUTPUT_DIR [--start S --length L] [--cpu]`, which wrote `voice.wav`, `rest.wav` and a `trial.json` with `audio_seconds`, `wall_seconds` (the time of `msst inference` alone, with model loading and writing, without extraction and mixing), `seconds_per_audio_minute`, `episode_24min_seconds`, `device`, the VRAM peaks, `vram_limit_gib` (8), `vram_within_limit`, `peak_rss_gib` and `error`. Its `wall_seconds` is therefore not the `wall_seconds` of `SeparationStats`.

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

Sources read on 2026-12-07.

| Item | Licence | Source |
| --- | --- | --- |
| `msst` 0.1.0 / MSST code | MIT | [PyPI](https://pypi.org/project/msst/0.1.0/), [LICENSE](https://github.com/ZFTurbo/Music-Source-Separation-Training/blob/main/LICENSE) |
| Original BandIt code | Apache-2.0 | [kwatcharasupat/bandit LICENSE](https://github.com/kwatcharasupat/bandit/blob/main/LICENSE) |
| **BandIt Plus weights and config, as the app downloads them** (release `v.1.0.3`) | **Non-commercial (CC BY-NC 4.0), inherited from the authors' checkpoint. The release itself states no licence.** The release has no description and no licence file among its assets, and the [model list](https://github.com/ZFTurbo/Music-Source-Separation-Training/blob/main/docs/pretrained_models.md) names no licence | [release](https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/tag/v.1.0.3), [API](https://api.github.com/repos/ZFTurbo/Music-Source-Separation-Training/releases/tags/v.1.0.3) |
| Authors' checkpoints ([Zenodo record 10160698](https://zenodo.org/records/10160698), "Model Weights for A Generalized Bandsplit Neural Network for Cinematic Audio Source Separation", Watcharasupat et al., 2023-11-20) | **CC BY-NC 4.0** (non-commercial, attribution), open access | [record API](https://zenodo.org/api/records/10160698), field `metadata.license.id` = `cc-by-nc-4.0` |
| Divide and Remaster training data v1 and v2 | **CC BY 4.0** on the two Zenodo records. The audio in it is mixed from LibriSpeech, FMA and FSD50K, whose tracks carry their own licences | [record 5574713](https://zenodo.org/api/records/5574713), [record 6949108](https://zenodo.org/api/records/6949108) (`metadata.license.id` = `cc-by-4.0` for both); [DnR v3 paper](https://arxiv.org/html/2407.07275) (only 10.5 % of FMA tracks allow commercial use) |
| Other dependencies | Not audited | |

**How the MSST file is linked to the authors' checkpoint.** The MSST file is not byte-identical to any file of the Zenodo record, but it is a slimmed copy of one. Both are PyTorch zip archives. All 1,540 distinct tensor blobs (size and CRC-32) of `model_bandit_plus_dnr_sdr_11.47.chpt` (148,891,175 bytes, MD5 `53437898aa69f8845a7f8569ec89088f`) are inside `dnr-3s-mus64-l1snr-plus.ckpt` (446,403,715 bytes, MD5 `aac7e202a91de2c354a18606236a8038`, the Zenodo file whose name matches the config's `mus64`). The Zenodo file holds 296 MB more, about twice the model size, which fits the optimizer state of a training checkpoint. So the MSST release is a repackaged copy of the authors' weights: the weights are the authors' work, and their licence applies. This was found by comparing the archive tables of both files; no model was loaded and no output was compared. The MSST repository never says who trained the weights: the [commit adding the model](https://github.com/ZFTurbo/Music-Source-Separation-Training/commit/9fbe4b6b6908ee521df9bd9a3632bc562093a4f1) and the release notes are silent. The maintainer [says](https://github.com/ZFTurbo/Music-Source-Separation-Training/issues/254#issuecomment-5914058767) that he released his own checkpoints under MIT, and [that](https://github.com/ZFTurbo/Music-Source-Separation-Training/issues/90#issuecomment-2455294869) not all models were posted by him and he cannot decide for each; he does not name BandIt Plus (comments read 2026-12-07).

**Consequences.**

- **Weights: non-commercial.** CC BY-NC 4.0 permits private and research use with attribution to the authors and bars commercial use. A non-commercial licence is not a free-software licence, so these weights cannot be combined with GPL-3.0 code in one distributed work. The repository does not ship them: the user downloads them, so the GPL is not breached, but the restriction binds every user.
- **MSST's copy has no licence text of its own.** Where the release says nothing, the authors' CC BY-NC 4.0 is the only licence that can apply. If that were disputed, the fallback would be "no licence stated, so all rights reserved", which is stricter. Either way the weights are not clearly usable commercially or redistributable beyond CC BY-NC 4.0 terms.
- **Training data is mixed.** The two DnR records say CC BY 4.0, but the audio in them comes from sources with their own terms. The DnR v3 paper had to filter FMA and FSD50K to get commercially usable data, which implies that v1 and v2 were not filtered. Whether a model trained on such data carries those terms is not settled by any source read; the authors chose CC BY-NC 4.0 for the weights.
- **Not checked:** the paper's own licence and which DnR version the checkpoint was trained on. The Bandit v2 weights are covered in [Bandit v2 `multi`](#bandit-v2-multi-feasibility-and-licence): CC BY-SA 4.0.
- **Substitute.** The authors' own checkpoint has the same licence, so it is no substitute. Demucs `htdemucs_ft` is the licensed alternative: the Demucs [README](https://raw.githubusercontent.com/facebookresearch/demucs/main/README.md) and [LICENSE](https://raw.githubusercontent.com/facebookresearch/demucs/main/LICENSE) say MIT (read 2026-12-07). The README does not name the weights separately, the repository is archived (last push 2024-04-24, per the [GitHub API](https://api.github.com/repos/facebookresearch/demucs), read 2026-12-07), and the licence of its training data (MUSDB HQ and 800 more songs) was not checked. It separates vocals from the rest, not speech from music and effects, so its quality for dialogue is untested here (see [local-ai-stack.md](local-ai-stack.md#5-voice-separation-remove-speech-keep-music-and-effects)).

## CPU sandbox check

**CPU only: says nothing about the GPU or about separation quality.** Run on 2026-12-05 in the agent sandbox (20 logical CPUs, `separation-cpu`, torch 2.11.0+cpu). `dbz-goku-vs-vegeta` is only on the founder's machine, so the input was the first 45 s of the [bench clip](../benchmarks/clips.md) `humanity-balloons-1937`:

To repeat it with the remaining path (the worker has no `--start`/`--length`, so cut the excerpt first):

```bash
mkdir -p benchmarks/results/voice-separation/cpu
ffmpeg -y -i benchmarks/media/humanity-balloons-1937/clip.mkv -t 45 -c copy benchmarks/results/voice-separation/cpu/excerpt.mkv
HF_HUB_OFFLINE=1 uv run --extra separation-cpu python -m pewpew_syncro.separation_worker \
  benchmarks/results/voice-separation/cpu/excerpt.mkv --language ja --ffmpeg "$(command -v ffmpeg)" \
  --model-dir benchmarks/media/bandit-plus --cpu \
  --voice-out benchmarks/results/voice-separation/cpu/voice.wav --background-out benchmarks/results/voice-separation/cpu/rest.wav
```

**History:** the figures below were measured with the old whole-file script (`voice_separation.py ... --start 0 --length 45 --cpu`), not with the worker; its `wall_seconds` is the time of `msst inference` alone.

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

The founder ran the trial on the RX 9070: one [successful run](#gpu-result), after a [first attempt](#first-attempt-setup-failure) that failed on setup. To repeat it, do steps 1 to 3 and set no allocator variable:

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
mkdir -p benchmarks/results/voice-separation/dbz-gpu
uv run --extra separation-rocm python -m pewpew_syncro.separation_worker \
  benchmarks/clips/dbz-goku-vs-vegeta/Vegeta-Vs-Goku.mp4 --language ja --ffmpeg "$(command -v ffmpeg)" \
  --model-dir benchmarks/media/bandit-plus \
  --voice-out benchmarks/results/voice-separation/dbz-gpu/voice.wav --background-out benchmarks/results/voice-separation/dbz-gpu/rest.wav
```

The result below was measured with the old whole-file script (`python -m pewpew_syncro.benchmarks.voice_separation INPUT benchmarks/results/voice-separation/dbz-gpu`), which is gone; a run of the command above reports `SeparationStats` instead of the JSON shown.

### GPU result

History, measured with the old whole-file script. Reported by the founder on 2026-12-05; no separate run date was given.

| Item | Value |
| --- | --- |
| GPU | RX 9070, reported as `cuda:0 (AMD Radeon Graphics)`, extra `separation-rocm` |
| [Step 2](#2-verify-the-gpu) output | not handed over, so no output shows the torch version or the GPU architecture |
| Runs | 1 successful, after the failed setup attempt |
| Crashes or instability | none reported |
| Input | full clip, 195.3 s |
| Model load | 7.62 s |
| Separation (`Elapsed time`, 1 BigShifts pass) | 59.70 s |
| Wall time (`wall_seconds`) | 68.39 s |
| Per audio minute | 21.01 s |
| Extrapolated to a 24-minute episode | 504.3 s (about 8.4 min) |
| Peak VRAM, reserved / allocated | 0.97 GiB / 0.71 GiB, within the 8 GiB limit |
| Peak host RSS | 3.55 GiB |
| Error | none |

The printed JSON:

```json
{
  "input": "benchmarks/clips/dbz-goku-vs-vegeta/Vegeta-Vs-Goku.mp4",
  "start": null,
  "length": null,
  "device": "cuda:0 (AMD Radeon Graphics)",
  "audio_seconds": 195.3,
  "wall_seconds": 68.39,
  "seconds_per_audio_minute": 21.01,
  "episode_24min_seconds": 504.3,
  "peak_vram_reserved_gib": 0.97,
  "peak_vram_allocated_gib": 0.71,
  "vram_limit_gib": 8,
  "vram_within_limit": true,
  "peak_rss_gib": 3.55,
  "error": null
}
```

The run printed these warnings (paths shortened, source lines left out). The output also began with `(null): No such file or directory`, as in the first attempt; this run still finished without error.

```text
torchmetrics/utilities/imports.py:22: UserWarning: pkg_resources is deprecated as an API. [...]
asteroid/masknn/tac.py:15: SyntaxWarning: invalid escape sequence '\_'
asteroid/masknn/tac.py:42: SyntaxWarning: invalid escape sequence '\_'
msst/models/bandit/core/model/bsrnn/maskestim.py:291: UserWarning: ComplexHalf support is experimental and many operators don't support it yet. [...]
```

The first two kinds come from dependencies at import. The `ComplexHalf` warning comes from the model's mask estimation: it is a **possible precision or quality risk**, and its effect was not checked.

### First attempt: setup failure

The first run of the measurement command on the RX 9070 stopped before the separation because the input clip was missing. This is a **setup failure, not a BandIt Plus failure**, and gives no runtime, VRAM or quality result.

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

### Whole-episode run

History, measured with the old whole-file script (now removed). The founder ran the same script on the whole episode on the RX 9070 on 2026-12-06, one run, in the separation environment of the step (`UV_PROJECT_ENVIRONMENT=.venv-separation`, extra `separation-rocm`, torch 2.11.0+rocm7.2), with the weights already checked by SHA-256. This is the run that replaces the extrapolation above. The pipeline step `--separate-voice` printed no runtime or VRAM then, so the trial script was used; it called the same `extract_track` as the step's worker, but `run_msst` for the model. The episode is the one of the [bench episode run](../benchmarks/bench_episode_20261205.md) (1422.1 s of audio, the same length as in its report). The whole output is kept as [bench_separation-episode_20261206.md](../benchmarks/bench_separation-episode_20261206.md); the home path prefix in it is replaced by `<repo>`, nothing else was changed except trailing spaces at line ends. Since then the step reports its own runtime and peak memory ([Voice separation in usage.md](../usage.md#voice-separation)); the figures here stay the reference. **This run, and its 10.26 GiB of peak RAM, was made before the step separated in parts:** the trial script handed the whole file to one `msst inference` call, as the step's worker did then. The step's worker works in parts ([Peak RAM with parts](#peak-ram-with-parts-cpu)) and is now the only path, so the 10.26 GiB figure no longer describes the step.

The command of the remaining path, which reports `SeparationStats` as its last line (the figures below were not measured with it):

```bash
mkdir -p benchmarks/results/separation-episode
UV_PROJECT_ENVIRONMENT=.venv-separation uv run --extra separation-rocm python -m pewpew_syncro.separation_worker \
  benchmarks/results/episode.mkv --language ja --ffmpeg "$(command -v ffmpeg)" --model-dir benchmarks/media/bandit-plus \
  --voice-out benchmarks/results/separation-episode/voice.wav --background-out benchmarks/results/separation-episode/rest.wav
```

| Item | Value |
| --- | --- |
| GPU | RX 9070, reported as `cuda:0 (AMD Radeon Graphics)` |
| Input | whole episode, 1422.14 s |
| Model load | 9.36 s |
| Separation (`Elapsed time`, 1 BigShifts pass) | 384.16 s |
| Wall time (`wall_seconds`) | 394.62 s (about 6.6 min), 3.6 times faster than real time |
| Per audio minute | 16.65 s |
| Peak VRAM, reserved / allocated | 0.97 GiB / 0.71 GiB, within the 8 GiB limit |
| Peak host RSS | 10.26 GiB (3.55 GiB on the 195.3 s clip, so it grows with the length of the track) |
| Error | none |

`wall_seconds` is the time of `msst inference`; ffmpeg extraction and the mixing of the background stem come on top and are not measured. The same warnings as in the [clip run](#gpu-result) were printed, including `ComplexHalf`. The founder gave no listening impression for this run.

The 504.3 s extrapolated from the clip was too high: the episode took 394.62 s, close to the 399.6 s the script extrapolated for 24 minutes from this very run. The peak VRAM did not change with the length (0.97 GiB reserved in both runs).

## Peak RAM with parts (CPU)

**CPU only: says nothing about the GPU, the speed on it or the separation quality.** The step's worker (`separation_worker.py`) separates the track in parts of 300 s that overlap by 5 s, with the model loaded once and the stems appended with a linear crossfade ([usage.md](../usage.md#voice-separation)). The founder's 10.26 GiB for the 1422 s episode was [measured before this](#whole-episode-run). This section checks, in the agent sandbox, that the peak RAM no longer follows the length of the track. It was run on 2026-12-06 (20 logical CPUs, `separation-cpu`, torch 2.11.0+cpu), at the commit that introduced the parts.

The old trial script (`benchmarks/voice_separation.py`, removed since) did not go through the parts (it called `run_msst` on the whole excerpt), so the worker itself was run. Its last output line is the JSON of `SeparationStats`, whose `peak_rss_gib` is the `ru_maxrss` of the worker process (without ffmpeg).

```bash
UV_PROJECT_ENVIRONMENT=.venv-separation uv sync --extra separation-cpu
UV_PROJECT_ENVIRONMENT=.venv-separation uv run python -c "from pewpew_syncro.separation import ensure_models; print(ensure_models())"  # downloads, SHA-256 checked

# synthetic input: a 220 Hz tone plus pink noise, amplitude-modulated, as the Japanese audio track of a tiny video
mk() { ffmpeg -v error -y -f lavfi -i "testsrc=duration=$2:rate=25:size=64x48" -f lavfi -i "sine=f=220:d=$2:r=44100" \
  -f lavfi -i "anoisesrc=d=$2:r=44100:a=0.1:c=pink" -filter_complex "[1:a][2:a]amix=inputs=2:normalize=0,tremolo=f=3:d=0.7[a]" \
  -map 0:v -map "[a]" -c:v mpeg4 -c:a aac -metadata:s:a:0 language=jpn "$1"; }
mk benchmarks/results/chunking/short-60s.mkv 60
mk benchmarks/results/chunking/part-299s.mkv 299
mk benchmarks/results/chunking/long-610s.mkv 610

for name in short-60s part-299s long-610s; do   # one after the other, so that the runs do not slow each other
  .venv-separation/bin/python -m pewpew_syncro.separation_worker benchmarks/results/chunking/$name.mkv --language ja \
    --ffmpeg "$(command -v ffmpeg)" --model-dir "$XDG_CACHE_HOME/pewpew-syncro/bandit-plus" \
    --voice-out benchmarks/results/chunking/$name.voice.wav --background-out benchmarks/results/chunking/$name.background.wav --cpu \
    > benchmarks/results/chunking/$name.stdout 2> benchmarks/results/chunking/$name.stderr
done
```

(`benchmarks/results/` is git-ignored. The weights are in `$XDG_CACHE_HOME/pewpew-syncro/bandit-plus/`, the default of the step.) The parts are counted from the model's progress bars, one per model call. The sizes in samples, including the model's own padding, were 3,042,916 for the 60 s track, 13,582,948 for the 299 s track, and 13,626,900, 13,626,900 and 1,279,404 for the 610 s track.

| Track | Parts (model calls) | Wall time | Per second of audio | Peak RSS |
| --- | --- | --- | --- | --- |
| 60 s | 1 | 476.65 s | 7.9 s | 1.96 GiB |
| 299 s (just under one part) | 1 | 2026.44 s (33.8 min) | 6.8 s | 2.79 GiB |
| 610 s (610.02 s) | 3 (0 to 300 s, 295 to 595 s, 590 to 610 s) | 4269.79 s (71.2 min) | 7.0 s | 3.18 GiB |

All three runs ended with exit status 0, and the stems have the length of the input. The model load took 8.6 to 8.9 s in each. The wall time is dominated by the model, as on the [first CPU check](#cpu-sandbox-check) (about 8 s per second of audio there).

**Result.** The peak RAM does not follow the length of the track: a track ten times longer than the short one (610 s against 60 s) peaks at 1.6 times its RAM, not ten times, and from one full part (299 s) to three parts (610 s) it rises by 0.39 GiB (14 %) while the audio doubles. What makes the RAM larger is the size of a part: 60 s gives 1.96 GiB and a full part of 300 s about 2.8 GiB. For comparison, the unchunked GPU run needed 3.55 GiB for a 195 s clip and 10.26 GiB for the 1422 s episode, which grew with the track. These are different devices (GPU against CPU), so this is not a like-for-like comparison, and an unchunked CPU run of the 610 s track was not made (about 70 min).

**Not measured.** The small rise from one to three parts could be a one-off cost of the second part (allocator reserve, the held-back overlap and the buffers of the open stem files) or a slow growth with the number of parts. Only 1 and 3 parts were run; a 24-minute episode is 5 parts and would take about 2.8 h on this CPU, so it was not run. The input is synthetic (tone and noise, no speech), so the separated content and the quality say nothing. Nobody listened to the stems, and a check for audible seams on the episode waits for the separation quality metric.

## Founder listening rating

The founder gave no rating, so nothing is known about the separation quality. Scale: 1 to 5 (5 = best) with a short comment, after listening to `voice.wav` and `rest.wav`.

**Rating the quality with the bench.** `pewpew-syncro-bench --separation` is the way to rate it: it runs the pipeline's separation step on the public clips, scores the stems with [three metrics](../benchmarks/bench.md#separation-quality) (voice leakage, RMS in the cues, music and effects lost outside them) and writes a 20 s listening excerpt of the mix and of the background per clip. [`scripts/bench-separation.sh`](../benchmarks/bench.md#separation-script) does setup, clip fetch and run in one command. The metrics do not replace the listening ratings below, which stay open.

| Point | Question | Rating |
| --- | --- | --- |
| Voice clean | Is `voice.wav` free of music and effects? | not provided |
| Artefacts | Are both files free of distortion, warbling or dropouts? (5 = none) | not provided |
| Dialogue kept out of rest | Is `rest.wav` free of speech? | not provided |
| Overall | Good enough to continue with BandIt Plus? Does `rest.wav` keep music and effects well? | not provided |

## Recommendation

**Continue with BandIt Plus, up to a listening check; do not integrate it before that check passes.** No alternative needs testing now.

| Criterion | Finding | Verdict |
| --- | --- | --- |
| Runtime of a whole episode | Measured: 394.62 s (about 6.6 min) for 1422.14 s of audio, 3.6 times faster than real time ([whole-episode run](#whole-episode-run)). It would add to ASR and translation, which the bench derives as [2.7 min per episode for `best`](../benchmarks/bench_best_20261205.md) on the RX 9070 | Fast enough to continue, though it would be the larger share of the run |
| Peak VRAM against 8 GiB | 0.97 GiB reserved by torch, on the clip and on the whole episode | Passes with a wide margin |
| Peak host memory | 10.26 GiB RSS on the whole episode | Fine on a 62 GiB machine; it grows with the length of the track |
| Stability | Two successful runs, a 195.3 s clip and a whole episode, no crash or instability reported | No problem seen; no repeated or longer runs |
| Founder's rating | not provided | **Open, and decisive** |

Runtime, VRAM and stability give no reason to switch. Quality is the purpose of the trial and is still unjudged, and the `ComplexHalf` [warning](#gpu-result) is a possible quality risk.

Next:

1. Listen to `voice.wav` and `rest.wav` in `benchmarks/results/voice-separation/dbz-gpu/` on the founder's machine and fill in the [rating](#founder-listening-rating). No new run is needed while the files are there.
2. If the overall answer is yes, continue. Before an integration: mind the non-commercial [weights licence](#licences); the torch version conflict is solved by the separate `.venv-separation` of the [step](../usage.md#voice-separation), and the whole episode has [run](#whole-episode-run).
3. If it is no, test Demucs `htdemucs_ft`, the [fallback in the research](local-ai-stack.md#5-voice-separation-remove-speech-keep-music-and-effects), on the same clip. It is trained on music, so listen for what lands in the wrong stem.

## Bandit v2 `multi`: feasibility and licence

Checked on 2026-12-07 on the CPU, without a GPU, a bench or a founder run, as the preparation for the measurement named in [state-of-the-art.md](state-of-the-art.md). No app code was changed. This section is the state of that check; later results:

- **CPU, 30 s windows** of the five public clips: where the model puts the speech, in [separation-parts-eval.md, section 8](../benchmarks/separation-parts-eval.md#8-bandit-v2-multi-per-stem-on-30-s-windows-cpu).
- **GPU, founder run of 2026-12-15** (RX 9070, opt-in `bandit-v2-multi` with `--inference-batch-size 1`): leakage, runtime and peak VRAM per clip are in [bench_separation-bandit-v2_20261215.md](../benchmarks/bench_separation-bandit-v2_20261215.md) (seven clips: the five 1936 films, the built clip, `dbz-goku-vs-vegeta`), and BandIt Plus next to Bandit v2 on the four Overlord clips in [bench_separation-overlord_20261215.md](../benchmarks/bench_separation-overlord_20261215.md) and [bench_separation-overlord-bandit-v2_20261215.md](../benchmarks/bench_separation-overlord-bandit-v2_20261215.md). The groups are read apart in [section 9](../benchmarks/separation-parts-eval.md#9-founder-gpu-run-of-2026-12-15-bandit-v2-and-overlord). Peak VRAM was 1.30 GiB reserved and 0.98 GiB allocated on every clip of the seven-clip block, against the expectation of about 1 GiB; the leakage is below 0.5 on four of the five 1936 films and 0.602 on `sisters-gion-quiet-1936`. Silero is the judge and does not hear shouts.
- **Still open:** the peak VRAM with the pinned 8 chunks (not run), the listening verdict (the listening sheet is empty, nobody listened), the BandIt Plus per-cue-kind rows on `dbz-goku-vs-vegeta` (that block is Bandit v2 only) and the CER and chrF of the Overlord clips (that run crashed with a `ModuleNotFoundError` from transformers).

**Premise.** The app has no Bandit v2 support: a search of `src/`, `scripts/` and `tests/` for `bandit v2`, `bandit_v2`, `bandit-v2` and `banditv2` finds nothing. The only places are research text in `docs/research/`. The worker loads BandIt Plus only: `separation_worker.py:107-115` calls `msst.Separator(..., model_type="bandit")`, and `separation.py:31-37` names the BandIt Plus release, checkpoint, config and SHA-256.

**Verdict: feasible, with no new dependency, but not by changing the config alone.** `msst` 0.1.0 (the pinned version) has the Bandit v2 architecture, and the checkpoint loads on the CPU after a one-time key rename. Three changes in the worker are needed (below). Nothing was heavier than a small code change.

### Evidence

| Question | Finding |
| --- | --- |
| Is the architecture in the pinned `msst`? | Yes. The wheel has `msst/models/bandit_v2/` and `utils/settings.py` builds `Bandit(**config.kwargs)` for `model_type="bandit_v2"`. Its imports are `torch`, `torchaudio`, `pytorch_lightning` and `librosa`; all are in the existing `separation-*` extras (`msst[bandit]==0.1.0` pulls `pytorch-lightning` and `torchaudio`; `librosa`, `omegaconf`, `ml-collections` and `matplotlib` are `msst` core dependencies). The Bandit v2 reference repository is **not** needed |
| Does `Separator` load the checkpoint as published? | **No.** The Zenodo file is a training checkpoint: `state_dict` has 2,952 entries, 2,946 prefixed `model.` and 6 `loss_handler.*` (loss weights). `msst` loads strictly and fails with "Missing key(s) in state_dict: stft.window, istft.window, band_split…" |
| Does it load after renaming? | Yes. Dropping `loss_handler.*` and removing the `model.` prefix gives 2,946 tensors (62,949,730 parameters, 148,863,661 bytes as a `{"state_dict": ...}` file). `Separator(config_path, checkpoint_path, model_type="bandit_v2", force_cpu=True)` then loads in 2.4 s. Both the Zenodo file and the renamed file load with `torch.load(weights_only=True)`, so no pickle code has to run |
| Stems | `separator.instruments` and the result keys are `speech`, `music`, `sfx` (not `effects`). 4 s of synthetic stereo 44.1 kHz audio, shape `(2, 176400)`, gave three stems of shape `(2, 192001)`, float32: the model runs at 48 kHz, `Separator.separate(audio, sample_rate=44100)` resamples the input to 48 kHz with librosa and does **not** resample the result back. The speech stem was silent for the tone and noise input; no quality was judged |
| Runtime | 36.8 s for that 4 s on the CPU (default inference: 8 s chunks, `num_overlap` 4). Only a CPU figure; no GPU speed, VRAM or half-precision behaviour was measured in this check. The GPU speed and VRAM of the run of 2026-12-15 are in [bench_separation-bandit-v2_20261215.md](../benchmarks/bench_separation-bandit-v2_20261215.md), see the list above; the block says nothing about half precision |
| Environment of the check | A fresh venv inside the worktree (the worktree had no `.venv-separation`): Python 3.12, `torch` 2.11.0+cpu and `torchaudio` 2.11.0+cpu (the pins of the extras), `msst` 0.1.0 installed without dependencies, `pytorch-lightning` 2.6.6, `librosa` 1.0.1, `numpy` 2.5.5, `omegaconf` 2.4.0, `ml-collections` 1.1.0, `matplotlib`. The ROCm 7.2 and CUDA builds of torch were not run |

**Source facts.** Model: [Zenodo record 12701995](https://zenodo.org/records/12701995) ("Model Weights for Remastering Divide and Remaster", Watcharasupat, Wu and Orife, 2024-07-09), seven checkpoints of 446,680,129 bytes each (`fra`, `fao`, `eng`, `cmn`, `deu`, `spa`, `multi`). The record publishes **MD5 only**, `fea2868787551b0cff36cfcf7c3622a3` for `checkpoint-multi.ckpt`; the downloaded file matched it and has SHA-256 `abcfccf65446752a057f4a302c941479a54b7560ebf8d7bca039d2ea98e64cfc`. File URL: `https://zenodo.org/api/records/12701995/files/checkpoint-multi.ckpt/content` (the first download attempt got an HTTP 500 and the repeat worked). Config: [`configs/config_dnr_bandit_v2_mus64.yaml`](https://github.com/ZFTurbo/Music-Source-Separation-Training/blob/4918d9810e4b4238b98c00046c3f3f9169e0d246/configs/config_dnr_bandit_v2_mus64.yaml) of the MSST repository, last changed in commit `4918d98` (2024-07-20), 1,948 bytes, SHA-256 `b7062645d3fcd996b2f6da6119775100faf3c5c91f7d048fe8f6d1a1f1453232`, with `sample_rate: 48000`, `chunk_size: 384000`, stems `['speech', 'music', 'sfx']`, `rnn_type: "GRU"`, `n_sqm_modules: 8`, 64 musical bands, 1 input channel (the model separates each stereo channel on its own). BandIt Plus, for comparison, runs at 44.1 kHz with a 149 MB file, so this model is three times as large to download.

### Plan for the next task

1. **Download** (`separation.py`): add the Zenodo URL, the size and the SHA-256 above next to the BandIt Plus entries; `_download` currently builds every URL as `RELEASE_URL/<name>`, so the URL has to become per file. Keep BandIt Plus the default; Bandit v2 is a choice, because its licence differs (below).
2. **Config:** ship the 1.9 kB MIT-licensed file with the app (or trimmed to `audio`, `kwargs`, `training.instruments` and `inference`, which was not tested), so that no extra host is needed. Fetching it instead needs `raw.githubusercontent.com` pinned to the commit above.
3. **Loader** (`separation_worker.load_separator`, the only place that touches `msst`): `model_type="bandit_v2"`, the v2 config, and a model-only checkpoint made once in the worker (torch is in the separation environment, not in the app's): `torch.load(raw, weights_only=True)`, drop `loss_handler.*`, strip `model.`, save `{"state_dict": ...}` next to the download and move it into place atomically. The SHA-256 check stays on the downloaded file.
4. **Stem mapping** (`separation_worker.separate`, the `speech`/`music`/`effects` check and the `joined` dict): require `speech`, `music`, `sfx`; voice = `speech`, background = `music + sfx`, as for BandIt Plus (background = music plus effects). "Mix minus speech" was not needed and was not tested.
5. **Sample rate:** resample each stem from 48 kHz back to the track's 44.1 kHz (`librosa.resample`, already installed) before `fit_stem`; the stems are 1 sample longer than 4 s at 48 kHz, which the one-frame tolerance of `fit_stem` and `check_stem_lengths` absorbs. The extracted track stays 44.1 kHz.
6. **Dependencies:** none; `pyproject.toml` and `uv.lock` stay as they are.
7. **Hosts** for the next task and for the founder run: `zenodo.org` (the file; the record API for the check), plus the hosts the trial already lists (`pypi.org`, `files.pythonhosted.org`, `download.pytorch.org`; see [Hosts to allow](#hosts-to-allow)). `github.com` is not needed for this model unless the config is fetched. By the project's rules the GPU measurement (the two fight clips and an episode, [state-of-the-art.md](state-of-the-art.md)) went into the one collected founder script, not a separate run; the clips of that script have run (see the list above), the episode run crashed in step `transcribe` ([block](../benchmarks/bench_separation-episode_20261215.md)) and has no value.

Hosts reached in this check: `zenodo.org`, `github.com`, `raw.githubusercontent.com`, `api.github.com`, `pypi.org`, `files.pythonhosted.org` and `download.pytorch.org`. `creativecommons.org` was blocked by the sandbox and was not worked around, so the CC legal code below was not read in this check.

### Licence: CC BY-SA 4.0 weights against CC BY-NC 4.0

| Item | Licence | Source |
| --- | --- | --- |
| Bandit v2 weights (all seven checkpoints, `multi` included) | **CC BY-SA 4.0** | [record API](https://zenodo.org/api/records/12701995), `metadata.license.id` = `cc-by-sa-4.0` |
| Bandit v2 code | Apache-2.0 | [bandit-v2 LICENSE](https://github.com/kwatcharasupat/bandit-v2/blob/main/LICENSE) (GitHub API `spdx_id`) |
| MSST code, the config file | MIT | [MSST LICENSE](https://github.com/ZFTurbo/Music-Source-Separation-Training/blob/main/LICENSE) |
| BandIt Plus weights (the current model) | CC BY-NC 4.0, see [Licences](#licences) | [record 10160698](https://zenodo.org/api/records/10160698) |

What this means, in short (general properties of the two licences; the legal code of CC BY-SA 4.0 is at [creativecommons.org](https://creativecommons.org/licenses/by-sa/4.0/legalcode) and was not read in this check):

- **Use.** BY-SA allows commercial use; BY-NC does not. For the app this is the reason to look at Bandit v2: the BandIt Plus restriction (non-commercial use only, binding every user) does not apply to the Bandit v2 weights.
- **Attribution.** Both need credit to the authors; the app's licence page would have to name the Bandit v2 authors, the record and the licence.
- **Redistribution.** BY-SA requires that a copy of the weights, or a modified version of them, is shared under CC BY-SA 4.0 (or a licence it lists as compatible), with attribution and a note of the changes. The renamed, model-only checkpoint of step 3 is such a modified copy. The app does not ship weights: the user downloads the file from Zenodo and the conversion happens on the user's machine, so nothing is redistributed by the project. Publishing the converted file, a fine-tuned or quantised model, or a bundle with the app would be redistribution and would need the BY-SA terms.
- **Not settled by any source read here:** whether the separated audio is itself covered by the share-alike clause, and the licences of the training data (Divide and Remaster v3 is built from LibriSpeech, FMA and FSD50K material, see the table under [Licences](#licences)). The authors state CC BY-SA 4.0 for the weights; a legal reading is left to the project.
