"""The cue-events mode: lost cues, event labels on the mix and the stem, the table and summary, the extra and its weights.

FireRedVAD, Silero, ffmpeg and the network are faked; no audio model runs.
"""

import io
import sys
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlparse

import numpy as np
import pytest
import soundfile

from pewpew_syncro import fetch
from pewpew_syncro.benchmarks import cue_events
from pewpew_syncro.benchmarks.check_lines import Line
from pewpew_syncro.benchmarks.cue_events import ClipResult, CueEventsError, CueRow

SECOND = cue_events.SAMPLE_RATE


def line(cue_id, start, end, label="speech", text="こんにちは"):
    return Line("fight", cue_id, start, end, label, text)


class FakeVad:
    """Gives fixed windows and probabilities; remembers the audio it got."""

    def __init__(self, windows, probabilities):
        self.windows, self.probabilities, self.audio = windows, probabilities, []

    def analyze(self, audio):
        self.audio.append(audio)
        return self.windows, self.probabilities


class FakeEvents:
    """Answers by the first sample of the audio: `answers` maps it to the events of that audio (the mix or the stem)."""

    def __init__(self, answers):
        self.answers, self.calls = answers, []

    def label(self, samples):
        self.calls.append(samples)
        return self.answers[int(samples[0])]


MIX = np.full(10 * SECOND, 1, dtype=np.int16)
STEM = np.full(10 * SECOND, 2, dtype=np.int16)


def test_a_cue_is_lost_when_it_overlaps_no_window_and_touching_does_not_count():
    lines = [line(1, 0.0, 1.0), line(2, 2.0, 3.0), line(3, 4.0, 5.0), line(4, 6.0, 7.0), line(5, 8.0, 9.0)]
    windows = [(0.5, 1.5), (3.0, 4.0), (6.5, 6.7)]  # cue 1 partly in, 2 and 3 only touch a window, 4 holds one, 5 has none

    assert [found.cue_id for found in cue_events.lost_cues(lines, windows)] == [2, 3, 5]


def test_every_cue_is_lost_without_any_window():
    assert [found.cue_id for found in cue_events.lost_cues([line(1, 0.0, 1.0), line(2, 2.0, 3.0)], [])] == [1, 2]


def test_an_event_labels_a_cue_when_it_covers_at_least_half_of_it_in_the_fixed_order():
    events = {
        "music": [(0.0, 10.0)],
        "speech": [(2.0, 2.5), (3.0, 3.5)],  # 1.0 s of a 2 s cue: exactly half
        "singing": [(2.0, 2.9)],  # 0.9 of 2.0 s: below half
    }

    assert cue_events.event_labels(events, 2.0, 4.0) == ("speech", "music")
    assert cue_events.event_labels({}, 2.0, 4.0) == ()


def test_spans_that_only_partly_lie_in_the_cue_count_with_the_part_inside():
    assert cue_events.event_labels({"speech": [(0.0, 2.5)]}, 2.0, 3.0) == ("speech",)  # 0.5 of 1.0 s
    assert cue_events.event_labels({"speech": [(0.0, 2.4)]}, 2.0, 3.0) == ()


def test_the_silero_maximum_is_taken_over_the_chunks_that_overlap_the_cue():
    frame = cue_events.FRAME_S
    probabilities = [0.0, 0.2, 0.9, 0.1, 0.6, 0.0]

    assert cue_events.max_probability(probabilities, 2 * frame, 4 * frame) == 0.9  # chunks 2 and 3
    assert cue_events.max_probability(probabilities, 2.5 * frame, 4.5 * frame) == 0.9  # chunks 2, 3 and 4
    assert cue_events.max_probability(probabilities, 3.5 * frame, 4.5 * frame) == 0.6  # chunks 3 and 4
    assert cue_events.max_probability(probabilities, 4 * frame, 5 * frame) == 0.6  # touching the next chunk adds nothing
    assert cue_events.max_probability(probabilities, 10 * frame, 11 * frame) is None  # beyond the audio


