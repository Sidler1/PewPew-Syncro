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


# Ready-cut clips: the default path copies the file of the checkout and verifies it against the manifest.

READY = b"ready cut of the clip"
READY_AUDIO = b"decoded pcm of the ready cut"
READY_SHA1 = hashlib.sha1(READY).hexdigest()
READY_SHA256 = hashlib.sha256(READY).hexdigest()


def write_ready(tmp_path, monkeypatch, data=READY, **overrides):
    """A clip with a `distribution` section; the ready-cut file `data` stands in tmp_path/clips-dist/demo/."""
    path = write_metadata(tmp_path)
    meta = json.loads(path.read_text())
    meta["distribution"] = {
        "file": "clips-dist/demo/clip.mkv", "size_bytes": len(READY), "sha1": READY_SHA1, "sha256": READY_SHA256,
        "audio_pcm_sha256": hashlib.sha256(READY_AUDIO).hexdigest(), **overrides,
    }
    path.write_text(json.dumps(meta))
    if data is not None:
        (tmp_path / "clips-dist" / "demo").mkdir(parents=True)
        (tmp_path / "clips-dist" / "demo" / "clip.mkv").write_bytes(data)
    monkeypatch.setattr(fetch, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(fetch, "CLIPS_DIR", tmp_path / "clips")
    return tmp_path / "media"


def fake_ffmpeg_cutting(monkeypatch, calls, cut=b"cut", pcm=b"other pcm"):
    """A fake ffmpeg: the cut writes `cut`, the audio decode (s16le to stdout) returns `pcm`."""
    monkeypatch.setattr(fetch.tools, "check_ffmpeg", lambda: "ffmpeg")

    def run(command, **kwargs):
        calls.append(command)
        if "s16le" in command:
            return type("Result", (), {"returncode": 0, "stdout": pcm, "stderr": b""})()
        Path(command[-1]).write_bytes(cut)
        return type("Result", (), {"returncode": 0, "stderr": ""})()

    monkeypatch.setattr(fetch.subprocess, "run", run)


def test_shipped_clips_carry_their_manifest():
    clip = fetch.load_clip(ROOT / "benchmarks" / "clips" / "priest-of-darkness-fight-1936" / "metadata.json")
    assert clip.ready == fetch.ReadyCut(
        file="clips-dist/priest-of-darkness-fight-1936/clip.mkv", size=8892026,
        sha1="ee780998fa30a4c88adfde936e6aa13011c0b1f0",
        sha256="02771867adbbe611e5818c0667e5f0742431401eeb22e30b3b2a6f2486632548",
        audio_sha256="b3695a84aaa457197cfaa547e29eea32de89aa95b0196e5cdb23bc5f129127e2",
    )


def test_the_local_only_clip_stays_local_only_and_has_no_ready_cut():
    path = ROOT / "benchmarks" / "clips" / "dbz-goku-vs-vegeta" / "metadata.json"
    assert fetch.is_local_only(path)
    assert "distribution" not in json.loads(path.read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    "override, message",
    [
        ({"file": "../outside.mkv"}, "inside the repository"),
        ({"file": "/etc/passwd"}, "inside the repository"),
        ({"size_bytes": 0}, "size_bytes"),
        ({"sha1": "abc"}, "sha1"),
        ({"sha256": "abc"}, "sha256"),
        ({"audio_pcm_sha256": "abc"}, "audio_pcm_sha256"),
    ],
)
def test_load_clip_rejects_an_invalid_distribution(tmp_path, monkeypatch, override, message):
    write_ready(tmp_path, monkeypatch, **override)
    with pytest.raises(fetch.FetchError, match=message):
        fetch.load_clip(tmp_path / "clips" / "demo" / "metadata.json")


def test_default_fetch_copies_the_ready_cut_without_ffmpeg_or_the_film(tmp_path, monkeypatch, capsys):
    media = write_ready(tmp_path, monkeypatch)
    (tmp_path / "src.ogv").unlink()  # the film is not needed, and there is no network
    monkeypatch.setattr(fetch.subprocess, "run", lambda *a, **k: pytest.fail("ffmpeg must not run"))

    assert fetch.main(["--dest", str(media)]) == 0

    assert (media / "demo" / "clip.mkv").read_bytes() == READY
    assert sorted(p.name for p in (media / "demo").iterdir()) == ["clip.mkv"]  # no temp file, no stamp
    assert not (media / "sources").exists()
    assert "ok: ready cut copied and verified" in capsys.readouterr().out


def test_a_valid_present_clip_is_not_fetched_again(tmp_path, monkeypatch, capsys):
    media = write_ready(tmp_path, monkeypatch)
    assert fetch.main(["--dest", str(media)]) == 0
    (tmp_path / "clips-dist" / "demo" / "clip.mkv").unlink()  # a second copy would fail

    assert fetch.main(["--dest", str(media)]) == 0
    assert (media / "demo" / "clip.mkv").read_bytes() == READY
    assert capsys.readouterr().out.endswith("ok: skipped, cut exists\n")


def test_a_present_cut_from_the_film_with_a_current_stamp_is_kept(tmp_path, monkeypatch):
    media = write_ready(tmp_path, monkeypatch)
    (media / "demo").mkdir(parents=True)
    (media / "demo" / "clip.mkv").write_bytes(b"cut from the film")
    clip = fetch.load_clip(tmp_path / "clips" / "demo" / "metadata.json")
    (media / "demo" / "clip.range").write_text(f"{clip.sha1} 00:01:00 00:03:30")

    assert fetch.main(["--dest", str(media)]) == 0
    assert (media / "demo" / "clip.mkv").read_bytes() == b"cut from the film"


def test_a_damaged_present_clip_is_replaced_by_the_ready_cut(tmp_path, monkeypatch):
    media = write_ready(tmp_path, monkeypatch)
    (media / "demo").mkdir(parents=True)
    (media / "demo" / "clip.mkv").write_bytes(b"damaged")

    assert fetch.main(["--dest", str(media)]) == 0
    assert (media / "demo" / "clip.mkv").read_bytes() == READY


@pytest.mark.parametrize(
    "data, expected",
    [
        (b"short", f"ready cut clips-dist/demo/clip.mkv: size differs, expected {len(READY)}, found 5"),
        (b"X" * len(READY), f"ready cut clips-dist/demo/clip.mkv: SHA-1 differs, expected {READY_SHA1}, found {hashlib.sha1(b'X' * len(READY)).hexdigest()}"),
    ],
    ids=["wrong size", "wrong content"],
)
def test_a_wrong_ready_cut_fails_clearly_and_leaves_nothing(tmp_path, monkeypatch, capsys, data, expected):
    media = write_ready(tmp_path, monkeypatch, data=data)

    assert fetch.main(["--dest", str(media)]) == 1

    error = capsys.readouterr().err
    assert f"demo: {expected}" in error
    assert "--from-films" in error
    assert list((media / "demo").iterdir()) == []  # neither clip.mkv nor a .part file


def test_a_wrong_sha256_alone_is_named(tmp_path, monkeypatch, capsys):
    media = write_ready(tmp_path, monkeypatch, sha256="0" * 64)

    assert fetch.main(["--dest", str(media)]) == 1
    assert f"SHA-256 differs, expected {'0' * 64}, found {READY_SHA256}" in capsys.readouterr().err
    assert not (media / "demo" / "clip.mkv").exists()


def test_a_missing_ready_cut_fails_clearly(tmp_path, monkeypatch, capsys):
    media = write_ready(tmp_path, monkeypatch, data=None)

    assert fetch.main(["--dest", str(media)]) == 1
    error = capsys.readouterr().err
    assert "demo: ready cut clips-dist/demo/clip.mkv is missing in the checkout" in error and "--from-films" in error
    assert not (media / "demo" / "clip.mkv").exists()


def test_a_clip_without_a_distribution_section_is_cut_from_its_film(tmp_path, monkeypatch, capsys):
    calls = []
    fake_ffmpeg(monkeypatch, calls)
    write_metadata(tmp_path)
    monkeypatch.setattr(fetch, "CLIPS_DIR", tmp_path / "clips")

    assert fetch.main(["--dest", str(tmp_path / "media")]) == 0
    assert len(calls) == 1
    assert "no ready cut in metadata.json: cutting from the film" in capsys.readouterr().out


def test_from_films_downloads_and_cuts_the_old_way(tmp_path, monkeypatch, capsys):
    calls = []
    media = write_ready(tmp_path, monkeypatch, data=None)  # no ready cut needed
    fake_ffmpeg_cutting(monkeypatch, calls, cut=READY, pcm=READY_AUDIO)

    assert fetch.main(["--dest", str(media), "--from-films"]) == 0

    command = calls[0]
    assert command[command.index("-ss") + 1] == "00:01:00" and command[command.index("-to") + 1] == "00:03:30"
    assert (media / "sources" / "demo.ogv").read_bytes() == PAYLOAD  # the film was fetched and verified
    assert (media / "demo" / "clip.mkv").read_bytes() == READY
    assert "warning" not in capsys.readouterr().err  # identical to the manifest: no warning


def test_from_films_still_verifies_the_checksums_of_the_film(tmp_path, monkeypatch, capsys):
    media = write_ready(tmp_path, monkeypatch, data=None)
    meta = json.loads((tmp_path / "clips" / "demo" / "metadata.json").read_text())
    meta["source"]["sha1"] = "0" * 40
    (tmp_path / "clips" / "demo" / "metadata.json").write_text(json.dumps(meta))

    assert fetch.main(["--dest", str(media), "--from-films"]) == 1
    assert "SHA-1" in capsys.readouterr().err


def test_from_films_warns_with_the_file_hash_and_the_audio_hash_when_they_differ(tmp_path, monkeypatch, capsys):
    media = write_ready(tmp_path, monkeypatch, data=None)
    fake_ffmpeg_cutting(monkeypatch, [], cut=b"other bytes", pcm=b"other pcm")

    assert fetch.main(["--dest", str(media), "--from-films"]) == 0

    error = capsys.readouterr().err
    assert f"warning: demo: file hash differs from the ready cut (SHA-256 expected {READY_SHA256}, found {hashlib.sha256(b'other bytes').hexdigest()})" in error
    assert (
        f"decoded-audio SHA-256 differs from the ready cut (expected {hashlib.sha256(READY_AUDIO).hexdigest()}, "
        f"found {hashlib.sha256(b'other pcm').hexdigest()})"
    ) in error


def test_from_films_notes_when_only_the_container_bytes_differ(tmp_path, monkeypatch, capsys):
    media = write_ready(tmp_path, monkeypatch, data=None)
    fake_ffmpeg_cutting(monkeypatch, [], cut=b"same audio, other muxer ids", pcm=READY_AUDIO)

    assert fetch.main(["--dest", str(media), "--from-films"]) == 0

    error = capsys.readouterr().err
    assert "file hash differs from the ready cut" in error
    assert "decoded audio is identical" in error and "decoded-audio SHA-256 differs" not in error


def test_pin_needs_the_film_option(tmp_path, monkeypatch, capsys):
    media = write_ready(tmp_path, monkeypatch)
    with pytest.raises(SystemExit) as exit_info:
        fetch.main(["--dest", str(media), "--pin"])
    assert exit_info.value.code == 2
    assert "--pin needs --from-films" in capsys.readouterr().err


def test_only_fetches_just_the_named_clip(tmp_path, monkeypatch):
    media = write_ready(tmp_path, monkeypatch)

    assert fetch.main(["--dest", str(media), "--only", "demo"]) == 0
    assert (media / "demo" / "clip.mkv").read_bytes() == READY
    with pytest.raises(SystemExit):
        fetch.main(["--dest", str(media), "--only", "nope"])
