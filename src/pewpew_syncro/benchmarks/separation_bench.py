"""The separation mode of the bench: excerpts, seam comparison, `separate_clip`, the result and its report block.

`pewpew-syncro-bench --separation` (argument parsing and the run over the clips stay in bench.py) separates each clip with the
step's worker, scores the stems against the cues and prints one block (docs/benchmarks/bench.md).
"""

from __future__ import annotations

import dataclasses
import json
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

from pewpew_syncro.benchmarks import separation_metrics
from pewpew_syncro.benchmarks.report_common import (
    BLOCK_END,
    BLOCK_START,
    ClipInput,
    Crash,
    _commit_lines,
    display_path,
    format_table,
)
from pewpew_syncro.benchmarks.vocal import (
    ANNOTATION_NAME,
    KINDS,
    MATCH_TOLERANCE_S,
    Annotated,
)
from pewpew_syncro.config import DEFAULT_SEPARATION_MODEL, Config
from pewpew_syncro.separation import SeparateVoice, SeparationError, detect_extra
from pewpew_syncro.separation_seams import seam_positions
from pewpew_syncro.separation_worker import OVERLAP_SECONDS, PART_SECONDS, extract_track
from pewpew_syncro.steps.base import PipelineContext, Segment
from pewpew_syncro.tools import check_ffmpeg

EXCERPT_SECONDS = 20.0  # length of the listening excerpts of --separation
EXCERPT_DIR = "excerpts"
STEMS_DIR = "stems"  # the raw music and effects stems of the worker (--stems-dir), next to the result file
HUMAN_EXCERPT_DIR = "excerpts-human"  # excerpts and raw stems of human-reference clips: folders of their own, never committed
HUMAN_STEMS_DIR = "stems-human"
HUMAN_HEADING = "human reference clips (cues timed by people, offset checked; not part of the TOTAL above)"
HUMAN_NOTE = (
    "scored on the human-timed cues of the named clips only, apart from the other clips; the same columns as above; "
    f"audio of these clips: {HUMAN_EXCERPT_DIR}/ and {HUMAN_STEMS_DIR}/ next to the result file (git-ignored, never committed)"
)
STEM_KINDS = ("background", "music", "effects")  # the stems that get RMS in cues and leakage
RAW_STEM_KINDS = ("music", "effects")  # the ones the worker writes with --stems-dir; background is the pipeline's own
STEM_METRICS = (("rms_in_cues_db", 1), ("leakage", 3))
# Per cue kind (speech, vocalization) of a clip with a vocalizations.tsv: JSON key and the table's columns (key, digits).
CUE_KIND_KEY = "by_cue_kind"
CUE_KIND_METRICS = (("cues", 0), ("rms_ratio_db", 1), ("voice_rms_in_cues_db", 1), ("voice_leakage", 3))
CUE_KIND_HEADER = ["clip", "cue kind", "cues", "RMS in cues dB", "voice_dB", "leakage"]
CUE_KIND_NOTE = (
    f"per cue kind: the cues of the clip's {ANNOTATION_NAME} split by label; cues = merged cues of that kind, RMS in cues, "
    "voice_dB and leakage as above but on those cues only (n/a = no cue of that kind)"
)
ABSENT = "absent"  # the value of a stem metric when the stem was not written (older run, or no separate stems)
SEAM_WINDOW_S = 2.5  # the background of the two runs is compared this far either side of each seam
SEPARATION_METRICS = ("voice_leakage", "rms_ratio_db", "music_effects_loss_db", "leakage_floor", "voice_rms_in_cues_db")
# The loss out of cues split by the judge's speech on the mix: (dB key, seconds key) of the speech-free and the speech side.
LOSS_SPLIT_SIDES = (("loss_speech_free_db", "loss_speech_free_seconds"), ("loss_speech_db", "loss_speech_seconds"))
LOSS_SPLIT_KEYS = tuple(key for side in LOSS_SPLIT_SIDES for key in side)
LOSS_SPLIT_HEADER = [
    "loss out of cues, speech-free dB", "speech-free s", "loss out of cues, speech dB", "speech s",
]
LOSS_SPLIT_NOTES = (
    (
        "loss out of cues, speech-free / speech: the same loss split by the judge's speech on the original mix (one judge run "
        "on the mix per clip), each with its seconds; n/a = under "
        f"{separation_metrics.MIN_SPLIT_SECONDS:g} s of that time (the seconds are still shown)"
    ),
    (
        "TOTAL of the two split losses: mean over the clips that have a value for that side (n/a clips left out); "
        "its seconds are the sum over those clips"
    ),
)
# Against the true stems of a clip with `references` in its metadata.json; the table headers are in the same order.
REFERENCE_METRICS = ("si_sdr_voice_db", "si_sdr_background_db", "speech_in_background_db")
REFERENCE_HEADER = ["SI-SDR voice dB", "SI-SDR bg dB", "speech in bg dB"]
REFERENCE_NOTES = (
    (
        "SI-SDR voice / bg: scale-invariant SDR of the voice stem against the true speech and of the background stem against "
        "the true background in dB (higher is better; clips without true stems: n/a)"
    ),
    (
        "speech in bg: energy of the projection of the background stem onto the true speech relative to the true speech in dB "
        "(about 0 = all the speech is still in the background, very low = none)"
    ),
)
SEPARATION_STAT_KEYS = (
    "wall_seconds", "extract_seconds", "model_seconds", "mix_seconds",
    "peak_vram_reserved_gib", "peak_vram_allocated_gib", "peak_rss_gib",
)