def test_lost_cues_are_labelled_on_the_mix_and_on_the_stem_and_found_cues_are_left_out():
    lines = [line(1, 0.0, 1.0), line(2, 2.0, 3.0, "vocalization", "ああ"), line(3, 5.0, 6.0)]
    vad = FakeVad([(0.0, 1.0)], [0.9, 0.9, 0.3, 0.1])
    events = FakeEvents({
        1: {"music": [(2.0, 3.0)], "speech": [(5.0, 6.0)]},  # the mix
        2: {"speech": [(2.0, 2.8)]},  # the stem
    })

    result = cue_events.analyse_clip("fight", lines, MIX, vad, events, STEM)

    assert result.cues == 3 and result.has_stem
    assert [(row.cue_id, row.kind, row.mix, row.stem) for row in result.rows] == [
        (2, "vocalization", ("music",), ("speech",)),
        (3, "speech", ("speech",), ()),
    ]
    assert events.calls[0] is MIX and events.calls[1] is STEM  # each audio is labelled once, the mix first
    assert len(events.calls) == 2
    assert vad.audio[0].dtype == np.float32 and vad.audio[0][0] == pytest.approx(1 / 32768)  # Silero gets the same audio as float


def test_without_a_stem_the_stem_labels_are_none_and_the_stem_is_not_labelled():
    events = FakeEvents({1: {"speech": [(0.0, 1.0)]}})

    result = cue_events.analyse_clip("fight", [line(1, 0.0, 1.0)], MIX, FakeVad([], [0.4]), events)

    assert not result.has_stem
    assert [(row.mix, row.stem) for row in result.rows] == [(("speech",), None)]
    assert len(events.calls) == 1


def test_a_clip_without_lost_cues_does_not_run_the_event_model():
    events = FakeEvents({})

    result = cue_events.analyse_clip("fight", [line(1, 0.0, 1.0)], MIX, FakeVad([(0.0, 2.0)], []), events, STEM)

    assert result.rows == [] and events.calls == []


def test_the_row_carries_the_silero_maximum_inside_the_cue():
    frame = cue_events.FRAME_S
    probabilities = [0.0] * 10 + [0.8, 0.3] + [0.0] * 10

    result = cue_events.analyse_clip(
        "fight", [line(1, 10 * frame, 12 * frame)], MIX, FakeVad([], probabilities), FakeEvents({1: {}})
    )

    assert result.rows[0].silero_max == 0.8


def rows_of(*specs):
    return [CueRow(i, "x", kind, mix, stem, 0.5) for i, (kind, mix, stem) in enumerate(specs, 1)]


def test_the_summary_counts_lost_cues_per_kind_as_labelled_speech_or_not_on_mix_and_stem():
    one = ClipResult("a", 5, rows_of(
        ("speech", ("speech",), ("speech",)),
        ("speech", ("music",), ()),
        ("speech", (), None),
        ("vocalization", ("speech", "music"), ()),
        ("vocalization", ("singing",), ("speech",)),
    ), has_stem=True)
    two = ClipResult("b", 2, rows_of(("vocalization", (), None), ("speech", ("speech",), None)))

    summary = cue_events.summarize([one, two])

    assert summary == {
        "speech": {"lost": 4, "mix_speech": 2, "mix_other": 2, "stem_speech": 1, "stem_other": 1},
        "vocalization": {"lost": 3, "mix_speech": 1, "mix_other": 2, "stem_speech": 1, "stem_other": 1},
    }


