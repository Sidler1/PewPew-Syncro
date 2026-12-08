"""Dub timing: syllable estimate, ratio against the slot, summary statistics and edge cases. No model, no media."""

import json
from pathlib import Path

import pytest

from pewpew_syncro.benchmarks import dub_timing
from pewpew_syncro.benchmarks.dub_timing import (
    SYLLABLES_PER_SECOND_DE,
    analyse,
    clean_text,
    count_syllables,
    estimate,
    main,
    report,
    summarise,
)
from pewpew_syncro.steps.base import Segment


@pytest.mark.parametrize(
    ("text", "syllables"),
    [
        ("Hallo", 2),  # Hal-lo
        ("Vielen Dank.", 3),  # Vie-len Dank: ie is one
        ("Entschuldigen Sie bitte die Wartezeit,", 11),  # Ent-schul-di-gen Sie bit-te die War-te-zeit
        ("Überall ist es dasselbe.", 8),  # Ü-ber-all ist es da-sel-be
        ("Das Haus der Bäume", 5),  # äu is one: Bäu-me has two, Haus one, Das, der
        ("Ich bin neu hier", 4),  # eu is one
        ("Mein Auto", 3),  # ei is one, Au-to
        ("Quelle", 2),  # u after q is no vowel: Quel-le
        ("Er hat das Boot gesehen", 7),  # oo is one: Er hat das Boot ge-se-hen
        ("Poet", 2),  # other vowel pairs are two
        ("Wo?", 1),
        ("Hobby", 2),  # y is a vowel
    ],
)
def test_german_syllable_estimate(text, syllables):
    assert count_syllables(text) == syllables


def test_numbers_count_as_words_read_aloud():
    assert count_syllables("3") == 1
    assert count_syllables("23") == 4  # dreiundzwanzig has 4
    assert count_syllables("1936") == 8


def test_markup_punctuation_and_other_scripts_count_nothing():
    assert clean_text("<i>Hallo</i>\n{\\an8}Welt") == "Hallo Welt"
    assert count_syllables("♪ ... ♪") == 0
    assert count_syllables("こんにちは") == 0
    assert count_syllables("") == 0


def test_the_rate_is_the_named_constant_with_its_source():
    assert SYLLABLES_PER_SECOND_DE == 5.97
    source = Path(dub_timing.__file__).read_text(encoding="utf-8")
    assert "Pellegrino" in source


def test_ratio_is_speaking_time_over_the_slot():
    cue = estimate(1, Segment(10.0, 12.0, "Vielen Dank."))  # 3 syllables in 2 s
    assert cue.syllables == 3
    assert cue.slot == pytest.approx(2.0)
    assert cue.speaking_time == pytest.approx(3 / SYLLABLES_PER_SECOND_DE)
    assert cue.ratio == pytest.approx(3 / SYLLABLES_PER_SECOND_DE / 2.0)
    assert cue.chars == len("Vielen Dank.")


def test_a_rate_can_be_given():
    cue = estimate(1, Segment(0.0, 1.0, "Hallo Welt"), rate=2.0)  # Hal-lo Welt: 3 syllables
    assert cue.speaking_time == pytest.approx(1.5)
    assert cue.ratio == pytest.approx(1.5)


def test_zero_length_and_empty_cues_are_skipped_and_counted():
    cues = [
        Segment(0.0, 0.0, "Hallo"),  # zero length
        Segment(5.0, 4.0, "Hallo"),  # negative slot
        Segment(1.0, 2.0, ""),  # empty
        Segment(2.0, 3.0, "♪"),  # no syllable
        Segment(0.0, 0.0, ""),  # both: counted as zero length
        Segment(3.0, 4.0, "Hallo Welt"),
    ]
    result = analyse("x", cues)
    assert (result.skipped_zero_length, result.skipped_empty) == (3, 2)
    assert [cue.index for cue in result.cues] == [6]


def test_summary_statistics_on_known_ratios():
    # slots of 1 s at rate 5.97: n syllables give ratio n / 5.97; use a rate of 1 so that the ratio is the syllable count
    texts = ["a", "a a", "a a a", "a a a a"]  # 1, 2, 3, 4 syllables (single letters)
    cues = [Segment(float(i * 10), float(i * 10 + 1), text) for i, text in enumerate(texts)]
    items = analyse("x", cues, rate=2.0).cues  # ratios 0.5, 1.0, 1.5, 2.0
    summary = summarise(items, top=2)
    assert summary["cues"] == 4
    assert summary["median_ratio"] == pytest.approx(1.25)
    assert summary["shares"] == {"1.0": 0.5, "1.2": 0.5, "1.5": 0.25}  # strictly above 1.0: 1.5 and 2.0; above 1.5: only 2.0
    assert [cue["index"] for cue in summary["longest"]] == [4, 3]
    assert summary["longest"][0]["text"] == "a a a a"


