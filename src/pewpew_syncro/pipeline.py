"""Sequential pipeline over an ordered list of steps."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from functools import partial

from pewpew_syncro.config import Config
from pewpew_syncro.steps.asr import Transcribe, check_asr_model
from pewpew_syncro.steps.base import PipelineContext, Step
from pewpew_syncro.steps.ffmpeg import ExtractAudio, MuxSubtitles
from pewpew_syncro.steps.subtitles import WriteSrt
from pewpew_syncro.steps.suggest import Suggest
from pewpew_syncro.steps.translate import Translate
from pewpew_syncro.tools import check_ffmpeg, check_ollama

Progress = Callable[[int, int, str], None]


class Pipeline:
    """Run steps one after another; each step gets the context the previous one returned.

    Checks run before the first step, so a missing tool fails before any work is done.
    """

    def __init__(self, steps: Iterable[Step], checks: Iterable[Callable[[], object]] = ()):
        self.steps: list[Step] = list(steps)
        self.checks: list[Callable[[], object]] = list(checks)

    def _index(self, name: str) -> int:
        for index, step in enumerate(self.steps):
            if step.name == name:
                return index
        raise ValueError(f"No step named '{name}' in the pipeline.")

    def insert_before(self, name: str, step: Step) -> None:
        self.steps.insert(self._index(name), step)

    def insert_after(self, name: str, step: Step) -> None:
        self.steps.insert(self._index(name) + 1, step)

    def run(self, context: PipelineContext, progress: Progress | None = None) -> PipelineContext:
        for check in self.checks:
            check()
        total = len(self.steps)
        for number, step in enumerate(self.steps, start=1):
            if progress is not None:
                progress(number, total, step.name)
            context = step.run(context)
        return context


def default_pipeline(config: Config) -> Pipeline:
    """Extract audio, transcribe, translate, write the .srt and mux it into an .mkv.

    With a series, name and term suggestions are collected at the end.
    """
    steps: list[Step] = [ExtractAudio(), Transcribe(), Translate(), WriteSrt(), MuxSubtitles()]
    if config.series_id is not None:
        steps.append(Suggest())
    return Pipeline(
        steps,
        checks=[
            check_ffmpeg,
            partial(check_asr_model, config),
            partial(check_ollama, config.ollama_host, config.translation_model),
        ],
    )
