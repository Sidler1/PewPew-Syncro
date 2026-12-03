from pathlib import Path

import pytest

from pewpew_syncro import glossary


def test_parse_skips_comments_and_blank_lines_and_splits_on_first_equals():
    text = "# names\n\n 鬼 = Oni \n式=a = b\n  # indented comment\n"
    assert glossary.parse(text) == {"鬼": "Oni", "式": "a = b"}


def test_parse_last_duplicate_wins():
    assert glossary.parse("猫 = Katze\n猫 = Kater\n") == {"猫": "Kater"}


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("a = b\nno separator\n", "g.txt:2: expected"),
        ("\n = Oni\n", "g.txt:2: empty"),
        ("鬼 =  \n", "g.txt:1: empty"),
    ],
)
def test_parse_reports_line_number_of_malformed_lines(text, message):
    with pytest.raises(ValueError, match=message):
        glossary.parse(text, "g.txt")


def test_load_reads_utf8_with_bom(tmp_path):
    path = tmp_path / "g.txt"
    path.write_bytes("﻿鬼 = Oni\n".encode("utf-8"))
    assert glossary.load(path) == {"鬼": "Oni"}


def test_load_missing_file_names_the_path(tmp_path):
    with pytest.raises(FileNotFoundError, match="Glossary not found"):
        glossary.load(tmp_path / "none.txt")


def test_load_rejects_non_utf8(tmp_path):
    path = tmp_path / "g.txt"
    path.write_bytes("鬼 = Oni".encode("shift_jis"))
    with pytest.raises(ValueError, match="not valid UTF-8"):
        glossary.load(path)


def test_select_returns_matching_entries_longer_terms_first():
    entries = {"鬼": "Oni", "桃太郎": "Momotaro", "犬": "Hund", "鬼ヶ島城": "Onigashima"}
    assert glossary.select(entries, ["桃太郎は鬼ヶ島城へ", "こんにちは"]) == [
        ("鬼ヶ島城", "Onigashima"),
        ("桃太郎", "Momotaro"),
        ("鬼", "Oni"),
    ]


def test_select_without_match_is_empty():
    assert glossary.select({"鬼": "Oni"}, ["こんにちは"]) == []


@pytest.mark.parametrize("variants", ["悟空", "ゴクウ| 悟空 |", "ゴクウ, 悟空"])  # the last: an imported list
def test_select_register_matches_a_spelling_variant(variants):
    entry = {"name_ja": "孫悟空", "name_de": "Son Goku", "variants": variants, "notes": ""}
    assert glossary.select_register([entry], ["悟空、行くぞ"]) == [entry]
    assert glossary.select_register([entry], ["行くぞ"]) == []


def test_cli_reports_missing_glossary_cleanly(tmp_path, capsys):
    from pewpew_syncro import cli

    video = tmp_path / "v.mkv"
    video.write_bytes(b"")
    assert cli.main([str(video), "--glossary", str(tmp_path / "none.txt")]) == 1
    assert "Glossary not found" in capsys.readouterr().err