def test_empty_summary_has_no_median_and_no_division():
    summary = summarise([])
    assert summary == {"cues": 0, "median_ratio": None, "shares": {"1.0": None, "1.2": None, "1.5": None}, "longest": []}


def test_total_pools_the_cues_of_all_files_and_names_the_file():
    one = analyse("one", [Segment(0.0, 1.0, "a a a a a a a a a a"), Segment(2.0, 2.0, "Hallo")])  # long, then zero length
    two = analyse("two", [Segment(0.0, 100.0, "Hallo"), Segment(1.0, 1.0, "")])  # short
    data = report([one, two])
    assert [entry["name"] for entry in data["files"]] == ["one", "two"]
    assert data["total"]["cues"] == 2
    assert data["total"]["skipped_zero_length"] == 2
    assert data["total"]["skipped_empty"] == 0
    assert data["total"]["longest"][0]["file"] == "one"
    assert data["total"]["shares"]["1.0"] == pytest.approx(0.5)


def test_an_empty_file_gives_zero_cues():
    data = report([analyse("empty", [])])
    assert data["files"][0]["cues"] == 0
    assert data["files"][0]["median_ratio"] is None
    assert "n/a" in dub_timing.render(data)


def test_the_japanese_pair_adds_text_and_slot_of_the_most_overlapping_cue():
    de = [Segment(0.0, 2.0, "Hallo Welt")]
    ja = [Segment(0.0, 0.5, "あ"), Segment(0.5, 3.0, "こんにちは")]
    cue = analyse("x", de, ja).cues[0]
    assert cue.ja_text == "こんにちは"
    assert cue.ja_slot == pytest.approx(2.5)
    lonely = analyse("x", de, [Segment(10.0, 11.0, "あ")]).cues[0]
    assert lonely.ja_text is None


SRT = "1\n00:00:00,000 --> 00:00:01,000\nVielen Dank.\n\n2\n00:00:02,000 --> 00:00:02,000\nNull\n\n3\n00:00:03,000 --> 00:00:04,000\n\n"


def test_command_line_reads_clip_folders_and_writes_markdown_and_json(tmp_path, monkeypatch, capsys):
    for name in ("alpha", "beta"):
        folder = tmp_path / "clips" / name
        folder.mkdir(parents=True)
        (folder / "de.srt").write_text(SRT, encoding="utf-8")
    (tmp_path / "clips" / "alpha" / "ja.srt").write_text("1\n00:00:00,000 --> 00:00:01,500\nありがとう\n", encoding="utf-8")
    (tmp_path / "clips" / "gamma").mkdir()  # no de.srt
    monkeypatch.setattr(dub_timing, "CLIPS_DIR", tmp_path / "clips")
    out, js = tmp_path / "out.md", tmp_path / "out.json"
    assert main(["--clips", "alpha", "beta", "--json", str(js), "--output", str(out)]) == 0
    text = capsys.readouterr().out
    assert text == out.read_text(encoding="utf-8")
    assert "| alpha | 1 | 1 | 1 |" in text  # one estimated cue; one zero-length and one empty cue skipped
    assert "ありがとう" in text
    data = json.loads(js.read_text(encoding="utf-8"))
    assert [entry["name"] for entry in data["files"]] == ["alpha", "beta"]
    assert data["total"]["cues"] == 2
    assert data["syllables_per_second_de"] == SYLLABLES_PER_SECOND_DE


def test_command_line_takes_any_de_srt_and_fails_without_input(tmp_path, monkeypatch, capsys):
    srt = tmp_path / "episode.de.srt"
    srt.write_text(SRT, encoding="utf-8")
    assert main([str(srt)]) == 0
    assert "| episode.de.srt | 1 |" in capsys.readouterr().out
    monkeypatch.setattr(dub_timing, "CLIPS_DIR", tmp_path / "nothing")
    assert main([]) == 2
    assert main([str(tmp_path / "missing.srt")]) == 2
