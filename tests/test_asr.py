import contextlib
import logging
import sys
import types
from dataclasses import replace
from pathlib import Path

import pytest

from pewpew_syncro import fetch
from pewpew_syncro.config import Config
from pewpew_syncro.skip import SkipRange
from pewpew_syncro.steps import asr
from pewpew_syncro.steps.base import AsrStats, DecodeCounts, PipelineContext, Segment, Word
from pewpew_syncro.tools import GpuMemoryError, ToolError


def fake_torch(monkeypatch, available):
    calls = []
    cuda = types.SimpleNamespace(
        is_available=lambda: available,
        empty_cache=lambda: calls.append("empty"),
        max_memory_allocated=lambda: 3 * 2**30,
    )
    torch = types.SimpleNamespace(cuda=cuda, inference_mode=contextlib.nullcontext)
    monkeypatch.setitem(sys.modules, "torch", torch)
    return calls


def test_to_segments_applies_span_offset_and_drops_empty_text():
    chunks = [
        {"timestamp": (0.0, 2.5), "text": " こんにちは "},
        {"timestamp": (2.5, 3.0), "text": "  "},
        {"timestamp": (3.0, None), "text": "さようなら"},
    ]
    assert asr.to_segments(chunks, offset=10.0, span_end=16.0) == [
        Segment(10.0, 12.5, "こんにちは"),
        Segment(13.0, 16.0, "さようなら"),
    ]


def test_to_segments_clamps_to_the_span_and_keeps_end_after_start():
    chunks = [
        {"timestamp": (1.0, 9.0), "text": "end past the span"},
        {"timestamp": (7.0, 8.0), "text": "start past the span"},
    ]
    assert asr.to_segments(chunks, offset=10.0, span_end=16.0) == [
        Segment(11.0, 16.0, "end past the span"),
        Segment(16.0, 16.0, "start past the span"),
    ]


def test_batched_segments_are_clamped_to_their_own_span(monkeypatch):
    config = Config(input_video=Path("a.mp4"), asr_batch_size=4)
    fake_batched_pipeline(monkeypatch, [(11.0, 18.0, "a"), (21.0, 30.0, "b"), (26.0, 27.0, "c")])
    segments = asr._transcribe_ct2(asr._load_ct2(config, "cpu"), [0.0] * asr.SAMPLE_RATE * 30, [(10.0, 16.0), (20.0, 24.0)], config)
    assert segments == [Segment(11.0, 16.0, "a"), Segment(21.0, 24.0, "b"), Segment(24.0, 24.0, "c")]


def test_select_device_falls_back_to_cpu(monkeypatch, caplog):
    fake_torch(monkeypatch, available=False)
    assert asr.select_device("cuda") == "cpu"
    assert "CPU" in caplog.text


def test_select_device_uses_gpu_when_available(monkeypatch):
    fake_torch(monkeypatch, available=True)
    assert asr.select_device("cuda") == "cuda"


def test_release_empties_gpu_cache(monkeypatch):
    calls = fake_torch(monkeypatch, available=True)
    asr.release_gpu_memory()
    assert calls == ["empty"]


def test_generate_kwargs_come_from_config_without_duplicate_suppress_args():
    config = Config(input_video=Path("a.mp4"), source_lang="en", asr_num_beams=3)
    kwargs = asr.generate_kwargs(config)
    assert (kwargs["language"], kwargs["task"], kwargs["num_beams"]) == ("en", "transcribe", 3)
    assert "generation_config" not in kwargs
    assert "suppress_tokens" not in kwargs and "begin_suppress_tokens" not in kwargs
    assert kwargs["compression_ratio_threshold"] == 1.35


def test_transcribe_passes_batch_size_and_generate_kwargs(monkeypatch):
    fake_torch(monkeypatch, available=False)
    seen = {}

    def fake_asr(inputs, **kwargs):
        seen.update(kwargs, count=len(inputs))
        return [{"chunks": [{"timestamp": (0.0, 1.0), "text": "a"}]}]

    config = Config(input_video=Path("a.mp4"), asr_batch_size=4)
    audio = [0.0] * (asr.SAMPLE_RATE * 5)
    segments = asr._transcribe(fake_asr, audio, [(1.0, 4.0)], config)
    assert segments == [Segment(1.0, 2.0, "a")]
    assert seen["batch_size"] == 4
    assert seen["generate_kwargs"] == asr.generate_kwargs(config)


def run_transcribe(monkeypatch, transcribe):
    monkeypatch.setattr(asr, "_read_audio", lambda path: "audio")
    monkeypatch.setattr(asr, "_speech_spans", lambda audio, config: [(1.0, 4.0)])
    monkeypatch.setattr(asr, "select_device", lambda requested: "cpu")
    monkeypatch.setattr(asr, "_load_asr", lambda config, device: object())
    monkeypatch.setattr(asr, "_transcribe", transcribe)
    released = []
    monkeypatch.setattr(asr, "release_gpu_memory", lambda: released.append(True))
    context = PipelineContext(config=Config(input_video=Path("a.mp4")), audio_path=Path("a.wav"))
    return asr.Transcribe, context, released


def test_transcribe_sets_segments_and_releases_model(monkeypatch):
    step, context, released = run_transcribe(monkeypatch, lambda *a: [Segment(1.0, 2.0, "x")])
    result = step().run(context)
    assert result.segments == [Segment(1.0, 2.0, "x")]
    assert released == [True]


def test_transcribe_releases_model_on_failure(monkeypatch):
    def boom(*args):
        raise RuntimeError("out of memory")

    step, context, released = run_transcribe(monkeypatch, boom)
    with pytest.raises(RuntimeError):
        step().run(context)
    assert released == [True]


class OutOfMemoryError(RuntimeError):
    """Stands in for torch.OutOfMemoryError, which the code recognises by name."""


@pytest.mark.parametrize(("beams", "suggested"), [(1, False), (5, True)])
def test_transcribe_turns_a_torch_out_of_memory_into_a_project_error(monkeypatch, beams, suggested):
    def oom(*args):
        raise OutOfMemoryError("CUDA out of memory. Tried to allocate 2.00 GiB")

    step, context, released = run_transcribe(monkeypatch, oom)
    with pytest.raises(GpuMemoryError) as caught:
        step().run(replace(context, config=Config(input_video=Path("a.mp4"), asr_batch_size=1, asr_num_beams=beams)))
    message = str(caught.value)
    assert "transcribe step" in message and "openai/whisper-large-v3" in message
    assert "preset best" in message and "batch size 1" in message
    assert "--preset fast" in message and "free GPU memory" in message
    assert ("--asr-beams 1" in message) is suggested and ("--asr-beams" in message) is suggested
    assert "--asr-batch-size" not in message
    assert isinstance(caught.value.__cause__, OutOfMemoryError)
    assert released == [True]


def test_transcribe_turns_a_ctranslate2_out_of_memory_into_a_project_error(monkeypatch):
    def oom(*args):
        raise RuntimeError("CUDA failed with error out of memory")

    step, context, _ = run_transcribe(monkeypatch, oom)
    with pytest.raises(GpuMemoryError):
        step().run(context)


def test_transcribe_keeps_other_errors(monkeypatch):
    def broken(*args):
        raise RuntimeError("HIP error: invalid kernel image")

    step, context, _ = run_transcribe(monkeypatch, broken)
    with pytest.raises(RuntimeError, match="invalid kernel image") as caught:
        step().run(context)
    assert not isinstance(caught.value, GpuMemoryError)


def test_transcribe_needs_audio():
    context = PipelineContext(config=Config(input_video=Path("a.mp4")))
    with pytest.raises(ValueError, match="ExtractAudio"):
        asr.Transcribe().run(context)


def tiny_whisper():
    """A random, weightless Whisper in fp16 that runs on the CPU."""
    torch = pytest.importorskip("torch")
    transformers = pytest.importorskip("transformers")
    config = transformers.WhisperConfig(
        vocab_size=51866, d_model=16, encoder_layers=1, decoder_layers=1,
        encoder_attention_heads=2, decoder_attention_heads=2, encoder_ffn_dim=16,
        decoder_ffn_dim=16, num_mel_bins=128, max_target_positions=64,
        decoder_start_token_id=50258, eos_token_id=50257, pad_token_id=50257, bos_token_id=50257,
    )
    model = transformers.WhisperForConditionalGeneration(config).eval().half()
    generation = model.generation_config
    generation.no_timestamps_token_id = 50363
    generation.is_multilingual = True
    generation.lang_to_id = {"<|ja|>": 50266}
    generation.task_to_id = {"transcribe": 50359}
    generation.forced_decoder_ids = None
    generation.suppress_tokens = []
    generation.begin_suppress_tokens = []
    return model, torch.randn(2, 128, 3000).half()


def load_tiny_whisper(monkeypatch, configure=None):
    """The tiny Whisper as _load_asr sets it up, and its features; `configure(model)` runs before the setup."""
    model, features = tiny_whisper()
    if configure:
        configure(model)
    fake_transformers = types.SimpleNamespace(
        pipeline=lambda *a, **k: types.SimpleNamespace(model=model),
        AutoModelForSpeechSeq2Seq=types.SimpleNamespace(from_pretrained=lambda *a, **k: model),
        AutoProcessor=types.SimpleNamespace(from_pretrained=lambda *a, **k: types.SimpleNamespace(tokenizer=None, feature_extractor=None)),
    )
    monkeypatch.setitem(sys.modules, "transformers", fake_transformers)
    config = Config(input_video=Path("a.mp4"), source_lang="ja")
    asr._load_asr(config, "cuda")  # patched pipeline: no weights are loaded
    return model, features, {**asr.generate_kwargs(config), "return_timestamps": True, "max_new_tokens": 8}


@pytest.mark.parametrize("skipped", [False, True])
def test_fp16_generate_returns_integer_ids_even_when_spans_are_skipped(monkeypatch, skipped):
    """Whisper pads skipped (no-speech) spans with a float tensor; the ids must stay integers."""
    torch = pytest.importorskip("torch")
    model, features, kwargs = load_tiny_whisper(monkeypatch)
    if skipped:
        kwargs.update(logprob_threshold=100.0, no_speech_threshold=-1.0)
    with torch.inference_mode():
        ids = model.generate(features, **kwargs)
    assert ids.dtype == torch.long
    assert ids.shape[0] == 2