def test_the_report_has_a_table_per_clip_with_the_documented_columns_and_the_summary():
    result = ClipResult("fight", 4, [
        CueRow(2, "あ | い", "vocalization", ("speech", "music"), (), 0.456),
        CueRow(7, "text", "speech", (), ("speech",), None),
    ], has_stem=True)
    clean = ClipResult("calm", 3)

    report = cue_events.render([result, clean], ["a note"])

    assert "## fight\n\n2 of 4 annotated cues are lost.\n" in report
    assert "| cue | text | kind | events (mix) | events (stem) | Silero max p |" in report
    assert "| 2 | あ \\| い | vocalization | speech+music | none | 0.46 |" in report
    assert "| 7 | text | speech | none | speech | n/a |" in report
    assert "## calm\n\n0 of 3 annotated cues are lost.\n" in report
    assert "| kind | lost | mix: speech | mix: other | stem: speech | stem: other |" in report
    assert "| speech | 1 | 0 | 1 | 1 | 0 |" in report
    assert "| vocalization | 1 | 1 | 0 | 0 | 1 |" in report
    assert report.endswith("Note: a note\n")


def test_a_clip_without_a_stem_shows_n_a_in_the_stem_column():
    report = cue_events.render([ClipResult("fight", 1, [CueRow(1, "x", "speech", ("speech",), None, 0.1)])])

    assert "| 1 | x | speech | speech | n/a | 0.10 |" in report


def test_without_the_extra_the_message_names_the_install_command(monkeypatch):
    monkeypatch.setitem(sys.modules, "fireredvad", None)  # an import of it raises ImportError

    with pytest.raises(CueEventsError) as error:
        cue_events.FireRedEvents(Path("weights"))

    message = str(error.value)
    assert "uv sync --extra cue-events" in message and "FireRedVAD is not installed" in message
    assert "--extra rocm --extra cue-events" in message  # an extra already in use must be named too


def test_the_mode_exits_with_2_and_prints_the_install_command_when_the_extra_is_missing(monkeypatch, capsys, tmp_path):
    monkeypatch.setitem(sys.modules, "fireredvad", None)
    monkeypatch.setattr(cue_events, "ensure_weights", lambda: tmp_path)
    monkeypatch.setattr(cue_events, "check_ffmpeg", lambda: "ffmpeg")

    assert cue_events.main([]) == 2

    assert "uv sync --extra cue-events" in capsys.readouterr().err


FILES = {"model.pth.tar": b"model bytes", "cmvn.ark": b"cmvn bytes"}


@pytest.fixture
def downloads(monkeypatch, tmp_path):
    """Serve fixed bytes for the weight URLs instead of Hugging Face."""
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.setattr(cue_events, "WEIGHTS_SHA256", {name: sha256(data).hexdigest() for name, data in FILES.items()})
    requested = []

    def urlopen(url, timeout):
        requested.append(url)
        return io.BytesIO(FILES[url.rsplit("/", 1)[1]])

    monkeypatch.setattr(cue_events.urllib.request, "urlopen", urlopen)
    return requested


def test_the_weights_are_fetched_once_into_the_cache_and_a_second_call_needs_no_download(downloads, tmp_path):
    folder = cue_events.ensure_weights()
    cue_events.ensure_weights()

    assert folder == tmp_path / "cache" / "pewpew-syncro" / "fireredvad-aed"
    assert {path.name: path.read_bytes() for path in folder.iterdir()} == FILES
    assert downloads == [f"{cue_events.WEIGHTS_URL}/{name}" for name in FILES]


def test_a_corrupt_cached_file_is_replaced(downloads, tmp_path):
    folder = tmp_path / "cache" / "pewpew-syncro" / "fireredvad-aed"
    folder.mkdir(parents=True)
    (folder / "cmvn.ark").write_bytes(b"damaged")

    cue_events.ensure_weights()

    assert (folder / "cmvn.ark").read_bytes() == FILES["cmvn.ark"]


