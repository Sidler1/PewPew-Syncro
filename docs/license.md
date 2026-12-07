# Licenses

PewPew-Syncro is licensed under GPL-3.0-or-later; the text is in [LICENSE](../LICENSE).

This page lists the licenses of the direct runtime dependencies and of the default models, and whether each is compatible with GPL-3.0. It is not legal advice. Licenses were read from the package metadata on pypi.org, the license files inside the wheels and the upstream repositories on github.com and huggingface.co and the Zenodo records (zenodo.org); "unclear" means they could not be checked. Versions are the ones pinned in `pyproject.toml`.

The repository contains none of these packages or models. `uv sync` installs the packages and `pewpew-syncro-fetch-models` downloads the models on the user's machine. Compatibility matters most for anyone who redistributes an installed environment, a container image or the models together with this code.

## Python dependencies

"Compatible" means the license is on the FSF list of GPL-compatible licenses, so the package can be used with GPL-3.0-or-later code.

| Package | Extra | License | Source | GPL-3.0 |
| --- | --- | --- | --- | --- |
| `transformers` 5.24.1 | all | Apache-2.0 | PyPI, GitHub `LICENSE` | Compatible (Apache-2.0 is compatible with GPL-3.0, not with GPL-2.0) |
| `silero-vad` 6.3 | all | MIT | PyPI classifier, GitHub `LICENSE` | Compatible |
| `imageio-ffmpeg` 0.8.2 | all | BSD-2-Clause | PyPI, wheel `LICENSE` | Compatible. The ffmpeg binary in its wheel is covered in [Other components](#other-components) |
| `soundfile` 0.14.0 | all | BSD-3-Clause | PyPI, GitHub `LICENSE` | Compatible |
| `torch` 2.15.0 | rocm, rocm-gfx110x, cuda | BSD-style; PyPI lists `Apache-2.0 AND Apache-2.0 WITH LLVM-exception AND BSD-2-Clause AND BSD-3-Clause AND BSL-1.0 AND ISC AND MIT AND Zlib` | PyPI (default build) | Compatible. The `+rocm` and `cu132` wheels from download.pytorch.org were not opened |
| `torchaudio` 2.11.1 | rocm, rocm-gfx110x, cuda | BSD-2-Clause | PyPI, GitHub `LICENSE` | Compatible |
| `triton-rocm` 3.9.0 | rocm, rocm-gfx110x | MIT | wheel metadata | Compatible |
| `rocm-sdk-core` 7.14.* | rocm, rocm-gfx110x | Mixed; the wheel metadata has no license field. The license files inside are MIT, NCSA and Apache-2.0 with LLVM exception | wheel from repo.amd.com | Those three are compatible. **Unclear** for the rest of the wheel, which was not audited file by file |
| `rocm-sdk-libraries` 7.14.* | rocm, rocm-gfx110x | **Unclear**: no license field and no license file in the wheel | wheel from repo.amd.com | **Unclear**. The ROCm sources are published by AMD under licenses such as MIT, but the binary wheel does not say so |
| `rocm-sdk-device-gfx1200`, `-gfx1201`, `-gfx1100`, `-gfx1101`, `-gfx1102` 7.14.* | rocm, rocm-gfx110x | **Unclear**: no license field and no license file in the `gfx1201` wheel; the others were not opened | wheel from repo.amd.com | **Unclear** |
| `faster-whisper` 1.2.1 | cuda | MIT | PyPI, GitHub `LICENSE` | Compatible |
| `ctranslate2` 4.9.1 | cuda | MIT | PyPI, GitHub `LICENSE` | Compatible. The libraries bundled in its wheel were not audited |
| `nvidia-cublas-cu12` 12.* | cuda | **NVIDIA proprietary** (`LicenseRef-NVIDIA-Proprietary`, the CUDA End User License Agreement in the wheel) | PyPI, wheel `License.txt` | **Not GPL-compatible.** It is not free software and cannot be relicensed under the GPL |
| `nvidia-cudnn-cu12` 9.x | cuda | **NVIDIA proprietary** (`LicenseRef-NVIDIA-Proprietary`, the "License Agreement for NVIDIA Software Development Kits" in the wheel). The PyPI page shows no license; the wheel metadata does | wheel `METADATA` and `License.txt` | **Not GPL-compatible.** Same as above |

The two NVIDIA libraries are the only proprietary packages. They stay in the optional `cuda` extra, are installed on the user's machine from PyPI and are never copied into this repository. Do not ship them in a bundle, container or installer together with this code without reading the NVIDIA agreements first.

Also imported directly, but installed as a dependency of `transformers`: `huggingface_hub` (Apache-2.0, PyPI and GitHub `LICENSE`; compatible).

## Other components

| Component | License | GPL-3.0 |
| --- | --- | --- |
| ffmpeg binary inside the `imageio-ffmpeg` wheel | The wheel does not state it. Its build tooling takes the Linux binary from the BtbN "gpl" builds, so it is a GPL build; the GPL version was not checked | Runs as a separate process and is not linked, so there is no conflict with GPL-3.0-or-later. **Unclear** whether it is GPL-2.0-only or version 3 |
| Ollama (separate program, installed by the user) | MIT (GitHub `LICENSE`) | Compatible; it is not linked either |

## Default models

The models are not distributed with the repository. The user downloads them at setup time: Whisper and the faster-whisper conversions from Hugging Face by `pewpew-syncro-fetch-models`, the translation models by `ollama pull` (also done by `pewpew-syncro-fetch-models`). Silero VAD comes inside the `silero-vad` package. Model weights are data that the program loads, not code linked into it, so the GPL does not apply to them; only their own license applies.

| Model | Used by | License | Source | Relation to GPL-3.0 |
| --- | --- | --- | --- | --- |
| `openai/whisper-large-v3` | `best` preset, transformers backend | Apache-2.0 | Hugging Face model card | Compatible |
| `openai/whisper-large-v3-turbo` | `fast` preset, transformers backend | MIT | Hugging Face model card | Compatible |
| `Systran/faster-whisper-large-v3` | `best` preset, ctranslate2 backend | MIT | Hugging Face model card | Compatible |
| `mobiuslabsgmbh/faster-whisper-large-v3-turbo` | `fast` preset, ctranslate2 backend | MIT | Hugging Face model card | Compatible |
| Silero VAD | all presets | MIT | `silero-vad` package, GitHub `LICENSE` | Compatible |
| `qwen3.5:9b` | `best` preset, translation | Apache-2.0 | Hugging Face model card, license layer of the Ollama model | Compatible |
| `translategemma:4b` | `fast` preset, translation | **Gemma Terms of Use** (license layer of the Ollama model) | ollama.com registry | **Not an open-source license, so not GPL-compatible.** See below |
| BandIt Plus (`model_bandit_plus_dnr_sdr_11.47.chpt`), only with `--separate-voice` | opt-in voice separation | **CC BY-NC 4.0** (non-commercial). The MSST release states no licence; its file is a slimmed copy of the authors' `dnr-3s-mus64-l1snr-plus.ckpt` | Zenodo record 10160698 (`metadata.license.id`, read 2026-12-07), GitHub release `v.1.0.3` of Music-Source-Separation-Training | **Not GPL-compatible.** See below |

The two Whisper cards differ (Apache-2.0 for large-v3, MIT for the turbo model); both are permissive. Both translation models are used only through the local Ollama server.

**Gemma Terms of Use.** They bind the user who downloads and runs the model. They require the Gemma Prohibited Use Policy (incorporated by reference) to be passed on to anyone the model is distributed to, a copy of the terms and a notice file with each distribution, and they let Google restrict use remotely when it believes the terms are violated. A license that adds these conditions cannot be combined with GPL-3.0 in one distributed work, because the GPL forbids further restrictions. Using the model from this program is not a combination, since it is a separate download that Ollama runs. Do not ship `translategemma` weights with this project. `translategemma:12b` (opt-in, see [usage.md](usage.md)) was not checked, so its license is unclear.

**BandIt Plus weights.** The authors published the checkpoints on Zenodo ([record 10160698](https://zenodo.org/records/10160698)) under CC BY-NC 4.0. The weights that the app downloads come from a release of Music-Source-Separation-Training (MIT code), which has no licence text for them; comparing the archives shows that they are a repackaged copy of the authors' `dnr-3s-mus64-l1snr-plus.ckpt`, so the authors' licence applies (details and sources: [voice-separation-trial.md](research/voice-separation-trial.md#licences)). They may be used for non-commercial purposes with attribution to Watcharasupat et al.; commercial use and redistribution beyond those terms are not allowed. A non-commercial licence is not an open-source licence, so it cannot be combined with GPL-3.0 in one distributed work. Using the weights from this program is not a combination, since the user downloads them and the separation runs them in a worker process of its own. Do not ship the weights with this project. The training data (Divide and Remaster v1 and v2, CC BY 4.0 on Zenodo) mixes audio with its own licences; its effect on the weights was not settled. The licensed alternative is Demucs `htdemucs_ft` (MIT per the Demucs repository; the weights are not named separately and the training data was not checked).