@pytest.mark.parametrize("skipped", [False, True])
def test_fp16_generate_with_word_timestamps_returns_integer_ids(monkeypatch, skipped):
    """With word timestamps generate returns the ids in a dict, next to the token times."""
    torch = pytest.importorskip("torch")
    model, features, kwargs = load_tiny_whisper(monkeypatch)
    model.generation_config.alignment_heads = [[0, 0]]
    kwargs.update(return_token_timestamps=True, num_frames=3000)
    if skipped:
        kwargs.update(logprob_threshold=100.0, no_speech_threshold=-1.0)
    with torch.inference_mode():
        result = model.generate(features, **kwargs)
    assert result["sequences"].dtype == torch.long
    assert result["sequences"].shape[0] == 2


def test_decoding_is_counted_per_attempt_and_the_check_stays_as_it_was(monkeypatch):
    """A fake generate that, like Whisper's, checks each window after an attempt and retries the failed ones."""
    asked, verdicts = [], []

    def need_fallback(seek_sequence, seek_outputs, index, logits_processor, generation_config, vocab_size, temperature):
        asked.append((seek_sequence, temperature))
        return temperature < {"easy": 0.0, "hard": 0.4}[seek_sequence], False

    def generate(batch):
        for temperature in (0.0, 0.2, 0.4, 0.6):
            verdicts.extend(model._need_fallback(w, None, i, None, None, 1, temperature) for i, w in enumerate(batch))
            batch = [w for w, (failed, _) in zip(batch, verdicts[-len(batch) :]) if failed]
            if not batch:
                return

    model = types.SimpleNamespace(_need_fallback=need_fallback)
    loaded = types.SimpleNamespace(model=model)
    asr._count_decoding(loaded)
    generate(["easy", "hard"])
    generate(["easy"])
    assert loaded.decode_counts == DecodeCounts(windows=3, attempts=4, fallback_windows=1)
    assert asked == [("easy", 0.0), ("hard", 0.0), ("hard", 0.2), ("hard", 0.4), ("easy", 0.0)]
    assert verdicts == [(False, False), (True, False), (True, False), (False, False), (False, False)]


@pytest.mark.parametrize(
    ("logprob_threshold", "expected"),
    [(-1e9, DecodeCounts(windows=2, attempts=1, fallback_windows=0)), (1e9, DecodeCounts(windows=2, attempts=3, fallback_windows=2))],
    ids=["passes", "falls back"],
)
def test_the_attempts_of_the_real_whisper_generate_are_counted(monkeypatch, logprob_threshold, expected):
    torch = pytest.importorskip("torch")
    _, features, kwargs = load_tiny_whisper(monkeypatch)
    loaded = asr._load_asr(Config(input_video=Path("a.mp4")), "cuda")
    kwargs.update(temperature=(0.0, 0.2, 0.4), logprob_threshold=logprob_threshold)
    kwargs.update(compression_ratio_threshold=1e9, no_speech_threshold=1.0)
    with torch.inference_mode():
        # One decode per window; the random model would otherwise seek through it a varying number of times.
        loaded.model.generate(features, force_unique_generate_call=True, **kwargs)
    assert loaded.decode_counts == expected


def test_transcribe_records_the_decode_counts_of_the_attempt_that_succeeded(monkeypatch):
    class Whisper:
        model = types.SimpleNamespace(_need_fallback=lambda *args: (False, False))

        def __call__(self, inputs, batch_size, **kwargs):
            for temperature in (0.0, 0.2):
                self.model._need_fallback(None, None, 0, None, None, 1, temperature)
            if batch_size > 1:
                raise OutOfMemoryError("CUDA out of memory")
            return [{"chunks": []} for _ in inputs]

    context, _, _ = run_with_fake_whisper(monkeypatch, "transformers", batch_size=2, fits=1)
    sys.modules["torch"].inference_mode = contextlib.nullcontext
    whisper = Whisper()
    asr._count_decoding(whisper)
    monkeypatch.setattr(asr, "_load_asr", lambda config, device: whisper)
    stats = asr.Transcribe().run(context).asr_stats
    assert stats.batch_size_used == 1
    assert stats.decode_counts == DecodeCounts(windows=1, attempts=2, fallback_windows=1)


def test_ctranslate2_does_not_count_the_decoding(monkeypatch):
    context, _, _ = run_with_fake_whisper(monkeypatch, "ctranslate2", batch_size=1, fits=1)
    assert asr.Transcribe().run(context).asr_stats.decode_counts is None


def test_speech_spans_keep_the_torch_thread_count(monkeypatch):
    """Loading Silero VAD sets torch to one thread; Whisper on the CPU must keep its threads."""
    torch = pytest.importorskip("torch")
    import numpy as np

    def load_silero_vad():
        torch.set_num_threads(1)
        return "vad"

    fake_vad = types.SimpleNamespace(
        load_silero_vad=load_silero_vad,
        get_speech_timestamps=lambda audio, model, **kwargs: [{"start": 0.5, "end": 1.5}],
    )
    monkeypatch.setitem(sys.modules, "silero_vad", fake_vad)
    threads = torch.get_num_threads()
    try:
        torch.set_num_threads(2)
        assert asr._speech_spans(np.zeros(16_000, dtype="float32"), Config(input_video=Path("a.mp4"))) == [(0.5, 1.5)]
        assert torch.get_num_threads() == 2
    finally:
        torch.set_num_threads(threads)


def fake_torch_version(monkeypatch, hip):
    monkeypatch.setitem(sys.modules, "torch", types.SimpleNamespace(version=types.SimpleNamespace(hip=hip)))


def test_backend_defaults_to_transformers_without_importing_torch(monkeypatch):
    monkeypatch.setitem(sys.modules, "torch", None)  # an import would fail
    assert asr.resolve_backend(Config(input_video=Path("a.mp4"))) == "transformers"


def test_ctranslate2_is_used_without_rocm(monkeypatch):
    fake_torch_version(monkeypatch, hip=None)
    assert asr.resolve_backend(Config(input_video=Path("a.mp4"), asr_backend="ctranslate2")) == "ctranslate2"


def test_ctranslate2_falls_back_to_transformers_on_rocm(monkeypatch, caplog):
    fake_torch_version(monkeypatch, hip="7.1")
    assert asr.resolve_backend(Config(input_video=Path("a.mp4"), asr_backend="ctranslate2")) == "transformers"
    assert "ROCm" in caplog.text


@pytest.mark.parametrize(
    ("preset", "device", "expected"),
    [("fast", "cuda", "int8_float16"), ("best", "cuda", "float16"), ("fast", "cpu", "int8"), ("best", "cpu", "int8")],
)
def test_ct2_compute_type_follows_the_preset(preset, device, expected):
    assert asr.ct2_compute_type(Config(input_video=Path("a.mp4"), preset=preset), device) == expected


def fake_empty_cache(monkeypatch):
    """A huggingface_hub that has no model cached; returns the repositories asked for."""
    asked = []

    def snapshot_download(repo, **kwargs):
        asked.append(repo)
        raise FileNotFoundError(repo)

    monkeypatch.setitem(sys.modules, "huggingface_hub", types.SimpleNamespace(snapshot_download=snapshot_download))
    return asked


@pytest.mark.parametrize(
    ("backend", "model", "example"),
    [
        ("ctranslate2", "medium", "Systran/faster-whisper-medium"),
        ("transformers", "medium", "openai/whisper-medium"),
        ("transformers", "large-v3", "openai/whisper-medium"),
    ],
)
def test_a_size_name_as_asr_model_asks_for_a_repository_id(monkeypatch, backend, model, example):
    asked = fake_empty_cache(monkeypatch)
    fake_torch_version(monkeypatch, hip=None)
    with pytest.raises(ToolError) as err:
        asr.check_asr_model(Config(input_video=Path("a.mp4"), asr_backend=backend, asr_model=model))
    message = str(err.value)
    assert f"'{model}'" in message and "repository id" in message and example in message
    assert "fetch-models" not in message
    assert asked == []


@pytest.mark.parametrize(
    ("model", "repo"),
    [("large-v3", "Systran/faster-whisper-large-v3"), ("large-v3-turbo", "mobiuslabsgmbh/faster-whisper-large-v3-turbo")],
)
def test_the_preset_size_names_still_select_their_ctranslate2_repository(monkeypatch, model, repo):
    asked = fake_empty_cache(monkeypatch)
    fake_torch_version(monkeypatch, hip=None)
    with pytest.raises(ToolError, match="is not downloaded"):
        asr.check_asr_model(Config(input_video=Path("a.mp4"), asr_backend="ctranslate2", asr_model=model))
    assert asked == [repo]


def test_a_local_model_directory_without_a_slash_is_accepted(monkeypatch, tmp_path):
    asked = fake_empty_cache(monkeypatch)
    fake_torch_version(monkeypatch, hip=None)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "medium").mkdir()
    asr.check_asr_model(Config(input_video=Path("a.mp4"), asr_backend="ctranslate2", asr_model="medium"))
    assert asked == []


@pytest.mark.parametrize("backend", ["transformers", "ctranslate2"])
def test_a_missing_custom_model_gets_the_manual_download(monkeypatch, backend):
    fake_empty_cache(monkeypatch)
    fake_torch_version(monkeypatch, hip=None)
    config = Config(input_video=Path("a.mp4"), asr_backend=backend, asr_model="kotoba-tech/kotoba-whisper-v2.2")
    with pytest.raises(ToolError) as err:
        asr.check_asr_model(config)
    message = str(err.value)
    assert (
        'uv run --extra <extra> python -c "from huggingface_hub import snapshot_download; '
        f"snapshot_download('kotoba-tech/kotoba-whisper-v2.2', allow_patterns={fetch.allow_patterns(backend)})\""
    ) in message
    assert "pewpew-syncro-fetch-models" not in message
    assert "docs/usage.md#models" in fix_line(message)


