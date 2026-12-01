"""Command line interface."""

from __future__ import annotations

import argparse
from pathlib import Path

from pewpew_syncro.config import Config


def build_parser() -> argparse.ArgumentParser:
    defaults = Config(input_video=Path())
    parser = argparse.ArgumentParser(
        prog="pewpew-syncro",
        description="Transcribe and translate a video into subtitles.",
    )
    parser.add_argument("input_video", type=Path, help="video file to process")
    parser.add_argument("--source-lang", default=defaults.source_lang)
    parser.add_argument("--target-lang", default=defaults.target_lang)
    parser.add_argument("--asr-model", default=defaults.asr_model)
    parser.add_argument("--translation-model", default=defaults.translation_model)
    parser.add_argument("--output-dir", type=Path, default=defaults.output_dir)
    return parser


def config_from_args(args: argparse.Namespace) -> Config:
    return Config(
        input_video=args.input_video,
        source_lang=args.source_lang,
        target_lang=args.target_lang,
        asr_model=args.asr_model,
        translation_model=args.translation_model,
        output_dir=args.output_dir,
    )


def main(argv: list[str] | None = None) -> int:
    config_from_args(build_parser().parse_args(argv))
    return 0
