"""The CPU-only command that measures mix_speech_in_cues of the clips without a separation: ffmpeg and the VAD faked."""

import json

import numpy as np
import pytest
import soundfile
from test_bench import write_clip

from pewpew_syncro.benchmarks import mix_speech, separation_metrics
from pewpew_syncro.benchmarks.metrics import parse_srt
from pewpew_syncro.benchmarks.report_common import ClipInput

RATE = 1000
JA = "1\n00:00:05,000 --> 00:00:08,000\nあ\n\n2\n00:00:10,000 --> 00:00:12,000\nい\n"


def clip_of(ja):
    return ClipInput("clip", None, parse_srt(ja), [])


def test_the_row_uses_the_leakage_judge_on_the_mix(monkeypatch):
    mix = np.zeros((30 * RATE, 2), dtype=np.float32)
    monkeypatch.setattr(separation_metrics, "silero_speech_spans", lambda signal, rate: [(5.0, 7.5)])

    row = mix_speech.clip_mix_speech(clip_of(JA), mix, RATE)

    # 2.5 s of speech in 5 s of cues
    assert row == {"audio_seconds": 30.0, "cues": 2, "cue_seconds": 5.0, "mix_speech_in_cues": pytest.approx(0.5)}


def test_a_clip_without_cue_time_gives_none(monkeypatch):
    mix = np.zeros((10 * RATE, 1), dtype=np.float32)
    monkeypatch.setattr(separation_metrics, "silero_speech_spans", lambda signal, rate: [(1.0, 2.0)])

    row = mix_speech.clip_mix_speech(clip_of("1\n00:00:20,000 --> 00:00:22,000\nあ\n"), mix, RATE)  # after the 10 s clip

    assert row["cues"] == 0 and row["cue_seconds"] == 0.0 and row["mix_speech_in_cues"] is None
    assert "n/a" in mix_speech.render({"clip": row})


def test_the_table_and_the_json_line_name_the_clip_and_the_metric():
    rows = {"a": {"audio_seconds": 30.0, "cues": 2, "cue_seconds": 5.0, "mix_speech_in_cues": 0.5}}

    out = mix_speech.render(rows)

    header = out.splitlines()[0].split()
    assert header[:2] == ["clip", "audio"] and "mix_speech" in header
    assert next(line for line in out.splitlines() if line.startswith("a ")).split() == ["a", "30.0", "2", "5.0", "0.500"]
    assert json.loads(out.strip().splitlines()[-1]) == rows


def test_main_extracts_the_mix_of_each_fetched_clip_with_ffmpeg_on_the_cpu_and_prints_the_table(tmp_path, monkeypatch, capsys):
    clips, media = tmp_path / "clips", tmp_path / "media"
    write_clip(clips, media, "long", ja=JA, de=None)
    write_clip(clips, media, "not-fetched", ja=JA, de=None, fetched=False)
    extracted = []

    def extract(ffmpeg, source, wav, language, start=None, length=None):
        extracted.append((source.parent.name, language))
        soundfile.write(str(wav), np.zeros((30 * RATE, 2), dtype=np.float32), RATE, subtype="FLOAT")
        return 0.0

    monkeypatch.setattr(mix_speech, "CLIPS_DIR", clips)
    monkeypatch.setattr(mix_speech, "check_ffmpeg", lambda: "ffmpeg")
    monkeypatch.setattr(mix_speech, "extract_track", extract)
    monkeypatch.setattr(separation_metrics, "silero_speech_spans", lambda signal, rate: [(5.0, 7.5)])

    code = mix_speech.main(["--media", str(media)])

    captured = capsys.readouterr()
    assert code == 0 and extracted == [("long", "ja")]
    assert "long" in captured.out and "0.500" in captured.out
    assert "not-fetched" in captured.err
    assert json.loads(captured.out.strip().splitlines()[-1])["long"]["mix_speech_in_cues"] == pytest.approx(0.5)


def test_main_without_a_measurable_clip_exits_1(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(mix_speech, "CLIPS_DIR", tmp_path / "none")
    monkeypatch.setattr(mix_speech, "check_ffmpeg", lambda: "ffmpeg")

    assert mix_speech.main(["--media", str(tmp_path)]) == 1
    assert "No clip was measured" in capsys.readouterr().err