def not_ignored_reason(*folders: Path) -> str | None:
    """Why audio of a human-reference clip must not go to these folders (git does not ignore one), else None.

    Only a definite "not ignored" from `git check-ignore` counts; outside a repository, or without git, nothing can be committed.
    """
    for folder in folders:
        existing = next(path for path in (folder, *folder.parents) if path.is_dir())  # the folder may not exist yet
        try:
            done = subprocess.run(
                ["git", "check-ignore", "-q", "--no-index", str(folder.absolute() / "x.wav")],
                cwd=existing, capture_output=True, check=False,
            )
        except OSError:
            return None
        if done.returncode == 1:
            return f"{folder.name} is not git-ignored: audio of a human-reference clip is not written there; use a result file under benchmarks/results/"
    return None


def excerpt_offset(cues: list[tuple[float, float]], duration: float) -> float:
    """Start of the listening excerpt: the start of the first cue (0 without cues), kept so that it fits the clip."""
    first = cues[0][0] if cues else 0.0
    return max(0.0, min(first, duration - EXCERPT_SECONDS))


def write_excerpts(folder: Path, name: str, offset: float, rate: int, stems: dict[str, Any]) -> dict[str, str]:
    """Write `EXCERPT_SECONDS` (or what the clip has left) from `offset` of each signal as `<folder>/<name>.<kind>.wav`.

    Returns the file names of the kinds relative to the folder's parent, which holds the result file.
    """
    import soundfile

    folder.mkdir(parents=True, exist_ok=True)
    first, last = round(offset * rate), round((offset + EXCERPT_SECONDS) * rate)
    written = {}
    for kind, signal in stems.items():
        path = folder / f"{name}.{kind}.wav"
        soundfile.write(str(path), signal[first:last], rate, subtype="FLOAT")
        written[kind] = f"{folder.name}/{path.name}"
    return written


def _stem_metrics(
    background: Any, voice: Any, mix: Any, rate: int, cues: list[tuple[float, float]], duration: float,
    spans: list[tuple[float, float]] | None = None,
) -> dict[str, Any]:
    """The metrics of one pair of stems; leakage and its floor on the whole background stem, one VAD run for both.

    `leakage_floor` is the same judge outside the cues, `voice_rms_in_cues_db` the voice stem against the mix inside them.
    `spans` are the background's VAD speech spans when the caller already has them.
    """
    outside = separation_metrics.complement_intervals(cues, duration)
    if spans is None:
        spans = separation_metrics.silero_speech_spans(background, rate)

    def judge(signal: Any, sample_rate: int) -> list[tuple[float, float]]:
        return spans

    return {
        "voice_leakage": separation_metrics.voice_leakage(background, rate, cues, vad=judge),
        "rms_ratio_db": separation_metrics.rms_ratio_db(background, mix, rate, cues),
        "music_effects_loss_db": separation_metrics.music_effects_loss_db(mix, background, rate, outside),
        "leakage_floor": separation_metrics.leakage_floor(background, rate, cues, vad=judge),
        "voice_rms_in_cues_db": separation_metrics.voice_rms_in_cues_db(voice, mix, rate, cues),
    }


def split_cues_by_kind(annotation: Sequence[Annotated], cues: Sequence[Segment]) -> dict[str, list[tuple[float, float]]]:
    """The time spans of the clip's cues per label of its annotation (row n labels cue n).

    Raises ValueError when the annotation and the cues differ in number or in times.
    """
    if len(annotation) != len(cues):
        raise ValueError(f"it has {len(annotation)} rows but ja.srt has {len(cues)} cues")
    for number, (row, cue) in enumerate(zip(annotation, cues, strict=True), 1):
        if abs(row.start - cue.start) > MATCH_TOLERANCE_S or abs(row.end - cue.end) > MATCH_TOLERANCE_S:
            raise ValueError(f"row {number} has other times than cue {number} of ja.srt")
    return {
        kind: [(cue.start, cue.end) for row, cue in zip(annotation, cues, strict=True) if row.kind == kind] for kind in KINDS
    }


def metrics_by_cue_kind(
    kind_cues: dict[str, list[tuple[float, float]]], background: Any, voice: Any, mix: Any, rate: int, duration: float,
    spans: list[tuple[float, float]],
) -> dict[str, dict[str, Any]]:
    """Per kind the cue count and seconds, background RMS against the mix, voice RMS against the mix and leakage.

    The metrics are those of the whole clip, called with the cues of the kind; `spans` are the background's VAD speech
    spans from the one VAD run of the clip. A kind without cues has count 0 and None values.
    """
    judge = _spans_judge(spans)
    result = {}
    for kind, spans_of_kind in kind_cues.items():
        cues = separation_metrics.merge_intervals(spans_of_kind, duration)
        result[kind] = {
            "cues": len(cues),
            "cue_seconds": round(separation_metrics.total_seconds(cues), 3),
            "rms_ratio_db": separation_metrics.rms_ratio_db(background, mix, rate, cues),
            "voice_rms_in_cues_db": separation_metrics.voice_rms_in_cues_db(voice, mix, rate, cues),
            "voice_leakage": separation_metrics.voice_leakage(background, rate, cues, vad=judge),
        }
    return result


def _read_reference(path: Path | None, rate: int) -> Any:
    """The reference stem at the track's `rate`; None without a path. Another rate is an error: no resampling is done."""
    if path is None:
        return None
    import soundfile

    stem, stem_rate = soundfile.read(str(path), dtype="float32", always_2d=True)
    if stem_rate != rate:
        raise SeparationError(f"The reference {path.name} has {stem_rate} Hz, the extracted track {rate} Hz.")
    return stem