def fix_line(message):
    return next(line for line in message.splitlines() if line.startswith("Fix: "))


@pytest.mark.parametrize("model", ["./nodir", "../nodir", "~/nodir", "{tmp}/no/model", "models/whisper/nodir", "nodir/"])
def test_a_missing_model_path_is_rejected_with_a_fix(monkeypatch, tmp_path, model):
    monkeypatch.chdir(tmp_path)
    model = model.format(tmp=tmp_path)
    # The real huggingface_hub, which raises its own error for a value that is no repository id.
    with pytest.raises(ToolError) as err:
        asr.check_asr_model(Config(input_video=Path("a.mp4"), asr_model=model))
    message = str(err.value)
    assert f"'{model}'" in message and "not an existing directory" in message
    assert "docs/usage.md#models" in fix_line(message)
    assert "fetch-models" not in message


@pytest.mark.parametrize(
    ("backend", "model"),
    [("transformers", None), ("ctranslate2", None), ("ctranslate2", "Systran/faster-whisper-large-v3")],
)
def test_a_missing_preset_model_gets_the_fetch_command(monkeypatch, backend, model):
    fake_empty_cache(monkeypatch)
    fake_torch_version(monkeypatch, hip=None)
    with pytest.raises(ToolError) as err:
        asr.check_asr_model(Config(input_video=Path("a.mp4"), asr_backend=backend, asr_model=model))
    message = str(err.value)
    assert "run `pewpew-syncro-fetch-models`" in message
    assert "snapshot_download" not in message


def fake_faster_whisper(monkeypatch, found):
    """A faster_whisper module whose model returns `found` (start, end, text) for every span.

    A fourth item gives the words of a segment.
    """
    seen = {"calls": []}

    class WhisperModel:
        def __init__(self, model, **kwargs):
            seen.update(model=model, **kwargs)

        def transcribe(self, audio, **kwargs):
            seen["calls"].append((len(audio), kwargs))
            segments = [
                types.SimpleNamespace(start=s, end=e, text=t, words=words[0] if words else None)
                for s, e, t, *words in found
            ]
            return iter(segments), None

    monkeypatch.setitem(sys.modules, "faster_whisper", types.SimpleNamespace(WhisperModel=WhisperModel))
    monkeypatch.setitem(sys.modules, "ctranslate2", types.SimpleNamespace(set_random_seed=lambda seed: None))
    return seen


@pytest.mark.parametrize(
    ("model", "expected"),
    [("openai/whisper-large-v3", "large-v3"), ("openai/whisper-large-v3-turbo", "large-v3-turbo"), ("org/ct2-model", "org/ct2-model")],
)
def test_ct2_model_ids_are_mapped(monkeypatch, model, expected):
    seen = fake_faster_whisper(monkeypatch, [])
    asr._load_ct2(Config(input_video=Path("a.mp4"), asr_model=model, preset="fast"), "cuda")
    assert (seen["model"], seen["device"], seen["compute_type"]) == (expected, "cuda", "int8_float16")


def test_ct2_uses_the_guards_and_language_of_the_config(monkeypatch):
    config = Config(input_video=Path("a.mp4"), source_lang="en", asr_num_beams=3)
    seen = fake_faster_whisper(monkeypatch, [])
    asr._transcribe_ct2(asr._load_ct2(config, "cpu"), [0.0] * asr.SAMPLE_RATE * 5, [(1.0, 4.0)], config)
    (length, kwargs), = seen["calls"]
    assert length == 3 * asr.SAMPLE_RATE
    assert (kwargs["language"], kwargs["task"], kwargs["beam_size"]) == ("en", "transcribe", 3)
    assert kwargs["condition_on_previous_text"] is False
    assert kwargs["compression_ratio_threshold"] == 2.4
    assert kwargs["log_prob_threshold"] == -1.0
    assert kwargs["no_speech_threshold"] == 0.6
    assert kwargs["temperature"] == (0.0, 0.2, 0.4, 0.6, 0.8, 1.0)


def fake_batched_pipeline(monkeypatch, found):
    """faster_whisper with a batched pipeline that returns `found` (start, end, text) in video time.

    A fourth item overrides the decoding scores of a segment, which pass every guard otherwise.
    """
    seen = fake_faster_whisper(monkeypatch, [(0.0, 1.0, "loop")])
    seen["batched"] = []
    passing = {"no_speech_prob": 0.0, "avg_logprob": -0.2, "compression_ratio": 1.0}

    class BatchedInferencePipeline:
        def __init__(self, model):
            self.model = seen["wrapped"] = model

        def transcribe(self, audio, **kwargs):
            seen["batched"].append((len(audio), kwargs))
            segments = [
                types.SimpleNamespace(start=s, end=e, text=t, **{**passing, **(scores[0] if scores else {})})
                for s, e, t, *scores in found
            ]
            return iter(segments), None

    sys.modules["faster_whisper"].BatchedInferencePipeline = BatchedInferencePipeline
    return seen


def test_ct2_batches_the_vad_spans_when_the_batch_size_is_above_one(monkeypatch):
    config = Config(input_video=Path("a.mp4"), source_lang="en", asr_num_beams=3, asr_batch_size=4)
    seen = fake_batched_pipeline(monkeypatch, [(10.0, 12.5, " a "), (13.0, 14.0, "b"), (20.0, 22.5, "c")])
    model = asr._load_ct2(config, "cpu")
    segments = asr._transcribe_ct2(model, [0.0] * asr.SAMPLE_RATE * 30, [(10.0, 16.0), (20.0, 24.0)], config)
    assert segments == [Segment(10.0, 12.5, "a"), Segment(13.0, 14.0, "b"), Segment(20.0, 22.5, "c")]
    assert seen["calls"] == []
    assert seen["wrapped"] is model
    (length, kwargs), = seen["batched"]
    assert length == 30 * asr.SAMPLE_RATE
    assert kwargs["clip_timestamps"] == [{"start": 10.0, "end": 16.0}, {"start": 20.0, "end": 24.0}]
    assert (kwargs["vad_filter"], kwargs["batch_size"], kwargs["without_timestamps"]) == (False, 4, False)
    assert (kwargs["language"], kwargs["task"], kwargs["beam_size"]) == ("en", "transcribe", 3)
    assert kwargs["compression_ratio_threshold"] == 2.4
    assert kwargs["log_prob_threshold"] == -1.0
    assert kwargs["no_speech_threshold"] == 0.6


def test_ct2_guards_drop_silence_and_decode_suspicious_spans_again(monkeypatch):
    silence = {"no_speech_prob": 0.9, "avg_logprob": -1.5}
    seen = fake_batched_pipeline(
        monkeypatch,
        [
            (0.0, 2.0, "kept", {"compression_ratio": 2.0}),  # above the transformers ratio only
            (10.0, 12.0, "silence", silence),
            (20.0, 21.0, "fine"),
            (21.0, 22.0, "repetitive", {"compression_ratio": 3.0}),
            (30.0, 32.0, "unsure", {"avg_logprob": -1.5}),
            (40.0, 42.0, "confident", {"no_speech_prob": 0.9}),
        ],
    )
    fake_torch_version(monkeypatch, hip=None)
    spans = [(0.0, 5.0), (10.0, 15.0), (20.0, 24.0), (30.0, 33.0), (40.0, 45.0)]
    monkeypatch.setattr(asr, "_read_audio", lambda path: [0.0] * asr.SAMPLE_RATE * 45)
    monkeypatch.setattr(asr, "_speech_spans", lambda audio, config: spans)
    monkeypatch.setattr(asr, "select_device", lambda requested: "cpu")
    monkeypatch.setattr(asr, "release_gpu_memory", lambda: None)
    config = Config(input_video=Path("a.mp4"), asr_backend="ctranslate2", asr_batch_size=4, asr_redecode=True)
    result = asr.Transcribe().run(PipelineContext(config=config, audio_path=Path("a.wav")))
    assert result.segments == [
        Segment(0.0, 2.0, "kept"),
        Segment(20.0, 21.0, "loop"),  # replaces both segments of the span
        Segment(30.0, 31.0, "loop"),
        Segment(40.0, 42.0, "confident"),
    ]
    # Only the two suspicious spans go through the span loop, with the temperature fallback.
    assert [length / asr.SAMPLE_RATE for length, _ in seen["calls"]] == [4.0, 3.0]
    assert all(kwargs["temperature"] == (0.0, 0.2, 0.4, 0.6, 0.8, 1.0) for _, kwargs in seen["calls"])
    assert (result.asr_stats.silence_dropped_spans, result.asr_stats.redecoded_spans) == (1, 2)
    assert result.asr_stats.empty_spans == [(10.0, 15.0)]


def test_ct2_without_redecode_keeps_flagged_spans_and_still_drops_silence(monkeypatch):
    seen = fake_batched_pipeline(
        monkeypatch,
        [
            (0.0, 2.0, "repetitive", {"compression_ratio": 3.0}),
            (10.0, 11.0, "silence", {"no_speech_prob": 0.9, "avg_logprob": -1.5}),
            (11.0, 12.0, "unsure", {"avg_logprob": -1.5}),
            (20.0, 22.0, "quiet", {"no_speech_prob": 0.9, "avg_logprob": -1.5}),
        ],
    )
    config = Config(input_video=Path("a.mp4"), asr_batch_size=4)
    spans = [(0.0, 5.0), (10.0, 15.0), (20.0, 24.0)]
    stats = AsrStats()
    segments = asr._transcribe_ct2(asr._load_ct2(config, "cpu"), [0.0] * asr.SAMPLE_RATE * 30, spans, config, stats)
    assert segments == [Segment(0.0, 2.0, "repetitive"), Segment(11.0, 12.0, "unsure")]
    assert seen["calls"] == []
    assert (stats.silence_dropped_spans, stats.redecoded_spans) == (1, 0)


