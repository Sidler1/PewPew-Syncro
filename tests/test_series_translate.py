from pathlib import Path

import pytest

from pewpew_syncro import cli
from pewpew_syncro.config import Config
from pewpew_syncro.library import Library
from pewpew_syncro.steps import translate
from pewpew_syncro.steps.base import PipelineContext, Segment
from test_translate import FakeOllama, numbered_translation


@pytest.fixture
def library_path(tmp_path):
    path = tmp_path / "library.sqlite3"
    library = Library(path)
    series = library.create_series("Momo")
    library.add_glossary_entry(series, "鬼", "Dämon")
    library.add_register_entry(series, "桃太郎", "Momotaro", variants="Momotarou", notes="duzt alle")
    library.add_register_entry(series, "犬", "Hund")
    return path


def prompts(monkeypatch, texts, **config):
    fake = FakeOllama(monkeypatch, numbered_translation)
    config = Config(input_video=Path("a.mp4"), ollama_host="http://x:1", translation_model="translategemma:12b", **config)
    segments = [Segment(i, i + 1, text) for i, text in enumerate(texts)]
    translate.Translate().run(PipelineContext(config=config, segments=segments))
    return [payload["messages"][0]["content"] for url, payload in fake.calls if url.endswith("/api/chat")]


def test_series_glossary_and_register_notes_are_in_the_prompt(monkeypatch, library_path):
    (prompt,) = prompts(monkeypatch, ["桃太郎が鬼を見た"], series_id=1, library_path=library_path)
    assert "鬼 = Dämon" in prompt
    assert "桃太郎 = Momotaro (spelling: Momotarou; duzt alle)" in prompt
    assert "犬" not in prompt


def test_register_names_are_only_added_to_batches_that_contain_them(monkeypatch, library_path):
    first, second = prompts(
        monkeypatch, ["桃太郎"] + [f"t{i}" for i in range(1, 20)], series_id=1, library_path=library_path
    )
    assert "Momotaro" in first
    assert "Momotaro" not in second


def test_no_series_leaves_the_prompt_unchanged(monkeypatch, library_path):
    (prompt,) = prompts(monkeypatch, ["桃太郎が鬼を見た"], library_path=library_path)
    assert prompt == translate.build_prompt(["桃太郎が鬼を見た"], "translategemma:12b", "ja", "de")


def test_series_is_merged_with_the_file_glossary_and_wins(monkeypatch, tmp_path, library_path):
    file = tmp_path / "g.txt"
    file.write_text("鬼 = Oni\n見た = sah\n", encoding="utf-8")
    (prompt,) = prompts(monkeypatch, ["鬼を見た"], glossary_path=file, series_id=1, library_path=library_path)
    assert "鬼 = Dämon" in prompt and "見た = sah" in prompt
    assert "Oni" not in prompt


def test_file_glossary_still_works_without_a_series(monkeypatch, tmp_path):
    file = tmp_path / "g.txt"
    file.write_text("鬼 = Oni\n", encoding="utf-8")
    (prompt,) = prompts(monkeypatch, ["鬼"], glossary_path=file)
    assert "鬼 = Oni" in prompt


def test_unknown_series_fails_the_translation(monkeypatch, library_path):
    with pytest.raises(translate.TranslationError, match="Unknown series 9"):
        prompts(monkeypatch, ["鬼"], series_id=9, library_path=library_path)


def test_cli_resolves_the_series_name(library_path):
    args = cli.build_parser().parse_args(["a.mp4", "--series", "Momo", "--library", str(library_path)])
    config = cli.config_from_args(args)
    assert (config.series_id, config.library_path) == (1, library_path)
    args = cli.build_parser().parse_args(["a.mp4", "--series", "Nope", "--library", str(library_path)])
    with pytest.raises(ValueError, match="Unknown series 'Nope'"):
        cli.config_from_args(args)