def reference_metrics(references: dict[str, Path], voice: Any, background: Any, rate: int) -> dict[str, float | None]:
    """The values against the clip's true stems; each is None when the stem it needs is not in `references`.

    The voice stem is judged against the true speech, the background stem against the true background, and the
    speech left in the background stem against the true speech.
    """
    values: dict[str, float | None] = dict.fromkeys(REFERENCE_METRICS)
    speech = _read_reference(references.get("speech"), rate)
    if speech is not None:
        values["si_sdr_voice_db"] = separation_metrics.si_sdr(voice, speech)
        values["speech_in_background_db"] = separation_metrics.speech_leak_db(background, speech)
    true_background = _read_reference(references.get("background"), rate)
    if true_background is not None:
        values["si_sdr_background_db"] = separation_metrics.si_sdr(background, true_background)
    return values


def stems_worker_args(folder: Path) -> list[str]:
    """The worker arguments that make it write the raw music and effects stems to `folder`; the bench's only."""
    return ["--stems-dir", str(folder)]


def batch_worker_args(batch_size: int | None) -> list[str]:
    """The worker argument that lowers the inference batch size; nothing when `batch_size` is None."""
    return [] if batch_size is None else ["--inference-batch-size", str(batch_size)]


def clear_raw_stems(folder: Path) -> None:
    """Remove the raw stems of an earlier run, so that a run without them reports 'absent', not old audio."""
    for kind in RAW_STEM_KINDS:
        (folder / f"{kind}.wav").unlink(missing_ok=True)


def read_raw_stems(folder: Path, rate: int) -> dict[str, Any]:
    """The raw stems the worker wrote to `folder` at the track's `rate`; a missing, unreadable or other-rate one is left out."""
    import soundfile

    found = {}
    for kind in RAW_STEM_KINDS:
        path = folder / f"{kind}.wav"
        if not path.is_file():
            continue
        try:
            stem, stem_rate = soundfile.read(str(path), dtype="float32", always_2d=True)
        except (OSError, RuntimeError):
            continue
        if stem_rate == rate:
            found[kind] = stem
    return found


def _spans_judge(spans: list[tuple[float, float]]) -> separation_metrics.VadFunction:
    """A judge that returns the given speech spans, so that a metric uses a VAD run that was already made."""
    return lambda signal, sample_rate: spans


def per_stem_metrics(
    background_metrics: dict[str, Any], raw: dict[str, Any], mix: Any, rate: int, cues: list[tuple[float, float]]
) -> dict[str, dict[str, Any]]:
    """RMS inside the cues relative to the mix (dB) and the judge's leakage for background, music and effects.

    The background values are those of `_stem_metrics` (`rms_ratio_db`, `voice_leakage`), not computed twice. A stem that
    is not in `raw` (or whose channel count differs from the mix) has `ABSENT` for both values.
    """
    result = {
        "background": {"rms_in_cues_db": background_metrics["rms_ratio_db"], "leakage": background_metrics["voice_leakage"]}
    }
    for kind in RAW_STEM_KINDS:
        stem = raw.get(kind)
        if stem is None or stem.ndim != 2 or stem.shape[1] != mix.shape[1]:
            result[kind] = dict.fromkeys((key for key, _ in STEM_METRICS), ABSENT)
            continue
        result[kind] = {
            "rms_in_cues_db": separation_metrics.rms_ratio_db(stem, mix, rate, cues),
            "leakage": separation_metrics.voice_leakage(
                stem, rate, cues, vad=_spans_judge(separation_metrics.silero_speech_spans(stem, rate))
            ),
        }
    return result


def mix_speech_metric(
    mix: Any, rate: int, cues: list[tuple[float, float]], spans: list[tuple[float, float]] | None = None
) -> float | None:
    """`mix_speech_in_cues` of a clip: the leakage judge on the original mix, once per clip and the same for every model.

    `spans` are the judge's speech spans on the mix when the caller already has them; the judge is then not run again.
    """
    return separation_metrics.mix_speech_in_cues(mix, rate, cues, vad=None if spans is None else _spans_judge(spans))


def loss_split_metrics(
    mix: Any, background: Any, rate: int, cues: list[tuple[float, float]], mix_spans: list[tuple[float, float]]
) -> dict[str, float | None]:
    """The loss out of cues in speech-free and in speech time of the mix, each with its seconds (None dB: too little time)."""
    split = separation_metrics.music_effects_loss_split(mix, background, rate, cues, mix_spans)
    return {
        "loss_speech_free_db": split.speech_free_loss_db,
        "loss_speech_db": split.speech_loss_db,
        "loss_speech_free_seconds": round(float(split.speech_free_seconds), 3),
        "loss_speech_seconds": round(float(split.speech_seconds), 3),
    }


QUALITY_CUES_LABEL ="cues: own ASR transcript, not a reference"
QUALITY_VAD_NOTE = "lines the VAD dropped count as outside the cues, which raises leakage_floor"


def quality_not_computed(reason: str) -> dict[str, Any]:
    """The `separation_quality` field of an episode whose metrics could not be computed, with the reason."""
    return {
        "cues_label": QUALITY_CUES_LABEL, "vad_note": QUALITY_VAD_NOTE, "not_computed": reason,
        "audio_seconds": None, "cues": None, "cue_seconds": None, "mix_speech_in_cues": None, "stems": None,
        **dict.fromkeys(SEPARATION_METRICS), **dict.fromkeys(LOSS_SPLIT_KEYS),
    }


