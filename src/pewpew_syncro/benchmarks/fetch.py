"""Fetch the benchmark clips described in benchmarks/clips/*/metadata.json.

A clip with a `distribution` section is copied from its ready-cut file in the checkout and verified against that
section; `--from-films` downloads the whole film and cuts it instead. A clip with a `build` section is rendered from
several sources by `built_clip`."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from pewpew_syncro import tools
from pewpew_syncro.benchmarks import local_ranges

BENCHMARKS_DIR = Path(__file__).resolve().parents[3] / "benchmarks"
REPO_ROOT = BENCHMARKS_DIR.parent  # the `file` of a distribution section is relative to it
CLIPS_DIR = BENCHMARKS_DIR / "clips"
DEFAULT_DEST = BENCHMARKS_DIR / "media"
USER_AGENT = "pewpew-syncro-fetch-clips (python-urllib)"
CHUNK = 1 << 20
TIMESTAMP = re.compile(r"(\d+):([0-5]\d):([0-5]\d(?:\.\d+)?)")


class FetchError(Exception):
    """A clip could not be fetched, verified or cut."""


@dataclass(frozen=True)
class ReadyCut:
    """The ready-cut file of a clip as the `distribution` section of its metadata.json describes it."""

    file: str  # relative to REPO_ROOT
    size: int
    sha1: str
    sha256: str
    audio_sha256: str  # SHA-256 of the decoded audio (s16le of the first audio stream)


@dataclass(frozen=True)
class Clip:
    name: str
    path: Path  # metadata.json
    url: str
    size: int
    sha1: str
    sha256: str | None
    start: str
    end: str
    cache_name: str  # source file name in the cache; clips cut from one source share it
    ready: ReadyCut | None = None  # None: the clip has no ready-cut file and is cut from its film


def to_seconds(stamp: str) -> float:
    match = TIMESTAMP.fullmatch(stamp)
    if not match:
        raise ValueError(f"time {stamp!r} is not HH:MM:SS")
    hours, minutes, seconds = match.groups()
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds)


def load_clip(path: Path) -> Clip:
    """Parse one metadata.json; raise FetchError naming the file and the bad field."""
    try:
        meta = json.loads(path.read_text(encoding="utf-8"))
        source, window = meta["source"], meta["time_range"]
        clip = Clip(
            name=meta["name"], path=path, url=source["download_url"], size=source["size_bytes"],
            sha1=source["sha1"], sha256=source.get("sha256"), start=window["start"], end=window["end"],
            cache_name=source.get("cache_name", meta["name"]),
            ready=_ready_cut(meta["distribution"]) if "distribution" in meta else None,
        )
        problem = _validate(clip)
    except (OSError, ValueError, KeyError, TypeError) as err:
        problem = f"invalid or missing field ({err!r})"
    if problem:
        raise FetchError(f"{path}: {problem}")
    return clip


def _ready_cut(section: dict) -> ReadyCut:
    return ReadyCut(
        file=section["file"], size=section["size_bytes"], sha1=section["sha1"], sha256=section["sha256"],
        audio_sha256=section["audio_pcm_sha256"],
    )


def is_local_only(path: Path) -> bool:
    """True for a clip whose video sits in its own folder: there is nothing to fetch."""
    return bool(json.loads(path.read_text(encoding="utf-8")).get("local_only"))


def is_built(path: Path) -> bool:
    """True for a clip that is rendered from several sources by `built_clip` instead of cut from one."""
    return "build" in json.loads(path.read_text(encoding="utf-8"))


def _validate(clip: Clip) -> str | None:
    if clip.name != clip.path.parent.name:
        return f"name {clip.name!r} differs from the folder name"
    if not re.fullmatch(r"[\w.-]+", clip.cache_name):
        return "cache_name must be a plain file name"
    if urllib.parse.urlparse(clip.url).scheme not in ("https", "http", "file"):
        return f"download_url {clip.url!r} is not an http(s) URL"
    if not isinstance(clip.size, int) or isinstance(clip.size, bool) or clip.size <= 0:
        return "size_bytes must be a positive integer"
    if not re.fullmatch(r"[0-9a-f]{40}", str(clip.sha1)):
        return "sha1 must be 40 lowercase hex digits"
    if clip.sha256 is not None and not re.fullmatch(r"[0-9a-f]{64}", str(clip.sha256)):
        return "sha256 must be null or 64 lowercase hex digits"
    if to_seconds(clip.end) <= to_seconds(clip.start):
        return "time_range end must be after start"
    return _validate_ready(clip.ready) if clip.ready else None


def _validate_ready(ready: ReadyCut) -> str | None:
    relative = Path(str(ready.file))
    if relative.is_absolute() or ".." in relative.parts or not relative.name:
        return "distribution file must be a path inside the repository"
    if not isinstance(ready.size, int) or isinstance(ready.size, bool) or ready.size <= 0:
        return "distribution size_bytes must be a positive integer"
    if not re.fullmatch(r"[0-9a-f]{40}", str(ready.sha1)):
        return "distribution sha1 must be 40 lowercase hex digits"
    for field, value in (("sha256", ready.sha256), ("audio_pcm_sha256", ready.audio_sha256)):
        if not re.fullmatch(r"[0-9a-f]{64}", str(value)):
            return f"distribution {field} must be 64 lowercase hex digits"
    return None


def digests(path: Path) -> tuple[str, str]:
    """Return (sha1, sha256) of a file, read in chunks."""
    sha1, sha256 = hashlib.sha1(), hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(CHUNK):
            sha1.update(chunk)
            sha256.update(chunk)
    return sha1.hexdigest(), sha256.hexdigest()


def verify(path: Path, clip: Clip) -> str:
    """Check size, SHA-1 and a pinned SHA-256; delete the file on mismatch. Return its SHA-256."""
    sha1, sha256 = digests(path)
    size = path.stat().st_size
    problem = None
    if size != clip.size:
        problem = f"size {size} differs from metadata {clip.size}"
    elif sha1 != clip.sha1:
        problem = f"SHA-1 {sha1} differs from metadata {clip.sha1}"
    elif clip.sha256 and sha256 != clip.sha256:
        problem = f"SHA-256 {sha256} differs from metadata {clip.sha256}"
    if problem:
        path.unlink()
        raise FetchError(f"{path.name}: {problem}. The file was deleted; run again to download it anew.")
    return sha256


def download(url: str, target: Path, clip: Clip) -> str:
    """Stream url to a temp file, verify it, then rename it to target. Return its SHA-256."""
    part = target.with_name(target.name + ".part")
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=60) as response, part.open("wb") as out:
            shutil.copyfileobj(response, out, CHUNK)
        sha256 = verify(part, clip)
        part.replace(target)
        return sha256
    except (urllib.error.URLError, OSError) as err:
        raise FetchError(f"{clip.name}: download from {url} failed ({err})") from err
    finally:
        part.unlink(missing_ok=True)


def fetch_source(clip: Clip, cache: Path) -> tuple[Path, str]:
    """Return the verified source in the cache, downloading it when missing, and its SHA-256."""
    cache.mkdir(parents=True, exist_ok=True)
    path = cache / (clip.cache_name + Path(urllib.parse.urlparse(clip.url).path).suffix)
    if path.exists():
        return path, verify(path, clip)
    print(f"  downloading {clip.url}")
    return path, download(clip.url, path, clip)


def pin_sha256(clip: Clip, sha256: str) -> None:
    meta = json.loads(clip.path.read_text(encoding="utf-8"))
    meta["source"]["sha256"] = sha256
    meta["source"]["sha256_status"] = "verified by pewpew-syncro-fetch-clips --pin"
    clip.path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def cut(ffmpeg: str, source: Path, clip: Clip, out_dir: Path) -> Path:
    """Re-encode the time range to a small MKV, written atomically.

    Re-encoding instead of stream copy keeps the start exact; a copy starts at the previous
    keyframe and would shift the audio against the reference subtitles.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / "clip.mkv"
    part = out_dir / "clip.mkv.part"
    command = [
        ffmpeg, "-y", "-v", "error", "-ss", clip.start, "-to", clip.end, "-i", str(source),
        "-map", "0:v:0", "-map", "0:a:0", "-map_metadata", "-1",
        "-vf", "scale=-2:480", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-c:a", "aac", "-b:a", "128k", "-f", "matroska", str(part),
    ]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode:
        part.unlink(missing_ok=True)
        raise FetchError(f"{clip.name}: ffmpeg failed: {result.stderr.strip()[-500:]}")
    part.replace(target)
    return target


