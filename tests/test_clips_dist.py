"""The ready-cut clips in clips-dist/ match the `distribution` data in each clip's metadata.json."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = (
    "humanity-balloons-1937", "mr-thank-you-1936", "sisters-gion-1936", "sisters-gion-quiet-1936",
    "priest-of-darkness-fight-1936",
)


def distribution(name: str) -> dict:
    meta = json.loads((ROOT / "benchmarks" / "clips" / name / "metadata.json").read_text(encoding="utf-8"))
    return meta["distribution"]


@pytest.mark.parametrize("name", PUBLIC)
def test_the_committed_cut_has_the_size_and_hashes_of_the_manifest(name):
    entry = distribution(name)
    data = (ROOT / entry["file"]).read_bytes()

    assert entry["file"] == f"clips-dist/{name}/clip.mkv"
    assert len(data) == entry["size_bytes"]
    assert hashlib.sha1(data).hexdigest() == entry["sha1"]
    assert hashlib.sha256(data).hexdigest() == entry["sha256"]
    assert re.fullmatch(r"[0-9a-f]{64}", entry["audio_pcm_sha256"])


def test_every_file_is_below_50_mb_and_all_together_at_most_60_mb():
    sizes = [distribution(name)["size_bytes"] for name in PUBLIC]

    assert max(sizes) < 50 * 1000 * 1000
    assert sum(sizes) <= 60 * 1000 * 1000


def test_the_local_only_and_the_built_clip_have_no_distribution_data_and_no_file():
    for name in ("dbz-goku-vs-vegeta", "built-inakura-terraces"):
        meta = json.loads((ROOT / "benchmarks" / "clips" / name / "metadata.json").read_text(encoding="utf-8"))
        assert "distribution" not in meta
        assert not (ROOT / "clips-dist" / name).exists()
