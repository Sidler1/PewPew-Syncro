from pathlib import Path

import pytest

from pewpew_syncro.config import Config
from pewpew_syncro.steps import asr, translate
from pewpew_syncro.steps.base import PipelineContext, Segment
from pewpew_syncro.steps.subtitles import WriteSrt, build_cues
from pewpew_syncro.vocalization import SPEECH, VOCALIZATION, classify
from test_translate import FakeOllama, numbered_translation


@pytest.mark.parametrize(
    "text",
    [
        "くっ", "うわ！", "うわああああ！", "ぐあっ…", "きゃあ！", "ウォォ！", "あー", "ああっ", "ははは！", "はぁ", "はぁ…", "ふん",
        "あ" * 17, "は" * 13, "うわ" + "あ" * 13 + "っ…",
    ],
)
def test_shouts_gasps_and_laughs_are_vocalizations(text):
    assert classify(text) == VOCALIZATION


@pytest.mark.parametrize(
    "text",
    [
        "ありがとう", "待ってくれ", "行くぞ！", "今日は暑いね", "ええ", "はっ", "は", "あ", "はは", "ふくろう",
        "はぁ？", "はぁ?!", "あー、そうか", "ありがとうございました", "…", "", "Ah!",
    ],
)
def test_normal_lines_and_ambiguous_items_stay_speech(text):
    assert classify(text) == SPEECH


def test_asr_segments_get_their_kind():
    chunks = [{"text": "うわあっ！", "timestamp": (0.0, 1.0)}, {"text": "行くぞ", "timestamp": (1.0, 2.0)}]
    assert [s.kind for s in asr.to_segments(chunks, offset=0.0, span_end=2.0)] == [VOCALIZATION, SPEECH]


def test_translation_skips_vocalizations_but_keeps_them_in_the_job_data(monkeypatch):
    fake = FakeOllama(monkeypatch, numbered_translation)
    segments = [
        Segment(0, 1, "行くぞ"),
        Segment(1, 2, "ぐあっ", VOCALIZATION),
        Segment(2, 3, "待て"),
    ]
    config = Config(input_video=Path("a.mp4"), ollama_host="http://x:1", translation_model="translategemma:12b")
    result = translate.Translate().run(PipelineContext(config=config, segments=segments))

    assert [(s.start, s.text) for s in result.translated_segments] == [(0, "de:行くぞ"), (2, "de:待て")]
    prompts = [p["messages"][0]["content"] for url, p in fake.calls if url.endswith("/api/chat")]
    assert all("ぐあっ" not in prompt for prompt in prompts)
    assert result.segments == segments


def test_subtitles_omit_vocalizations(tmp_path):
    segments = [Segment(0, 1, "Los!"), Segment(1, 2, "Ahh", VOCALIZATION), Segment(2, 3, "Warte!")]
    assert [cue.text for cue in build_cues(segments)] == ["Los!", "Warte!"]

    config = Config(input_video=Path("a.mp4"), output_dir=tmp_path)
    result = WriteSrt().run(PipelineContext(config=config, translated_segments=segments))
    assert "Ahh" not in result.srt_path.read_text(encoding="utf-8")


def test_stored_data_without_kind_loads_as_speech():
    old = {"start": 1.0, "end": 2.5, "text": "こんにちは"}
    assert Segment(**old).kind == SPEECH