FILM_HINT = "Nothing was written to the clips folder. To cut the clip from the film instead, run with --from-films."


def check_ready(path: Path, clip: Clip) -> None:
    """Raise FetchError naming the first check (size, SHA-1, SHA-256) of the ready cut that fails."""
    ready = clip.ready
    sha1, sha256 = digests(path)
    for what, expected, found in (
        ("size", ready.size, path.stat().st_size), ("SHA-1", ready.sha1, sha1), ("SHA-256", ready.sha256, sha256),
    ):
        if expected != found:
            raise FetchError(f"{clip.name}: ready cut {ready.file}: {what} differs, expected {expected}, found {found}. {FILM_HINT}")


def _wanted(clip: Clip) -> str:
    return f"{clip.sha1} {clip.start} {clip.end}"


def fetch_ready(clip: Clip, dest: Path) -> str:
    """Copy the verified ready cut of the checkout to dest/<name>/clip.mkv; return a short status.

    A present cut is kept when it matches the manifest or is a cut from the film (its clip.range is current).
    The copy goes to a temp file that is verified before the rename, so a bad file is never left as the clip.
    """
    ready = clip.ready
    out_dir = dest / clip.name
    target, stamp, part = out_dir / "clip.mkv", out_dir / "clip.range", out_dir / "clip.mkv.part"
    if target.exists():
        if stamp.exists() and stamp.read_text() == _wanted(clip):
            return "skipped, cut exists"
        try:
            check_ready(target, clip)
            return "skipped, cut exists"
        except FetchError:
            pass  # damaged or another cut: replaced by the ready cut
    source = REPO_ROOT / ready.file
    if not source.is_file():
        raise FetchError(f"{clip.name}: ready cut {ready.file} is missing in the checkout. {FILM_HINT}")
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, part)
        check_ready(part, clip)
        part.replace(target)
    except OSError as err:
        raise FetchError(f"{clip.name}: copying {ready.file} failed ({err}). {FILM_HINT}") from err
    finally:
        part.unlink(missing_ok=True)
    stamp.unlink(missing_ok=True)  # a stamp of an older cut from the film no longer describes this file
    return "ready cut copied and verified"


