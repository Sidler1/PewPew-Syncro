import hashlib
import json
from dataclasses import replace
from pathlib import Path

import pytest

from pewpew_syncro.benchmarks import fetch

ROOT = Path(__file__).resolve().parent.parent
METADATA = [
    path for path in sorted((ROOT / "benchmarks" / "clips").glob("*/metadata.json"))
    if not fetch.is_local_only(path) and not fetch.is_built(path)  # a built clip has its own checks in test_built_clip.py
]
PAYLOAD = b"clip data"


def write_metadata(tmp_path, **overrides):
    """A clip whose source is a local file, so no network is involved."""
    source = tmp_path / "src.ogv"
    source.write_bytes(PAYLOAD)
    meta = {
        "name": "demo",
        "source": {
            "download_url": source.as_uri(),
            "size_bytes": len(PAYLOAD),
            "sha1": hashlib.sha1(PAYLOAD).hexdigest(),
            "sha256": None,
        },
        "time_range": {"start": "00:01:00", "end": "00:03:30"},
    }
    for key, value in overrides.items():
        section, field = key.split("__")
        meta[section][field] = value
    path = tmp_path / "clips" / "demo" / "metadata.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(meta), encoding="utf-8")
    return path


def fake_ffmpeg(monkeypatch, calls):
    monkeypatch.setattr(fetch.tools, "check_ffmpeg", lambda: "ffmpeg")

    def run(command, **kwargs):
        Path(command[-1]).write_bytes(b"cut")
        calls.append(command)
        return type("Result", (), {"returncode": 0, "stderr": ""})()

    monkeypatch.setattr(fetch.subprocess, "run", run)


@pytest.mark.parametrize("path", METADATA, ids=lambda path: path.parent.name)
def test_shipped_metadata_parses(path):
    clip = fetch.load_clip(path)
    assert fetch.to_seconds(clip.end) - fetch.to_seconds(clip.start) == 150


def test_load_clip_reads_fields(tmp_path):
    clip = fetch.load_clip(write_metadata(tmp_path))
    assert (clip.name, clip.size, clip.start, clip.end) == ("demo", len(PAYLOAD), "00:01:00", "00:03:30")
    assert clip.sha256 is None


@pytest.mark.parametrize(
    "override, message",
    [
        ({"source__sha1": "abc"}, "sha1"),
        ({"source__sha256": "abc"}, "sha256"),
        ({"source__size_bytes": 0}, "size_bytes"),
        ({"source__download_url": "ftp://host/x"}, "download_url"),
        ({"time_range__end": "00:00:30"}, "after start"),
        ({"time_range__start": "1:75:00"}, "HH:MM:SS"),
    ],
)
def test_load_clip_rejects_invalid_fields(tmp_path, override, message):
    with pytest.raises(fetch.FetchError, match=message):
        fetch.load_clip(write_metadata(tmp_path, **override))


def test_load_clip_rejects_missing_field(tmp_path):
    path = write_metadata(tmp_path)
    meta = json.loads(path.read_text())
    del meta["source"]["sha1"]
    path.write_text(json.dumps(meta))
    with pytest.raises(fetch.FetchError, match="sha1"):
        fetch.load_clip(path)


def test_fetch_source_downloads_and_leaves_no_temp_file(tmp_path):
    clip = fetch.load_clip(write_metadata(tmp_path))
    path, sha256 = fetch.fetch_source(clip, tmp_path / "cache")
    assert path.read_bytes() == PAYLOAD
    assert sha256 == hashlib.sha256(PAYLOAD).hexdigest()
    assert [p.name for p in path.parent.iterdir()] == ["demo.ogv"]


@pytest.mark.parametrize(
    "override, message",
    [
        ({"source__sha1": "0" * 40}, "SHA-1"),
        ({"source__sha256": "0" * 64}, "SHA-256"),
        ({"source__size_bytes": 1}, "size"),
    ],
)
def test_download_with_wrong_checksum_fails_and_stores_nothing(tmp_path, override, message):
    clip = fetch.load_clip(write_metadata(tmp_path, **override))
    cache = tmp_path / "cache"
    with pytest.raises(fetch.FetchError, match=message):
        fetch.fetch_source(clip, cache)
    assert list(cache.iterdir()) == []


def test_cached_source_with_wrong_checksum_is_deleted(tmp_path):
    clip = fetch.load_clip(write_metadata(tmp_path))
    cache = tmp_path / "cache"
    cache.mkdir()
    (cache / "demo.ogv").write_bytes(b"corrupt!!")
    with pytest.raises(fetch.FetchError, match="deleted"):
        fetch.fetch_source(clip, cache)
    assert list(cache.iterdir()) == []


