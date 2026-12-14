from dataclasses import replace
from pathlib import Path

import pytest

from pewpew_syncro import cli
from pewpew_syncro.config import Config
from pewpew_syncro.library import Library
from pewpew_syncro.pipeline import Pipeline, default_pipeline
from pewpew_syncro.separation import SeparateVoiceFailed, SeparationError
from pewpew_syncro.steps.base import PipelineContext, Segment, SeparationStats
from pewpew_syncro.tools import ToolError
from pewpew_syncro.voice_check import VOICE_WARNING
from pewpew_syncro.vocalization import VOCALIZATION
from test_translate import FakeOllama, numbered_translation


class FakeStep:
    def __init__(self, name, calls):
        self.name = name
        self.calls = calls

    def run(self, context):
        self.calls.append(self.name)
        return replace(context, artifacts={**context.artifacts, self.name: Path(self.name)})


def make_context():
    return PipelineContext(Config(input_video=Path("clip.mp4")))


def test_steps_run_in_order_and_share_the_context():
    calls = []
    pipeline = Pipeline([FakeStep(n, calls) for n in "abc"])
    result = pipeline.run(make_context())
    assert calls == ["a", "b", "c"]
    assert list(result.artifacts) == ["a", "b", "c"]


def test_insert_before_and_after():
    calls = []
    pipeline = Pipeline([FakeStep(n, calls) for n in "ab"])
    pipeline.insert_after("a", FakeStep("tts", calls))
    pipeline.insert_before("a", FakeStep("separate", calls))
    pipeline.run(make_context())
    assert calls == ["separate", "a", "tts", "b"]


def test_insert_next_to_unknown_step_fails():
    with pytest.raises(ValueError, match="nope"):
        Pipeline([]).insert_after("nope", FakeStep("x", []))


def test_progress_reports_each_step():
    seen = []
    Pipeline([FakeStep("a", []), FakeStep("b", [])]).run(
        make_context(), lambda number, total, name: seen.append((number, total, name))
    )
    assert seen == [(1, 2, "a"), (2, 2, "b")]


def test_failing_check_stops_before_any_step():
    calls = []

    def missing_tool():
        raise ToolError("no ffmpeg")

    pipeline = Pipeline([FakeStep("a", calls)], checks=[missing_tool])
    with pytest.raises(ToolError):
        pipeline.run(make_context())
    assert calls == []


@pytest.mark.parametrize(
    ("series_id", "after_translate"),
    [(None, ["write_srt", "mux_subtitles"]), (1, ["suggest", "write_srt", "mux_subtitles"])],
)
def test_default_pipeline_step_order(series_id, after_translate):
    config = Config(input_video=Path("clip.mp4"), series_id=series_id, library_path=Path("library.sqlite3"))
    names = [step.name for step in default_pipeline(config).steps]
    assert names == ["extract_audio", "transcribe", "write_source_srt", "translate", *after_translate]


def test_series_run_unloads_the_model_once_after_the_suggestions(monkeypatch, tmp_path):
    fake = FakeOllama(monkeypatch, lambda prompt: "[]" if "JSON list" in prompt else numbered_translation(prompt))
    library = tmp_path / "library.sqlite3"
    config = Config(input_video=Path("clip.mp4"), series_id=Library(library).create_series("Show"), library_path=library)
    steps = [step for step in default_pipeline(config).steps if step.name in ("translate", "suggest")]
    Pipeline(steps).run(PipelineContext(config, segments=[Segment(0, 1, "行こう")]))

    assert [url.rsplit("/", 1)[1] for url, _ in fake.calls] == ["chat", "chat", "generate"]
    assert fake.calls[-1][1]["keep_alive"] == 0