def test_a_checksum_mismatch_keeps_no_file_and_names_the_file_and_both_checksums(downloads, monkeypatch, tmp_path):
    monkeypatch.setattr(cue_events, "WEIGHTS_SHA256", {**cue_events.WEIGHTS_SHA256, "model.pth.tar": sha256(b"other").hexdigest()})

    with pytest.raises(CueEventsError) as error:
        cue_events.ensure_weights()

    message = str(error.value)
    assert "model.pth.tar" in message and sha256(b"model bytes").hexdigest() in message
    assert sha256(b"other").hexdigest() in message and "not kept" in message
    assert not (tmp_path / "cache" / "pewpew-syncro" / "fireredvad-aed" / "model.pth.tar").exists()


def test_a_failed_download_names_the_hosts_to_reach(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))

    def unreachable(url, timeout):
        raise cue_events.urllib.error.URLError("no route")

    monkeypatch.setattr(cue_events.urllib.request, "urlopen", unreachable)

    with pytest.raises(CueEventsError, match="huggingface.co and us.aws.cdn.hf.co must be reachable"):
        cue_events.ensure_weights()


def test_the_pinned_weights_are_the_two_aed_files_of_the_fixed_commit_with_the_recorded_checksums():
    assert urlparse(cue_events.WEIGHTS_URL).hostname == "huggingface.co"
    assert cue_events.WEIGHTS_URL.endswith(
        "/FireRedTeam/FireRedVAD/resolve/7990aaccc6b7aec1e527743bd30201f2c4a03b8c/AED"
    )
    assert cue_events.WEIGHTS_SHA256 == {
        "model.pth.tar": "ad08a4e05b58ca328154e158d24cff57a2fe796ceabb63bb701544c3f7d4f7ad",
        "cmvn.ark": "c87f6f13edf0f0ec7535ddfc9cc3387d9268cb234b70182d566c5e2edf3ca473",
    }


def test_the_fetch_command_fetches_only_the_cue_events_weights_with_only_cue_events(monkeypatch, capsys):
    fetched = []
    monkeypatch.setattr(cue_events, "ensure_weights", lambda: fetched.append("weights"))
    monkeypatch.setattr(fetch, "_download", lambda *args: pytest.fail("a Whisper model was downloaded"))
    monkeypatch.setattr(fetch, "_pull", lambda model: pytest.fail("an Ollama model was pulled"))

    assert fetch.main(["--cue-events", "--only-cue-events"]) == 0

    assert fetched == ["weights"]
    assert "FireRedVAD audio-event weights" in capsys.readouterr().out


def test_only_cue_events_needs_cue_events(capsys):
    with pytest.raises(SystemExit):
        fetch.main(["--only-cue-events"])

    assert "--only-cue-events needs --cue-events" in capsys.readouterr().err


def write_wav(path: Path, samples) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    soundfile.write(str(path), samples, SECOND, subtype="PCM_16")


def make_clips(root: Path):
    """Two annotated clips; `fight` has its video fetched, `missing` has none."""
    clips, media = root / "clips", root / "media"
    for name in ("fight", "missing"):
        (clips / name).mkdir(parents=True)
        (clips / name / "metadata.json").write_text("{}", encoding="utf-8")
        (clips / name / "vocalizations.tsv").write_text(
            "cue\tstart_s\tend_s\tkind\ttext\n1\t0.0\t1.0\tspeech\tはい\n2\t3.0\t4.0\tvocalization\tああ\n",
            encoding="utf-8",
        )
    (media / "fight").mkdir(parents=True)
    (media / "fight" / "clip.mkv").write_bytes(b"video")
    return clips, media


def fake_extraction(monkeypatch):
    """ffmpeg is faked: a mix extraction writes ones, a stem extraction writes twos, as 16 kHz mono WAV."""
    monkeypatch.setattr(cue_events, "check_ffmpeg", lambda: "ffmpeg")

    def extract(ffmpeg, source, wav, language=None):
        write_wav(wav, np.full(5 * SECOND, 2 if source.name.endswith(cue_events.STEM_SUFFIX) else 1, dtype=np.int16))

    monkeypatch.setattr(cue_events, "extract_16k", extract)