def test_fetch_clip_cuts_then_skips_without_source_or_network(tmp_path, monkeypatch):
    calls = []
    fake_ffmpeg(monkeypatch, calls)
    clip = fetch.load_clip(write_metadata(tmp_path))
    dest, cache = tmp_path / "media", tmp_path / "cache"

    assert fetch.fetch_clip(clip, dest, cache) == "source verified, cut"
    command = calls[0]
    assert command[command.index("-ss") + 1] == "00:01:00" and command[command.index("-to") + 1] == "00:03:30"
    assert (dest / "demo" / "clip.mkv").read_bytes() == b"cut"

    (cache / "demo.ogv").unlink()
    Path(tmp_path / "src.ogv").unlink()
    assert fetch.fetch_clip(clip, dest, cache) == "skipped, cut exists"
    assert len(calls) == 1


def test_clips_with_the_same_cache_name_share_one_source(tmp_path, monkeypatch):
    fake_ffmpeg(monkeypatch, [])
    first = fetch.load_clip(write_metadata(tmp_path, source__cache_name="film"))
    second = replace(first, name="demo-quiet")
    dest, cache = tmp_path / "media", tmp_path / "cache"
    fetch.fetch_clip(first, dest, cache)
    (tmp_path / "src.ogv").unlink()  # a second download would fail
    assert fetch.fetch_clip(second, dest, cache) == "source verified, cut"
    assert [p.name for p in cache.iterdir()] == ["film.ogv"]
    assert (dest / "demo-quiet" / "clip.mkv").exists()


def test_load_clip_rejects_a_cache_name_with_a_path(tmp_path):
    with pytest.raises(fetch.FetchError, match="cache_name"):
        fetch.load_clip(write_metadata(tmp_path, source__cache_name="../x"))


def test_cut_is_redone_when_the_time_range_changes(tmp_path, monkeypatch):
    calls = []
    fake_ffmpeg(monkeypatch, calls)
    dest, cache = tmp_path / "media", tmp_path / "cache"
    fetch.fetch_clip(fetch.load_clip(write_metadata(tmp_path)), dest, cache)
    changed = fetch.load_clip(write_metadata_again(tmp_path, end="00:04:00"))
    assert fetch.fetch_clip(changed, dest, cache) == "source verified, cut"
    assert len(calls) == 2


def write_metadata_again(tmp_path, end):
    path = tmp_path / "clips" / "demo" / "metadata.json"
    meta = json.loads(path.read_text())
    meta["time_range"]["end"] = end
    path.write_text(json.dumps(meta))
    return path


def test_pin_writes_sha256_and_it_is_then_verified(tmp_path, monkeypatch):
    fake_ffmpeg(monkeypatch, [])
    path = write_metadata(tmp_path)
    fetch.fetch_clip(fetch.load_clip(path), tmp_path / "media", tmp_path / "cache", pin=True)
    pinned = json.loads(path.read_text())["source"]["sha256"]
    assert pinned == hashlib.sha256(PAYLOAD).hexdigest()
    assert fetch.load_clip(path).sha256 == pinned


def test_main_exits_non_zero_when_a_clip_fails(tmp_path, monkeypatch, capsys):
    write_metadata(tmp_path, source__sha1="0" * 40)
    monkeypatch.setattr(fetch, "CLIPS_DIR", tmp_path / "clips")
    assert fetch.main(["--dest", str(tmp_path / "media")]) == 1
    assert "SHA-1" in capsys.readouterr().err


def test_main_succeeds_when_all_clips_are_fetched(tmp_path, monkeypatch):
    fake_ffmpeg(monkeypatch, [])
    write_metadata(tmp_path)
    monkeypatch.setattr(fetch, "CLIPS_DIR", tmp_path / "clips")
    assert fetch.main(["--dest", str(tmp_path / "media")]) == 0
    assert (tmp_path / "media" / "demo" / "clip.mkv").exists()


def test_main_skips_a_local_only_clip(tmp_path, monkeypatch, capsys):
    folder = tmp_path / "clips" / "own"
    folder.mkdir(parents=True)
    (folder / "metadata.json").write_text('{"name": "own", "local_only": true}', encoding="utf-8")
    monkeypatch.setattr(fetch, "CLIPS_DIR", tmp_path / "clips")
    assert fetch.main(["--dest", str(tmp_path / "media")]) == 0
    assert "own" not in capsys.readouterr().out
