"""The prepare command cuts clips and subtitles from a synthetic episode with a fake ffmpeg and a fake VAD."""

from __future__ import annotations

import json
import shutil
import subprocess
import textwrap
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from pewpew_syncro.benchmarks import overlord_prepare
from pewpew_syncro.benchmarks.overlord_prepare import PrepareError, prepare

ROOT = Path(__file__).resolve().parents[1]
RATE = 16_000
NAMES = ("overlord-dialogue", "overlord-fight", "overlord-quiet", "overlord-music")
JA = """\
1
00:05:00,000 --> 00:05:02,000
前の場面

2
00:10:05,000 --> 00:10:08,000
こんにちは

3
00:10:15,000 --> 00:10:18,000
元気ですか

4
00:10:25,000 --> 00:10:29,000
はい
"""
DE = """\
1
00:05:00,000 --> 00:05:02,000
Vorher

2
00:10:05,000 --> 00:10:08,000
Hallo

3
00:10:15,000 --> 00:10:18,000
Wie geht es dir?

4
00:10:25,000 --> 00:10:29,000
Ja
"""
CLIP_JA = "1\n00:00:05,000 --> 00:00:08,000\nこんにちは\n\n2\n00:00:15,000 --> 00:00:18,000\n元気ですか\n\n3\n00:00:25,000 --> 00:00:29,000\nはい\n"
CLIP_JA_SHIFTED = "1\n00:00:06,000 --> 00:00:09,000\nこんにちは\n\n2\n00:00:16,000 --> 00:00:19,000\n元気ですか\n\n3\n00:00:26,000 --> 00:00:30,000\nはい\n"
CLIP_DE = "1\n00:00:05,000 --> 00:00:08,000\nHallo\n\n2\n00:00:15,000 --> 00:00:18,000\nWie geht es dir?\n\n3\n00:00:25,000 --> 00:00:29,000\nJa\n"
RANGE = [["overlord-dialogue", "00:10:00", "00:10:40"]]
# The speech in the cut video is 1 s after the cues: the subtitles are 1 s early.
SPEECH = [(6.0, 9.0), (16.0, 19.0), (26.0, 30.0)]


def fake_ffmpeg(directory: Path, duration: str = "00:24:00.00", fail_cut: bool = False) -> SimpleNamespace:
    """An executable that lists a Duration for `-i` alone and writes its last argument for a cut; logs its arguments."""
    log = directory / "ffmpeg.log"
    script = directory / "ffmpeg"
    duration_line = f'echo "  Duration: {duration}, start: 0.000000" >&2' if duration else "echo 'no duration' >&2"
    cut = "echo boom >&2; exit 1" if fail_cut else 'echo cut > "$last"'
    script.write_text(textwrap.dedent(f"""\
        #!/bin/sh
        echo "$@" >> '{log}'
        for last; do :; done
        case " $* " in *" -hide_banner "*) {duration_line}; exit 1;; esac
        {cut}
    """))
    script.chmod(0o755)
    return SimpleNamespace(path=str(script), log=log)


def tones(spans, seconds=40.0):
    """16 kHz audio with a 440 Hz tone in the spans and silence elsewhere."""
    audio = np.zeros(int(seconds * RATE), dtype=np.float32)
    t = np.arange(len(audio)) / RATE
    for start, end in spans:
        inside = (t >= start) & (t < end)
        audio[inside] = 0.5 * np.sin(2 * np.pi * 440 * t[inside])
    return audio


def energy_vad(audio):
    """Spans of 20 ms frames whose peak is above 0.1."""
    frame = RATE // 50
    loud = [float(np.abs(audio[i:i + frame]).max()) > 0.1 for i in range(0, len(audio) - frame + 1, frame)]
    spans, begin = [], None
    for index, on in enumerate(loud + [False]):
        if on and begin is None:
            begin = index
        if not on and begin is not None:
            spans.append((begin * 0.02, index * 0.02))
            begin = None
    return spans


