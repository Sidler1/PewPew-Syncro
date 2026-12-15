"""Sequential pipeline over an ordered list of steps."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import replace
from functools import partial

from pewpew_syncro import skip
from pewpew_syncro.config import Config
from pewpew_syncro.separation import (
    SeparateVoice,
    SeparateVoiceFailed,
    SeparationError,
    check_separation,
)
from pewpew_syncro.steps.asr import Transcribe, check_asr_model
from pewpew_syncro.steps.base import PipelineContext, Step
from pewpew_syncro.steps.ffmpeg import AddBackgroundTrack, ExtractAudio, MuxSubtitles
from pewpew_syncro.steps.sections import detect_chapters, detect_recurring
from pewpew_syncro.steps.subtitles import WriteSourceSrt, WriteSrt
from pewpew_syncro.steps.suggest import Suggest
from pewpew_syncro.steps.translate import Translate, free_ollama_vram
from pewpew_syncro.tools import check_ffmpeg, check_ollama

Progress = Callable[[int, int, str], None]
# Finds the skip ranges of an episode (chapters, audio analysis); see skip.py.
SkipDetector = Callable[[PipelineContext], list[skip.SkipRange]]

# The detectors run once this step is done, because they may need its audio.
DETECT_AFTER = "extract_audio"


class Pipeline:
    """Run steps one after another; each step gets the context the previous one returned.

    Checks run before the first step, so a missing tool fails before any work is done.
    After the audio step (before the first step when there is none) the skip ranges are set: the manual
    ranges of the config plus those of the detectors, the best source per kind (manual > chapter > auto).
    A SeparationError of the `separate_voice` step is raised as SeparateVoiceFailed, with the context before the step.
    """

    def __init__(
        self,
        steps: Iterable[Step],
        checks: Iterable[Callable[[], object]] = (),
        detectors: Iterable[SkipDetector] = (),
    ):
        self.steps: list[Step] = list(steps)
        self.checks: list[Callable[[], object]] = list(checks)
        self.detectors: list[SkipDetector] = list(detectors)

    def _index(self, name: str) -> int:
        for index, step in enumerate(self.steps):
            if step.name == name:
                return index
        raise ValueError(f"No step named '{name}' in the pipeline.")

    def insert_before(self, name: str, step: Step) -> None:
        self.steps.insert(self._index(name), step)

    def insert_after(self, name: str, step: Step) -> None:
        self.steps.insert(self._index(name) + 1, step)

    def _detect_skip_ranges(self, context: PipelineContext) -> PipelineContext:
        config = context.config
        found = skip.manual_ranges(config.skip_opening, config.skip_ending)
        for detect in self.detectors:
            found += detect(context)
        return replace(context, skip_ranges=skip.resolve(found))

    def run(self, context: PipelineContext, progress: Progress | None = None) -> PipelineContext:
        for check in self.checks:
            check()
        detect_first = all(step.name != DETECT_AFTER for step in self.steps)
        if detect_first:
            context = self._detect_skip_ranges(context)
        total = len(self.steps)
        for number, step in enumerate(self.steps, start=1):
            if progress is not None:
                progress(number, total, step.name)
            try:
                context = step.run(context)
            except SeparationError as err:
                if step.name != SeparateVoice.name:
                    raise
                raise SeparateVoiceFailed(str(err), context) from err
            if step.name == DETECT_AFTER:
                context = self._detect_skip_ranges(context)
        return context


def default_pipeline(config: Config, inference_batch_size: int | None = None) -> Pipeline:
    """Extract audio, transcribe, write the transcript, translate, write the .srt and mux it into an .mkv.

    With a series, name and term suggestions are collected right after the translation, while the model is
    still loaded.

    With `separate_voice`, the voice and background stems follow as the last steps (the background is
    remuxed into the .mkv as an extra track), and the check that the
    separation is installed runs before everything else; ASR and VAD still use the original mix.
    `inference_batch_size` is passed to the separation worker; unset, the worker gets no such argument.
    """
    suggest = config.series_id is not None
    steps: list[Step] = [ExtractAudio(), Transcribe(), WriteSourceSrt(), Translate(keep_loaded=suggest)]
    if suggest:
        steps.append(Suggest())
    steps += [WriteSrt(), MuxSubtitles()]
    checks: list[Callable[[], object]] = [
        check_ffmpeg,
        partial(check_asr_model, config),
        partial(check_ollama, config.ollama_host, config.translation_model),
        partial(free_ollama_vram, config.ollama_host, config.translation_model),
    ]
    if config.separate_voice:
        worker_args = [] if inference_batch_size is None else ["--inference-batch-size", str(inference_batch_size)]
        steps += [SeparateVoice(worker_args), AddBackgroundTrack()]
        checks.insert(1, partial(check_separation, config))
    return Pipeline(steps, detectors=[detect_chapters, detect_recurring], checks=checks)