def test_ct2_segment_rounded_to_just_before_its_span_stays_in_that_span(monkeypatch):
    """The batched pipeline rounds times to 3 decimals; a span cut at a skip range can start between them."""
    seen = fake_batched_pipeline(
        monkeypatch,
        [(80.0, 82.0, "first"), (90.123, 92.0, "second"), (100.123, 102.0, "unsure", {"avg_logprob": -1.5})],
    )
    config = Config(input_video=Path("a.mp4"), asr_batch_size=4, asr_redecode=True)
    spans = [(80.0, 85.0), (90.12345, 95.0), (100.12345, 104.0)]
    segments = asr._transcribe_ct2(asr._load_ct2(config, "cpu"), [0.0] * asr.SAMPLE_RATE * 105, spans, config)
    assert [(s.text, s.start) for s in segments] == [("first", 80.0), ("second", 90.12345), ("loop", 100.12345)]
    assert len(seen["calls"]) == 1
    assert asr.empty_spans(spans, segments) == []


def test_real_batched_pipeline_slices_the_spans_and_reports_video_seconds(monkeypatch):
    """Runs faster-whisper's own clip handling, so a change of the clip_timestamps unit fails here."""
    np = pytest.importorskip("numpy")
    faster_transcribe = pytest.importorskip("faster_whisper.transcribe")
    monkeypatch.setattr(faster_transcribe, "Tokenizer", lambda *args, **kwargs: None)
    monkeypatch.setattr(faster_transcribe, "get_suppressed_tokens", lambda tokenizer, tokens: tokens)
    sliced = []

    class Extractor:
        sampling_rate = asr.SAMPLE_RATE
        chunk_length = 30

        def __call__(self, chunk):
            sliced.append(chunk)
            return np.zeros((1, len(chunk) + 1), dtype="float32")

    model = types.SimpleNamespace(
        feature_extractor=Extractor(),
        logger=logging.getLogger("fake"),
        model=types.SimpleNamespace(is_multilingual=True),
        hf_tokenizer=None,
    )

    class Pipeline(faster_transcribe.BatchedInferencePipeline):
        def forward(self, features, tokenizer, chunks_metadata, options):
            return [
                [dict(text="t", start=m["offset"] + 1.0, end=m["offset"] + 2.0, tokens=[], avg_logprob=0.0,
                      no_speech_prob=0.0, compression_ratio=0.0, seek=0)]
                for m in chunks_metadata
            ]

    audio = np.arange(30 * asr.SAMPLE_RATE, dtype="float32")
    spans = [(10.0, 16.0), (20.0, 24.0)]
    segments = asr._transcribe_ct2_batched(Pipeline(model), audio, spans, Config(input_video=Path("a.mp4"), asr_batch_size=2))
    rate = asr.SAMPLE_RATE
    assert [len(chunk) for chunk in sliced] == [6 * rate, 4 * rate]
    assert np.array_equal(sliced[0], audio[10 * rate : 16 * rate])
    assert np.array_equal(sliced[1], audio[20 * rate : 24 * rate])
    assert segments == [Segment(11.0, 12.0, "t"), Segment(21.0, 22.0, "t")]


def test_ct2_without_spans_does_not_start_the_batched_pipeline(monkeypatch):
    config = Config(input_video=Path("a.mp4"), asr_batch_size=4)
    seen = fake_batched_pipeline(monkeypatch, [(0.0, 1.0, "x")])
    assert asr._transcribe_ct2(asr._load_ct2(config, "cpu"), [0.0] * asr.SAMPLE_RATE, [], config) == []
    assert seen["batched"] == []


def test_ct2_keeps_the_span_loop_for_batch_size_one(monkeypatch):
    config = Config(input_video=Path("a.mp4"), asr_batch_size=1)
    seen = fake_batched_pipeline(monkeypatch, [(0.0, 1.0, "batched")])
    segments = asr._transcribe_ct2(asr._load_ct2(config, "cpu"), [0.0] * asr.SAMPLE_RATE * 30, [(10.0, 16.0)], config)
    assert segments == [Segment(10.0, 11.0, "loop")]
    assert seen["batched"] == []


def test_both_backends_give_the_same_offsets(monkeypatch):
    """The same raw timestamps and spans give the same video times through either backend."""
    fake_torch(monkeypatch, available=False)
    spans = [(10.0, 16.0), (20.0, 24.0)]
    raw = [(0.0, 2.5, " a "), (2.5, 3.0, " "), (3.0, 4.0, "b")]
    audio = [0.0] * (asr.SAMPLE_RATE * 30)
    config = Config(input_video=Path("a.mp4"))

    def fake_asr(inputs, **kwargs):
        return [{"chunks": [{"timestamp": (s, e), "text": t} for s, e, t in raw]} for _ in inputs]

    fake_faster_whisper(monkeypatch, raw)
    ct2 = asr._transcribe_ct2(asr._load_ct2(config, "cuda"), audio, spans, config)
    assert ct2 == asr._transcribe(fake_asr, audio, spans, config)
    assert ct2 == [Segment(10.0, 12.5, "a"), Segment(13.0, 14.0, "b"), Segment(20.0, 22.5, "a"), Segment(23.0, 24.0, "b")]


def test_transcribe_runs_the_ctranslate2_path_and_releases_the_model(monkeypatch):
    seen = fake_faster_whisper(monkeypatch, [(0.0, 1.0, "x")])
    fake_torch_version(monkeypatch, hip=None)
    monkeypatch.setattr(asr, "_read_audio", lambda path: [0.0] * asr.SAMPLE_RATE * 5)
    monkeypatch.setattr(asr, "_speech_spans", lambda audio, config: [(1.0, 4.0)])
    monkeypatch.setattr(asr, "select_device", lambda requested: "cuda")
    released = []
    monkeypatch.setattr(asr, "release_gpu_memory", lambda: released.append(True))
    config = Config(input_video=Path("a.mp4"), asr_backend="ctranslate2")
    result = asr.Transcribe().run(PipelineContext(config=config, audio_path=Path("a.wav")))
    assert result.segments == [Segment(1.0, 2.0, "x")]
    assert seen["compute_type"] == "float16"
    assert released == [True]


def test_speech_spans_pass_the_vad_settings_of_the_config(monkeypatch):
    seen = {}

    def get_speech_timestamps(audio, model, **kwargs):
        seen.update(kwargs)
        return [{"start": 0.5, "end": 1.5}]

    torch = types.SimpleNamespace(from_numpy=lambda a: a, get_num_threads=lambda: 1, set_num_threads=lambda n: None)
    monkeypatch.setitem(sys.modules, "torch", torch)
    fake_vad = types.SimpleNamespace(load_silero_vad=lambda: "vad", get_speech_timestamps=get_speech_timestamps)
    monkeypatch.setitem(sys.modules, "silero_vad", fake_vad)
    default = Config(input_video=Path("a.mp4"))
    assert asr._speech_spans("audio", default) == [(0.5, 1.5)]
    assert (seen["threshold"], seen["speech_pad_ms"], seen["min_speech_duration_ms"]) == (0.5, 30, 250)
    asr._speech_spans("audio", Config(input_video=Path("a.mp4"), vad_threshold=0.3, vad_pad_ms=100, vad_min_speech_ms=80))
    assert (seen["threshold"], seen["speech_pad_ms"], seen["min_speech_duration_ms"]) == (0.3, 100, 80)


def test_transcribe_records_vad_spans_and_marks_spans_without_text(monkeypatch):
    spans = [(1.0, 4.0), (6.0, 9.0)]
    step, context, _ = run_transcribe(monkeypatch, lambda *a: [Segment(1.5, 2.0, "x")])
    monkeypatch.setattr(asr, "_speech_spans", lambda audio, config: spans)
    result = step().run(context)
    assert result.asr_stats.vad_spans == spans
    assert result.asr_stats.empty_spans == [(6.0, 9.0)]
    assert result.segments == [Segment(1.5, 2.0, "x")]


@pytest.mark.parametrize(
    "duration, windows",
    [
        (75.5, [(0.0, 30.0), (30.0, 60.0), (60.0, 75.5)]),
        (60.0, [(0.0, 30.0), (30.0, 60.0)]),
        (0.0, []),
        (60.2, [(0.0, 30.0), (30.0, 60.0)]),  # a remainder below 0.25 s is dropped
        (60.25, [(0.0, 30.0), (30.0, 60.0), (60.0, 60.25)]),
    ],
)
def test_fixed_windows_cover_the_duration_with_a_partial_last_window(duration, windows):
    assert asr.fixed_windows(duration) == windows


def test_without_vad_transcribe_decodes_fixed_windows_outside_the_skip_ranges(monkeypatch):
    decoded = []

    def decode(model, audio, spans, config):
        decoded.extend(spans)
        return [Segment(41.0, 42.0, "x")]

    def detector(audio, config):
        raise AssertionError("the VAD must not run")

    step, context, _ = run_transcribe(monkeypatch, decode)
    monkeypatch.setattr(asr, "_read_audio", lambda path: [0.0] * (asr.SAMPLE_RATE * 75))
    monkeypatch.setattr(asr, "_speech_spans", detector)
    config = Config(input_video=Path("a.mp4"), vad=False)
    result = step().run(replace(context, config=config, skip_ranges=[SkipRange(10, 40, "opening", "manual")]))
    assert decoded == [(0.0, 10.0), (40.0, 60.0), (60.0, 75.0)]
    assert result.asr_stats.vad_spans == decoded
    assert result.asr_stats.empty_spans == [(0.0, 10.0), (60.0, 75.0)]


@pytest.mark.parametrize(
    "skip_ranges, decoded_seconds, segments",
    [
        ([], [30.0], [Segment(0.0, 1.0, "a")]),
        # The range leaves 0.1 s of the first window before it.
        ([SkipRange(0.1, 20.0, "opening", "manual")], [10.0], [Segment(20.0, 21.0, "a")]),
    ],
)
def test_without_vad_no_near_empty_window_is_decoded_and_no_zero_length_segment_comes_out(
    monkeypatch, skip_ranges, decoded_seconds, segments
):
    seen = fake_faster_whisper(monkeypatch, [(0.0, 1.0, "a"), (30.0, 30.0, "b")])
    fake_torch_version(monkeypatch, hip=None)
    monkeypatch.setattr(asr, "_read_audio", lambda path: [0.0] * 480_001)
    monkeypatch.setattr(asr, "select_device", lambda requested: "cpu")
    monkeypatch.setattr(asr, "release_gpu_memory", lambda: None)
    config = Config(input_video=Path("a.mp4"), asr_backend="ctranslate2", asr_batch_size=1, vad=False)
    context = PipelineContext(config=config, audio_path=Path("a.wav"), skip_ranges=skip_ranges)
    result = asr.Transcribe().run(context)
    assert [length / asr.SAMPLE_RATE for length, _ in seen["calls"]] == decoded_seconds
    assert result.segments == segments


