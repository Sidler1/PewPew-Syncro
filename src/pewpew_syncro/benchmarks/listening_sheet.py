"""The listening sheet of a founder measurement run: one row per separation excerpt, to fill in by listening.

`python -m pewpew_syncro.benchmarks.listening_sheet [--out-dir DIR] [--date YYYYMMDD] [--reuse-from DIR] RESULT.json ...` reads the result JSONs
of the separation parts that ran (`result.json` of `scripts/bench-separation.sh` for the clips, `episode.json` for the episode
run; `scripts/founder-measure.sh` passes the ones of its run) and writes `DIR/listening-sheet_<date>[_N].md`
(default DIR `docs/benchmarks`). It reads no audio and changes no metric: the numbers are those in the JSONs. Standard
library only, so it runs in any environment of the project.

Rows are sorted by clip, then kind (mix, background, seam 1, seam 2 ..., seam max), then model, so the runs of different
models on the same excerpt stand next to each other. Home, cache, data and repository path prefixes are replaced by
`<home>`, `<cache>`, `<data>` and `<repo>`, as `scripts/founder-measure.sh` does for the report blocks, and a file name that
exists is not overwritten (`_2`, `_3` ... as for `bench_<mode>_<date>.md`).

Reuse (`--reuse-from DIR`, the folder of the separation runs, `benchmarks/results/separation`): when the given results hold a
clip run with a non-default model and none with the default model, the sheet would have no rows of the default model to pair
with. Then the newest earlier default-model clip `result.json` in `DIR/<run folder>/` is added (`plan_reuse`). Default model =
no `separation_model` setting, or `bandit-plus`. "Newest" is by the run folder name, its leading UTC timestamp
`YYYYMMDDTHHMMSSZ` (`scripts/bench-separation.sh` names the folders so; a name without one is ignored). A folder of the given
results, or one with a timestamp not before the earliest of theirs, is never picked, and neither is a run of another model.
Metrics that run did not record show as `absent`.

Episode pairing: the rows of an episode result are identified by the episode file name of its JSON (`episode`; the
clip name when it is absent) and the audio length of the extracted track in whole seconds (`audio_seconds`; none when it is
absent). Results with the same identity are one episode: their seam excerpts stand side by side per seam number (the same
seam number is the same time, the parts are cut by the same defaults), and a seam that only one model has gets a row for the
other model that says `missing`. Results of other episodes are never paired. With only one model nothing is added. When the
given results hold the episode with a non-default model only, `--reuse-from` also adds the newest earlier default-model
`episode.json` of the same episode (same identity, excerpt files present; same timestamp rule as for the clips).

Standard output is one line: `listening sheet: PATH (N rows)`, or, when nothing was written,
`no separation part ran, no listening sheet` (no result file given) or `no separation excerpts in the given result files, no
listening sheet`. With `--reuse-from` a second line follows when a reuse was needed: `reused, not run again: PATH ...`, or
`note: no earlier default-model clip run ...` (no earlier run is a note, not an error). Files that cannot be used are named on
standard error. The exit code is 0 unless the sheet could not be written (then 1 and the error on standard error).
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

DEFAULT_OUT_DIR = Path("docs") / "benchmarks"
DEFAULT_MODEL = "bandit-plus"  # a separation result without a `separation_model` setting is a default-model run
ABSENT = "absent"
NO_PART = "no separation part ran, no listening sheet"
NO_ROWS = "no separation excerpts in the given result files, no listening sheet"
COLUMNS = (
    "clip or episode", "model", "kind", "excerpt", "voice_leakage", "leakage_floor", "voice_dB",
    "speech audible in background (yes/no)", "artefacts 1–5", "seam audible (yes/no)",
)
_SEAM_FILE = re.compile(r"\.background_seam(\d+)\.wav$")
_RUN_STAMP = re.compile(r"\d{8}T\d{6}Z")  # the leading UTC timestamp of a `benchmarks/results/separation/<stamp>` folder


@dataclass(frozen=True)
class Row:
    """One excerpt: what it is, where it lies and the three metrics of the stem it was cut from."""

    clip: str
    model: str
    kind: str
    path: str
    voice_leakage: float | None
    leakage_floor: float | None
    voice_db: float | None
    episode: str | None = None  # the identity of an episode row (`episode_identity`); None for a clip row
    missing: bool = False  # a placeholder: the other model's run has this excerpt, this model's run has not


def redact_prefixes(env: Mapping[str, str] | None = None, cwd: str | None = None) -> list[tuple[str, str]]:
    """The (prefix, placeholder) pairs in the order `scripts/founder-measure.sh` applies them."""
    env = os.environ if env is None else env
    home = env.get("HOME", "")
    pairs = [
        (env.get("PWD", ""), "<repo>"),
        (cwd if cwd is not None else os.getcwd(), "<repo>"),
        (env.get("XDG_CACHE_HOME") or (f"{home}/.cache" if home else ""), "<cache>"),
        (env.get("UV_CACHE_DIR", ""), "<cache>"),
        (env.get("XDG_DATA_HOME") or (f"{home}/.local/share" if home else ""), "<data>"),
        (home, "<home>"),
    ]
    return [(prefix.rstrip("/"), placeholder) for prefix, placeholder in pairs if prefix.rstrip("/")]


def redact(text: str, env: Mapping[str, str] | None = None, cwd: str | None = None) -> str:
    """`text` with the home, cache, data and repository prefixes (and any other `/home/<x>`, `/Users/<x>`) replaced."""
    for prefix, placeholder in redact_prefixes(env, cwd):
        text = text.replace(prefix, placeholder)
    return re.sub(r"/(?:home|Users)/[^/\s\"']*", "<home>", text)


def _number(value: Any) -> float | None:
    """A metric of the JSON as a float; None for a missing, null, non-numeric or non-finite value."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value) if math.isfinite(value) else None


