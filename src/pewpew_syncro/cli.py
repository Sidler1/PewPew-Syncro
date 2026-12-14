"""Command line interface."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from pewpew_syncro import glossary, skip
from pewpew_syncro.config import (
    ASR_BACKENDS,
    DEFAULT_PRESET,
    PRESETS,
    SEPARATION_EXTRAS,
    SEPARATION_MODELS,
    TRANSLATION_CONTEXT_MODES,
    VAD_EXTRAS,
    Config,
)
from pewpew_syncro.library import Library
from pewpew_syncro.pipeline import default_pipeline
from pewpew_syncro.separation import SeparateVoiceFailed, format_stats
from pewpew_syncro.steps.base import PipelineContext
from pewpew_syncro.steps.ffmpeg import FfmpegError
from pewpew_syncro.steps.translate import TranslationError
from pewpew_syncro.tools import ToolError

# Errors with a message meant for the user; anything else shows a traceback.
DEFAULT_LIBRARY = Path("library.sqlite3")

EXPECTED_ERRORS = (ToolError, FfmpegError, TranslationError, ValueError, OSError)


class _Presets(argparse.Action):
    """Take several presets: `presets` holds all of them, `preset` the first."""

    def __call__(self, parser, namespace, values, option_string=None):
        namespace.presets = values
        namespace.preset = values[0]


def add_model_options(parser: argparse.ArgumentParser, several_presets: bool = False) -> None:
    """Add the language and model options shared with the benchmark command.

    With `several_presets` --preset takes one or more names (`args.presets`).
    """
    defaults = Config(input_video=Path())
    parser.add_argument("--source-lang", default=defaults.source_lang)
    parser.add_argument("--target-lang", default=defaults.target_lang)
    many = {"nargs": "+", "action": _Presets, "metavar": "{" + ",".join(sorted(PRESETS)) + "}"} if several_presets else {}
    parser.add_argument(
        "--preset", choices=sorted(PRESETS), default=DEFAULT_PRESET, **many,
        help="model settings" + ("; several run one after the other" if several_presets else "")
        + "; the options below override it (default: %(default)s)",
    )
    parser.add_argument("--asr-model", help="Whisper checkpoint (default: from the preset)")
    parser.add_argument("--asr-beams", type=int, help="Whisper beams, 1 = greedy (default: from the preset)")
    parser.add_argument("--asr-batch-size", type=int, help="speech spans decoded at once (default: from the preset)")
    parser.add_argument("--translation-model", help="Ollama model tag (default: from the preset)")
    parser.add_argument(
        "--translation-context", type=int, default=defaults.translation_context, metavar="N",
        help="earlier lines passed to the translator as context (default: %(default)s)",
    )
    parser.add_argument(
        "--translation-context-mode", choices=TRANSLATION_CONTEXT_MODES, default=defaults.translation_context_mode,
        help="context lines with their translations or source lines only (default: %(default)s)",
    )
    parser.add_argument(
        "--asr-backend", choices=ASR_BACKENDS, default=defaults.asr_backend,
        help="Whisper runtime; ROCm always uses transformers (default: %(default)s)",
    )
    parser.add_argument(
        "--asr-redecode", action="store_true",
        help="ctranslate2 with batch size above 1: decode spans that fail a hallucination guard again one by one",
    )
    parser.add_argument(
        "--asr-split-at-gaps", action="store_true",
        help="decode word timestamps and split segments whose words lie on both sides of a silent gap",
    )
    parser.add_argument(
        "--no-vad", dest="vad", action="store_false",
        help="recognize the whole audio in fixed 30 s windows instead of the speech Silero VAD finds",
    )


def model_options(args: argparse.Namespace) -> dict[str, object]:
    """The Config fields set by add_model_options."""
    return {
        "preset": args.preset,
        "source_lang": args.source_lang,
        "target_lang": args.target_lang,
        "asr_model": args.asr_model,
        "asr_num_beams": args.asr_beams,
        "asr_batch_size": args.asr_batch_size,
        "translation_model": args.translation_model,
        "translation_context": args.translation_context,
        "translation_context_mode": args.translation_context_mode,
        "asr_backend": args.asr_backend,
        "asr_redecode": args.asr_redecode,
        "asr_split_at_gaps": args.asr_split_at_gaps,
        "vad": args.vad,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pewpew-syncro",
        description="Transcribe and translate a video into subtitles.",
    )
    parser.add_argument("input_video", type=Path, nargs="?", help="video file to process")
    add_model_options(parser)
    parser.add_argument(
        "--vad-merge-gap-s", type=float, default=Config(input_video=Path()).vad_merge_gap_s, metavar="S",
        help="recognize speech spans at most S seconds apart as one window of up to 30 s, 0 = off (default: %(default)s)",
    )
    parser.add_argument(
        "--vad-rescue-threshold", type=float, metavar="P",
        help="opt-in second VAD pass at this lower threshold; speech it finds outside the first-pass windows is "
        "decoded with stricter guards (default: off)",
    )
    parser.add_argument(
        "--vad-extra", choices=VAD_EXTRAS,
        help="opt-in extra speech pass: speech this second detector finds on the CPU outside the first-pass windows is "
        "decoded with the rescue guards (default: off)",
    )
    parser.add_argument("--output-dir", type=Path, default=Config(input_video=Path()).output_dir)
    parser.add_argument("--glossary", type=Path, help="file of fixed term translations, one 'ja = de' per line")
    parser.add_argument("--series", help="series of the library whose glossary and character register to use")
    parser.add_argument(
        "--library", type=Path, default=DEFAULT_LIBRARY, help="series library file (default: %(default)s)"
    )
    parser.add_argument(
        "--opening", type=_range, metavar="START-END",
        help="opening to skip in recognition and translation, seconds or mm:ss, e.g. 0-90 or 0:05-1:35",
    )
    parser.add_argument(
        "--ending", type=_range, metavar="START-END", help="ending to skip, same format as --opening"
    )
    parser.add_argument(
        "--separate-voice", action="store_true",
        help="also write the voice and the background of the audio track as two WAV stems (needs a separation extra)",
    )
    parser.add_argument(
        "--separation-extra", choices=SEPARATION_EXTRAS,
        help="extra of the separation environment (default: from the installed torch)",
    )
    parser.add_argument(
        "--separation-model", choices=SEPARATION_MODELS, default=Config(input_video=Path()).separation_model,
        help="model of --separate-voice; bandit-v2-multi needs its weights fetched first, see "
        "`pewpew-syncro-fetch-models --separation-model` (default: %(default)s)",
    )
    parser.add_argument(
        "--import-characters", type=Path, metavar="FILE",
        help="add the characters of a TSV, CSV or JSON file to --series as pending suggestions, then exit",
    )
    return parser


def _range(text: str) -> tuple[float, float]:
    try:
        return skip.parse_range(text)
    except ValueError as err:
        raise argparse.ArgumentTypeError(str(err)) from None


def series_id(library_path: Path, name: str) -> int:
    """The id of the series called `name`."""
    if not library_path.is_file():
        raise FileNotFoundError(f"Series library not found: {library_path}")
    ids = [series["id"] for series in Library(library_path).list_series() if series["name"] == name]
    if len(ids) != 1:
        raise ValueError(f"{'Unknown series' if not ids else 'Several series named'} '{name}' in {library_path}.")
    return ids[0]


def config_from_args(args: argparse.Namespace) -> Config:
    series = {}
    if args.series:
        series = {"series_id": series_id(args.library, args.series), "library_path": args.library}
    return Config(
        input_video=args.input_video,
        output_dir=args.output_dir,
        glossary_path=args.glossary,
        skip_opening=args.opening,
        skip_ending=args.ending,
        vad_merge_gap_s=args.vad_merge_gap_s,
        vad_rescue_threshold=args.vad_rescue_threshold,
        vad_extra=args.vad_extra,
        separate_voice=args.separate_voice,
        separation_extra=args.separation_extra,
        separation_model=args.separation_model,
        **series,
        **model_options(args),
    )


def print_progress(number: int, total: int, name: str) -> None:
    print(f"[{number}/{total}] {name}", flush=True)


def print_outputs(context: PipelineContext) -> None:
    print(f"Subtitles: {context.srt_path}")
    print(f"Video: {context.output_video}")


def import_characters(args: argparse.Namespace) -> None:
    added = Library(args.library).import_characters(series_id(args.library, args.series), args.import_characters)
    print(f"Added {added} character suggestion(s) to '{args.series}'. Confirm or reject them in the web interface.")


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.import_characters:
        if not args.series or args.input_video:
            parser.error("--import-characters needs --series and takes no video")
    elif args.input_video is None:
        parser.error("the input_video argument is required")
    try:
        if args.import_characters:
            import_characters(args)
            return 0
        config = config_from_args(args)
        if not config.input_video.is_file():
            raise FileNotFoundError(f"Input video not found: {config.input_video}")
        if config.glossary_path:
            glossary.load(config.glossary_path)  # fail on a bad file before the slow steps
        context = default_pipeline(config).run(PipelineContext(config), print_progress)
    except SeparateVoiceFailed as err:
        written = err.context  # the subtitles and the video exist before the step
        if all(path is not None and path.is_file() for path in (written.srt_path, written.output_video)):
            print_outputs(written)
        print(f"Error: {err}", file=sys.stderr)
        return 1
    except EXPECTED_ERRORS as err:
        print(f"Error: {err}", file=sys.stderr)
        return 1
    print_outputs(context)
    for kind in ("voice", "background"):
        if kind in context.artifacts:
            print(f"{kind.capitalize()} stem: {context.artifacts[kind]}")
    if context.separation_stats is not None:
        print(f"Voice separation: {format_stats(context.separation_stats)}")
        if context.separation_stats.voice_warning:
            print(f"Warning: {context.separation_stats.voice_warning}")
    for found in context.skip_ranges:
        print(f"Skipped {found.kind}: {found.start:g}-{found.end:g} s ({found.source})")
    return 0