def audio_sha256(ffmpeg: str, clip_file: Path) -> str:
    """SHA-256 of the decoded audio: s16le PCM of the first audio stream at its own rate and channels."""
    command = [ffmpeg, "-v", "error", "-i", str(clip_file), "-map", "0:a:0", "-f", "s16le", "-"]
    result = subprocess.run(command, capture_output=True, check=False)
    if result.returncode:
        raise FetchError(f"{clip_file}: decoding the audio failed: {result.stderr.decode(errors='replace').strip()[-300:]}")
    return hashlib.sha256(result.stdout).hexdigest()


def compare_with_ready(ffmpeg: str, target: Path, clip: Clip) -> list[str]:
    """Warnings for what differs between a cut from the film and the manifest of the ready cut (none: identical)."""
    ready = clip.ready
    sha1, sha256 = digests(target)
    if (target.stat().st_size, sha1, sha256) == (ready.size, ready.sha1, ready.sha256):
        return []
    warnings = [f"file hash differs from the ready cut (SHA-256 expected {ready.sha256}, found {sha256})"]
    try:
        found = audio_sha256(ffmpeg, target)
    except FetchError as err:
        return warnings + [f"decoded audio not compared: {err}"]
    if found == ready.audio_sha256:
        warnings.append("decoded audio is identical (only container bytes such as the muxer ids differ)")
    else:
        warnings.append(f"decoded-audio SHA-256 differs from the ready cut (expected {ready.audio_sha256}, found {found})")
    return warnings