def test_the_run_analyses_each_clip_with_a_video_and_reads_the_stem_from_the_stems_folder(tmp_path, monkeypatch):
    clips, media = make_clips(tmp_path)
    fake_extraction(monkeypatch)
    write_wav(tmp_path / "stems" / f"fight{cue_events.STEM_SUFFIX}", np.zeros(SECOND, dtype=np.int16))
    events = FakeEvents({1: {"singing": [(3.0, 4.0)]}, 2: {"speech": [(0.0, 1.0)]}})

    results, notes = cue_events.run(
        clips, media, tmp_path / "stems", None, FakeVad([], [0.2] * 200), lambda: events, tmp_path / "work"
    )

    assert [result.name for result in results] == ["fight"]
    assert [(row.cue_id, row.mix, row.stem) for row in results[0].rows] == [(1, (), ("speech",)), (2, ("singing",), ())]
    assert len(notes) == 1 and notes[0].startswith("missing: skipped, ") and "fetch-clips" in notes[0]
    assert str(tmp_path) not in notes[0]  # no local absolute path in a note


def test_a_clip_without_a_stem_file_gets_a_note_and_stays_n_a(tmp_path, monkeypatch):
    clips, media = make_clips(tmp_path)
    fake_extraction(monkeypatch)
    events = FakeEvents({1: {"speech": [(0.0, 1.0)]}})

    results, notes = cue_events.run(
        clips, media, tmp_path / "stems", ["fight"], FakeVad([], [0.2] * 200), lambda: events, tmp_path / "work"
    )

    assert [row.stem for row in results[0].rows] == [None, None]
    assert any("no voice stem" in note and "stem column stays n/a" in note for note in notes)


class KeyedVad:
    """Answers by the first sample of the audio (1 = the mix, 2 = the stem): `answers` maps it to (windows, probabilities)."""

    def __init__(self, answers):
        self.answers, self.calls = answers, []

    def analyze(self, audio):
        key = round(float(audio[0]) * 32768)
        self.calls.append(key)
        return self.answers[key]


def recovery_clip():
    """Six cues: 1 found on the mix; 2 and 4 and 6 lost and recovered on the stem; 3 and 5 lost and not recovered."""
    lines = [
        line(1, 0.0, 1.0), line(2, 2.0, 3.0), line(3, 4.0, 5.0),
        line(4, 6.0, 6.5, "vocalization", "ああ"), line(5, 7.0, 8.0, "vocalization", "ああ"),
        line(6, 9.0, 9.5, "vocalization", "ああ"),
    ]
    mix_probabilities = [0.1] * 300
    stem_probabilities = [0.0] * 300
    stem_probabilities[70] = 0.8  # cue 2 spans chunks 62 to 93
    stem_probabilities[130] = 0.3  # cue 3: chunks 125 to 156
    stem_probabilities[190] = 0.6  # cue 4: chunks 187 to 202
    stem_probabilities[225] = 0.1  # cue 5: chunks 218 to 249
    stem_probabilities[290] = 0.9  # cue 6: chunks 281 to 296
    vad = KeyedVad({
        1: ([(0.0, 1.0)], mix_probabilities),
        2: ([(2.5, 3.5), (6.0, 6.5), (9.0, 9.5)], stem_probabilities),
    })
    return lines, vad, FakeEvents({1: {}, 2: {}})


def test_a_lost_cue_gets_the_vad_probability_and_window_result_on_the_stem_with_the_rule_of_the_mix():
    lines, vad, events = recovery_clip()

    result = cue_events.analyse_clip("fight", lines, MIX, vad, events, STEM)

    assert vad.calls == [1, 2]  # the stem goes through the same VAD as the mix
    assert [(row.cue_id, row.stem_silero_max, row.stem_found) for row in result.rows] == [
        (2, 0.8, True), (3, 0.3, False), (4, 0.6, True), (5, 0.1, False), (6, 0.9, True),
    ]  # cue 1 is found on the mix and is not a row


