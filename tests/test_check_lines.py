"""The listening check: checklist rows, the clamped excerpt bounds and the TSV columns. No audio, ffmpeg is faked."""

import csv
import hashlib
import json
from pathlib import Path

import pytest

from pewpew_syncro.benchmarks import check_lines

TSV = (
    "cue\tstart_s\tend_s\tkind\ttext\tambiguous\tnote\n"
    "1\t0.40\t2.00\tspeech\tこんにちは\t0\t\n"
    "2\t5.00\t6.00\tvocalization\tああ\t1\tsingle mora\n"
    "3\t58.50\t59.50\tspeech\tさよなら\t0\t\n"
)
SRT = (
    "1\n00:00:00,400 --> 00:00:02,000\nこんにちは\n\n"
    "2\n00:00:05,000 --> 00:00:06,000\nああ\n\n"
    "3\n00:00:58,500 --> 00:00:59,500\nさよなら\n"
)


def make_clip(root: Path, tsv: str = TSV, srt: str | None = SRT, name: str = "fight") -> Path:
    folder = root / name
    folder.mkdir(parents=True)
    (folder / "vocalizations.tsv").write_text(tsv, encoding="utf-8")
    if srt is not None:
        (folder / "ja.srt").write_text(srt, encoding="utf-8")
    return folder