def probe(ffmpeg: str, clip_file: Path) -> str:
    """Describe how much of the cut is silent, to check the chosen range."""
    result = subprocess.run(
        [ffmpeg, "-hide_banner", "-i", str(clip_file), "-af", "silencedetect=noise=-35dB:d=0.5", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    log = result.stderr
    if "Audio:" not in log:
        return "NO AUDIO STREAM, replace this clip"
    duration = re.search(r"Duration: (\d+):(\d+):([\d.]+)", log)
    total = int(duration[1]) * 3600 + int(duration[2]) * 60 + float(duration[3]) if duration else 0.0
    silent = sum(float(value) for value in re.findall(r"silence_duration: ([\d.]+)", log))
    share = f"{100 * silent / total:.0f} %" if total else "unknown"
    return f"{total:.0f} s long, {silent:.0f} s silent ({share}), {log.count('silence_start')} pauses"


def fetch_clip(clip: Clip, dest: Path, cache: Path, pin: bool = False, probing: bool = False) -> str:
    """Fetch the film and cut one clip; return a short status. A present cut needs no source and no network.

    A clip with a ready cut is compared with its manifest after the cut; differences are printed as warnings.
    """
    out_dir = dest / clip.name
    target, stamp = out_dir / "clip.mkv", out_dir / "clip.range"
    wanted = _wanted(clip)
    needs_pin = pin and clip.sha256 is None
    current = target.exists() and stamp.exists() and stamp.read_text() == wanted
    status = ["skipped, cut exists"]
    if not current or needs_pin:
        source, sha256 = fetch_source(clip, cache)
        status = ["source verified"]
        if needs_pin:
            pin_sha256(clip, sha256)
            status.append("SHA-256 pinned")
        if not current:
            ffmpeg = tools.check_ffmpeg()
            cut(ffmpeg, source, clip, out_dir)
            stamp.write_text(wanted)
            status.append("cut")
            if clip.ready:
                for warning in compare_with_ready(ffmpeg, target, clip):
                    print(f"  warning: {clip.name}: {warning}", file=sys.stderr)
    if probing:
        status.append(f"probe: {probe(tools.check_ffmpeg(), target)}")
    return ", ".join(status)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Copy the ready-cut benchmark clips from the checkout and verify them (size, SHA-1, SHA-256).",
    )
    parser.add_argument("--dest", type=Path, default=DEFAULT_DEST, help="folder for the clips (default: %(default)s)")
    parser.add_argument("--cache", type=Path, help="folder for downloaded sources: the films (--from-films) and the built clip's (default: DEST/sources)")
    parser.add_argument("--only", nargs="+", metavar="NAME", help="fetch only these clips")
    parser.add_argument(
        "--from-films", action="store_true",
        help="download the whole films (about 3.6 GB), check their checksums and cut the clips; the cut is compared "
        "with the ready cut and differences are printed as warnings",
    )
    parser.add_argument("--pin", action="store_true", help="with --from-films: write a missing SHA-256 of the film into metadata.json")
    parser.add_argument("--probe", action="store_true", help="report the silent share of each clip")
    args = parser.parse_args(argv)
    if args.pin and not args.from_films:
        parser.error("--pin needs --from-films: the SHA-256 is of the film")

    from pewpew_syncro.benchmarks import built_clip

    paths = [path for path in sorted(CLIPS_DIR.glob("*/metadata.json")) if not is_local_only(path)]
    names = [path.parent.name for path in paths]
    unknown = set(args.only or ()) - set(names)
    if unknown:
        parser.error(f"unknown clip(s) {', '.join(sorted(unknown))}; available: {', '.join(names)}")
    cache = args.cache or args.dest / "sources"
    for note in local_ranges.local_notes(CLIPS_DIR, args.only):  # local-only clips cut by hand: nothing to fetch
        print(note)

    failed = 0
    for path in paths:
        if args.only and path.parent.name not in args.only:
            continue
        print(path.parent.name)
        try:
            if is_built(path):
                status = built_clip.build_clip(path, args.dest, cache)
            else:
                clip = load_clip(path)
                if args.from_films or clip.ready is None:
                    if clip.ready is None and not args.from_films:
                        print("  no ready cut in metadata.json: cutting from the film")
                    status = fetch_clip(clip, args.dest, cache, args.pin, args.probe)
                else:
                    status = fetch_ready(clip, args.dest)
                    if args.probe:
                        status += f", probe: {probe(tools.check_ffmpeg(), args.dest / clip.name / 'clip.mkv')}"
            print(f"  ok: {status}")
        except (FetchError, built_clip.BuildError, tools.ToolError) as err:
            failed += 1
            print(f"  FAILED: {err}", file=sys.stderr)
    if failed:
        print(f"{failed} clip(s) failed.", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