def episode_quality(video: Path, config: Config, context: PipelineContext) -> dict[str, Any]:
    """The five stem metrics of an episode run, judged against the pipeline's own ASR segments as cues.

    The stems are those the separation step wrote (`config.background_path`, `config.voice_path`); the mix is the
    track extracted again, as in `separate_clip`. The raw music and effects stems come from `<output_dir>/stems` (the
    bench's `benchmark_episode` has the worker write them there); without them they are `absent`. It runs on the CPU after the pipeline, so the runtime and the memory
    of the steps are not touched. A missing stem or mix, no segment or any error gives `quality_not_computed`.
    """
    import soundfile

    cues = separation_metrics.merge_intervals(((s.start, s.end) for s in context.segments), float("inf"))
    if not cues:
        return quality_not_computed("the ASR transcript has no segments, so there are no cues")
    for kind, path in (("voice", config.voice_path), ("background", config.background_path)):
        if not path.is_file():
            return quality_not_computed(f"the {kind} stem is missing")
    try:
        with tempfile.TemporaryDirectory(prefix="pewpew-bench-") as scratch:
            mix_path = Path(scratch) / "mix.wav"
            try:
                extract_track(check_ffmpeg(), video, mix_path, config.source_lang)
                mix, rate = soundfile.read(str(mix_path), dtype="float32", always_2d=True)
            except Exception as err:  # noqa: BLE001, bench-only: the metrics must never fail the episode
                return quality_not_computed(f"the audio track could not be extracted again ({type(err).__name__})")
        stems = {}
        for kind, path in (("voice", config.voice_path), ("background", config.background_path)):
            stems[kind], stem_rate = soundfile.read(str(path), dtype="float32", always_2d=True)
            if stem_rate != rate:
                return quality_not_computed(f"the {kind} stem has {stem_rate} Hz, the extracted track {rate} Hz")
        duration = len(mix) / rate
        cues = separation_metrics.merge_intervals(cues, duration)
        if not cues:
            return quality_not_computed("the ASR segments lie outside the audio, so there are no cues")
        metrics = _stem_metrics(stems["background"], stems["voice"], mix, rate, cues, duration)
        per_stem = per_stem_metrics(metrics, read_raw_stems(config.output_dir / STEMS_DIR, rate), mix, rate, cues)
        mix_spans = separation_metrics.silero_speech_spans(mix, rate)  # the one judge run on the mix
        mix_speech = mix_speech_metric(mix, rate, cues, mix_spans)
        loss_split = loss_split_metrics(mix, stems["background"], rate, cues, mix_spans)
    except Exception as err:  # noqa: BLE001, bench-only: the metrics must never fail the episode
        return quality_not_computed(f"the metrics failed ({type(err).__name__})")
    return {
        "cues_label": QUALITY_CUES_LABEL, "vad_note": QUALITY_VAD_NOTE, "not_computed": None,
        "audio_seconds": round(duration, 3), "cues": len(cues), "cue_seconds": round(separation_metrics.total_seconds(cues), 3),
        "mix_speech_in_cues": mix_speech,
        "stems": per_stem,
        **metrics,
        **loss_split,
    }


def seam_excerpt_offset(seam: float, duration: float) -> float:
    """Start of the 20 s excerpt centred on `seam`, kept inside the clip."""
    return max(0.0, min(seam - EXCERPT_SECONDS / 2, duration - EXCERPT_SECONDS))


def max_seam_index(seam_diffs: list[float | None]) -> int | None:
    """Index of the seam with the largest background difference (the first of equal ones); None if none is known."""
    known = [(diff, index) for index, diff in enumerate(seam_diffs) if diff is not None]
    if not known:
        return None
    largest = max(diff for diff, _ in known)
    return min(index for diff, index in known if diff == largest)


def max_seam_excerpt(
    seams_s: list[float], seam_diffs: list[float | None], duration_s: float, length_s: float = EXCERPT_SECONDS
) -> float | None:
    """Start of the excerpt centred on the seam with the largest background difference, kept inside the clip.

    None without seams or when the largest difference is at the first seam (the `background_seam1` excerpt covers
    it). The start is computed like that of `seam_excerpt_offset`.
    """
    index = max_seam_index(seam_diffs[: len(seams_s)])
    if index is None or index == 0:
        return None
    return max(0.0, min(seams_s[index] - length_s / 2, duration_s - length_s))


def _seam_comparison(
    one_part: Any, parted: Any, voices: tuple[Any, Any], mix: Any, rate: int, cues: list[tuple[float, float]],
    duration: float, part_seconds: float, overlap_seconds: float, parted_stats: dict[str, Any],
) -> dict[str, Any]:
    """The fields of a clip's `seam` block: both runs' metrics, their deltas and the background difference at the seams.

    `voices` are the voice stems of the one-part and of the parted run.
    """
    baseline = _stem_metrics(one_part, voices[0], mix, rate, cues, duration)
    split = _stem_metrics(parted, voices[1], mix, rate, cues, duration)
    seams = seam_positions(duration, part_seconds, overlap_seconds)
    differences = separation_metrics.max_seam_difference(one_part, parted, rate, seams, SEAM_WINDOW_S)
    return {
        "part_seconds": part_seconds,
        "overlap_seconds": overlap_seconds,
        "one_part": baseline,
        "parted": {**split, "wall_seconds": parted_stats.get("wall_seconds")},
        "delta": separation_metrics.metric_deltas(split, baseline, SEPARATION_METRICS),
        "seams_s": seams,
        "max_background_difference": differences,
        "max_background_difference_overall": separation_metrics.overall_seam_difference(differences),
    }