@pytest.fixture
def env(tmp_path):
    clips = tmp_path / "clips"
    for name in NAMES:
        (clips / name).mkdir(parents=True)
        shutil.copy(ROOT / "benchmarks" / "clips" / name / "metadata.json", clips / name / "metadata.json")
    # Its own ranges file with every value open, not the committed one: that file holds the founder's real ranges.
    open_ranges = {"episode": None, "release": None, "clips": {name: {"start": None, "end": None, "offset": None} for name in NAMES}}
    (clips / "overlord-ranges.json").write_text(json.dumps(open_ranges), encoding="utf-8")
    episode = tmp_path / "episode.mkv"
    episode.write_bytes(b"")
    (tmp_path / "ja.srt").write_text(JA, encoding="utf-8")
    (tmp_path / "de.srt").write_text(DE, encoding="utf-8")
    return SimpleNamespace(
        root=tmp_path, clips=clips, episode=episode, ja=tmp_path / "ja.srt", de=tmp_path / "de.srt",
        ffmpeg=fake_ffmpeg(tmp_path),
    )


def run(env, speech=SPEECH, names=("overlord-dialogue",), ranges=RANGE, offsets=None, release="Fake.Release.1080p", ffmpeg=None):
    audio = tones(speech)

    def reader(_ffmpeg, video):
        assert video == env.clips / "overlord-dialogue" / "clip.mkv"
        return audio

    return prepare(
        env.episode, env.ja, env.de, env.clips, list(names) if names else None, "episode 1", release, ranges, offsets,
        ffmpeg or env.ffmpeg.path, reader, energy_vad,
    )


def ranges_file(env):
    return json.loads((env.clips / "overlord-ranges.json").read_text(encoding="utf-8"))


def folder(env, name="overlord-dialogue"):
    return sorted(path.name for path in (env.clips / name).iterdir())


def test_a_clip_is_cut_with_both_subtitles_and_a_shifted_speech_is_a_warning_not_applied(env):
    lines = run(env)
    assert lines == [
        ("overlord-dialogue: applied offset +0.00 s, best +1.00 s, overlap at applied 70%, at best 100%: "
        "WARNING shift beyond 0.3 s, not applied; rerun with --offset overlord-dialogue 1.00; offset left unset")
    ]
    clip = env.clips / "overlord-dialogue"
    assert (clip / "ja.srt").read_text(encoding="utf-8") == CLIP_JA
    assert (clip / "de.srt").read_text(encoding="utf-8") == CLIP_DE
    assert folder(env) == ["clip.mkv", "de.srt", "ja.srt", "metadata.json"]
    assert ranges_file(env) == {
        "episode": "episode 1",
        "release": "Fake.Release.1080p",
        "clips": {
            "overlord-dialogue": {"start": "00:10:00", "end": "00:10:40", "offset": None},
            "overlord-fight": {"start": None, "end": None, "offset": None},
            "overlord-quiet": {"start": None, "end": None, "offset": None},
            "overlord-music": {"start": None, "end": None, "offset": None},
        },
    }


def test_the_video_is_cut_with_the_ffmpeg_arguments_of_fetch(env):
    run(env)
    cut = env.ffmpeg.log.read_text().splitlines()[-1]
    assert cut.startswith(f"-y -v error -ss 600.000 -to 640.000 -i {env.episode} -map 0:v:0 -map 0:a:0 -map_metadata -1 -vf scale=-2:480 ")
    assert cut.endswith("-f matroska " + str(env.clips / "overlord-dialogue" / "clip.mkv.part"))


def test_a_rerun_with_the_suggested_offset_shifts_the_cues_and_writes_the_checked_offset(env):
    run(env)
    lines = run(env, ranges=[], offsets=[["overlord-dialogue", "1.0"]])
    assert lines == [
        ("overlord-dialogue: applied offset +1.00 s, best +0.00 s, overlap at applied 100%, at best 100%: "
        "ok (within 0.3 s); offset +1.00 s written to overlord-ranges.json")
    ]
    assert (env.clips / "overlord-dialogue" / "ja.srt").read_text(encoding="utf-8") == CLIP_JA_SHIFTED
    assert ranges_file(env)["clips"]["overlord-dialogue"] == {"start": "00:10:00", "end": "00:10:40", "offset": 1.0}


