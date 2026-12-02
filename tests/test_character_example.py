from pathlib import Path

from pewpew_syncro.benchmarks.metrics import parse_srt
from pewpew_syncro.config import Config
from pewpew_syncro.library import Library
from pewpew_syncro.steps import translate
from pewpew_syncro.steps.base import PipelineContext
from test_translate import FakeOllama, numbered_translation

ROOT = Path(__file__).parent.parent
EXAMPLE = ROOT / "docs" / "features" / "characters.example.tsv"
CLIP_JA = ROOT / "benchmarks" / "clips" / "humanity-balloons-1937" / "ja.srt"


def test_confirmed_example_characters_reach_the_prompt_of_their_batch(monkeypatch, tmp_path):
    library = Library(tmp_path / "library.sqlite3")
    series = library.create_series("Humanity")
    assert library.import_characters(series, EXAMPLE) == 2
    for suggestion in library.get_series(series)["suggestions"]:
        library.confirm_suggestion(suggestion["id"])

    fake = FakeOllama(monkeypatch, numbered_translation)
    config = Config(
        input_video=Path("a.mp4"), ollama_host="http://x:1", translation_model="translategemma:4b",
        series_id=series, library_path=library.path,
    )
    segments = parse_srt(CLIP_JA.read_text(encoding="utf-8"))
    translate.Translate().run(PipelineContext(config=config, segments=segments))

    first, second = [p["messages"][0]["content"] for url, p in fake.calls if url.endswith("/api/chat")][:2]
    assert "市 = Ichi" in first and "与七" not in first
    assert "与七 = Yoshichi" in second and "市 = Ichi" not in second