def test_run_writes_the_transcript_and_the_translation(monkeypatch, tmp_path):
    FakeOllama(monkeypatch, numbered_translation)
    segments = [
        Segment(1.0, 3.0, "こんにちは"),
        Segment(4.0, 5.0, "うわあ", VOCALIZATION),
        Segment(12.0, 15.0, "主題歌"),
        Segment(50.0, 53.0, "行こう"),
    ]

    class Recognized:
        name = "transcribe"

        def run(self, context):
            return replace(context, segments=segments)

    config = Config(input_video=Path("clip.mp4"), output_dir=tmp_path / "out", skip_opening=(10, 40))
    pipeline = default_pipeline(config)
    steps = [Recognized() if step.name == "transcribe" else step for step in pipeline.steps]
    Pipeline([step for step in steps if step.name not in ("extract_audio", "mux_subtitles")]).run(
        PipelineContext(config)
    )

    assert (tmp_path / "out" / "clip.ja.srt").read_text(encoding="utf-8") == (
        "1\n00:00:01,000 --> 00:00:03,000\nこんにちは\n\n"
        "2\n00:00:50,000 --> 00:00:53,000\n行こう\n"
    )
    assert (tmp_path / "out" / "clip.de.srt").read_text(encoding="utf-8") == (
        "1\n00:00:01,000 --> 00:00:03,000\nde:こんにちは\n\n"
        "2\n00:00:50,000 --> 00:00:53,000\nde:行こう\n"
    )


def test_default_pipeline_checks_ollama_before_it_frees_vram():
    checks = default_pipeline(Config(input_video=Path("clip.mp4"))).checks
    names = [getattr(check, "func", check).__name__ for check in checks]
    assert names.index("check_ollama") < names.index("free_ollama_vram")


def test_cli_prints_outputs(monkeypatch, tmp_path, capsys):
    video = tmp_path / "clip.mp4"
    video.touch()

    class Finish:
        name = "finish"

        def run(self, context):
            return replace(context, srt_path=Path("a.srt"), output_video=Path("a.mkv"))

    monkeypatch.setattr(cli, "default_pipeline", lambda config: Pipeline([Finish()]))
    assert cli.main([str(video)]) == 0
    out = capsys.readouterr().out
    assert "[1/1] finish" in out
    assert "a.srt" in out and "a.mkv" in out


@pytest.mark.parametrize(
    ("warning", "printed"),
    [(VOICE_WARNING, True), (None, False)],
    ids=["below the threshold", "no warning"],
)
def test_cli_summary_prints_the_voice_warning_and_still_exits_zero(monkeypatch, tmp_path, capsys, warning, printed):
    video = tmp_path / "clip.mp4"
    video.touch()
    stats = SeparationStats(wall_seconds=1.0, voice_rms_in_cues_db=-60.0 if warning else -1.0, voice_warning=warning)

    class Finish:
        name = "finish"

        def run(self, context):
            return replace(context, srt_path=Path("a.srt"), output_video=Path("a.mkv"), separation_stats=stats)

    monkeypatch.setattr(cli, "default_pipeline", lambda config: Pipeline([Finish()]))

    assert cli.main([str(video)]) == 0
    out = capsys.readouterr().out
    assert "Voice separation: " in out
    assert (VOICE_WARNING in out) is printed


def test_cli_reports_expected_error_without_traceback(monkeypatch, tmp_path, capsys):
    video = tmp_path / "clip.mp4"
    video.touch()

    def missing_tool():
        raise ToolError("no ffmpeg")

    monkeypatch.setattr(
        cli, "default_pipeline", lambda config: Pipeline([], checks=[missing_tool])
    )
    assert cli.main([str(video)]) == 1
    err = capsys.readouterr().err
    assert "no ffmpeg" in err and "Traceback" not in err


def test_cli_reports_gpu_out_of_memory_without_traceback(monkeypatch, tmp_path, capsys):
    from pewpew_syncro.steps import asr

    class OutOfMemoryError(RuntimeError):
        """Stands in for torch.OutOfMemoryError, which the code recognises by name."""

    def oom(*args):
        raise OutOfMemoryError("CUDA out of memory")

    video = tmp_path / "clip.mp4"
    video.touch()
    for name, value in {
        "_read_audio": lambda path: "audio", "_speech_spans": lambda audio, config: [(1.0, 4.0)],
        "select_device": lambda requested: "cpu", "_load_asr": lambda config, device: object(),
        "_transcribe": oom, "release_gpu_memory": lambda: None,
    }.items():
        monkeypatch.setattr(asr, name, value)

    class Extract:
        name = "extract_audio"

        def run(self, context):
            return replace(context, audio_path=Path("a.wav"))

    monkeypatch.setattr(cli, "default_pipeline", lambda config: Pipeline([Extract(), asr.Transcribe()]))
    assert cli.main([str(video)]) == 1
    err = capsys.readouterr().err
    assert err.startswith("Error: The GPU ran out of memory in the transcribe step")
    assert "--preset fast" in err and "--asr-beams" not in err
    assert "--asr-batch-size" not in err and "Traceback" not in err


