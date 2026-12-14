"""Cache of the separated stems of one audio window, for `stem_window` only (never for a timing or memory run).

An entry is a folder `<root>/<key digest>/` with the stem files and `manifest.json`. The key holds everything that
changes the stems: clip, window range, a hash of the audio samples given to the separator, the model name, a hash of
every weights and config file, the separation configuration and `FORMAT_VERSION` (raise it when the worker's output
changes). An entry is written in a temporary folder next to it and renamed, so an interrupted run leaves no half entry.
An entry is used only when its manifest is complete, equals the key and every stem file has the recorded size and
SHA-256; anything else is a miss, and the next store replaces it. Nothing is ever evicted: clear the cache by deleting
the folder.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

FORMAT_VERSION = 1
ENV_VAR = "PEWPEW_STEM_CACHE"
DEFAULT_ROOT = Path("benchmarks/results/stem-cache")
MANIFEST = "manifest.json"
PARTIAL_PREFIX = ".partial-"
CHUNK_BYTES = 1 << 20


def cache_root(disabled: bool, option: Path | None, environ: Mapping[str, str]) -> Path | None:
    """The cache folder: None when switched off, else the option, else the environment variable, else the default."""
    if disabled:
        return None
    return option or (Path(environ[ENV_VAR]) if environ.get(ENV_VAR) else DEFAULT_ROOT)


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        while chunk := file.read(CHUNK_BYTES):
            digest.update(chunk)
    return digest.hexdigest()


def file_digests(folder: Path, names: Iterable[str]) -> dict[str, str]:
    """SHA-256 of each named file of `folder` (the weights and the config of a model); OSError when one is missing."""
    return {name: file_sha256(folder / name) for name in sorted(names)}


def audio_sha256(samples: Any, sample_rate: int) -> str:
    """SHA-256 of the float32 samples of a (frames, channels) array with its shape and rate."""
    import numpy as np

    data = np.ascontiguousarray(samples, dtype=np.float32)
    digest = hashlib.sha256(f"{sample_rate}:{data.shape}".encode())
    digest.update(data.tobytes())
    return digest.hexdigest()


def make_key(
    *, clip: str, start: float, end: float, audio: str, model: str, weights: Mapping[str, str], part_seconds: float,
    overlap_seconds: float, batch_size: int | None, device: str, sample_rate: int, channels: int,
) -> dict[str, Any]:
    """The key parts in clear text; `weights` maps each weights and config file name to its SHA-256."""
    return {
        "format": FORMAT_VERSION, "clip": clip, "window_start_s": start, "window_end_s": end, "audio_sha256": audio,
        "model": model, "weights_sha256": dict(sorted(weights.items())), "part_seconds": part_seconds,
        "overlap_seconds": overlap_seconds, "inference_batch_size": batch_size, "device": device,
        "sample_rate": sample_rate, "channels": channels,
    }


def key_digest(key: Mapping[str, Any]) -> str:
    return hashlib.sha256(json.dumps(key, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class StemCache:
    """The entries under `root`; the folder is created by the first store."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def entry(self, key: Mapping[str, Any]) -> Path:
        return self.root / key_digest(key)

    def lookup(self, key: Mapping[str, Any], targets: Mapping[str, Path]) -> bool:
        """Copy the stems of the entry of `key` to `targets` (stem name -> file) and return True; False when there is no
        valid entry. The copies are checked, not the entry, so what is returned is what was checked; on False no target
        is left behind."""
        folder = self.entry(key)
        try:
            manifest = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
            files = manifest["files"]
            if manifest["format"] != FORMAT_VERSION or manifest["key"] != dict(key) or set(files) != set(targets):
                return False
            if any(Path(entry["file"]).name != entry["file"] for entry in files.values()):  # a plain file name only
                return False
            copied = []
            try:
                for name, target in targets.items():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    copied.append(target)
                    shutil.copyfile(folder / files[name]["file"], target)
                    if target.stat().st_size != files[name]["size"] or file_sha256(target) != files[name]["sha256"]:
                        raise ValueError(f"the {name} stem does not match its manifest")
            except (OSError, ValueError, KeyError, TypeError):
                for target in copied:
                    target.unlink(missing_ok=True)
                return False
        except (OSError, ValueError, KeyError, TypeError, AttributeError):  # no or broken manifest
            return False
        return True

    def store(self, key: Mapping[str, Any], sources: Mapping[str, Path]) -> None:
        """Write the entry of `key` from `sources` (stem name -> file), replacing an invalid one; OSError on failure,
        with nothing left behind."""
        self.root.mkdir(parents=True, exist_ok=True)
        partial = Path(tempfile.mkdtemp(prefix=PARTIAL_PREFIX, dir=self.root))
        try:
            files = {}
            for name, source in sources.items():
                shutil.copyfile(source, partial / source.name)
                files[name] = {"file": source.name, "size": (partial / source.name).stat().st_size, "sha256": file_sha256(partial / source.name)}
            manifest = {"format": FORMAT_VERSION, "key": dict(key), "files": files}
            (partial / MANIFEST).write_text(json.dumps(manifest, indent=1, sort_keys=True), encoding="utf-8")
            final = self.entry(key)
            shutil.rmtree(final, ignore_errors=True)
            os.rename(partial, final)
        finally:
            shutil.rmtree(partial, ignore_errors=True)