def _metrics(source: Any) -> tuple[float | None, float | None, float | None]:
    source = source if isinstance(source, dict) else {}
    return _number(source.get("voice_leakage")), _number(source.get("leakage_floor")), _number(source.get("voice_rms_in_cues_db"))


def _model(report: dict[str, Any]) -> str:
    settings = report.get("settings")
    model = settings.get("separation_model") if isinstance(settings, dict) else None
    return model if isinstance(model, str) and model else DEFAULT_MODEL


def _excerpt_path(folder: Path, relative: Any) -> str | None:
    return (folder / relative).as_posix() if isinstance(relative, str) and relative else None


def _clip_rows(folder: Path, model: str, name: str, clip: dict[str, Any]) -> list[Row]:
    """The mix and background excerpts of a clip and, with a seam comparison, its seam excerpts (parted run's metrics)."""
    rows: list[Row] = []
    excerpts = clip.get("excerpts") if isinstance(clip.get("excerpts"), dict) else {}
    for kind in ("mix", "background"):
        path = _excerpt_path(folder, excerpts.get(kind))
        if path:
            rows.append(Row(name, model, kind, path, *(_metrics(clip) if kind == "background" else (None, None, None))))
    seam = clip.get("seam") if isinstance(clip.get("seam"), dict) else {}
    parted = _metrics(seam.get("parted"))
    path = _excerpt_path(folder, seam.get("excerpt"))
    if path:
        rows.append(Row(name, model, "seam 1", path, *parted))
    path = _excerpt_path(folder, seam.get("max_excerpt"))
    if path:
        rows.append(Row(name, model, "seam max", path, *parted))
    return rows


def episode_identity(report: dict[str, Any], name: str, clip: dict[str, Any]) -> str:
    """What identifies the episode of a result: its file name (the clip name without one) and its audio seconds, if known."""
    video = report.get("episode")
    seconds = _number(clip.get("audio_seconds"))
    return f"{video if isinstance(video, str) and video else name}|{'?' if seconds is None else round(seconds)}"


def _episode_rows(folder: Path, model: str, name: str, clip: dict[str, Any], identity: str) -> list[Row]:
    """The seam excerpts that `scripts/bench-separation.sh` cut from the episode's background stem (whole-stem metrics)."""
    metrics = _metrics(clip.get("separation_quality"))
    excerpts = folder / "excerpts"
    found = sorted(excerpts.glob(f"{name}.background_seam*.wav")) if excerpts.is_dir() else []
    rows = []
    for file in found:
        match = _SEAM_FILE.search(file.name)
        if match:
            rows.append(Row(name, model, f"seam {int(match.group(1))}", file.as_posix(), *metrics, episode=identity))
    return rows