def separate_clip(
    clip: ClipInput, config: Config, excerpt_folder: Path, seam: tuple[float, float] | None = None,
    stems_folder: Path | None = None, batch_size: int | None = None,
) -> dict[str, Any]:
    """Run the separation step on one clip and score the stems against the cues of its ja.srt.

    The step is the one of the pipeline (its worker process, parts and stats); the mix is the same extracted track
    the worker separates, so both are aligned with the video. Leakage is measured on the whole background stem
    and counted inside the cues; the RMS ratio inside the cues, the loss outside them.
    With `seam` = (part seconds, overlap seconds) the worker runs a second time with those parts and the clip's row gets
    a `seam` block comparing that run with the normal one, and a 20 s excerpt of the parted background at the first seam (and one at
    the seam with the largest background difference, unless that is the first).
    The normal run also writes the raw music and effects stems to `stems_folder` (a scratch folder when None), for the
    per-stem metrics in the row's `stems`; the parted run does not. `batch_size` is the worker's `--inference-batch-size`
    for both runs (None: the model's config).
    """
    import soundfile

    kind_cues = None
    if clip.annotation_error:
        print(f"{ANNOTATION_NAME} of {clip.name} not used, no per-kind rows: {clip.annotation_error}", file=sys.stderr)
    elif clip.annotation:
        try:
            kind_cues = split_cues_by_kind(clip.annotation, clip.ja)
        except ValueError as err:
            print(f"{ANNOTATION_NAME} of {clip.name} not used, no per-kind rows: {err}", file=sys.stderr)

    def read_stem(context: PipelineContext, rate: int, kind: str) -> Any:
        stem, stem_rate = soundfile.read(str(context.artifacts[kind]), dtype="float32", always_2d=True)
        if stem_rate != rate:
            raise SeparationError(f"The {kind} stem has {stem_rate} Hz, the extracted track {rate} Hz.")
        return stem

    parted = parted_voice = parted_stats = None
    with tempfile.TemporaryDirectory(prefix="pewpew-bench-") as scratch:
        clip_config = dataclasses.replace(config, input_video=clip.video, output_dir=Path(scratch))
        stems_folder = Path(scratch) / STEMS_DIR if stems_folder is None else stems_folder
        stems_folder.mkdir(parents=True, exist_ok=True)
        clear_raw_stems(stems_folder)
        context = SeparateVoice([*stems_worker_args(stems_folder), *batch_worker_args(batch_size)]).run(PipelineContext(clip_config))
        mix_path = Path(scratch) / "mix.wav"
        extract_track(check_ffmpeg(), clip.video, mix_path, config.source_lang)
        mix, rate = soundfile.read(str(mix_path), dtype="float32", always_2d=True)
        background, voice = read_stem(context, rate, "background"), read_stem(context, rate, "voice")
        raw = read_raw_stems(stems_folder, rate)
        if seam:
            parted_config = dataclasses.replace(clip_config, output_dir=Path(scratch) / "parted")
            parted_step = SeparateVoice(
                ["--part-seconds", f"{seam[0]:g}", "--overlap-seconds", f"{seam[1]:g}", *batch_worker_args(batch_size)]
            )
            parted_context = parted_step.run(PipelineContext(parted_config))
            parted, parted_voice = read_stem(parted_context, rate, "background"), read_stem(parted_context, rate, "voice")
            parted_stats = dataclasses.asdict(parted_context.separation_stats) if parted_context.separation_stats else {}
    duration = len(mix) / rate
    cues = separation_metrics.merge_intervals(((cue.start, cue.end) for cue in clip.ja), duration)
    offset = excerpt_offset(cues, duration)
    stats = dataclasses.asdict(context.separation_stats) if context.separation_stats else {}
    spans = None if kind_cues is None else separation_metrics.silero_speech_spans(background, rate)
    metrics = _stem_metrics(background, voice, mix, rate, cues, duration, spans)
    mix_spans = separation_metrics.silero_speech_spans(mix, rate)  # once per clip: it does not depend on the model
    row = {
        "audio_seconds": round(duration, 3),
        "cues": len(cues),
        "cue_seconds": round(separation_metrics.total_seconds(cues), 3),
        "mix_speech_in_cues": mix_speech_metric(mix, rate, cues, mix_spans),
        **metrics,
        **loss_split_metrics(mix, background, rate, cues, mix_spans),
        **reference_metrics(clip.references, voice, background, rate),
        "stems": per_stem_metrics(metrics, raw, mix, rate, cues),
        **({} if kind_cues is None else {CUE_KIND_KEY: metrics_by_cue_kind(kind_cues, background, voice, mix, rate, duration, spans)}),
        **{key: stats.get(key) for key in SEPARATION_STAT_KEYS},
        "excerpt_start_s": round(offset, 3),
        "excerpts": write_excerpts(excerpt_folder, clip.name, offset, rate, {"mix": mix, "background": background}),
    }
    if parted is not None:
        row["seam"] = _seam_comparison(
            background, parted, (voice, parted_voice), mix, rate, cues, duration, *seam, parted_stats
        )
        if row["seam"]["seams_s"]:
            first = seam_excerpt_offset(row["seam"]["seams_s"][0], duration)
            row["seam"]["excerpt_start_s"] = round(first, 3)
            row["seam"]["excerpt"] = write_excerpts(
                excerpt_folder, clip.name, first, rate, {"background_seam1": parted}
            )["background_seam1"]
            largest = max_seam_index(row["seam"]["max_background_difference"])
            peak = max_seam_excerpt(row["seam"]["seams_s"], row["seam"]["max_background_difference"], duration)
            row["seam"]["max_seam_index"] = None if largest is None else largest + 1  # 1-based like background_seamN
            row["seam"]["max_seam_s"] = None if largest is None else row["seam"]["seams_s"][largest]
            row["seam"]["max_excerpt_start_s"] = None if peak is None else round(peak, 3)
            if peak is not None:
                row["seam"]["max_excerpt"] = write_excerpts(
                    excerpt_folder, clip.name, peak, rate, {"background_seam_max": parted}
                )["background_seam_max"]
    return row


def _mean(values: list[float | None]) -> float | None:
    known = [value for value in values if value is not None]
    return sum(known) / len(known) if known else None


def _max(values: list[float | None]) -> float | None:
    known = [value for value in values if value is not None]
    return max(known) if known else None


