"""Download the models of all presets; pipeline runs load them offline.

`--separation-model bandit-v2-multi` also downloads (and checks by SHA-256) the weights of that opt-in voice separation
model, which no run fetches on its own; BandIt Plus, the default one, is fetched by the run that needs it.

Silero VAD needs no download: its weights ship inside the silero-vad package.
"""

from __future__ import annotations

import argparse
import importlib.util
import shutil
import subprocess
from collections.abc import Callable
from functools import partial

from pewpew_syncro.config import ASR_BACKENDS, PRESETS, SEPARATION_MODELS
from pewpew_syncro.separation import MODEL_HOSTS, ensure_models
from pewpew_syncro.steps.asr import asr_models
from pewpew_syncro.tools import _fail


# The files each backend loads; the repositories also hold other weight formats of many GB.
TRANSFORMERS_PATTERNS = ["*.json", "*.txt", "model.safetensors", "model-*.safetensors"]
# The list faster-whisper itself downloads.
CTRANSLATE2_PATTERNS = ["config.json", "preprocessor_config.json", "model.bin", "tokenizer.json", "vocabulary.*"]


def allow_patterns(backend: str) -> list[str]:
    """The repository files to download, and to require in the local cache."""
    return CTRANSLATE2_PATTERNS if backend == "ctranslate2" else TRANSFORMERS_PATTERNS


def ollama_models() -> list[str]:
    """The translation model of every preset."""
    return list(dict.fromkeys(str(preset["translation_model"]) for preset in PRESETS.values()))


def available_backends() -> list[str]:
    """The ASR backends whose package is installed; faster-whisper is missing on ROCm."""
    return [b for b in ASR_BACKENDS if b != "ctranslate2" or importlib.util.find_spec("faster_whisper")]


def _download(backend: str, repo: str) -> None:
    from huggingface_hub import snapshot_download

    snapshot_download(repo, allow_patterns=allow_patterns(backend))


def _pull(model: str) -> None:
    if shutil.which("ollama") is None:
        raise _fail("Ollama is not installed.", "install Ollama, then start it with `ollama serve`.")
    subprocess.run(["ollama", "pull", model], check=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Download the Whisper models (every preset, every installed backend) and pull the Ollama models."
    )
    parser.add_argument(
        "--separation-model", choices=SEPARATION_MODELS,
        help="also fetch the weights of this voice separation model into the cache (only these files, checked by "
        "SHA-256); bandit-v2-multi is about 447 MB from zenodo.org plus a 2 kB config from raw.githubusercontent.com",
    )
    parser.add_argument(
        "--only-separation", action="store_true",
        help="with --separation-model: fetch only the separation weights, not the Whisper and Ollama models",
    )
    args = parser.parse_args(argv)
    if args.only_separation and args.separation_model is None:
        parser.error("--only-separation needs --separation-model")

    tasks: list[tuple[str, Callable[[], None]]] = []
    if not args.only_separation:
        backends = available_backends()
        if "ctranslate2" not in backends:
            print("Skipping the ctranslate2 models: faster-whisper is not installed (NVIDIA `cuda` extra only).")
        tasks += [
            (f"Whisper model {repo} ({backend})", partial(_download, backend, repo)) for backend, repo in asr_models(backends)
        ]
        tasks += [(f"Ollama model {model}", partial(_pull, model)) for model in ollama_models()]
    if args.separation_model is not None:
        model = args.separation_model
        tasks.append((f"Separation model {model} (from {MODEL_HOSTS[model]})", partial(ensure_models, model)))

    failed = []
    for number, (label, run) in enumerate(tasks, start=1):
        print(f"[{number}/{len(tasks)}] {label} ...", flush=True)
        try:
            run()
        except Exception as err:  # keep going, so one failure does not hide the others
            print(f"FAILED: {label}: {err}", flush=True)
            failed.append(label)
    if failed:
        print(f"{len(failed)} of {len(tasks)} downloads failed.")
        return 1
    print(f"All {len(tasks)} models are ready.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