def rows_of(result_file: Path) -> list[Row]:
    """The rows of one result JSON (a clip separation run or an episode run); ValueError when it is neither."""
    try:
        report = json.loads(result_file.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as err:
        raise ValueError(f"cannot read it ({type(err).__name__})") from err
    if not isinstance(report, dict) or report.get("mode") not in ("separation", "episode"):
        raise ValueError("not a separation or episode result")
    clips = report.get("clips") if isinstance(report.get("clips"), dict) else {}
    human = report.get("human_reference") if isinstance(report.get("human_reference"), dict) else {}
    if report["mode"] == "separation" and isinstance(human.get("clips"), dict):  # human-reference clips of a separation run: mix and background excerpts too
        clips = {**clips, **human["clips"]}
    model, folder = _model(report), result_file.parent
    if report["mode"] == "separation":
        return [row for name, clip in clips.items() if isinstance(clip, dict) for row in _clip_rows(folder, model, str(name), clip)]
    return [
        row for name, clip in clips.items() if isinstance(clip, dict)
        for row in _episode_rows(folder, model, str(name), clip, episode_identity(report, str(name), clip))
    ]


@dataclass(frozen=True)
class Reuse:
    """The reuse decision: the earlier result file to add (or None) and the summary line (or None when none was needed)."""

    file: Path | None
    line: str | None


def _load(file: Path) -> dict[str, Any] | None:
    try:
        report = json.loads(file.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    return report if isinstance(report, dict) else None


def _run_stamp(folder: Path) -> str | None:
    match = _RUN_STAMP.match(folder.name)
    return match.group() if match else None


def plan_reuse(
    results: Iterable[Path], root: Path, env: Mapping[str, str] | None = None, cwd: str | None = None,
) -> Reuse:
    """Whether the sheet needs the default model's clip rows of an earlier run, and which file gives them.

    Needed when the results hold a clip run with another model and none with the default model. The pick is the newest
    default-model clip `result.json` in `root/<run folder>/` by the folder's leading timestamp, from a folder that is not one
    of the results' and not newer than the earliest of them.
    """
    files = list(results)
    reports = [(file, _load(file)) for file in files]
    models = [_model(report) for _, report in reports if report and report.get("mode") == "separation"]
    if not models or DEFAULT_MODEL in models:
        return Reuse(None, None)
    own = {file.parent.resolve() for file in files}
    stamps = [stamp for file in files if (stamp := _run_stamp(file.parent))]
    limit = min(stamps) if stamps else None
    best: tuple[str, str, Path] | None = None
    for folder in sorted(root.iterdir()) if root.is_dir() else []:
        stamp = _run_stamp(folder)
        if stamp is None or folder.resolve() in own or (limit is not None and stamp >= limit):
            continue
        candidate = folder / "result.json"
        report = _load(candidate)
        if report and report.get("mode") == "separation" and _model(report) == DEFAULT_MODEL:
            best = max(best, (stamp, folder.name, candidate)) if best else (stamp, folder.name, candidate)
    if best is None:
        shown = redact(root.as_posix(), env, cwd)
        return Reuse(None, f"note: no earlier default-model clip run under {shown}, so the sheet has no {DEFAULT_MODEL} clip rows")
    shown = redact(best[2].as_posix(), env, cwd)
    return Reuse(best[2], f"reused, not run again: {shown} (newest earlier {DEFAULT_MODEL} clip run by folder timestamp)")


def _episode_identities(report: dict[str, Any]) -> set[str]:
    clips = report.get("clips") if isinstance(report.get("clips"), dict) else {}
    return {episode_identity(report, str(name), clip) for name, clip in clips.items() if isinstance(clip, dict)}


def plan_episode_reuse(
    results: Iterable[Path], root: Path, env: Mapping[str, str] | None = None, cwd: str | None = None,
) -> Reuse:
    """Whether the sheet needs the default model's rows of the same episode from an earlier run, and which file gives them.

    Needed when the results hold an episode run with another model and none with the default model. The pick is the newest
    `root/<run folder>/episode.json` of the default model by the folder's leading timestamp, from a folder that is not one of
    the results' and not newer than the earliest of them, for the same episode (`episode_identity`) and with its seam excerpt
    files on disk. A file that is broken, of another episode or without excerpts is passed over.
    """
    files = list(results)
    reports = [(file, _load(file)) for file in files]
    episodes = [report for _, report in reports if report and report.get("mode") == "episode"]
    if not episodes or any(_model(report) == DEFAULT_MODEL for report in episodes):
        return Reuse(None, None)
    wanted = set().union(*(_episode_identities(report) for report in episodes))
    own = {file.parent.resolve() for file in files}
    stamps = [stamp for file in files if (stamp := _run_stamp(file.parent))]
    limit = min(stamps) if stamps else None
    best: tuple[str, str, Path] | None = None
    for folder in sorted(root.iterdir()) if root.is_dir() else []:
        stamp = _run_stamp(folder)
        if stamp is None or folder.resolve() in own or (limit is not None and stamp >= limit):
            continue
        candidate = folder / "episode.json"
        report = _load(candidate)
        if not report or report.get("mode") != "episode" or _model(report) != DEFAULT_MODEL:
            continue
        if not _episode_identities(report) & wanted:
            continue
        try:
            has_excerpts = bool(rows_of(candidate))
        except ValueError:
            has_excerpts = False
        if has_excerpts:
            best = max(best, (stamp, folder.name, candidate)) if best else (stamp, folder.name, candidate)
    if best is None:
        shown = redact(root.as_posix(), env, cwd)
        return Reuse(None, f"note: no earlier default-model run of the same episode with excerpts under {shown}, so the sheet has no {DEFAULT_MODEL} episode rows")
    shown = redact(best[2].as_posix(), env, cwd)
    return Reuse(best[2], f"reused, not run again: {shown} (newest earlier {DEFAULT_MODEL} run of the same episode by folder timestamp)")


def add_missing(rows: list[Row]) -> list[Row]:
    """The rows plus a `missing` placeholder for every episode excerpt that one model has and another has not.

    Only rows of one episode (same identity) are compared, and only when two or more models have rows of it.
    """
    models: dict[str, set[str]] = {}
    have: dict[tuple[str, str, str], set[str]] = {}  # (identity, clip, kind) -> models that have the excerpt
    for row in rows:
        if row.episode is not None and not row.missing:
            models.setdefault(row.episode, set()).add(row.model)
            have.setdefault((row.episode, row.clip, row.kind), set()).add(row.model)
    extra = [
        Row(clip, model, kind, "", None, None, None, episode=identity, missing=True)
        for (identity, clip, kind), present in have.items()
        for model in sorted(models[identity] - present)
        if len(models[identity]) > 1
    ]
    return [*rows, *extra]


def _kind_key(kind: str) -> tuple[int, int]:
    if kind == "mix":
        return (0, 0)
    if kind == "background":
        return (1, 0)
    if kind == "seam max":
        return (3, 0)
    digits = re.search(r"\d+", kind)
    return (2, int(digits.group()) if digits else 0)


def sort_rows(rows: Iterable[Row]) -> list[Row]:
    """By clip, kind (mix, background, seam 1, 2 ..., seam max), then model: models of one excerpt are adjacent."""
    return sorted(rows, key=lambda row: (row.clip, _kind_key(row.kind), row.episode or "", row.model, row.path))


def _cell(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ")


def _fixed(value: float | None, digits: int) -> str:
    return ABSENT if value is None else f"{value:.{digits}f}"


def render(
    rows: list[Row], env: Mapping[str, str] | None = None, cwd: str | None = None, reused: Path | None = None,
    reused_episode: Path | None = None,
) -> str:
    """The markdown of the sheet; every cell is redacted. `reused` and `reused_episode` are the earlier result files
    (the clip run, the episode run) whose rows were added."""
    lines = [
        "# Listening sheet",
        "",
        "Listen to each excerpt (20 s) and fill in the three empty columns of its row. Nothing needs typing in a terminal:",
        "open this file in any text editor, write into the table cells and save it under the same name.",
        "Then send it back: paste the filled table into the chat or commit the saved file as it is.",
        "",
        "- **speech audible in background (yes/no):** can you still hear a voice or words in the excerpt?",
        "- **artefacts 1–5:** 1 = clean, 5 = very disturbing (swirls, pumping, holes where the music or effects should be).",
        "- **seam audible (yes/no):** for the `seam` rows only: do you hear a jump or change where two parts meet, in the middle?",
        "",
        "Rows of one excerpt for different models stand next to each other. The metrics are those of the result files:",
        "`voice_leakage` and `leakage_floor` (share of time with speech in the background stem, 0 = none, inside and outside the",
        "cues) and `voice_dB` (voice stem against the mix inside the cues). `absent` = the result file has no value, always for",
        "`mix` rows (the mix is not a stem). `seam` rows of the clips show the metrics of the run in parts, the `seam` rows of an",
        "episode those of the whole background stem against the episode's own ASR transcript. When two models have results of the",
        "same episode, the same seam number is the same time in both: a seam that only one model's run has shows `missing` in the",
        "excerpt cell of the other model's row (nothing to listen to there).",
        "",
        *(
            [
                f"The `{DEFAULT_MODEL}` clip rows were not measured in this run: they come from an earlier run, `{redact(reused.as_posix(), env, cwd)}`",
                "(reused, not run again). A metric that run did not record shows as `absent`.",
                "",
            ]
            if reused is not None
            else []
        ),
        *(
            [
                f"The `{DEFAULT_MODEL}` episode rows were not measured in this run: they come from an earlier run of the same episode, `{redact(reused_episode.as_posix(), env, cwd)}`",
                "(reused, not run again).",
                "",
            ]
            if reused_episode is not None
            else []
        ),
        "| " + " | ".join(COLUMNS) + " |",
        "|" + "|".join("---" for _ in COLUMNS) + "|",
    ]
    for row in rows:
        shown = "missing: this model's run has no such excerpt" if row.missing else f"`{row.path}`"
        cells = (
            row.clip, row.model, row.kind, shown, _fixed(row.voice_leakage, 3), _fixed(row.leakage_floor, 3),
            _fixed(row.voice_db, 1),
        )
        lines.append("| " + " | ".join(_cell(redact(cell, env, cwd)) for cell in cells) + " |  |  |  |")
    return "\n".join(lines) + "\n"


def claim_path(out_dir: Path, stamp: str) -> Path:
    """`listening-sheet_<date>.md`, or with `_2`, `_3` ... the first name no file has yet."""
    base = f"listening-sheet_{stamp}"
    target, number = out_dir / f"{base}.md", 1
    while target.exists():
        number += 1
        target = out_dir / f"{base}_{number}.md"
    return target


def write_sheet(
    results: Iterable[Path], out_dir: Path = DEFAULT_OUT_DIR, stamp: str | None = None,
    env: Mapping[str, str] | None = None, cwd: str | None = None, reused: Path | None = None,
    reused_episode: Path | None = None,
) -> tuple[Path | None, int, str, list[str]]:
    """Write the sheet of the result files: (path or None, row count, the one-line state, notes on unusable files).

    `reused` is an earlier result file (`plan_reuse`) and `reused_episode` an earlier episode result
    (`plan_episode_reuse`) whose rows are added to those of the result files. The row count is that of the excerpts;
    the `missing` placeholders are not counted.
    """
    stamp = stamp or date.today().strftime("%Y%m%d")
    files = list(results)
    rows: list[Row] = []
    notes: list[str] = []
    for file in files:
        try:
            rows.extend(rows_of(file))
        except ValueError as err:
            notes.append(f"{file}: {err}")
    if not files:
        return None, 0, NO_PART, notes
    if not rows:
        return None, 0, NO_ROWS, notes
    if reused is not None:
        try:
            rows.extend(rows_of(reused))
        except ValueError as err:
            notes.append(f"{reused}: {err}")
            reused = None
    if reused_episode is not None:
        try:
            rows.extend(rows_of(reused_episode))
        except ValueError as err:
            notes.append(f"{reused_episode}: {err}")
            reused_episode = None
    out_dir.mkdir(parents=True, exist_ok=True)
    target = claim_path(out_dir, stamp)
    target.write_text(render(sort_rows(add_missing(rows)), env, cwd, reused, reused_episode), encoding="utf-8")
    shown = redact(target.as_posix(), env, cwd)
    return target, len(rows), f"listening sheet: {shown} ({len(rows)} rows)", notes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("results", nargs="*", type=Path, help="result JSONs of the separation parts that ran")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR, help="folder of the sheet (default docs/benchmarks)")
    parser.add_argument("--date", help="YYYYMMDD of the file name (default: today)")
    parser.add_argument(
        "--reuse-from", type=Path, metavar="DIR",
        help="folder of the separation runs: when only another model ran, add the newest earlier default-model clip result",
    )
    args = parser.parse_args(argv)
    if args.date is not None and not re.fullmatch(r"\d{8}", args.date):
        parser.error("--date must be YYYYMMDD")
    reuse = plan_reuse(args.results, args.reuse_from) if args.reuse_from is not None else Reuse(None, None)
    episode_reuse = plan_episode_reuse(args.results, args.reuse_from) if args.reuse_from is not None else Reuse(None, None)
    try:
        _path, _count, state, notes = write_sheet(
            args.results, args.out_dir, args.date, reused=reuse.file, reused_episode=episode_reuse.file,
        )
    except OSError as err:
        print(f"error: the listening sheet could not be written: {redact(str(err))}", file=sys.stderr)
        return 1
    for note in notes:
        print(f"note: ignored {redact(note)}", file=sys.stderr)
    print(state)
    for line in (reuse.line, episode_reuse.line):
        if line:
            print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
