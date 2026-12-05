from pathlib import Path

import pytest

from pewpew_syncro.cli import build_parser, config_from_args
from pewpew_syncro.config import Config


def test_defaults(monkeypatch):
    monkeypatch.delenv("OLLAMA_HOST", raising=False)
    config = Config(input_video=Path("clip.mp4"))
    assert (config.source_lang, config.target_lang) == ("ja", "de")
    assert config.asr_model == "openai/whisper-large-v3"
    assert config.translation_model == "qwen3.5:9b"
    assert config.ollama_host == "http://localhost:11434"


def test_asr_memory_settings_default_to_greedy_and_the_measured_batch():
    config = Config(input_video=Path("clip.mp4"))
    assert config.asr_num_beams == 1
    assert config.asr_batch_size == 4


@pytest.mark.parametrize("field", ["asr_num_beams", "asr_batch_size"])
def test_asr_memory_settings_must_be_positive(field):
    with pytest.raises(ValueError, match=field):
        Config(input_video=Path("clip.mp4"), **{field: 0})


def test_ollama_host_from_environment(monkeypatch):
    monkeypatch.setenv("OLLAMA_HOST", "10.0.0.5:11434")
    assert Config(input_video=Path("clip.mp4")).ollama_host == "10.0.0.5:11434"


def test_output_paths():
    config = Config(input_video=Path("in/clip.mkv"), output_dir=Path("out"))
    assert config.srt_path == Path("out/clip.de.srt")
    assert config.output_video == Path("out/clip.de.mkv")
    assert config.audio_path == Path("out/clip.wav")


def test_cli_defaults_and_overrides():
    parser = build_parser()
    default = config_from_args(parser.parse_args(["clip.mp4"]))
    assert default.input_video == Path("clip.mp4")
    assert (default.source_lang, default.target_lang) == ("ja", "de")

    args = parser.parse_args([
        "clip.mp4", "--source-lang", "en", "--target-lang", "fr",
        "--asr-model", "openai/whisper-large-v3-turbo",
        "--translation-model", "qwen3:14b", "--output-dir", "out",
        "--asr-beams", "5", "--asr-batch-size", "3",
    ])
    config = config_from_args(args)
    assert (config.source_lang, config.target_lang) == ("en", "fr")
    assert config.asr_model == "openai/whisper-large-v3-turbo"
    assert config.translation_model == "qwen3:14b"
    assert config.output_dir == Path("out")
    assert (config.asr_num_beams, config.asr_batch_size) == (5, 3)


BEST = ("openai/whisper-large-v3", 1, 4, "qwen3.5:9b")


def settings(config):
    return (config.asr_model, config.asr_num_beams, config.asr_batch_size, config.translation_model)


def test_best_preset_is_the_default():
    config = Config(input_video=Path("clip.mp4"))
    assert config.preset == "best"
    assert settings(config) == BEST
    assert settings(Config(input_video=Path("clip.mp4"), preset="best")) == BEST


def test_fast_preset_uses_the_turbo_and_the_small_translation_model():
    config = Config(input_video=Path("clip.mp4"), preset="fast")
    assert settings(config) == ("openai/whisper-large-v3-turbo", 1, 8, "translategemma:4b")


def test_translategemma_12b_is_selectable_explicitly():
    parser = build_parser()
    config = config_from_args(parser.parse_args(["clip.mp4", "--preset", "fast", "--translation-model", "translategemma:12b"]))
    assert settings(config)[3] == "translategemma:12b"


def test_explicit_settings_override_the_preset():
    config = Config(input_video=Path("clip.mp4"), preset="fast", asr_model="m", asr_num_beams=4, translation_model="t")
    assert settings(config) == ("m", 4, 8, "t")


def test_unknown_preset_is_rejected():
    with pytest.raises(ValueError, match="Unknown preset 'turbo'.*best"):
        Config(input_video=Path("clip.mp4"), preset="turbo")


def test_cli_preset_with_overrides_winning():
    parser = build_parser()
    assert settings(config_from_args(parser.parse_args(["clip.mp4"]))) == BEST
    fast = config_from_args(parser.parse_args(["clip.mp4", "--preset", "fast"]))
    assert fast.asr_model == "openai/whisper-large-v3-turbo"
    mixed = config_from_args(parser.parse_args(["clip.mp4", "--preset", "fast", "--asr-model", "m", "--asr-beams", "3"]))
    assert (mixed.asr_model, mixed.asr_num_beams, mixed.asr_batch_size) == ("m", 3, 8)
    with pytest.raises(SystemExit):
        parser.parse_args(["clip.mp4", "--preset", "turbo"])