def test_a_stored_offset_is_used_by_the_next_run_without_the_option(env):
    run(env, offsets=[["overlord-dialogue", "1.0"]])
    lines = run(env, ranges=[])
    assert lines[0].startswith("overlord-dialogue: applied offset +1.00 s, best +0.00 s")
    assert (env.clips / "overlord-dialogue" / "ja.srt").read_text(encoding="utf-8") == CLIP_JA_SHIFTED


def test_a_weak_estimate_is_printed_as_weak_and_the_applied_offset_is_kept(env):
    lines = run(env, speech=[])  # nothing in the audio that the VAD calls speech
    assert lines == [
        ("overlord-dialogue: applied offset +0.00 s, best +0.00 s, overlap at applied 0%, at best 0%: WEAK estimate "
        "(low or flat overlap, the VAD is less reliable here), not applied; check by ear; "
        "offset +0.00 s written to overlord-ranges.json")
    ]
    assert ranges_file(env)["clips"]["overlord-dialogue"]["offset"] == 0.0


def test_a_missing_release_is_noted(env):
    lines = run(env, release=None)
    assert lines[-1] == "note: the release is not set; pass --release NAME, the bench skips the clips until it is"


def test_the_range_options_are_written_back_even_when_a_range_has_no_cues(env):
    before = {path.relative_to(env.clips) for path in env.clips.rglob("*") if path.is_file()}
    ranges = RANGE + [
        ["overlord-fight", "1:00", "1:40"], ["overlord-quiet", "90", "120"], ["overlord-music", "00:20:00", "00:20:45"],
    ]
    with pytest.raises(PrepareError, match="overlord-fight: no cue of"):
        run(env, names=None, ranges=ranges)
    clips = ranges_file(env)["clips"]
    assert clips["overlord-fight"] == {"start": "1:00", "end": "1:40", "offset": None}
    assert clips["overlord-quiet"] == {"start": "90", "end": "120", "offset": None}
    assert clips["overlord-music"] == {"start": "00:20:00", "end": "00:20:45", "offset": None}
    assert ranges_file(env)["release"] == "Fake.Release.1080p"
    after = {path.relative_to(env.clips) for path in env.clips.rglob("*") if path.is_file()}
    assert after == before  # the failed run wrote only the ranges file


def test_the_written_files_are_git_ignored():
    names = [f"benchmarks/clips/{clip}/{file}" for clip in NAMES for file in ("clip.mkv", "ja.srt", "de.srt")]
    result = subprocess.run(["git", "check-ignore", *names], cwd=ROOT, capture_output=True, text=True, check=False)
    assert result.returncode == 0
    assert sorted(result.stdout.split()) == sorted(names)


# --- bad inputs: each fails before anything is written and names the clip and the file


def nothing_written(env):
    assert folder(env) == ["metadata.json"]


def test_a_missing_episode_fails_naming_the_file(env):
    env.episode.unlink()
    with pytest.raises(PrepareError) as err:
        run(env)
    assert str(err.value) == f"episode video {env.episode} does not exist"
    nothing_written(env)


def test_missing_subtitle_files_fail_naming_each(env):
    env.ja.unlink()
    env.de.unlink()
    with pytest.raises(PrepareError) as err:
        run(env)
    assert str(err.value) == f"JA subtitles {env.ja} does not exist; DE subtitles {env.de} does not exist"
    nothing_written(env)


def test_a_null_range_fails_naming_the_clip_and_how_to_set_it(env):
    with pytest.raises(PrepareError) as err:
        run(env, names=["overlord-fight"], ranges=[])
    assert str(err.value) == (
        "overlord-fight: start and end not set in benchmarks/clips/overlord-ranges.json; pass --range overlord-fight START END"
    )
    nothing_written(env)


