"""Cleaning of hearing-impaired markup from reference cues; all lines are synthetic."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pewpew_syncro.benchmarks import bench
from pewpew_syncro.benchmarks.metrics import cer, chrf, parse_srt
from pewpew_syncro.benchmarks.reference_clean import clean_cues, clean_text
from pewpew_syncro.steps.base import Segment

CLIPS = Path(__file__).parent.parent / "benchmarks" / "clips"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("（アインズ）ここにいたのか", "ここにいたのか"),  # full-width round brackets, speaker name
        ("(アインズ)ここにいたのか", "ここにいたのか"),  # half-width
        ("（物音）", ""),  # whole line, a sound
        ("［笑い声］", ""),
        ("[音楽]", ""),
        ("【ナレーション】そして朝が来た", "そして朝が来た"),
        ("〔拍手〕", ""),
        ("♪～", ""),
        ("♪ 星よ 輝け ♪", ""),
        ("♪～ 星よ", ""),
        ("アインズ：ここにいたのか", "ここにいたのか"),
        ("アインズ:ここにいたのか", "ここにいたのか"),
        ("（アインズ）（笑い声）ここにいたのか", "ここにいたのか"),  # several groups
        ("[Musik]", ""),
        ("(lacht)", ""),
        ("(Tür knallt)", ""),
        ("[Musik] Guten Abend", "Guten Abend"),
        ("(lacht) Das stimmt nicht", "Das stimmt nicht"),
        ("AINZ: Wo warst du?", "Wo warst du?"),
        ("Ainz: Wo warst du?", "Wo warst du?"),
        ("Herr Müller: Wo warst du?", "Wo warst du?"),
        ("- Wo warst du?", "Wo warst du?"),
        ("– Wo warst du?", "Wo warst du?"),
        ("－ここにいたのか", "ここにいたのか"),
        ("- AINZ: (flüstert) Wo warst du?", "Wo warst du?"),  # dash, label and group together
        ("- Wo warst du?\n- Hier.", "Wo warst du?\nHier."),  # two speakers
        ("(lacht)\nDas stimmt nicht", "Das stimmt nicht"),  # a hint line beside a spoken line
        ("♪ Lalala ♪\nGuten Abend", "Guten Abend"),
    ],
)
def test_the_markup_is_removed(text, expected):
    assert clean_text(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "彼は（たぶん）来る",  # a group inside the sentence
        "Er sagte (leise), dass er geht",
        "Das ist [sic] falsch",
        "「ここにいたのか」",  # corner brackets are dialogue
        "《ナレーション》と書いてある",  # double angle brackets are not hints
        "Er sagte: Komm her",  # a colon inside a sentence
        "Um 12:30 geht es los",
        "Treffen um 12:30 Uhr",
        "午後3：30に会おう",
        "彼は言った：行こう",
        "(1) Die erste Regel",  # a group without a letter
        "(...) Und dann?",
        "(Das ist ein langer Satz in Klammern, der wirklich gesprochen wird.) Ja",
        "Wo warst du? - Hier.",
        "-5 Grad",
        "ちょっと♪待って",  # a note inside a line
        "Guten Abend",
        "ここにいたのか",
        "A  B\n  C ",  # spacing of an ordinary line is kept
    ],
)
def test_normal_dialogue_is_not_changed(text):
    assert clean_text(text) == text


def test_a_cue_that_is_empty_after_cleaning_is_dropped_and_the_others_keep_their_times():
    cues = [
        Segment(0.0, 1.0, "（物音）"),
        Segment(1.0, 2.0, "(lacht)\n[Musik]"),
        Segment(2.0, 4.0, "（アインズ）おい"),
        Segment(4.0, 5.0, "Er sagte: Komm"),
    ]

    assert clean_cues(cues) == [Segment(2.0, 4.0, "おい"), Segment(4.0, 5.0, "Er sagte: Komm")]


def test_cleaning_moves_the_scores_of_a_reference_with_markup_to_the_spoken_text():
    cues = [Segment(0.0, 1.0, "（アインズ）おい"), Segment(1.0, 2.0, "(Tür knallt)\nGuten Abend")]
    ref, cleaned = "\n".join(c.text for c in cues), "\n".join(c.text for c in clean_cues(cues))

    assert cer(cleaned, "おい\nGuten Abend") == 0.0
    assert cer(ref, "おい\nGuten Abend") > 0.0
    assert chrf(cleaned, "おい\nGuten Abend") == 100.0
    assert chrf(ref, "おい\nGuten Abend") < 100.0


def test_every_committed_reference_of_an_unflagged_clip_is_scored_unchanged():
    checked = []
    for folder in sorted(path for path in CLIPS.iterdir() if path.is_dir()):  # overlord-ranges.json is a file
        meta = json.loads((folder / "metadata.json").read_text(encoding="utf-8"))
        if meta.get("hearing_impaired_reference"):
            continue  # a flagged clip is cleaned on purpose
        for name in ("ja.srt", "de.srt"):
            if (folder / name).is_file():
                cues = parse_srt((folder / name).read_text(encoding="utf-8"))
                assert [c.text for c in clean_cues(cues)] == [c.text for c in cues], f"{folder.name}/{name}"
                assert clean_cues(cues) == cues
                checked.append(f"{folder.name}/{name}")
    assert "sisters-gion-1936/ja.srt" in checked and "sisters-gion-1936/de.srt" in checked and len(checked) >= 11


def write_clip(clips, name, flagged):
    folder = clips / name
    folder.mkdir(parents=True)
    (folder / "metadata.json").write_text(json.dumps({"hearing_impaired_reference": True} if flagged else {}))
    (folder / "ja.srt").write_text("1\n00:00:00,000 --> 00:00:01,000\n（アインズ）おい\n\n2\n00:00:01,000 --> 00:00:02,000\n（物音）\n", encoding="utf-8")
    (folder / "de.srt").write_text("1\n00:00:00,000 --> 00:00:01,000\nAINZ: Hallo\n", encoding="utf-8")


def test_only_a_flagged_clip_has_its_references_cleaned_by_find_clips(tmp_path):
    clips, media = tmp_path / "clips", tmp_path / "media"
    for name, flagged in (("flagged", True), ("plain", False)):
        write_clip(clips, name, flagged)
        (media / name).mkdir(parents=True)
        (media / name / "clip.mkv").write_bytes(b"")

    found, skipped = bench.find_clips(clips, media)

    by_name = {clip.name: clip for clip in found}
    assert skipped == {}
    assert by_name["flagged"].ja == [Segment(0.0, 1.0, "おい")]
    assert by_name["flagged"].de == [Segment(0.0, 1.0, "Hallo")]
    assert [c.text for c in by_name["plain"].ja] == ["（アインズ）おい", "（物音）"]
    assert [c.text for c in by_name["plain"].de] == ["AINZ: Hallo"]