def test_asr_backend_defaults_to_transformers_and_is_set_by_cli():
    assert Config(input_video=Path("clip.mp4")).asr_backend == "transformers"
    parser = build_parser()
    assert config_from_args(parser.parse_args(["clip.mp4"])).asr_backend == "transformers"
    assert config_from_args(parser.parse_args(["clip.mp4", "--asr-backend", "ctranslate2"])).asr_backend == "ctranslate2"
    with pytest.raises(SystemExit):
        parser.parse_args(["clip.mp4", "--asr-backend", "onnx"])


def test_unknown_asr_backend_is_rejected():
    with pytest.raises(ValueError, match="Unknown ASR backend 'onnx'.*transformers"):
        Config(input_video=Path("clip.mp4"), asr_backend="onnx")


@pytest.mark.parametrize("preset", ["best", "fast"])
def test_translation_context_is_off_by_default_and_set_by_cli(preset):
    parser = build_parser()
    assert Config(input_video=Path("clip.mp4"), preset=preset).translation_context == 0
    args = parser.parse_args(["clip.mp4", "--preset", preset, "--translation-context", "2"])
    assert config_from_args(args).translation_context == 2


def test_negative_translation_context_is_rejected():
    with pytest.raises(ValueError, match="translation_context"):
        Config(input_video=Path("clip.mp4"), translation_context=-1)


def test_translation_context_mode_is_translated_by_default_and_set_by_cli():
    parser = build_parser()
    assert config_from_args(parser.parse_args(["clip.mp4"])).translation_context_mode == "translated"
    args = parser.parse_args(["clip.mp4", "--translation-context-mode", "source"])
    assert config_from_args(args).translation_context_mode == "source"
    with pytest.raises(SystemExit):
        parser.parse_args(["clip.mp4", "--translation-context-mode", "both"])


def test_unknown_translation_context_mode_is_rejected():
    with pytest.raises(ValueError, match="translation_context_mode 'both'.*source"):
        Config(input_video=Path("clip.mp4"), translation_context_mode="both")


def test_asr_redecode_is_off_by_default_and_set_by_cli():
    parser = build_parser()
    assert Config(input_video=Path("clip.mp4")).asr_redecode is False
    assert config_from_args(parser.parse_args(["clip.mp4"])).asr_redecode is False
    assert config_from_args(parser.parse_args(["clip.mp4", "--asr-redecode"])).asr_redecode is True


def test_asr_split_at_gaps_is_off_by_default_and_set_by_cli():
    parser = build_parser()
    assert Config(input_video=Path("clip.mp4")).asr_split_at_gaps is False
    assert config_from_args(parser.parse_args(["clip.mp4"])).asr_split_at_gaps is False
    assert config_from_args(parser.parse_args(["clip.mp4", "--asr-split-at-gaps"])).asr_split_at_gaps is True


def test_vad_settings_default_to_the_silero_defaults():
    config = Config(input_video=Path("clip.mp4"))
    assert (config.vad_threshold, config.vad_pad_ms) == (0.5, 30)


@pytest.mark.parametrize("preset", ["best", "fast"])
def test_vad_is_on_by_default_and_turned_off_by_cli(preset):
    parser = build_parser()
    assert Config(input_video=Path("clip.mp4"), preset=preset).vad is True
    assert config_from_args(parser.parse_args(["clip.mp4", "--preset", preset])).vad is True
    assert config_from_args(parser.parse_args(["clip.mp4", "--preset", preset, "--no-vad"])).vad is False


def test_span_merging_gap_defaults_to_one_second_and_is_set_by_cli():
    parser = build_parser()
    assert config_from_args(parser.parse_args(["clip.mp4"])).vad_merge_gap_s == 1
    assert config_from_args(parser.parse_args(["clip.mp4", "--vad-merge-gap-s", "0"])).vad_merge_gap_s == 0
    assert config_from_args(parser.parse_args(["clip.mp4", "--vad-merge-gap-s", "0.5"])).vad_merge_gap_s == 0.5


@pytest.mark.parametrize(
    "field, value",
    [("vad_threshold", 0), ("vad_threshold", 1), ("vad_pad_ms", -1), ("vad_min_speech_ms", -1), ("vad_merge_gap_s", -0.1)],
)
def test_vad_settings_must_be_in_range(field, value):
    with pytest.raises(ValueError, match=field):
        Config(input_video=Path("clip.mp4"), **{field: value})