class Write:
    """A step that writes the subtitles and the video, as the mux does."""

    name = "mux_subtitles"

    def run(self, context):
        srt, mkv = context.config.output_dir / "a.srt", context.config.output_dir / "a.mkv"
        srt.parent.mkdir(parents=True, exist_ok=True)
        srt.touch()
        mkv.touch()
        return replace(context, srt_path=srt, output_video=mkv)


class Raises:
    def __init__(self, name):
        self.name = name

    def run(self, context):
        raise SeparationError("worker died")


def test_cli_prints_the_outputs_before_the_error_when_only_the_separation_fails(monkeypatch, tmp_path, capsys):
    video = tmp_path / "clip.mp4"
    video.touch()
    out_dir = tmp_path / "out"
    monkeypatch.setattr(cli, "default_pipeline", lambda config: Pipeline([Write(), Raises("separate_voice")]))

    assert cli.main([str(video), "--output-dir", str(out_dir)]) == 1

    captured = capsys.readouterr()
    assert captured.out.endswith(f"Subtitles: {out_dir / 'a.srt'}\nVideo: {out_dir / 'a.mkv'}\n")
    assert captured.err == "Error: worker died\n"


def test_cli_prints_no_outputs_when_the_failure_comes_before_the_mux(monkeypatch, tmp_path, capsys):
    video = tmp_path / "clip.mp4"
    video.touch()
    monkeypatch.setattr(cli, "default_pipeline", lambda config: Pipeline([Raises("transcribe"), Write()]))

    assert cli.main([str(video), "--output-dir", str(tmp_path / "out")]) == 1

    captured = capsys.readouterr()
    assert "Subtitles:" not in captured.out and "Video:" not in captured.out
    assert captured.err == "Error: worker died\n"


def test_cli_prints_no_outputs_when_the_separation_fails_without_the_files(monkeypatch, tmp_path, capsys):
    video = tmp_path / "clip.mp4"
    video.touch()
    monkeypatch.setattr(cli, "default_pipeline", lambda config: Pipeline([Raises("separate_voice")]))

    assert cli.main([str(video)]) == 1

    captured = capsys.readouterr()
    assert "Subtitles:" not in captured.out
    assert captured.err == "Error: worker died\n"


def test_cli_missing_input_file(tmp_path, capsys):
    assert cli.main([str(tmp_path / "missing.mp4")]) == 1
    assert "not found" in capsys.readouterr().err


def test_a_separation_error_of_the_separation_step_carries_the_context_before_it():
    def fail(context):
        raise SeparationError("worker died")

    class Separate:
        name = "separate_voice"

        def run(self, context):
            return fail(context)

    pipeline = Pipeline([FakeStep("a", []), Separate()])

    with pytest.raises(SeparateVoiceFailed, match="worker died") as raised:
        pipeline.run(make_context())

    assert list(raised.value.context.artifacts) == ["a"]
    assert isinstance(raised.value, SeparationError)


def test_a_separation_error_of_another_step_or_of_a_check_stays_plain():
    class Raises:
        name = "transcribe"

        def run(self, context):
            raise SeparationError("not from the separation step")

    def check():
        raise SeparationError("not installed")

    for pipeline in (Pipeline([Raises()]), Pipeline([FakeStep("a", [])], checks=[check])):
        with pytest.raises(SeparationError) as raised:
            pipeline.run(make_context())
        assert not isinstance(raised.value, SeparateVoiceFailed)
