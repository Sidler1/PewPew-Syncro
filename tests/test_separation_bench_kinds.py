"""The separation bench scores the cues of a clip with a vocalizations.tsv per kind. Synthetic stems and fakes only."""

import math
from dataclasses import replace

import numpy as np
import pytest
import soundfile
from test_separation_bench import (  # noqa: F401
    RATE,
    STATS,
    clip_name,
    mix_of,
    report_of,
    run,
    separation,
)

from pewpew_syncro.benchmarks import bench, separation_bench, separation_metrics

HEADER = "start_s\tend_s\tkind\ttext\n"
# long clip, 30 s: cue 1 at 5-8 s (3 s), cue 2 at 10-12 s (2 s); see test_separation_bench.LONG_JA
BOTH = HEADER + "5.0\t8.0\tspeech\tあ\n10.0\t12.0\tvocalization\tあー\n"
ONLY_SPEECH = HEADER + "5.0\t8.0\tspeech\tあ\n10.0\t12.0\tspeech\tい\n"
# Per cue: the background keeps this share of the mix amplitude, the voice stem that share; outside the cues
# the background is the mix. 0.1 is -20 dB, 0.5 is -6.0206 dB.
BACKGROUND_SCALE = (0.1, 0.5)
VOICE_SCALE = (0.5, 0.1)
SPEECH_DB, QUARTER_DB = -20.0, 20 * math.log10(0.5)
VAD_SPANS = [(5.0, 6.5), (10.0, 10.5)]  # 1.5 s of the 3 s speech cue and 0.5 s of the 2 s vocalization cue


@pytest.fixture
def kinds(separation, monkeypatch, tmp_path):  # noqa: F811, the imported fixture
    """The separation fixture with stems that differ per cue and a VAD that finds speech in both cues."""
    cues = [(5, 8), (10, 12)]

    class StemsPerCue:
        def __init__(self, worker_args=()):
            self.worker_args = list(worker_args)

        def run(self, context):
            config = context.config
            config.output_dir.mkdir(parents=True, exist_ok=True)
            mix = mix_of(clip_name(config.input_video))
            background, voice = mix.copy(), mix.copy()
            for (start, end), keep_background, keep_voice in zip(cues, BACKGROUND_SCALE, VOICE_SCALE, strict=True):
                background[start * RATE:end * RATE] *= keep_background
                voice[start * RATE:end * RATE] *= keep_voice
            soundfile.write(str(config.voice_path), voice, RATE, subtype="FLOAT")
            soundfile.write(str(config.background_path), background, RATE, subtype="FLOAT")
            return replace(
                context, artifacts={"voice": config.voice_path, "background": config.background_path},
                separation_stats=STATS["long"],
            )

    monkeypatch.setattr(separation_bench, "SeparateVoice", StemsPerCue)
    monkeypatch.setattr(separation_metrics, "silero_speech_spans", lambda signal, rate: list(VAD_SPANS))
    return separation


def annotate(tsv):
    (bench.CLIPS_DIR / "long" / "vocalizations.tsv").write_text(tsv, encoding="utf-8")


def long_row(tmp_path):
    return report_of(tmp_path)["clips"]["long"]


def test_a_clip_with_both_kinds_gets_one_row_per_kind_with_hand_computed_values(kinds, capsys, tmp_path):
    annotate(BOTH)
    code, out = run(kinds, capsys, "--clips", "long")

    by_kind = long_row(tmp_path)["by_cue_kind"]
    assert code == 0 and list(by_kind) == ["speech", "vocalization"]
    speech, vocalization = by_kind["speech"], by_kind["vocalization"]
    assert (speech["cues"], speech["cue_seconds"]) == (1, 3.0)
    assert (vocalization["cues"], vocalization["cue_seconds"]) == (1, 2.0)
    # background: 0.1 of the mix in the speech cue, 0.5 in the vocalization cue
    assert speech["rms_ratio_db"] == pytest.approx(SPEECH_DB, abs=0.01)
    assert vocalization["rms_ratio_db"] == pytest.approx(QUARTER_DB, abs=0.01)
    # voice stem: the other way round
    assert speech["voice_rms_in_cues_db"] == pytest.approx(QUARTER_DB, abs=0.01)
    assert vocalization["voice_rms_in_cues_db"] == pytest.approx(SPEECH_DB, abs=0.01)
    # VAD speech: 1.5 of 3 s and 0.5 of 2 s
    assert speech["voice_leakage"] == pytest.approx(0.5)
    assert vocalization["voice_leakage"] == pytest.approx(0.25)
    # the overall values stay the whole-clip ones: 2 of 5 s with speech, and the voice stem over both cues
    assert long_row(tmp_path)["voice_leakage"] == pytest.approx(0.4)
    assert "per cue kind" in out
    kind_rows = [line.split() for line in out.splitlines() if line.startswith("long ") and line.split()[1] in by_kind]
    assert kind_rows == [
        ["long", "speech", "1", "-20.0", "-6.0", "0.500"],
        ["long", "vocalization", "1", "-6.0", "-20.0", "0.250"],
    ]