def test_with_vad_short_spans_and_zero_length_segments_stay_as_they_are(monkeypatch):
    spans = [(1.0, 4.0), (30.0, 30.0000625)]
    found = [Segment(1.0, 2.0, "a"), Segment(30.0, 30.0, "b")]
    decoded = []

    def decode(model, audio, spans, config):
        decoded.extend(spans)
        return found

    step, context, _ = run_transcribe(monkeypatch, decode)
    monkeypatch.setattr(asr, "_speech_spans", lambda audio, config: spans)
    result = step().run(context)
    assert decoded == spans
    assert result.asr_stats.vad_spans == spans
    assert result.segments == found


def test_filter_collapses_a_phrase_repeated_three_times_and_counts_it():
    segments = [Segment(0.0, 5.0, "待って待って待って待って、行くぞ"), Segment(6.0, 8.0, "そうだね、そうだね")]
    kept, dropped, shortened = asr.filter_hallucinations(segments)
    assert [s.text for s in kept] == ["待って、行くぞ", "そうだね、そうだね"]
    assert (dropped, shortened) == (0, 1)


@pytest.mark.parametrize(
    "text",
    [
        "1000年前の話だ", "2000円", "121212", "1,000,000,000円", "1，000，000，000円",
        "いいいい加減にしろ", "いいいいいい", "ドドドド", "ーーー", "……",
    ],
)
def test_filter_keeps_digit_and_single_character_runs(text):
    segments = [Segment(0.0, 2.0, text)]
    assert asr.filter_hallucinations(segments) == (segments, 0, 0)


@pytest.mark.parametrize(
    "text, collapsed",
    [
        ("ありがとうありがとうありがとう", "ありがとう"),
        ("はははそうだはははそうだはははそうだ", "はははそうだ"),  # starts with a single-character run
        ("100円100円100円", "100円"),
    ],
)
def test_filter_collapses_repeated_phrases_that_contain_runs_or_digits(text, collapsed):
    kept, _, shortened = asr.filter_hallucinations([Segment(0.0, 2.0, text)])
    assert ([s.text for s in kept], shortened) == ([collapsed], 1)


def test_filter_drops_the_same_text_right_after_the_previous_segment_only():
    segments = [
        Segment(0.0, 2.0, "行くぞ！"),
        Segment(3.0, 4.0, "行くぞ"),  # same text, 1 s later: dropped
        Segment(10.0, 11.0, "行くぞ"),  # same text, 6 s later: kept
    ]
    kept, dropped, shortened = asr.filter_hallucinations(segments)
    assert kept == [segments[0], segments[2]]
    assert (dropped, shortened) == (1, 0)


def test_filter_drops_known_outro_hallucinations():
    segments = [Segment(0.0, 2.0, "ありがとう"), Segment(20.0, 22.0, "ご視聴ありがとうございました。"), Segment(30.0, 31.0, "チャンネル登録")]
    kept, dropped, _ = asr.filter_hallucinations(segments)
    assert kept == [segments[0]]
    assert dropped == 2


def test_filter_leaves_vocalizations_alone():
    shouts = [Segment(0.0, 1.0, "ははは", "vocalization"), Segment(1.5, 2.5, "くっ", "vocalization"), Segment(3.0, 4.0, "くっ", "vocalization")]
    assert asr.filter_hallucinations(shouts) == (shouts, 0, 0)


def test_transcribe_filters_segments_and_records_the_counts(monkeypatch):
    found = [Segment(1.0, 2.0, "行くぞ行くぞ行くぞ"), Segment(2.5, 3.0, "行くぞ"), Segment(3.5, 4.0, "チャンネル登録")]
    step, context, _ = run_transcribe(monkeypatch, lambda *a: found)
    result = step().run(context)
    assert result.segments == [Segment(1.0, 2.0, "行くぞ")]
    assert (result.asr_stats.dropped_segments, result.asr_stats.shortened_segments) == (2, 1)


def run_with_fake_whisper(monkeypatch, backend, batch_size, fits):
    """Transcribe with a fake model that runs out of GPU memory above batch size `fits`.

    Returns the context to run and a log of model loads, decoded batch sizes and emptied caches.
    """
    events = fake_torch(monkeypatch, available=True)
    sys.modules["torch"].version = types.SimpleNamespace(hip=None)

    def decode(size):
        events.append(size)
        if size > fits:
            raise OutOfMemoryError("CUDA out of memory")

    def transformers_model(inputs, batch_size, **kwargs):
        decode(batch_size)
        return [{"chunks": [{"timestamp": (0.0, 1.0), "text": "a"}]} for _ in inputs]

    def load(config, device):
        events.append("load")
        return transformers_model

    seen = fake_batched_pipeline(monkeypatch, [(1.0, 2.0, "a")])
    batched = sys.modules["faster_whisper"].BatchedInferencePipeline
    model = sys.modules["faster_whisper"].WhisperModel
    in_batches, span_loop = batched.transcribe, model.transcribe

    def transcribe_batched(self, audio, **kwargs):
        decode(kwargs["batch_size"])
        return in_batches(self, audio, **kwargs)

    def transcribe_span(self, audio, **kwargs):
        decode(1)
        return span_loop(self, audio, **kwargs)

    monkeypatch.setattr(batched, "transcribe", transcribe_batched)
    monkeypatch.setattr(model, "transcribe", transcribe_span)
    monkeypatch.setitem(sys.modules, "transformers", types.SimpleNamespace(set_seed=lambda seed: None))
    monkeypatch.setattr(asr, "_load_asr", load)
    monkeypatch.setattr(asr, "_read_audio", lambda path: [0.0] * asr.SAMPLE_RATE * 5)
    monkeypatch.setattr(asr, "_speech_spans", lambda audio, config: [(1.0, 4.0)])
    monkeypatch.setattr(asr, "select_device", lambda requested: "cuda")
    config = Config(input_video=Path("a.mp4"), asr_backend=backend, asr_batch_size=batch_size)
    return PipelineContext(config=config, audio_path=Path("a.wav")), events, seen


def test_decoding_out_of_memory_halves_the_batch_size_and_keeps_the_model(monkeypatch, caplog):
    context, events, _ = run_with_fake_whisper(monkeypatch, "transformers", batch_size=8, fits=2)
    result = asr.Transcribe().run(context)
    assert events == ["load", 8, "empty", 4, "empty", 2, "empty"]
    assert result.segments == [Segment(1.0, 2.0, "a")]
    assert result.asr_stats.batch_size_used == 2
    (warning,) = [record for record in caplog.records if record.levelno == logging.WARNING]
    assert "batch size 2" in warning.getMessage()


def test_ct2_out_of_memory_falls_back_from_the_batched_pipeline_to_the_span_loop(monkeypatch):
    context, events, seen = run_with_fake_whisper(monkeypatch, "ctranslate2", batch_size=4, fits=1)
    result = asr.Transcribe().run(context)
    assert [e for e in events if e != "empty"] == [4, 2, 1]
    assert len(seen["calls"]) == 1  # the span loop ran
    assert result.asr_stats.batch_size_used == 1


UNSORTED_SPANS = [(0.0, 2.0), (5.0, 10.0), (12.0, 15.0)]  # 2 s, 5 s and 3 s long
UNSORTED_SEGMENTS = [Segment(0.0, 1.0, "2"), Segment(5.0, 6.0, "5"), Segment(12.0, 13.0, "3")]