def mean_stems(stems_per_clip: list[dict[str, Any] | None]) -> dict[str, dict[str, Any]]:
    """The per-stem metrics averaged over the clips that have the stem; `ABSENT` where no clip has a value."""
    total: dict[str, dict[str, Any]] = {}
    for kind in STEM_KINDS:
        total[kind] = {}
        for key, _ in STEM_METRICS:
            values = [
                stems[kind][key] for stems in stems_per_clip
                if stems and isinstance(stems.get(kind), dict) and isinstance(stems[kind].get(key), (int, float))
            ]
            total[kind][key] = sum(values) / len(values) if values else ABSENT
    return total


def stem_rows(label: str, stems: dict[str, Any] | None) -> list[list[str]]:
    """The table rows (clip, stem, RMS in cues dB, leakage) of one clip's `stems`; none when it has none."""

    def cell(value: Any, digits: int) -> str:
        if value is None:
            return "n/a"
        return value if isinstance(value, str) else f"{value:.{digits}f}"

    if not stems:
        return []
    rows = []
    for kind in STEM_KINDS:
        values = stems.get(kind)
        if not isinstance(values, dict):
            values = dict.fromkeys((key for key, _ in STEM_METRICS), ABSENT)
        rows.append([label, kind, *(cell(values.get(key), digits) for key, digits in STEM_METRICS)])
    return rows


STEM_TABLE_HEADER = ["clip", "stem", "RMS in cues dB", "leakage"]
STEM_TABLE_NOTE = (
    "per stem: RMS in cues = the stem relative to the mix inside the cues in dB, leakage = the same judge on the stem; "
    "background = music + effects; absent = the stem was not written (older run, or a model without separate stems)"
)


def cue_kind_rows(label: str, by_kind: dict[str, Any] | None) -> list[list[str]]:
    """The table rows (clip, cue kind, cues, RMS in cues dB, voice_dB, leakage) of one clip; none without `by_cue_kind`."""
    return [
        [label, kind, *("n/a" if values.get(key) is None else f"{values[key]:.{digits}f}" for key, digits in CUE_KIND_METRICS)]
        for kind, values in (by_kind or {}).items()
    ]


def loss_split_total(rows: list[dict[str, Any]]) -> dict[str, float | None]:
    """The TOTAL of the split losses: per side the mean dB over the clips with a value, and the seconds of those clips.

    A clip whose side is n/a (or that has no such key, an older row) is left out of both. With no row that has the keys
    at all, everything is None; with rows but none counting, the dB is None and the seconds 0.0.
    """
    if not any(key in row for row in rows for key in LOSS_SPLIT_KEYS):
        return dict.fromkeys(LOSS_SPLIT_KEYS)
    total: dict[str, float | None] = {}
    for db_key, seconds_key in LOSS_SPLIT_SIDES:
        counted = [row for row in rows if row.get(db_key) is not None]
        total[db_key] = _mean([row[db_key] for row in counted])
        total[seconds_key] = round(sum(row.get(seconds_key) or 0.0 for row in counted), 3)
    return total


def loss_split_cells(values: dict[str, Any]) -> list[str]:
    """The four table cells of the split losses (dB, seconds, dB, seconds) of a row; n/a for a missing or None value."""
    cells = []
    for db_key, seconds_key in LOSS_SPLIT_SIDES:
        cells.append("n/a" if values.get(db_key) is None else f"{values[db_key]:.1f}")
        cells.append("n/a" if values.get(seconds_key) is None else f"{values[seconds_key]:.2f}")  # 2 digits: 0.99 s is no 1.0 s
    return cells


def separation_total(clips: dict[str, dict[str, Any]]) -> dict[str, Any] | None:
    """The TOTAL row: the metrics are means over the clips, audio and runtime sums, the peaks maxima."""
    if not clips:
        return None
    rows = list(clips.values())
    wall = [row["wall_seconds"] for row in rows]
    return {
        "clips": len(rows),
        "audio_seconds": sum(row["audio_seconds"] for row in rows),
        "cues": sum(row["cues"] for row in rows),
        "mix_speech_in_cues": _mean([row.get("mix_speech_in_cues") for row in rows]),
        "stems": mean_stems([row.get("stems") for row in rows]),
        **{key: _mean([row[key] for row in rows]) for key in SEPARATION_METRICS},
        **loss_split_total(rows),
        **{key: _mean([row.get(key) for row in rows]) for key in REFERENCE_METRICS},
        "wall_seconds": None if None in wall else sum(wall),
        "peak_vram_reserved_gib": _max([row["peak_vram_reserved_gib"] for row in rows]),
        "peak_vram_allocated_gib": _max([row["peak_vram_allocated_gib"] for row in rows]),
        "peak_rss_gib": _max([row["peak_rss_gib"] for row in rows]),
    }