def test_a_clip_with_one_kind_only_has_an_empty_row_of_n_a_for_the_other(kinds, capsys, tmp_path):
    annotate(ONLY_SPEECH)
    code, out = run(kinds, capsys, "--clips", "long")

    by_kind = long_row(tmp_path)["by_cue_kind"]
    assert code == 0
    assert by_kind["speech"]["cues"] == 2 and by_kind["speech"]["cue_seconds"] == 5.0
    assert by_kind["speech"]["voice_leakage"] == pytest.approx(0.4)  # the same two cues as the whole clip
    assert by_kind["vocalization"] == {
        "cues": 0, "cue_seconds": 0.0, "rms_ratio_db": None, "voice_rms_in_cues_db": None, "voice_leakage": None,
    }
    assert ["long", "vocalization", "0", "n/a", "n/a", "n/a"] in [line.split() for line in out.splitlines()]


def test_a_clip_without_the_file_has_no_key_and_no_rows(kinds, capsys, tmp_path):
    code, out = run(kinds, capsys, "--clips", "long")

    assert code == 0
    assert "by_cue_kind" not in long_row(tmp_path)
    assert "per cue kind" not in out and "cue kind" not in out


@pytest.mark.parametrize(
    ("tsv", "problem"),
    [
        (HEADER + "5.0\t8.0\tshout\tあ\n10.0\t12.0\tspeech\tい\n", "kind must be one of"),
        ("start_s\tend_s\ttext\n5.0\t8.0\tあ\n10.0\t12.0\tい\n", "lacks the column"),
        (HEADER + "5.0\t8.0\tspeech\tあ\n", "1 rows but ja.srt has 2 cues"),
        (HEADER + "5.0\t8.0\tspeech\tあ\n10.0\t13.0\tvocalization\tあー\n", "row 2 has other times than cue 2"),
        (HEADER + "5.0\t8.0\tspeech\tあ\n10.0\n", "kind must be one of"),
    ],
    ids=["unknown label", "missing column", "fewer rows than cues", "other times", "short row"],
)
def test_a_malformed_file_gives_one_log_line_no_rows_and_the_run_completes(kinds, capsys, tmp_path, tsv, problem):
    annotate(tsv)
    code = bench.main(
        ["--separation", "--media", str(kinds["media"]), "--output", "res/sep.json", "--clips", "long"]
    )
    out, err = capsys.readouterr()
    row = long_row(tmp_path)
    assert code == 0 and "long" not in str(report_of(tmp_path)["failed"])
    assert "by_cue_kind" not in row and "per cue kind" not in out
    assert row["voice_leakage"] == pytest.approx(0.4) and row["voice_rms_in_cues_db"] is not None  # overall values stay
    lines = [line for line in err.splitlines() if "vocalizations.tsv" in line]
    assert len(lines) == 1 and "long" in lines[0] and problem in lines[0]


def test_the_overall_values_are_the_same_with_and_without_the_file(kinds, capsys, tmp_path):
    code, _ = run(kinds, capsys, "--clips", "long")
    without = long_row(tmp_path)
    annotate(BOTH)
    code_with, _ = run(kinds, capsys, "--clips", "long")
    with_file = long_row(tmp_path)

    assert code == 0 and code_with == 0
    assert "by_cue_kind" in with_file
    assert {key: value for key, value in with_file.items() if key != "by_cue_kind"} == without
    assert list(without) == [key for key in with_file if key != "by_cue_kind"]  # also the order of the keys


def test_the_vad_still_runs_once_on_the_background_of_a_clip_with_the_file(kinds, capsys, monkeypatch):
    seen = []

    def vad(signal, rate):
        seen.append(len(signal))
        return list(VAD_SPANS)

    monkeypatch.setattr(separation_metrics, "silero_speech_spans", vad)
    annotate(BOTH)
    run(kinds, capsys, "--clips", "long")
    seen_with_file = len(seen)
    seen.clear()
    (bench.CLIPS_DIR / "long" / "vocalizations.tsv").unlink()
    run(kinds, capsys, "--clips", "long")

    assert seen_with_file == len(seen) == 2  # the background and the mix; the per-kind values reuse the spans


def test_a_kind_with_cues_outside_the_audio_has_none_values():
    cues = {"speech": [(40.0, 45.0)], "vocalization": []}
    signal = np.ones((10 * RATE, 1), dtype=np.float32)
    result = separation_bench.metrics_by_cue_kind(cues, signal, signal, signal, RATE, 10.0, [])
    assert result["speech"]["cues"] == 0 and result["speech"]["rms_ratio_db"] is None
    assert result["vocalization"]["voice_leakage"] is None


def test_the_cue_kind_rows_of_a_clip_without_the_key_are_empty():
    assert separation_bench.cue_kind_rows("a", None) == []