def test_without_a_stem_the_vad_runs_once_and_the_stem_values_are_none():
    lines, vad, events = recovery_clip()

    result = cue_events.analyse_clip("fight", lines, MIX, vad, events)

    assert vad.calls == [1]
    assert {(row.stem_silero_max, row.stem_found) for row in result.rows} == {(None, None)}


def test_the_recovery_counts_the_cues_lost_on_the_mix_and_found_on_the_stem_per_kind():
    lines, vad, events = recovery_clip()
    result = cue_events.analyse_clip("fight", lines, MIX, vad, events, STEM)

    assert cue_events.recovery([result]) == {"speech": (2, 1), "vocalization": (3, 2)}


def test_the_report_with_a_stem_adds_the_stem_columns_and_one_recovery_line_per_kind():
    lines, vad, events = recovery_clip()
    result = cue_events.analyse_clip("fight", lines, MIX, vad, events, STEM)

    report = cue_events.render([result], stems=True)

    assert "| cue | text | kind | events (mix) | events (stem) | Silero max p | Silero max p (stem) | window found (stem) |" in report
    assert "| 2 | こんにちは | speech | none | none | 0.10 | 0.80 | yes |" in report
    assert "| 3 | こんにちは | speech | none | none | 0.10 | 0.30 | no |" in report
    assert "| 5 | ああ | vocalization | none | none | 0.10 | 0.10 | no |" in report
    assert "\nlost on the mix / recovered on the stem (speech): 2 / 1\n" in report
    assert "\nlost on the mix / recovered on the stem (vocalization): 3 / 2\n" in report
    assert "\n| 1 | " not in report  # the found cue is not listed


def test_a_kind_without_lost_cues_shows_zero_of_zero():
    result = cue_events.analyse_clip(
        "fight", [line(1, 2.0, 3.0), line(2, 5.0, 6.0)], MIX,
        KeyedVad({1: ([], [0.1] * 300), 2: ([(2.0, 3.0)], [0.9] * 300)}), FakeEvents({1: {}, 2: {}}), STEM,
    )

    report = cue_events.render([result], stems=True)

    assert "\nlost on the mix / recovered on the stem (speech): 2 / 1\n" in report
    assert "\nlost on the mix / recovered on the stem (vocalization): 0 / 0\n" in report


NO_STEM_REPORT = """# Cue events

Lost cue: an annotated cue that overlaps none of the windows Silero's default settings give the ASR. Events are \
FireRedVAD's labels (speech, singing, music; `none` = none covers at least 50% of the cue); `n/a` = no stem. \
Silero max p: the largest speech probability of any 32 ms chunk in the cue on the mix.

## fight

2 of 3 annotated cues are lost.

| cue | text | kind | events (mix) | events (stem) | Silero max p |
| --- | --- | --- | --- | --- | --- |
| 1 | x | speech | speech | n/a | 0.10 |
| 2 | y | vocalization | none | n/a | n/a |

## Summary

| kind | lost | mix: speech | mix: other | stem: speech | stem: other |
| --- | --- | --- | --- | --- | --- |
| speech | 1 | 1 | 0 | 0 | 0 |
| vocalization | 1 | 0 | 1 | 0 | 0 |

`speech` = FireRedVAD's speech label covers the cue (among others); `other` = it does not. Stem counts cover only the \
clips that have a stem.

Note: a note
"""


def test_without_stems_the_report_is_exactly_the_one_without_the_stem_additions():
    result = ClipResult("fight", 3, [
        CueRow(1, "x", "speech", ("speech",), None, 0.1),
        CueRow(2, "y", "vocalization", (), None, None),
    ])

    assert cue_events.render([result], ["a note"]) == NO_STEM_REPORT


