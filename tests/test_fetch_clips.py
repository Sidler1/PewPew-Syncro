import importlib.util
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("fetch_clips", ROOT / "benchmarks" / "fetch_clips.py")
fetch_clips = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(fetch_clips)

METADATA = sorted((ROOT / "benchmarks" / "clips").glob("*/metadata.json"))


def seconds(stamp):
    hours, minutes, secs = (int(part) for part in stamp.split(":"))
    return hours * 3600 + minutes * 60 + secs


def test_clip_metadata_is_complete():
    assert 3 <= len(METADATA) <= 5
    for path in METADATA:
        meta = json.loads(path.read_text(encoding="utf-8"))
        assert meta["name"] == path.parent.name
        assert meta["licence"]["proof"]["quote"] and meta["licence"]["url"].startswith("https://")
        source = meta["source"]
        assert source["download_url"].startswith("https://")
        assert re.fullmatch(r"[0-9a-f]{40}", source["sha1"])
        assert source["sha256"] is None or re.fullmatch(r"[0-9a-f]{64}", source["sha256"])
        length = seconds(meta["time_range"]["end"]) - seconds(meta["time_range"]["start"])
        assert 120 <= length <= 180
        assert meta["references"]["ja_srt"] and meta["references"]["de_srt"]


def write_source(tmp_path, monkeypatch, payload=b"clip data"):
    import hashlib

    source = tmp_path / "src.bin"
    source.write_bytes(payload)
    monkeypatch.setattr(fetch_clips, "MEDIA_DIR", tmp_path / "media")
    return source, {
        "source": {
            "download_url": source.as_uri(),
            "size_bytes": len(payload),
            "sha1": hashlib.sha1(payload).hexdigest(),
            "sha256": None,
        }
    }


def test_ensure_source_downloads_and_verifies(tmp_path, monkeypatch):
    _, meta = write_source(tmp_path, monkeypatch)
    path, sha256 = fetch_clips.ensure_source(meta)
    assert path.read_bytes() == b"clip data"
    assert len(sha256) == 64


def test_ensure_source_rejects_wrong_checksum(tmp_path, monkeypatch):
    _, meta = write_source(tmp_path, monkeypatch)
    meta["source"]["sha1"] = "0" * 40
    with pytest.raises(SystemExit, match="SHA-1"):
        fetch_clips.ensure_source(meta)


def test_ensure_source_rejects_wrong_pinned_sha256(tmp_path, monkeypatch):
    _, meta = write_source(tmp_path, monkeypatch)
    meta["source"]["sha256"] = "0" * 64
    with pytest.raises(SystemExit, match="SHA-256"):
        fetch_clips.ensure_source(meta)