class FakeCuts:
    """Stands in for ffmpeg: records each excerpt and writes a placeholder file."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, duration: float | None = 60.0) -> None:
        self.cuts: list[tuple[Path, float, float, Path]] = []
        monkeypatch.setattr(check_lines, "video_seconds", lambda ffmpeg, video: duration)
        monkeypatch.setattr(check_lines, "probe_listing", lambda ffmpeg, video: "")
        monkeypatch.setattr(check_lines, "cut_excerpt", self.cut)

    def cut(self, ffmpeg, source, low, high, target, stream=None):
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"wav")
        self.cuts.append((source, low, high, target))


def test_rows_come_from_the_annotation_in_file_order(tmp_path):
    lines = check_lines.read_lines(make_clip(tmp_path))

    assert [(line.cue_id, line.start, line.end, line.label, line.text) for line in lines] == [
        (1, 0.4, 2.0, "speech", "こんにちは"),
        (2, 5.0, 6.0, "vocalization", "ああ"),
        (3, 58.5, 59.5, "speech", "さよなら"),
    ]
    assert {line.clip for line in lines} == {"fight"}


def test_cue_id_is_taken_from_ja_srt_when_the_annotation_has_no_cue_column(tmp_path):
    tsv = "start_s\tend_s\tkind\ttext\n5.00\t6.00\tvocalization\tああ\n"

    (line,) = check_lines.read_lines(make_clip(tmp_path, tsv))

    assert line.cue_id == 2  # the second cue of ja.srt has these times


def test_cue_id_is_the_row_number_without_cue_column_and_matching_cue(tmp_path):
    tsv = "start_s\tend_s\tkind\ttext\n9.00\t10.00\tspeech\tえっ\n11.00\t12.00\tspeech\tはい\n"

    lines = check_lines.read_lines(make_clip(tmp_path, tsv, srt=None))

    assert [line.cue_id for line in lines] == [1, 2]


@pytest.mark.parametrize(
    ("start", "end", "duration", "expected"),
    [
        (10.0, 12.0, 60.0, (9.0, 13.0)),  # one second on both sides
        (0.4, 2.0, 60.0, (0.0, 3.0)),  # clamped at the clip start
        (58.5, 59.5, 60.0, (57.5, 60.0)),  # clamped at the clip end
        (0.0, 60.0, 60.0, (0.0, 60.0)),  # both edges at once
        (3.0, 4.0, None, (2.0, 5.0)),  # unknown duration: no upper clamp
    ],
)
def test_excerpt_bounds_are_one_second_each_side_and_clamped_to_the_clip(start, end, duration, expected):
    assert check_lines.excerpt_span(start, end, duration) == expected


def test_checklist_columns_are_in_the_documented_order_and_heard_and_text_ok_are_empty(tmp_path):
    folder = make_clip(tmp_path)
    rows = [check_lines.checklist_row(line, "m.wav", "v.wav") for line in check_lines.read_lines(folder)]
    target = tmp_path / "out" / "checklist.tsv"

    check_lines.write_checklist(target, rows)

    with target.open(encoding="utf-8", newline="") as handle:
        read = list(csv.reader(handle, delimiter="\t", quoting=csv.QUOTE_NONE))
    assert read[0] == ["clip", "cue_id", "start", "end", "label", "text", "excerpt_mix", "excerpt_voice", "heard", "text_ok"]
    assert read[2] == ["fight", "2", "5.00", "6.00", "vocalization", "ああ", "m.wav", "v.wav", "", ""]
    assert len(read) == 4


def test_the_check_cuts_mix_excerpts_with_clamped_bounds_and_leaves_voice_empty_without_a_separation_env(tmp_path, monkeypatch):
    folder = make_clip(tmp_path / "clips")
    video = tmp_path / "clip.mkv"
    video.write_bytes(b"x")
    fake = FakeCuts(monkeypatch, duration=60.0)
    out = tmp_path / "out"

    rows = check_lines.check_clip(folder, video, out, "ffmpeg", None, [])

    assert [(low, high) for _, low, high, _ in fake.cuts] == [(0.0, 3.0), (4.0, 7.0), (57.5, 60.0)]
    assert {source for source, *_ in fake.cuts} == {video}
    assert [row["excerpt_mix"] for row in rows] == [f"excerpts/fight/0{n}.mix.wav" for n in (1, 2, 3)]
    assert [row["excerpt_voice"] for row in rows] == ["", "", ""]
    assert (out / rows[0]["excerpt_mix"]).is_file()


def test_the_voice_stem_is_cut_with_the_same_bounds_when_the_separation_env_exists(tmp_path, monkeypatch):
    folder = make_clip(tmp_path / "clips")
    video = tmp_path / "clip.mkv"
    video.write_bytes(b"x")
    fake = FakeCuts(monkeypatch)
    separated = []
    monkeypatch.setattr(check_lines, "separate_voice", lambda ffmpeg, vid, voice, extra: separated.append((vid, voice, extra)))
    out = tmp_path / "out"

    rows = check_lines.check_clip(folder, video, out, "ffmpeg", "cpu", [])

    assert separated == [(video, out / "stems" / "fight.voice.wav", "cpu")]  # once per clip, not per line
    voice_cuts = [(low, high) for source, low, high, _ in fake.cuts if source == out / "stems" / "fight.voice.wav"]
    mix_cuts = [(low, high) for source, low, high, _ in fake.cuts if source == video]
    assert voice_cuts == mix_cuts == [(0.0, 3.0), (4.0, 7.0), (57.5, 60.0)]
    assert rows[1]["excerpt_voice"] == "excerpts/fight/02.voice.wav"


def test_a_failed_separation_leaves_the_voice_column_empty_and_says_why(tmp_path, monkeypatch):
    folder = make_clip(tmp_path / "clips")
    video = tmp_path / "clip.mkv"
    video.write_bytes(b"x")
    FakeCuts(monkeypatch)

    def fail(*args):
        raise check_lines.separation.SeparationError("no model")

    monkeypatch.setattr(check_lines, "separate_voice", fail)
    notes: list[str] = []

    rows = check_lines.check_clip(folder, video, tmp_path / "out", "ffmpeg", "cpu", notes)

    assert [row["excerpt_voice"] for row in rows] == ["", "", ""]
    assert any("voice excerpts skipped" in note and "no model" in note for note in notes)


def test_run_without_separation_env_prints_one_note_with_the_install_command_and_writes_the_checklist(
    tmp_path, monkeypatch, capsys
):
    clips = tmp_path / "clips"
    make_clip(clips)
    media = tmp_path / "media"
    (media / "fight").mkdir(parents=True)
    (media / "fight" / "clip.mkv").write_bytes(b"x")
    FakeCuts(monkeypatch)
    monkeypatch.setattr(check_lines, "check_ffmpeg", lambda: "ffmpeg")
    monkeypatch.setattr(check_lines.separation, "has_separation_env", lambda: False)
    (clips / "fight" / "metadata.json").write_text("{}", encoding="utf-8")

    code = check_lines.run(clips, media, tmp_path / "out", extra="cpu")

    err = capsys.readouterr().err
    assert code == 0
    assert err.count("Voice stem excerpts skipped") == 1
    assert "uv sync --extra separation-cpu" in err
    header, *body = (tmp_path / "out" / "checklist.tsv").read_text(encoding="utf-8").splitlines()
    assert len(body) == 3 and header.split("\t")[7] == "excerpt_voice"
    assert all(row.split("\t")[7] == "" for row in body)


def local_clip(clips: Path, content: bytes, sha: str | None = None) -> Path:
    folder = make_clip(clips, name="local")
    digest = sha or hashlib.sha256(content).hexdigest()
    meta = {"local_only": True, "source": {"file": "Local.mp4", "sha256": digest}}
    (folder / "metadata.json").write_text(json.dumps(meta), encoding="utf-8")
    return folder


def test_a_missing_local_video_says_where_to_copy_it_and_the_other_clip_still_runs(tmp_path, monkeypatch, capsys):
    clips = tmp_path / "clips"
    local_clip(clips, b"video")
    make_clip(clips, name="public")
    (clips / "public" / "metadata.json").write_text("{}", encoding="utf-8")
    media = tmp_path / "media"
    (media / "public").mkdir(parents=True)
    (media / "public" / "clip.mkv").write_bytes(b"x")
    FakeCuts(monkeypatch)
    monkeypatch.setattr(check_lines, "check_ffmpeg", lambda: "ffmpeg")
    monkeypatch.setattr(check_lines.separation, "has_separation_env", lambda: False)

    code = check_lines.run(clips, media, tmp_path / "out")

    err = capsys.readouterr().err
    assert code == 0
    assert "Local.mp4" in err and "Copy it to" in err and "sha256sum" in err
    clip_names = {line.split("\t")[0] for line in (tmp_path / "out" / "checklist.tsv").read_text(encoding="utf-8").splitlines()[1:]}
    assert clip_names == {"public"}


def test_a_local_video_with_the_wrong_sha256_is_refused(tmp_path):
    folder = local_clip(tmp_path, b"video", sha="0" * 64)
    (folder / "Local.mp4").write_bytes(b"video")

    video, problem = check_lines.local_video(folder)

    assert video is None and "SHA-256" in problem


def test_a_local_video_with_the_right_sha256_is_used(tmp_path):
    folder = local_clip(tmp_path, b"video")
    (folder / "Local.mp4").write_bytes(b"video")

    assert check_lines.local_video(folder) == (folder / "Local.mp4", None)


def test_nothing_is_written_and_the_exit_code_is_1_when_no_clip_has_a_video(tmp_path, monkeypatch):
    clips = tmp_path / "clips"
    make_clip(clips)
    (clips / "fight" / "metadata.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(check_lines, "check_ffmpeg", lambda: "ffmpeg")
    monkeypatch.setattr(check_lines.separation, "has_separation_env", lambda: False)

    assert check_lines.run(clips, tmp_path / "media", tmp_path / "out") == 1
    assert not (tmp_path / "out" / "checklist.tsv").exists()