def test_with_stems_requested_a_clip_without_a_stem_shows_n_a_and_an_unmeasured_recovery():
    result = ClipResult("fight", 3, [CueRow(1, "x", "speech", ("speech",), None, 0.1)])

    report = cue_events.render([result], ["fight: no voice stem"], stems=True)

    assert "| 1 | x | speech | speech | n/a | 0.10 | n/a | n/a |" in report
    assert "\nlost on the mix / recovered on the stem (speech): 1 / n/a\n" in report
    assert "\nlost on the mix / recovered on the stem (vocalization): 0 / 0\n" in report
    assert "Note: fight: no voice stem" in report


def test_with_two_clips_only_the_clip_with_a_stem_counts_and_a_kind_without_any_stem_result_is_n_a():
    with_stem = ClipResult("a", 4, [
        CueRow(1, "x", "speech", (), (), 0.1, 0.9, True),
        CueRow(2, "x", "speech", (), (), 0.1, 0.2, False),
    ], has_stem=True)
    without_stem = ClipResult("b", 2, [
        CueRow(1, "x", "speech", (), None, 0.1),
        CueRow(2, "x", "vocalization", (), None, 0.1),
    ])

    assert cue_events.recovery([with_stem, without_stem]) == {"speech": (2, 1), "vocalization": (1, None)}

    report = cue_events.render([with_stem, without_stem], stems=True)

    assert "\nlost on the mix / recovered on the stem (speech): 2 / 1\n" in report
    assert "\nlost on the mix / recovered on the stem (vocalization): 1 / n/a\n" in report


def test_the_run_gives_na_and_a_visible_reason_for_a_clip_whose_stem_is_missing(tmp_path, monkeypatch):
    clips, media = make_clips(tmp_path)
    fake_extraction(monkeypatch)
    vad = KeyedVad({1: ([], [0.2] * 200)})

    results, notes = cue_events.run(
        clips, media, tmp_path / "stems", ["fight"], vad, lambda: FakeEvents({1: {}}), tmp_path / "work"
    )
    report = cue_events.render(results, notes, stems=True)

    assert [(row.stem_silero_max, row.stem_found) for row in results[0].rows] == [(None, None), (None, None)]
    assert vad.calls == [1]
    assert "| 1 | はい | speech | none | n/a | 0.20 | n/a | n/a |" in report
    assert "\nlost on the mix / recovered on the stem (speech): 1 / n/a\n" in report
    assert "\nlost on the mix / recovered on the stem (vocalization): 1 / n/a\n" in report
    assert "Note: fight: no voice stem <stems>/fight.voice.wav; the stem column stays n/a, as do" in report


def test_the_run_puts_the_voice_stem_through_the_vad(tmp_path, monkeypatch):
    clips, media = make_clips(tmp_path)
    fake_extraction(monkeypatch)
    write_wav(tmp_path / "stems" / f"fight{cue_events.STEM_SUFFIX}", np.zeros(SECOND, dtype=np.int16))
    vad = KeyedVad({1: ([], [0.2] * 200), 2: ([(0.0, 1.0)], [0.7] * 200)})

    results, _ = cue_events.run(
        clips, media, tmp_path / "stems", ["fight"], vad, lambda: FakeEvents({1: {}, 2: {}}), tmp_path / "work"
    )

    assert vad.calls == [1, 2]
    assert [(row.cue_id, row.stem_silero_max, row.stem_found) for row in results[0].rows] == [
        (1, 0.7, True), (2, 0.7, False),
    ]


def test_the_run_stops_before_any_work_when_the_event_model_cannot_be_made(tmp_path, monkeypatch):
    clips, media = make_clips(tmp_path)
    fake_extraction(monkeypatch)

    def missing():
        raise CueEventsError("FireRedVAD is not installed")

    with pytest.raises(CueEventsError, match="not installed"):
        cue_events.run(clips, media, None, None, FakeVad([], []), missing, tmp_path / "work")

    assert not (tmp_path / "work").exists()