def test_all_clips_without_names_fail_for_the_null_ranges(env):
    with pytest.raises(PrepareError) as err:
        run(env, names=None)
    assert str(err.value).splitlines() == [
        f"{name}: start and end not set in benchmarks/clips/overlord-ranges.json; pass --range {name} START END"
        for name in NAMES[1:]
    ]
    nothing_written(env)


def test_a_range_beyond_the_episode_fails(env):
    with pytest.raises(PrepareError) as err:
        run(env, ranges=[["overlord-dialogue", "00:23:50", "00:25:00"]])
    assert str(err.value) == "overlord-dialogue: the range ends at 00:25:00, after the end of the episode (1440.0 s)"
    nothing_written(env)


def test_a_range_with_the_end_before_the_start_fails(env):
    with pytest.raises(PrepareError) as err:
        run(env, ranges=[["overlord-dialogue", "00:10:40", "00:10:00"]])
    assert str(err.value) == "--range overlord-dialogue: the end 00:10:00 must be after the start 00:10:40"


def test_an_unknown_clip_or_a_bad_time_fails(env):
    with pytest.raises(PrepareError, match="--range: unknown clip overlord-x"):
        run(env, ranges=[["overlord-x", "1:00", "2:00"]])
    with pytest.raises(PrepareError, match="--range overlord-dialogue: Invalid time 'soon'"):
        run(env, ranges=[["overlord-dialogue", "soon", "2:00"]])
    with pytest.raises(PrepareError, match="--offset overlord-dialogue: 'a bit' is not a number of seconds"):
        run(env, offsets=[["overlord-dialogue", "a bit"]])


def test_a_range_without_cues_names_both_empty_subtitle_cuts(env):
    with pytest.raises(PrepareError) as err:
        run(env, ranges=[["overlord-dialogue", "00:20:00", "00:20:30"]])
    assert str(err.value).splitlines() == [
        (f"overlord-dialogue: no cue of {env.ja} (ja.srt) lies in 00:20:00-00:20:30 with offset 0 s; check the range, "
        "the offset and that the subtitles match the video"),
        (f"overlord-dialogue: no cue of {env.de} (de.srt) lies in 00:20:00-00:20:30 with offset 0 s; check the range, "
        "the offset and that the subtitles match the video"),
    ]
    nothing_written(env)


def test_an_offset_that_pushes_all_cues_out_of_the_range_fails(env):
    with pytest.raises(PrepareError, match=r"no cue of .*ja\.srt\) lies in 00:10:00-00:10:40 with offset 100 s"):
        run(env, offsets=[["overlord-dialogue", "100"]])
    nothing_written(env)


def test_an_unreadable_episode_length_fails(env):
    other = env.root / "no-duration"
    other.mkdir()
    with pytest.raises(PrepareError) as err:
        run(env, ffmpeg=fake_ffmpeg(other, duration="").path)
    assert str(err.value) == f"cannot read the length of the episode video {env.episode}"
    nothing_written(env)


def test_a_failed_ffmpeg_cut_names_the_clip(env):
    other = env.root / "failing"
    other.mkdir()
    with pytest.raises(PrepareError) as err:
        run(env, ffmpeg=fake_ffmpeg(other, fail_cut=True).path)
    assert str(err.value) == "overlord-dialogue: ffmpeg failed: boom"
    assert "clip.mkv" not in folder(env)


def test_a_missing_clip_folder_fails(env):
    shutil.rmtree(env.clips / "overlord-dialogue")
    with pytest.raises(PrepareError) as err:
        run(env)
    assert str(err.value) == f"overlord-dialogue: the clip folder {env.clips / 'overlord-dialogue'} has no metadata.json"


def test_main_exits_2_and_prints_the_reason_on_a_bad_input(env, capsys):
    env.episode.unlink()
    code = overlord_prepare.main([str(env.episode), str(env.ja), str(env.de), "--clips-dir", str(env.clips)])
    assert code == 2
    assert capsys.readouterr().err == f"episode video {env.episode} does not exist\n"