def build_separation_report(
    config: Config,
    results: dict[str, dict[str, Any]],
    skipped: dict[str, str],
    failed: dict[str, str],
    timestamp: datetime,
    system: dict[str, str],
    seam: tuple[float, float] | None = None,
    batch_size: int | None = None,
    human_results: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """The result of a separation run; the excerpt paths in it are relative to the folder of the result file.

    `seam` = (part seconds, overlap seconds) of the comparison run adds its settings; without it no key is added.
    `batch_size` (the worker's `--inference-batch-size`) adds the `inference_batch_size` setting; None adds no key.
    `human_results` (human-reference clips) are the `human_reference` section, apart from `clips` and `total`; empty adds no key.
    """
    human = {} if not human_results else {
        "human_reference": {"note": HUMAN_NOTE, "clips": human_results, "total": separation_total(human_results)}
    }
    return {
        "timestamp": timestamp.isoformat(timespec="seconds"),
        "mode": "separation",
        "settings": {
            "separation_extra": config.separation_extra or detect_extra(),
            **({} if config.separation_model == DEFAULT_SEPARATION_MODEL else {"separation_model": config.separation_model}),
            **({} if batch_size is None else {"inference_batch_size": batch_size}),
            "language": config.source_lang,
            "part_seconds": PART_SECONDS,
            "overlap_seconds": OVERLAP_SECONDS,
            "excerpt_seconds": EXCERPT_SECONDS,
            **({} if seam is None else {
                "seam_part_seconds": seam[0], "seam_overlap_seconds": seam[1], "seam_window_seconds": SEAM_WINDOW_S,
            }),
        },
        "system": system,
        "clips": results,
        "total": separation_total(results),
        **human,
        "skipped": skipped,
        "failed": failed,
    }


def _seam_lines(report: dict[str, Any]) -> list[str]:
    """The seam comparison of a run with --seam-part-seconds: a table of both runs and their deltas, the seams."""
    settings = report["settings"]

    def cell(value: float | None, digits: int, sign: bool = False) -> str:
        return "n/a" if value is None else f"{value:{'+' if sign else ''}.{digits}f}"

    first_three = (("voice_leakage", 3), ("rms_ratio_db", 1), ("music_effects_loss_db", 1))
    floor_and_voice = (("leakage_floor", 3), ("voice_rms_in_cues_db", 1))
    rows, seam_lines, max_lines = [], [], []
    for name, clip in report["clips"].items():
        seam = clip["seam"]
        one, split, delta = seam["one_part"], seam["parted"], seam["delta"]
        rows.append([
            name,
            *(cell(one[key], digits) for key, digits in first_three),
            *(cell(split[key], digits) for key, digits in first_three),
            *(cell(delta[key], digits, True) for key, digits in first_three),
            *(cell(one[key], digits) for key, digits in floor_and_voice),
            *(cell(split[key], digits) for key, digits in floor_and_voice),
            *(cell(delta[key], digits, True) for key, digits in floor_and_voice),
            str(len(seam["seams_s"])), cell(seam["max_background_difference_overall"], 4),
        ])
        pairs = ", ".join(
            f"{position:g} s: {difference:.4f}"
            for position, difference in zip(seam["seams_s"], seam["max_background_difference"], strict=True)
        )
        seam_lines.append(f"seams {name} (position: max background difference): {pairs or 'none, the clip fits in one part'}")
        if seam.get("max_seam_index") is not None:
            where = f"seam {seam['max_seam_index']} at {seam['max_seam_s']:g} s"
            if seam.get("max_excerpt_start_s") is None:
                max_lines.append(f"seam_max excerpt {name}: the largest difference is at the first seam, seam1 covers it; no seam_max file")
            else:
                max_lines.append(
                    f"seam_max excerpt {name}: the largest difference is at {where}, "
                    f"{EXCERPT_DIR}/{name}.background_seam_max.wav from {seam['max_excerpt_start_s']:g} s"
                )
    header = [
        "clip", "leakage 1p", "RMS dB 1p", "loss dB 1p", "leakage parted", "RMS dB parted", "loss dB parted",
        "leakage delta", "RMS dB delta", "loss dB delta",
        "leak_floor 1p", "voice_dB 1p", "leak_floor parted", "voice_dB parted", "leak_floor delta", "voice_dB delta",
        "seams", "max seam diff",
    ]
    return [
        "",
        (
            f"seam comparison: each clip separated again in parts of {settings['seam_part_seconds']:g} s with "
            f"{settings['seam_overlap_seconds']:g} s overlap (parted) against the normal run (1p: parts of "
            f"{settings['part_seconds']:g} s, so one part for shorter clips)"
        ),
        format_table(header, rows), "",
        (
            "delta: parted minus 1p; leak_floor and voice_dB as in the table above; max seam diff: largest absolute sample difference of the two background stems "
            f"within {settings['seam_window_seconds']:g} s either side of a seam (full scale = 1.0)"
        ),
        *seam_lines,
        (
            f"seam excerpt: {settings['excerpt_seconds']:g} s of the parted background centred on the first seam as "
            f"{EXCERPT_DIR}/<clip>.background_seam1.wav"
        ),
        (
            "seam_max excerpt: the same, centred on the seam with the largest difference as "
            f"{EXCERPT_DIR}/<clip>.background_seam_max.wav, written only when that seam is not the first"
        ),
        *max_lines,
    ]


def _human_lines(human: dict[str, Any]) -> list[str]:
    """The human-reference section: its own table (leakage, RMS in cues, loss out of cues, ...) and per-stem table."""

    def cell(value: float | None, digits: int) -> str:
        return "n/a" if value is None else f"{value:.{digits}f}"

    sections = {**human["clips"], **({"HUMAN TOTAL": human["total"]} if human["total"] else {})}
    rows = [
        [
            name, cell(values["audio_seconds"], 1), str(values["cues"]), cell(values["voice_leakage"], 3),
            cell(values.get("mix_speech_in_cues"), 3), cell(values["rms_ratio_db"], 1), cell(values["music_effects_loss_db"], 1),
            cell(values["leakage_floor"], 3), cell(values["voice_rms_in_cues_db"], 1), cell(values["wall_seconds"], 1),
            cell(values["peak_vram_reserved_gib"], 2), cell(values["peak_rss_gib"], 2), *loss_split_cells(values),
        ]
        for name, values in sections.items()
    ]
    header = [
        "clip", "audio s", "cues", "leakage", "mix_speech", "RMS in cues dB", "loss out of cues dB", "leak_floor", "voice_dB",
        "wall s", "peak VRAM GiB", "peak RSS GiB", *LOSS_SPLIT_HEADER,
    ]
    stem_table = [row for name, values in sections.items() for row in stem_rows(name, values.get("stems"))]
    kind_table = [row for name, values in sections.items() for row in cue_kind_rows(name, values.get(CUE_KIND_KEY))]
    return [
        "", HUMAN_HEADING, human["note"], format_table(header, rows),
        *(["", format_table(STEM_TABLE_HEADER, stem_table)] if stem_table else []),
        *(["", format_table(CUE_KIND_HEADER, kind_table), CUE_KIND_NOTE] if kind_table else []),
    ]


def _separation_model_name(settings: dict[str, Any]) -> str:
    """The model of a separation report; reports without a `separation_model` setting are BandIt Plus runs."""
    return "Bandit v2 multi" if settings.get("separation_model") == "bandit-v2-multi" else "BandIt Plus"


def render_separation_report(
    report: dict[str, Any], files: list[Path] = (), notes: list[str] = (), crash: Crash | None = None
) -> str:
    """The one block a separation run ends with: machine, result table, skipped and failed clips, JSON."""
    system, settings = report["system"], report["settings"]

    def info(key: str) -> str:
        return system.get(key) or "unknown"

    def cell(value: float | None, digits: int) -> str:
        return "n/a" if value is None else f"{value:.{digits}f}"

    sections = {**report["clips"], **({"TOTAL": report["total"]} if report["total"] else {})}
    rows = [
        [
            name, cell(values["audio_seconds"], 1), str(values["cues"]), cell(values["voice_leakage"], 3),
            cell(values.get("mix_speech_in_cues"), 3), cell(values["rms_ratio_db"], 1), cell(values["music_effects_loss_db"], 1),
            cell(values["leakage_floor"], 3), cell(values["voice_rms_in_cues_db"], 1), cell(values["wall_seconds"], 1),
            cell(values["peak_vram_reserved_gib"], 2), cell(values["peak_rss_gib"], 2), *loss_split_cells(values),
        ]
        for name, values in sections.items()
    ]
    with_references = any(values.get(key) is not None for values in sections.values() for key in REFERENCE_METRICS)
    if with_references:  # the columns only appear when a clip has true stems; a run without them is unchanged
        rows = [
            [*row, *(cell(values.get(key), 1) for key in REFERENCE_METRICS)]
            for row, values in zip(rows, sections.values())
        ]
    status ="CRASHED" if crash else "completed with failed clips" if report["failed"] else "ok"
    lines = [
        BLOCK_START,
        f"status: {status}",
        f"mode: separation quality ({_separation_model_name(settings)} worker of the pipeline step; metrics with Silero VAD on the CPU)",
        f"separation: extra {settings['separation_extra']}, parts of {settings['part_seconds']:g} s "
        f"with {settings['overlap_seconds']:g} s overlap, language {settings['language']}",
        *_commit_lines(system),
        f"date: {info('date')}",
        f"GPU: {info('gpu')}, VRAM {info('vram_total')}",
        f"CPU: {info('cpu_model')}, cores {info('cpu_cores')}, RAM {info('ram_total')}",
        f"OS: {info('os')}",
    ]
    if rows:
        header = [
            "clip", "audio s", "cues", "leakage", "mix_speech", "RMS in cues dB", "loss out of cues dB", "leak_floor", "voice_dB",
            "wall s", "peak VRAM GiB", "peak RSS GiB", *LOSS_SPLIT_HEADER, *(REFERENCE_HEADER if with_references else []),
        ]
        lines += [
            "", format_table(header, rows), "",
            "leakage: share of the cue time with VAD speech in the background stem (0 = none left)",
            (
                "mix_speech: the same judge and settings on the original mix instead of the background stem (the most "
                "leakage there could be; the same for every model, computed once per clip)"
            ),
            "RMS in cues: background relative to the mix inside the cues in dB (the voice removed lowers it)",
            f"loss out of cues: energy of mix - background relative to the mix outside the cues in dB "
            f"({separation_metrics.DB_FLOOR:g} = floor, nothing lost; 0 = all lost)",
            *LOSS_SPLIT_NOTES,
            "leak_floor: share of the time outside the cues with VAD speech in the background stem (the judge's false alarms)",
            "voice_dB: voice stem relative to the mix inside the cues in dB (very negative = the voice stem is near silent)",
            "TOTAL: the metrics are means over the clips, audio s and wall s sums, the peaks maxima; n/a = not measured",
            *(REFERENCE_NOTES if with_references else []),
            f"excerpts: {settings['excerpt_seconds']:g} s of mix and background per clip from the start of its first cue "
            f"(kept inside the clip) as {EXCERPT_DIR}/<clip>.mix.wav and <clip>.background.wav next to the result file",
        ]
        stem_table = [row for name, values in sections.items() for row in stem_rows(name, values.get("stems"))]
        if stem_table:
            lines += ["", "per stem (music and effects are the raw stems before they are added to the background)",
                      format_table(STEM_TABLE_HEADER, stem_table), STEM_TABLE_NOTE]
        kind_table = [row for name, values in sections.items() for row in cue_kind_rows(name, values.get(CUE_KIND_KEY))]
        if kind_table:
            lines += ["", format_table(CUE_KIND_HEADER, kind_table), CUE_KIND_NOTE]
    if report.get("human_reference"):
        lines += _human_lines(report["human_reference"])
    if any("seam" in row for row in report["clips"].values()):
        lines += _seam_lines(report)
    problems = [f"skipped {clip}: {why}" for clip, why in report["skipped"].items()]
    problems += [f"failed {clip}: {why}" for clip, why in report["failed"].items()]
    if problems:
        lines += ["", *problems]
    if crash:
        lines += ["", f"CRASH in clip {crash.clip}; results above are partial.", crash.trace.rstrip()]
    lines += ["", *notes, *(f"Results: {display_path(path)}" for path in files), "", "result JSON (one line):"]
    lines.append(json.dumps(report, ensure_ascii=False, separators=(",", ":")))
    lines.append(BLOCK_END)
    return "\n".join(lines)
