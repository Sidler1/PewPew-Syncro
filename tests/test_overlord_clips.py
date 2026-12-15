"""The Overlord clips: local-only definitions, their one ranges file, and that no video or subtitle text is tracked."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from pewpew_syncro.benchmarks import fetch, local_ranges

ROOT = Path(__file__).resolve().parents[1]
CLIPS = ROOT / "benchmarks" / "clips"
SCENES = {"overlord-dialogue": "dialogue", "overlord-fight": "fight", "overlord-quiet": "quiet", "overlord-music": "music"}


def meta_of(name: str) -> dict:
    return json.loads((CLIPS / name / "metadata.json").read_text(encoding="utf-8"))


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=False)


def write_ranges(folder: Path, **entries) -> None:
    ranges = {"episode": "episode 3", "release": "Release.Name", "clips": {"overlord-fight": entries}}
    (folder / local_ranges.RANGES_FILE).write_text(json.dumps(ranges), encoding="utf-8")


def clips_dir(tmp_path: Path, **entries) -> Path:
    folder = tmp_path / "clips"
    (folder / "overlord-fight").mkdir(parents=True)
    meta = {"local_only": True, "ranges_file": local_ranges.RANGES_FILE}
    (folder / "overlord-fight" / "metadata.json").write_text(json.dumps(meta), encoding="utf-8")
    write_ranges(folder, **entries)
    return folder


# --- the committed definitions


def test_the_four_clips_are_local_only_with_scene_type_origin_and_release_note():
    found = sorted(path.parent.name for path in CLIPS.glob("overlord-*/metadata.json"))
    assert found == sorted(SCENES)
    for name, scene in SCENES.items():
        meta = meta_of(name)
        assert meta["name"] == name
        assert meta["local_only"] is True
        assert meta["scene_type"] == scene
        assert meta["reference_kind"] == "human"
        assert meta["hearing_impaired_reference"] is True
        assert meta["ranges_file"] == "overlord-ranges.json"
        assert meta["duration_seconds"] == {"min": 30, "max": 45}
        for lang in ("ja", "de"):
            reference = meta["references"][lang]
            assert reference["file"] == f"{lang}.srt"
            assert "OpenSubtitles" in reference["origin"] and "by hand" in reference["origin"]
            assert "must match the release of the video file" in reference["release_match"]


def test_the_metadata_has_no_url_no_distribution_data_and_no_copy_of_the_range():
    for name in SCENES:
        text = (CLIPS / name / "metadata.json").read_text(encoding="utf-8")
        meta = json.loads(text)
        assert "http" not in text
        assert not {"distribution", "source", "time_range", "download_url"} & set(meta)
        assert not (ROOT / "clips-dist" / name).exists()


def open_clips_dir(tmp_path: Path) -> Path:
    """The committed definitions of the four clips with a ranges file of its own in which every value is open (null).

    The committed ranges file holds the founder's real ranges and changes with every measurement, so the tests of the
    open state never read it.
    """
    folder = tmp_path / "open-clips"
    for name in SCENES:
        (folder / name).mkdir(parents=True)
        shutil.copy(CLIPS / name / "metadata.json", folder / name / "metadata.json")
    ranges = {"episode": None, "release": None, "clips": {name: {"start": None, "end": None, "offset": None} for name in SCENES}}
    (folder / local_ranges.RANGES_FILE).write_text(json.dumps(ranges), encoding="utf-8")
    return folder


def test_the_ranges_are_in_one_committed_file_with_an_entry_for_each_clip():
    """Only the shape of the committed file: its values are the founder's and may be open or set."""
    ranges = json.loads((CLIPS / "overlord-ranges.json").read_text(encoding="utf-8"))
    assert {"episode", "release", "clips"} <= set(ranges)
    assert set(ranges["clips"]) == set(SCENES)
    assert all(set(entry) == {"start", "end", "offset"} for entry in ranges["clips"].values())
    assert git("ls-files", "--error-unmatch", "benchmarks/clips/overlord-ranges.json").returncode == 0


@pytest.mark.parametrize("name", SCENES)
def test_a_clip_with_open_ranges_is_not_set_up_and_says_why(tmp_path, name):
    reason = local_ranges.unset_reason(open_clips_dir(tmp_path), meta_of(name), name)
    assert reason == (
        f"range of {name} not set up in benchmarks/clips/overlord-ranges.json: start, end, offset, release not set"
    )


def test_the_clips_with_open_ranges_give_one_skip_line_each_for_the_fetch_command(tmp_path):
    lines = local_ranges.local_notes(open_clips_dir(tmp_path))
    assert [line.split(":")[0] for line in lines] == sorted(SCENES)
    assert all("skipped, range of" in line and "not set up" in line for line in lines)


# --- no video and no subtitle text is tracked


def test_no_file_of_the_clips_but_metadata_json_is_tracked():
    tracked = git("ls-files", "benchmarks/clips/").stdout.splitlines()
    mine = [path for path in tracked if path.startswith("benchmarks/clips/overlord-")]
    assert sorted(mine) == sorted(["benchmarks/clips/overlord-ranges.json", *(f"benchmarks/clips/{n}/metadata.json" for n in SCENES)])
    assert not [path for path in tracked if "/overlord-" in path and path.endswith((".mp4", ".mkv", ".webm", ".srt"))]