def length_tagging_whisper(log, fails_above=None):
    """A fake pipeline that answers each window with its length in seconds as the text."""

    def whisper(inputs, batch_size, **kwargs):
        # Like the real pipeline, take "raw" and "sampling_rate" out of the caller's dicts.
        seconds = [len(window.pop("raw")) // asr.SAMPLE_RATE for window in inputs]
        for window in inputs:
            window.pop("sampling_rate")
        log.append((batch_size, seconds))
        if fails_above and batch_size > fails_above:
            raise OutOfMemoryError("CUDA out of memory")
        return [{"chunks": [{"timestamp": (0.0, 1.0), "text": str(n)}]} for n in seconds]

    return whisper


def test_transcribe_gives_windows_to_the_pipeline_longest_first(monkeypatch):
    fake_torch(monkeypatch, available=False)
    log = []
    config = Config(input_video=Path("a.mp4"), asr_batch_size=3)
    asr._transcribe(length_tagging_whisper(log), [0.0] * asr.SAMPLE_RATE * 16, UNSORTED_SPANS, config)
    assert log == [(3, [5, 3, 2])]


def test_transcribe_returns_segments_in_time_order_for_unsorted_windows(monkeypatch):
    fake_torch(monkeypatch, available=False)
    config = Config(input_video=Path("a.mp4"), asr_batch_size=3)
    segments = asr._transcribe(length_tagging_whisper([]), [0.0] * asr.SAMPLE_RATE * 16, UNSORTED_SPANS, config)
    assert segments == UNSORTED_SEGMENTS


def test_transcribe_keeps_time_order_of_equally_long_windows_and_word_groups(monkeypatch):
    fake_torch(monkeypatch, available=False)
    log = []
    config = Config(input_video=Path("a.mp4"), asr_batch_size=2, asr_split_at_gaps=True)
    spans = [(0.0, 3.0), (4.0, 7.0), (8.0, 9.0)]
    segments = asr._transcribe(length_tagging_whisper(log), [0.0] * asr.SAMPLE_RATE * 10, spans, config)
    assert log == [(2, [3, 3, 1])]
    assert [(s.start, s.text) for s in segments] == [(0.0, "3"), (4.0, "3"), (8.0, "1")]


def test_decode_counts_are_the_same_for_unsorted_windows(monkeypatch):
    fake_torch(monkeypatch, available=False)

    class Whisper:
        model = types.SimpleNamespace(_need_fallback=lambda *args: (False, False))
        inner = staticmethod(length_tagging_whisper([]))

        def __call__(self, inputs, batch_size, **kwargs):
            for index in range(len(inputs)):
                self.model._need_fallback(None, None, index, None, None, 1, 0.0)
            return self.inner(inputs, batch_size, **kwargs)

    whisper = Whisper()
    asr._count_decoding(whisper)
    whisper.decode_counts.windows = 99  # a stale count of an earlier attempt
    config = Config(input_video=Path("a.mp4"), asr_batch_size=3)
    segments = asr._transcribe(whisper, [0.0] * asr.SAMPLE_RATE * 16, UNSORTED_SPANS, config)
    assert segments == UNSORTED_SEGMENTS
    assert whisper.decode_counts == DecodeCounts(windows=3, attempts=1, fallback_windows=0)


def test_out_of_memory_retry_with_unsorted_windows_reuses_the_order_and_restores_time_order(monkeypatch):
    context, _, _ = run_with_fake_whisper(monkeypatch, "transformers", batch_size=4, fits=1)
    log = []
    monkeypatch.setattr(asr, "_load_asr", lambda config, device: length_tagging_whisper(log, fails_above=2))
    monkeypatch.setattr(asr, "_read_audio", lambda path: [0.0] * asr.SAMPLE_RATE * 16)
    monkeypatch.setattr(asr, "_speech_spans", lambda audio, config: UNSORTED_SPANS)
    result = asr.Transcribe().run(context)
    assert log == [(4, [5, 3, 2]), (2, [5, 3, 2])]
    assert result.segments == UNSORTED_SEGMENTS
    assert result.asr_stats.batch_size_used == 2


def test_ct2_batches_unsorted_spans_longest_first_and_returns_time_order(monkeypatch):
    config = Config(input_video=Path("a.mp4"), asr_batch_size=4)
    # What the pipeline yields for the windows it was given: in its own batch order.
    seen = fake_batched_pipeline(monkeypatch, [(5.5, 6.0, "5"), (12.5, 13.0, "3"), (0.5, 1.0, "2")])
    segments = asr._transcribe_ct2(asr._load_ct2(config, "cpu"), [0.0] * asr.SAMPLE_RATE * 16, UNSORTED_SPANS, config)
    (_, kwargs), = seen["batched"]
    assert kwargs["clip_timestamps"] == [
        {"start": 5.0, "end": 10.0}, {"start": 12.0, "end": 15.0}, {"start": 0.0, "end": 2.0}
    ]
    assert [(s.start, s.text) for s in segments] == [(0.5, "2"), (5.5, "5"), (12.5, "3")]


@pytest.mark.parametrize("backend", ["transformers", "ctranslate2"])
def test_transcribe_seeds_the_backend_before_decoding(monkeypatch, backend):
    context, events, _ = run_with_fake_whisper(monkeypatch, backend, batch_size=1, fits=1)
    module, name = ("ctranslate2", "set_random_seed") if backend == "ctranslate2" else ("transformers", "set_seed")
    monkeypatch.setattr(sys.modules[module], name, lambda seed: events.append(("seed", seed)))
    asr.Transcribe().run(context)
    assert [e for e in events if e not in ("load", "empty")] == [("seed", asr.ASR_SEED), 1]


@pytest.mark.parametrize("backend", ["transformers", "ctranslate2"])
def test_transcribe_times_load_and_decode_with_retries_separately(monkeypatch, backend):
    context, _, _ = run_with_fake_whisper(monkeypatch, backend, batch_size=4, fits=1)
    now = [0.0]
    monkeypatch.setattr(asr, "time", types.SimpleNamespace(perf_counter=lambda: now[0]))
    # Each call moves the clock; the decoder runs three times (batch sizes 4, 2, 1).
    costs = {"_speech_spans": 100, "_load_asr": 5, "_load_ct2": 5, "_transcribe": 2, "_transcribe_ct2": 2, "release_gpu_memory": 100}
    for name, cost in costs.items():

        def timed(*args, real=getattr(asr, name), cost=cost):
            now[0] += cost
            return real(*args)

        monkeypatch.setattr(asr, name, timed)
    stats = asr.Transcribe().run(context).asr_stats
    assert (stats.load_seconds, stats.decode_seconds) == (5, 6)


def test_out_of_memory_at_batch_size_one_raises_the_memory_error(monkeypatch):
    context, events, _ = run_with_fake_whisper(monkeypatch, "transformers", batch_size=4, fits=0)
    with pytest.raises(GpuMemoryError, match="batch size 4"):
        asr.Transcribe().run(context)
    assert [e for e in events if e != "empty"] == ["load", 4, 2, 1]


def test_out_of_memory_while_loading_is_not_retried(monkeypatch):
    context, events, _ = run_with_fake_whisper(monkeypatch, "transformers", batch_size=8, fits=8)

    def load(config, device):
        events.append("load")
        raise OutOfMemoryError("CUDA out of memory")

    monkeypatch.setattr(asr, "_load_asr", load)
    with pytest.raises(GpuMemoryError, match="batch size 8") as caught:
        asr.Transcribe().run(context)
    assert events == ["load", "empty"]
    message = str(caught.value)
    assert "--preset fast" in message and "free GPU memory" in message
    assert "--asr-batch-size" not in message and "--asr-beams" not in message


@pytest.mark.parametrize(
    "spans, merged",
    [
        # A window of exactly 30 s, gaps included, is allowed.
        ([(10.1, 20.0), (21.0, 40.1)], [(10.1, 40.1)]),
        ([(10.0, 20.0), (21.0, 40.1)], [(10.0, 20.0), (21.0, 40.1)]),
        # The cap counts from the first start, so a chain of close spans is split.
        ([(0.0, 10.0), (11.0, 20.0), (21.0, 31.0), (32.0, 33.0)], [(0.0, 20.0), (21.0, 33.0)]),
    ],
)
def test_merge_spans_keeps_windows_within_the_cap(spans, merged):
    assert asr.merge_spans(spans, max_gap=2.0) == merged


def test_merge_spans_joins_only_gaps_up_to_the_threshold():
    spans = [(1.0, 4.1), (4.4, 6.0), (6.4, 7.0)]
    assert asr.merge_spans(spans, max_gap=0.3) == [(1.0, 6.0), (6.4, 7.0)]


def test_merge_spans_is_off_with_a_gap_of_zero():
    spans = [(1.0, 2.0), (2.0, 3.0), (3.5, 4.0)]
    assert asr.merge_spans(spans, max_gap=0) == spans


@pytest.mark.parametrize(
    "times, snapped",
    [
        ((3.5, 5.0), (4.0, 5.0)),  # start in a gap
        ((2.0, 3.5), (2.0, 3.0)),  # end in a gap
        ((3.5, 6.5), (4.0, 6.0)),  # both
        ((1.5, 5.0), (1.5, 5.0)),  # inside speech, across a gap
        ((3.2, 3.8), (3.2, 3.8)),  # entirely in one gap: no speech to snap to
    ],
)
def test_snap_to_spans_moves_edges_out_of_gaps(times, snapped):
    spans = [(1.0, 3.0), (4.0, 6.0), (7.0, 9.0)]
    assert asr.snap_to_spans([Segment(*times, "x")], spans) == [Segment(*snapped, "x")]


def worded(*words, text, kind="speech"):
    """A segment from (start, end, text) words, timed by the first and last one."""
    words = tuple(Word(*word) for word in words)
    return Segment(words[0].start, words[-1].end, text, kind, words)


def ct2_words(*words):
    """Words as faster-whisper returns them."""
    return [types.SimpleNamespace(start=s, end=e, word=w) for s, e, w in words]


@pytest.mark.parametrize("split", [False, True])
def test_transformers_requests_word_timestamps_only_to_split_at_gaps(monkeypatch, split):
    fake_torch(monkeypatch, available=False)
    seen = {}

    def fake_asr(inputs, **kwargs):
        seen.update(kwargs)
        return [{"chunks": [{"timestamp": (0.0, 1.0), "text": " a"}]}]

    config = Config(input_video=Path("a.mp4"), **({"asr_split_at_gaps": True} if split else {}))
    segments = asr._transcribe(fake_asr, [0.0] * asr.SAMPLE_RATE * 5, [(1.0, 4.0)], config)
    assert seen["return_timestamps"] == ("word" if split else True)
    assert segments == [Segment(1.0, 2.0, "a", words=(Word(1.0, 2.0, " a"),) if split else ())]


def test_transformers_words_form_segments_in_video_time(monkeypatch):
    """The pipeline returns single words; segments end after a sentence and at a pause of half a second."""
    fake_torch(monkeypatch, available=False)
    words = [
        (0.0, 0.5, " One."),
        (0.5, 1.0, " two"),
        (1.25, 2.0, " three"),
        (2.5, 3.0, " four"),
        (3.0, None, " five"),
    ]

    def fake_asr(inputs, **kwargs):
        return [{"chunks": [{"timestamp": (s, e), "text": t} for s, e, t in words]}]

    config = Config(input_video=Path("a.mp4"), asr_split_at_gaps=True)
    segments = asr._transcribe(fake_asr, [0.0] * asr.SAMPLE_RATE * 15, [(10.0, 14.0)], config)
    assert segments == [
        Segment(10.0, 10.5, "One.", words=(Word(10.0, 10.5, " One."),)),
        Segment(10.5, 12.0, "two three", words=(Word(10.5, 11.0, " two"), Word(11.25, 12.0, " three"))),
        Segment(12.5, 14.0, "four five", words=(Word(12.5, 13.0, " four"), Word(13.0, 14.0, " five"))),
    ]


@pytest.mark.parametrize("batch_size", [1, 4])
def test_ct2_does_not_request_word_timestamps_by_default(monkeypatch, batch_size):
    seen = fake_batched_pipeline(monkeypatch, [(10.0, 11.0, "a")])
    config = Config(input_video=Path("a.mp4"), asr_batch_size=batch_size)
    segments = asr._transcribe_ct2(asr._load_ct2(config, "cpu"), [0.0] * asr.SAMPLE_RATE * 30, [(10.0, 16.0)], config)
    (_, kwargs), = seen["batched"] or seen["calls"]
    assert "word_timestamps" not in kwargs
    assert [segment.words for segment in segments] == [()]


def test_ct2_span_loop_fills_words_in_video_time(monkeypatch):
    words = ct2_words((0.5, 1.0, " a"), (1.0, 7.0, " b"))
    seen = fake_faster_whisper(monkeypatch, [(0.5, 7.0, " a b", words)])
    config = Config(input_video=Path("a.mp4"), asr_batch_size=1, asr_split_at_gaps=True)
    segments = asr._transcribe_ct2(asr._load_ct2(config, "cpu"), [0.0] * asr.SAMPLE_RATE * 30, [(10.0, 16.0)], config)
    assert seen["calls"][0][1]["word_timestamps"] is True
    assert segments == [Segment(10.5, 16.0, "a b", words=(Word(10.5, 11.0, " a"), Word(11.0, 16.0, " b")))]


def test_ct2_batched_pipeline_fills_words_within_their_span(monkeypatch):
    # The pipeline returns video time; rounding can put a first word just before its span.
    words = ct2_words((90.123, 91.0, " a"), (91.0, 96.0, " b"))
    seen = fake_batched_pipeline(monkeypatch, [(90.123, 96.0, " a b", {"words": words})])
    config = Config(input_video=Path("a.mp4"), asr_batch_size=4, asr_split_at_gaps=True)
    audio = [0.0] * asr.SAMPLE_RATE * 100
    segments = asr._transcribe_ct2(asr._load_ct2(config, "cpu"), audio, [(90.12345, 95.0)], config)
    assert seen["batched"][0][1]["word_timestamps"] is True
    assert segments == [Segment(90.12345, 95.0, "a b", words=(Word(90.12345, 91.0, " a"), Word(91.0, 95.0, " b")))]


@pytest.mark.parametrize("batch_size", [1, 4])
def test_ct2_times_are_plain_floats_with_numpy_word_times(monkeypatch, batch_size):
    """faster-whisper returns numpy times with word timestamps; counts made from them cannot be written as JSON."""
    np = pytest.importorskip("numpy")
    start, end = np.float64(10.5), np.float64(11.5)
    words = ct2_words((start, end, " a"))
    if batch_size == 1:
        fake_faster_whisper(monkeypatch, [(start - 10, end - 10, "a", words)])
    else:
        fake_batched_pipeline(monkeypatch, [(start, end, "a", {"words": words})])
    config = Config(input_video=Path("a.mp4"), asr_batch_size=batch_size, asr_split_at_gaps=True)
    audio = [0.0] * asr.SAMPLE_RATE * 30
    (segment,) = asr._transcribe_ct2(asr._load_ct2(config, "cpu"), audio, [(10.0, 16.0)], config)
    (word,) = segment.words
    assert [type(time) for time in (segment.start, segment.end, word.start, word.end)] == [float] * 4


@pytest.mark.parametrize(
    "words, kept",
    [
        # The removed copies take their words along; a word reaching past the kept copy is cut.
        (
            [(0.0, 1.0, " はい"), (1.0, 2.0, "どうぞ"), (2.0, 3.0, "どうぞ"), (3.0, 4.0, "どうぞね")],
            (Word(0.0, 1.0, "はい"), Word(1.0, 2.0, "どうぞ"), Word(3.0, 4.0, "ね")),
        ),
        ([(0.0, 4.0, "something else")], ()),  # words that do not spell the text cannot be cut
    ],
)
def test_filter_keeps_words_in_step_with_a_collapsed_text(words, kept):
    segment = Segment(0.0, 4.0, "はいどうぞどうぞどうぞね", words=tuple(Word(*word) for word in words))
    (result,), _, shortened = asr.filter_hallucinations([segment])
    assert (result.text, shortened) == ("はいどうぞね", 1)
    assert result.words == kept


def test_split_at_gaps_splits_a_segment_across_one_gap():
    before = (1.5, 2.0, " Hello"), (2.0, 2.8, " there")
    after = (4.2, 4.8, " good"), (4.8, 5.5, " bye")
    segment = worded(*before, *after, text="Hello there good bye")
    assert asr.split_at_gaps([segment], [(1.0, 3.0), (4.0, 6.0)]) == [
        worded(*before, text="Hello there"),
        worded(*after, text="good bye"),
    ]


def test_split_at_gaps_splits_across_several_gaps_by_word_midpoint():
    # The gap middles are 3.5 and 6.5; a word centred on one goes after it.
    first = (1.0, 2.0, " a"), (2.8, 3.4, " b")
    second = (3.4, 4.4, " c"), (5.0, 6.0, " d")
    third = ((6.25, 6.75, " e"),)
    segment = worded(*first, *second, *third, text="a b c d e")
    assert asr.split_at_gaps([segment], [(1.0, 3.0), (4.0, 6.0), (7.0, 9.0)]) == [
        worded(*first, text="a b"),
        worded(*second, text="c d"),
        worded(*third, text="e"),
    ]


def test_split_at_gaps_keeps_segments_that_cross_no_gap():
    segments = [
        worded((1.2, 1.8, " one"), (2.0, 2.5, " span"), text="one span"),
        worded((2.5, 2.9, " touching"), (3.1, 3.5, " spans"), text="touching spans"),
        Segment(4.0, 8.0, "no words"),
        # Only the segment's own end reaches into the gap, all words are before it.
        Segment(4.0, 6.0, "early", words=(Word(4.0, 4.5, "early"),)),
    ]
    assert asr.split_at_gaps(segments, [(1.0, 3.0), (3.0, 5.0), (7.0, 9.0)]) == segments


def test_split_at_gaps_joins_japanese_words_without_spaces_and_classifies_each_part():
    shout = (1.0, 1.5, "うわ"), (1.5, 2.0, "あ")
    speech = (4.0, 4.5, "早く"), (4.5, 5.5, "逃げろ")
    segment = worded(*shout, *speech, text="うわあ早く逃げろ")
    assert asr.split_at_gaps([segment], [(1.0, 3.0), (4.0, 6.0)]) == [
        worded(*shout, text="うわあ", kind="vocalization"),
        worded(*speech, text="早く逃げろ"),
    ]


def test_transcribe_snaps_segments_to_the_unmerged_spans_outside_the_skip_ranges(monkeypatch):
    # Merged and cut by the skip range, the windows are (1, 3) and (6, 12).
    found = [Segment(6.0, 9.5, "a"), Segment(9.5, 11.0, "b")]
    step, context, _ = run_transcribe(monkeypatch, lambda *a: found)
    monkeypatch.setattr(asr, "_speech_spans", lambda audio, config: [(1.0, 4.0), (5.0, 5.8), (6.5, 9.0), (10.0, 12.0)])
    result = step().run(replace(context, skip_ranges=[SkipRange(3, 6, "opening", "manual")]))
    assert result.segments == [Segment(6.5, 9.0, "a"), Segment(10.0, 11.0, "b")]


@pytest.mark.parametrize("split", [False, True])
def test_transcribe_splits_at_gaps_before_snapping_only_with_the_flag(monkeypatch, split):
    before = (2.0, 3.0, " a"), (3.5, 4.4, " b")  # the last word reaches into the gap from 4 to 5
    after = ((5.5, 7.0, " c"),)
    found = worded(*before, *after, text="a b c")
    step, context, _ = run_transcribe(monkeypatch, lambda *a: [found])
    monkeypatch.setattr(asr, "_speech_spans", lambda audio, config: [(1.0, 4.0), (5.0, 8.0)])
    config = Config(input_video=Path("a.mp4"), asr_split_at_gaps=split)
    result = step().run(replace(context, config=config))
    first = replace(worded(*before, text="a b"), end=4.0)
    assert result.segments == ([first, worded(*after, text="c")] if split else [found])


def test_transcribe_does_not_call_the_splitter_by_default(monkeypatch):
    def unexpected(*args):
        raise AssertionError("split_at_gaps called without asr_split_at_gaps")

    monkeypatch.setattr(asr, "split_at_gaps", unexpected)
    step, context, _ = run_transcribe(monkeypatch, lambda *a: [Segment(1.0, 2.0, "x")])
    assert step().run(context).segments == [Segment(1.0, 2.0, "x")]


def test_transcribe_cuts_the_skip_ranges_out_of_merged_windows(monkeypatch):
    decoded = []
    step, context, _ = run_transcribe(monkeypatch, lambda model, audio, spans, config: decoded.extend(spans) or [])
    monkeypatch.setattr(asr, "_speech_spans", lambda audio, config: [(1.0, 4.0), (5.0, 9.0), (10.0, 12.0)])
    config = Config(input_video=Path("a.mp4"), vad_merge_gap_s=1.0)
    result = step().run(replace(context, config=config, skip_ranges=[SkipRange(3, 6, "opening", "manual")]))
    assert decoded == [(1.0, 3.0), (6.0, 12.0)]
    assert result.asr_stats.vad_spans == decoded


def word_timestamp_kwargs(kwargs):
    """What the transformers pipeline passes to generate for word timestamps: two windows, the second half as long."""
    torch = pytest.importorskip("torch")
    mask = torch.ones(2, 3000, dtype=torch.long)
    mask[1, 1500:] = 0
    return {
        **kwargs,
        "return_token_timestamps": True,
        "return_segments": True,
        "attention_mask": mask,
        "temperature": (0.0, 0.2),
        "logprob_threshold": -1.0,
        "no_speech_threshold": None,
        "compression_ratio_threshold": None,
    }


def retry_first_window_only(model):
    """The temperature fallback as Whisper runs it: window 0 fails its check at temperature 0 and is decoded again."""
    check = model._need_fallback
    model._need_fallback = lambda seq, outs, i, *rest: (i == 0 and rest[-1] == 0, check(seq, outs, i, *rest)[1])


def test_word_timestamps_survive_a_retry_of_part_of_a_batch(monkeypatch, caplog):
    """The retry decodes one window while num_frames still lists both: transformers used to fail with IndexError."""
    torch = pytest.importorskip("torch")
    model, features, kwargs = load_tiny_whisper(monkeypatch)
    model.generation_config.alignment_heads = [[0, 0]]
    retry_first_window_only(model)
    with torch.inference_mode(), caplog.at_level(logging.WARNING):
        result = model.generate(features, **word_timestamp_kwargs(kwargs))
    assert result["sequences"].shape[0] == 2
    assert len(result["segments"]) == 2
    assert "Word timestamps of 1 retried window(s) are taken without the window lengths" in caplog.text


def test_word_timestamps_of_a_batch_without_retry_get_the_window_lengths(monkeypatch, caplog):
    torch = pytest.importorskip("torch")
    seen = []

    def spy(model):
        extract = model._extract_token_timestamps

        def spied(outputs, heads, **kwargs):
            seen.append(kwargs["num_frames"].tolist())
            return extract(outputs, heads, **kwargs)

        model._extract_token_timestamps = spied

    model, features, kwargs = load_tiny_whisper(monkeypatch, configure=spy)
    model.generation_config.alignment_heads = [[0, 0]]
    with torch.inference_mode(), caplog.at_level(logging.WARNING):
        result = model.generate(features, **word_timestamp_kwargs(kwargs))
    assert seen[0] == [3000, 1500]  # later loops of the long-form decoding start further in; all still list both windows
    assert all(len(frames) == 2 for frames in seen)
    assert len(result["segments"]) == 2
    assert "Word timestamps" not in caplog.text


def test_word_timestamps_are_skipped_with_a_reason_when_the_extraction_fails(monkeypatch, caplog):
    """An empty generate output reaches the extraction as a batch it cannot index: no crash, zero timestamps."""
    torch = pytest.importorskip("torch")

    def failing(model):
        def extract(outputs, heads, **kwargs):
            raise IndexError("index 0 is out of bounds for dimension 0 with size 0")

        model._extract_token_timestamps = extract

    model, features, kwargs = load_tiny_whisper(monkeypatch, configure=failing)
    model.generation_config.alignment_heads = [[0, 0]]
    with torch.inference_mode(), caplog.at_level(logging.WARNING):
        result = model.generate(features, **word_timestamp_kwargs(kwargs))
    assert result["sequences"].shape[0] == 2
    assert "Word timestamps skipped for" in caplog.text
    assert "index 0 is out of bounds" in caplog.text


def test_word_timestamps_of_an_empty_batch_are_empty_and_logged(monkeypatch, caplog):
    torch = pytest.importorskip("torch")

    def explode(*args, **kwargs):
        raise AssertionError("an empty batch must not reach transformers")

    guarded = asr._guard_token_timestamps(explode)
    outputs = types.SimpleNamespace(sequences=torch.zeros((0, 7), dtype=torch.long))
    with caplog.at_level(logging.WARNING):
        timestamps = guarded(outputs, [[0, 0]], num_frames=torch.tensor([]), num_input_ids=4)
    assert timestamps.shape == (0, 7)
    assert "returned no window" in caplog.text


def guarded_extraction(monkeypatch, error):
    """The guard around an extraction that raises `error`, with a stand-in torch; also returns the batch it is called on."""
    fake_torch(monkeypatch, available=False)
    sys.modules["torch"].float32 = "float32"
    sys.modules["torch"].zeros = lambda shape, dtype: ("zeros", tuple(shape), dtype)

    def extract(*args, **kwargs):
        raise error

    outputs = types.SimpleNamespace(sequences=types.SimpleNamespace(shape=(2, 7)))
    return asr._guard_token_timestamps(extract), outputs


@pytest.mark.parametrize(
    "error",
    [OutOfMemoryError("CUDA out of memory. Tried to allocate 2.00 GiB"), RuntimeError("CUDA out of memory (HIP)")],
    ids=["OutOfMemoryError", "RuntimeError out of memory"],
)
def test_a_gpu_out_of_memory_in_the_token_timestamp_extraction_is_not_swallowed(monkeypatch, caplog, error):
    guarded, outputs = guarded_extraction(monkeypatch, error)
    with caplog.at_level(logging.WARNING), pytest.raises(RuntimeError) as caught:
        guarded(outputs, [[0, 0]], num_frames=None)
    assert caught.value is error
    assert "Word timestamps skipped" not in caplog.text


def test_an_index_error_in_the_token_timestamp_extraction_still_gives_zero_timestamps(monkeypatch, caplog):
    guarded, outputs = guarded_extraction(monkeypatch, IndexError("index 0 is out of bounds for dimension 0 with size 0"))
    with caplog.at_level(logging.WARNING):
        timestamps = guarded(outputs, [[0, 0]], num_frames=None)
    assert timestamps == ("zeros", (2, 7), "float32")
    assert "Word timestamps skipped for 2 window(s)" in caplog.text
    assert "index 0 is out of bounds" in caplog.text


def test_an_out_of_memory_in_the_token_timestamp_extraction_lowers_the_batch_size(monkeypatch):
    sizes = []

    def transcribe(model, audio, spans, config):
        sizes.append(config.asr_batch_size)
        guarded, outputs = guarded_extraction(monkeypatch, OutOfMemoryError("CUDA out of memory"))
        if config.asr_batch_size <= 2:  # only batches above 2 run out of memory in the extraction
            return [Segment(1.0, 2.0, "x")]
        return guarded(outputs, [[0, 0]], num_frames=None)

    config = Config(input_video=Path("a.mp4"), asr_batch_size=8)
    monkeypatch.setattr(asr, "_empty_gpu_cache", lambda: None)
    segments, batch_size = asr._decode_with_fallback(transcribe, None, None, [(1.0, 2.0)], config)
    assert sizes == [8, 4, 2]
    assert batch_size == 2
    assert segments == [Segment(1.0, 2.0, "x")]


def test_a_window_without_audio_is_not_given_to_the_pipeline(monkeypatch, caplog):
    fake_torch(monkeypatch, available=False)
    log = []
    config = Config(input_video=Path("a.mp4"), asr_batch_size=3, asr_split_at_gaps=True)
    spans = [(1.0, 1.0), (2.0, 4.0), (6.0, 6.0)]

    def whisper(inputs, batch_size, **kwargs):
        assert all(len(window["raw"]) for window in inputs), "an empty window reached Whisper"
        return length_tagging_whisper(log)(inputs, batch_size, **kwargs)

    with caplog.at_level(logging.WARNING):
        segments = asr._transcribe(whisper, [0.0] * asr.SAMPLE_RATE * 8, spans, config)
    assert log == [(3, [2])]
    assert [(s.start, s.text) for s in segments] == [(2.0, "2")]
    assert caplog.text.count("has no audio") == 2


def test_only_empty_windows_return_no_segments_without_calling_the_pipeline(monkeypatch):
    fake_torch(monkeypatch, available=False)

    def whisper(*args, **kwargs):
        raise AssertionError("no window to decode")

    config = Config(input_video=Path("a.mp4"), asr_split_at_gaps=True)
    assert asr._transcribe(whisper, [0.0] * asr.SAMPLE_RATE, [(1.0, 1.0)], config) == []


def word_timestamp_generate(model, features, kwargs):
    """generate as the pipeline calls it for word timestamps, returning the dict with everything it keeps."""
    torch = pytest.importorskip("torch")
    model.generation_config.alignment_heads = [[0, 0]]
    options = {**word_timestamp_kwargs(kwargs), "return_segments": False, "return_dict_in_generate": True}
    torch.manual_seed(0)  # the temperature fallback samples
    with torch.inference_mode():
        return model.generate(features, num_frames=torch.tensor([3000, 1500]), **options)


def test_word_timestamps_keep_the_encoder_attention_of_every_layer_and_head():
    """The cause of the high VRAM peak: generate returns layers x heads x 1500 x 1500 fp16 values per window.

    The tiny model shows the formula; with it, large-v3 (32 layers, 20 heads) holds 2.7 GiB per window.
    """
    model, features = tiny_whisper()
    config = model.config
    result = word_timestamp_generate(model, features, {"max_new_tokens": 8, "language": "ja", "task": "transcribe"})
    kept = sum(t.numel() * t.element_size() for t in result["encoder_attentions"])
    per_window = config.encoder_layers * config.encoder_attention_heads * 1500 * 1500 * 2
    assert kept == 2 * per_window
    assert 32 * 20 * 1500 * 1500 * 2 / 2**30 == pytest.approx(2.68, abs=0.01)


def test_word_timestamps_leave_the_encoder_attention_out_and_change_nothing_else(monkeypatch):
    torch = pytest.importorskip("torch")
    model, features = tiny_whisper()
    kwargs = {"max_new_tokens": 8, "language": "ja", "task": "transcribe"}
    before = word_timestamp_generate(model, features, kwargs)
    asr._skip_encoder_attentions(model)
    after = word_timestamp_generate(model, features, kwargs)
    assert before["encoder_attentions"] and not after.get("encoder_attentions")
    assert len(after["cross_attentions"]) == len(before["cross_attentions"])  # the timestamps need these
    assert torch.equal(after["sequences"], before["sequences"])
    assert torch.equal(after["token_timestamps"], before["token_timestamps"])


def test_load_asr_keeps_the_encoder_attention_out_of_word_timestamps(monkeypatch):
    """The encoder of the long-form path _load_asr sets up is never asked for its attention."""
    asked = []

    def spy(model):
        forward = model.model.encoder.forward

        def encoder(*args, **kwargs):
            asked.append(kwargs.get("output_attentions"))
            return forward(*args, **kwargs)

        model.model.encoder.forward = encoder

    model, features, kwargs = load_tiny_whisper(monkeypatch, configure=spy)
    result = word_timestamp_generate(model, features, kwargs)
    assert asked and not any(asked)  # the base passes True here
    assert result["token_timestamps"].shape[0] == 2


def test_a_model_without_an_encoder_is_left_as_it_is():
    asr._skip_encoder_attentions(types.SimpleNamespace())
