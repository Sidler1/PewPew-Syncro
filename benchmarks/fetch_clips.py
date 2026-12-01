#!/usr/bin/env python3
"""Download, verify and cut the benchmark clips described in benchmarks/clips/*/metadata.json.

Sources go to benchmarks/clips/.media/ (git-ignored). Once fetched, the script works offline.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

CLIPS_DIR = Path(__file__).resolve().parent / "clips"
MEDIA_DIR = CLIPS_DIR / ".media"
USER_AGENT = "clip-fetch/1.0 (python-urllib)"
CHUNK = 1 << 20


def find_ffmpeg() -> str:
    """Return the project's bundled ffmpeg if importable, else ffmpeg on PATH."""
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except (ImportError, RuntimeError):
        exe = shutil.which("ffmpeg")
        if exe:
            return exe
    sys.exit("No ffmpeg found. Run with `uv run python benchmarks/fetch_clips.py` after `uv sync`.")


def hash_file(path: Path) -> tuple[str, str]:
    sha1, sha256 = hashlib.sha1(), hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(CHUNK):
            sha1.update(chunk)
            sha256.update(chunk)
    return sha1.hexdigest(), sha256.hexdigest()


def download(url: str, target: Path) -> None:
    part = target.with_suffix(target.suffix + ".part")
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    print(f"  downloading {url}")
    with urllib.request.urlopen(request, timeout=60) as response, part.open("wb") as out:
        shutil.copyfileobj(response, out, CHUNK)
    part.replace(target)


def ensure_source(meta: dict) -> tuple[Path, str]:
    """Return the verified source file and its SHA-256; download it when missing."""
    source = meta["source"]
    name = source["download_url"].rsplit("/", 1)[-1]
    path = MEDIA_DIR / "sources" / re.sub(r"[^\w.\-]", "_", name)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        download(source["download_url"], path)
    if path.stat().st_size != source["size_bytes"]:
        sys.exit(f"{path.name}: size {path.stat().st_size} differs from metadata {source['size_bytes']}. Delete it and retry.")
    sha1, sha256 = hash_file(path)
    if sha1 != source["sha1"]:
        sys.exit(f"{path.name}: SHA-1 {sha1} differs from metadata {source['sha1']}. Delete it and retry.")
    pinned = source.get("sha256")
    if pinned and sha256 != pinned:
        sys.exit(f"{path.name}: SHA-256 {sha256} differs from metadata {pinned}.")
    return path, sha256


def pin_sha256(meta_path: Path, meta: dict, sha256: str) -> None:
    meta["source"]["sha256"] = sha256
    meta["source"]["sha256_status"] = "verified by fetch_clips.py --pin"
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def cut(ffmpeg: str, source: Path, meta: dict, out_dir: Path) -> Path:
    """Re-encode the time range to a small MKV; skip when the cut is current."""
    start, end = meta["time_range"]["start"], meta["time_range"]["end"]
    clip, stamp = out_dir / "clip.mkv", out_dir / "clip.range"
    wanted = f"{source.name} {start} {end}"
    if clip.exists() and stamp.exists() and stamp.read_text() == wanted:
        return clip
    out_dir.mkdir(parents=True, exist_ok=True)
    command = [
        ffmpeg, "-y", "-v", "error", "-ss", start, "-to", end, "-i", str(source),
        "-map", "0:v:0", "-map", "0:a:0", "-map_metadata", "-1",
        "-vf", "scale=-2:480", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-c:a", "aac", "-b:a", "128k", str(clip),
    ]
    subprocess.run(command, check=True)
    stamp.write_text(wanted)
    return clip


def probe(ffmpeg: str, clip: Path) -> None:
    """Print how much of the clip is silent, to check the chosen range."""
    result = subprocess.run(
        [ffmpeg, "-hide_banner", "-i", str(clip), "-af", "silencedetect=noise=-35dB:d=0.5", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    log = result.stderr
    if "Audio:" not in log:
        print("  probe: NO AUDIO STREAM, replace this clip")
        return
    duration = re.search(r"Duration: (\d+):(\d+):([\d.]+)", log)
    total = int(duration[1]) * 3600 + int(duration[2]) * 60 + float(duration[3]) if duration else 0.0
    silent = sum(float(value) for value in re.findall(r"silence_duration: ([\d.]+)", log))
    share = f"{100 * silent / total:.0f} %" if total else "unknown"
    print(f"  probe: {total:.0f} s long, {silent:.0f} s silent ({share}), {log.count('silence_start')} pauses")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", nargs="+", metavar="NAME", help="fetch only these clips")
    parser.add_argument("--pin", action="store_true", help="write a missing SHA-256 into metadata.json")
    parser.add_argument("--probe", action="store_true", help="report silence share of each cut clip")
    args = parser.parse_args()

    metas = sorted(CLIPS_DIR.glob("*/metadata.json"))
    names = {path.parent.name for path in metas}
    unknown = set(args.only or ()) - names
    if unknown:
        sys.exit(f"Unknown clip(s): {', '.join(sorted(unknown))}. Available: {', '.join(sorted(names))}.")
    ffmpeg = find_ffmpeg()
    for meta_path in metas:
        name = meta_path.parent.name
        if args.only and name not in args.only:
            continue
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        print(name)
        source, sha256 = ensure_source(meta)
        if not meta["source"].get("sha256"):
            if args.pin:
                pin_sha256(meta_path, meta, sha256)
                print(f"  SHA-256 pinned: {sha256}")
            else:
                print(f"  SHA-256 not pinned yet ({sha256}); rerun with --pin to record it")
        clip = cut(ffmpeg, source, meta, MEDIA_DIR / name)
        print(f"  clip: {clip}")
        if args.probe:
            probe(ffmpeg, clip)


if __name__ == "__main__":
    main()