@pytest.mark.parametrize("name", SCENES)
@pytest.mark.parametrize("file", ["ja.srt", "de.srt", "clip.mp4", "clip.mkv", "clip.webm", "clip.avi", "clip.ass", "clip.wav"])
def test_the_cut_video_and_subtitles_are_git_ignored(name, file):
    assert git("check-ignore", "-q", f"benchmarks/clips/{name}/{file}").returncode == 0


@pytest.mark.parametrize("name", SCENES)
def test_the_metadata_is_not_ignored(name):
    assert git("check-ignore", "-q", f"benchmarks/clips/{name}/metadata.json").returncode == 1


# --- the ranges file, with tmp dirs only


def test_a_set_range_is_not_reported(tmp_path):
    folder = clips_dir(tmp_path, start="00:10:00", end="00:10:40", offset=-0.5)
    assert local_ranges.unset_reason(folder, meta_of_tmp(folder), "overlord-fight") is None


def meta_of_tmp(folder: Path) -> dict:
    return json.loads((folder / "overlord-fight" / "metadata.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    ("entries", "problem"),
    [
        ({"start": None, "end": "1:40", "offset": 0.0}, "start not set"),
        ({"start": "1:00", "end": None, "offset": 0.0}, "end not set"),
        ({"start": "1:00", "end": "1:40", "offset": None}, "offset not set"),
        ({"start": "1:40", "end": "1:00", "offset": 0.0}, "end is not after start"),
        ({"start": "1:00", "end": "1:00", "offset": 0.0}, "end is not after start"),
        ({"start": "soon", "end": "1:40", "offset": 0.0}, "start, end or offset is not a valid number or time"),
        ({"start": "1:00", "end": "1:40", "offset": "late"}, "start, end or offset is not a valid number or time"),
    ],
)
def test_each_open_or_bad_value_is_named(tmp_path, entries, problem):
    folder = clips_dir(tmp_path, **entries)
    expected = f"range of overlord-fight not set up in benchmarks/clips/overlord-ranges.json: {problem}"
    assert local_ranges.unset_reason(folder, meta_of_tmp(folder), "overlord-fight") == expected


def test_an_offset_of_zero_counts_as_checked(tmp_path):
    folder = clips_dir(tmp_path, start="1:00", end="1:40", offset=0)
    assert local_ranges.unset_reason(folder, meta_of_tmp(folder), "overlord-fight") is None


def test_an_open_release_makes_the_clip_not_set_up(tmp_path):
    folder = clips_dir(tmp_path, start="1:00", end="1:40", offset=0)
    ranges = json.loads((folder / local_ranges.RANGES_FILE).read_text(encoding="utf-8"))
    ranges["release"] = None
    (folder / local_ranges.RANGES_FILE).write_text(json.dumps(ranges), encoding="utf-8")
    assert local_ranges.unset_reason(folder, meta_of_tmp(folder), "overlord-fight").endswith(": release not set")


def test_a_clip_missing_from_the_file_or_an_unreadable_file_is_reported_not_raised(tmp_path):
    folder = clips_dir(tmp_path, start="1:00", end="1:40", offset=0)
    assert local_ranges.unset_reason(folder, meta_of_tmp(folder), "overlord-other").endswith(": no entry for overlord-other")
    (folder / local_ranges.RANGES_FILE).write_text("{not json", encoding="utf-8")
    assert local_ranges.unset_reason(folder, meta_of_tmp(folder), "overlord-fight").endswith(": cannot read it (JSONDecodeError)")
    (folder / local_ranges.RANGES_FILE).unlink()
    assert local_ranges.unset_reason(folder, meta_of_tmp(folder), "overlord-fight").endswith(": cannot read it (FileNotFoundError)")


def test_a_clip_without_a_ranges_file_is_never_reported(tmp_path):
    assert local_ranges.unset_reason(tmp_path, {"local_only": True}, "dbz-goku-vs-vegeta") is None


def test_the_fetch_command_prints_why_a_clip_is_skipped_and_the_set_one_needs_no_fetch(tmp_path, monkeypatch, capsys):
    folder = clips_dir(tmp_path, start=None, end=None, offset=None)
    monkeypatch.setattr(fetch, "CLIPS_DIR", folder)
    assert fetch.main(["--dest", str(tmp_path / "media")]) == 0
    assert capsys.readouterr().out == (
        "overlord-fight: skipped, range of overlord-fight not set up in benchmarks/clips/overlord-ranges.json: "
        "start, end, offset not set\n"
    )
    write_ranges(folder, start="1:00", end="1:40", offset=0)
    assert fetch.main(["--dest", str(tmp_path / "media")]) == 0
    assert capsys.readouterr().out == (
        "overlord-fight: local only, nothing to fetch (video and subtitles are kept in its folder)\n"
    )
