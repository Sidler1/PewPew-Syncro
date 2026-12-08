"""Dub timing: how long a German cue takes to speak against the time its cue slot gives (CPU only, stdlib only).

`python -m pewpew_syncro.benchmarks.dub_timing [--clips NAME ...] [--top N] [--json FILE] [--output FILE] [DE.SRT ...]`
reads German SRT files (default: the `de.srt` of every folder under `benchmarks/clips/`, or only the `--clips` named; any
other `de.srt`, for example an episode's output, as an argument) and prints a markdown report. No model, no GPU, no media.

Per cue the German syllables are estimated (`count_syllables`), the speaking time is `syllables / SYLLABLES_PER_SECOND_DE` and
the ratio is that time over the slot (`end - start`). A ratio above 1.0 means the German text, spoken at a typical conversational
rate, does not fit its slot. A paired Japanese file (`ja.srt` next to `de.srt`, or `<clip>.ja.srt` next to `<clip>.de.srt`) is
optional; it only adds the Japanese text and slot of the cue that overlaps most, for reading alongside.

A cue with a slot of zero or less is skipped as `zero_length`, a cue without a syllable (empty text, only punctuation or
music notes) as `empty`; both are counted per file and never enter a median or share. It is an estimate, not a measurement
of how long a voice takes.
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path

from pewpew_syncro.benchmarks.fetch import CLIPS_DIR
from pewpew_syncro.benchmarks.metrics import parse_srt
from pewpew_syncro.steps.base import Segment

# Typical rate of German speech in syllables per second, pauses left out: 5.97 for German in Pellegrino, Coupé and Marsico,
# "A cross-language perspective on speech information rate", Language 87(3), 2011, pp. 539-558 (read texts, ~ 6 syllables/s;
# the same paper has 6.19 for English and 7.84 for Japanese). It is a rate of read-aloud speech, so a conversational or
# acted line can be a little slower or faster; the ratio is an estimate and only the order of magnitude is meant to carry.
SYLLABLES_PER_SECOND_DE = 5.97

SHARE_THRESHOLDS = (1.0, 1.2, 1.5)  # the ratios above which a share of cues is reported
DEFAULT_TOP = 5  # longest-ratio cues listed per file and in total

_VOWELS = frozenset("aeiouyäöü")
# Two letters spoken as one syllable: the diphthongs (ei, ie, au, eu, äu, and ai, ay, ey as spelled in Mai, Bayern, Meyer) and the
# doubled vowels of long vowels (aa, ee, oo: Haar, Tee, Boot). Any other pair of vowels is two syllables (Poet, Museum).
_ONE_SYLLABLE = frozenset({"ei", "ie", "au", "eu", "äu", "ai", "ay", "ey", "aa", "ee", "oo"})
_TAG = re.compile(r"<[^>]*>|\{[^}]*\}")  # subtitle markup such as <i> and {\an8}
_NUMBER = re.compile(r"\d+")
_SPACE = re.compile(r"\s+")


def clean_text(text: str) -> str:
    """The cue text on one line, without subtitle markup."""
    return _SPACE.sub(" ", _TAG.sub("", text)).strip()


def _number_syllables(digits: str) -> int:
    """German syllables of a number read aloud, roughly: one digit is one word (eins, zwei, drei, sieben ...), so one syllable;
    a longer number needs about two syllables per digit (23 dreiundzwanzig 4, 1936 neunzehnhundertsechsunddreißig 9)."""
    return 1 if len(digits) == 1 else 2 * len(digits)


def count_syllables(text: str) -> int:
    """The German syllables of a text, by its vowel groups.

    A vowel (a e i o u y ä ö ü) is a syllable; the pairs in `_ONE_SYLLABLE` count once; a `u` after `q` is part of the
    consonant (Quelle). A run of digits is a number read aloud (`_number_syllables`). Letters of other scripts and
    punctuation count nothing. The count is heuristic: a final `ie` (Familie) and compound words with a vowel pair at the
    seam (Theater, Museum are fine, Kleie is not) can be off by one.
    """
    text = _NUMBER.sub(lambda m: f" {' '.join('a' * _number_syllables(m.group()))} ", clean_text(text).casefold())
    total = 0
    i = 0
    while i < len(text):
        char = text[i]
        if char in _VOWELS and not (char == "u" and i > 0 and text[i - 1] == "q"):
            total += 1
            i += 2 if text[i : i + 2] in _ONE_SYLLABLE else 1
        else:
            i += 1
    return total


@dataclass(frozen=True)
class CueTiming:
    """One German cue with its estimate; `ja_text` and `ja_slot` are those of the Japanese cue that overlaps most, if paired."""

    index: int
    start: float
    end: float
    text: str
    chars: int
    syllables: int
    slot: float
    speaking_time: float
    ratio: float
    ja_text: str | None = None
    ja_slot: float | None = None
    file: str = ""


@dataclass
class FileTiming:
    """The cues of one file that were estimated, and how many were skipped."""

    name: str
    cues: list[CueTiming] = field(default_factory=list)
    skipped_zero_length: int = 0
    skipped_empty: int = 0


def estimate(index: int, cue: Segment, rate: float = SYLLABLES_PER_SECOND_DE, file: str = "") -> CueTiming | str:
    """The estimate of one cue, or `"zero_length"` / `"empty"` when it is skipped (zero length is checked first)."""
    slot = cue.end - cue.start
    if slot <= 0:
        return "zero_length"
    text = clean_text(cue.text)
    syllables = count_syllables(text)
    if syllables == 0:
        return "empty"
    speaking_time = syllables / rate
    return CueTiming(index, cue.start, cue.end, text, len(text), syllables, slot, speaking_time, speaking_time / slot, file=file)


def _overlap(a: Segment, b: Segment) -> float:
    return min(a.end, b.end) - max(a.start, b.start)


def pair_japanese(cue: CueTiming, ja_cues: Sequence[Segment]) -> CueTiming:
    """The cue with the text and slot of the Japanese cue that overlaps it most (unchanged without any overlap)."""
    best = max(ja_cues, key=lambda ja: _overlap(Segment(cue.start, cue.end, ""), ja), default=None)
    if best is None or _overlap(Segment(cue.start, cue.end, ""), best) <= 0:
        return cue
    return CueTiming(**{**asdict(cue), "ja_text": clean_text(best.text), "ja_slot": best.end - best.start})


def analyse(name: str, cues: Sequence[Segment], ja_cues: Sequence[Segment] = (), rate: float = SYLLABLES_PER_SECOND_DE) -> FileTiming:
    """The estimates of the cues of one file; `ja_cues` (optional) only add the Japanese text and slot."""
    result = FileTiming(name)
    for index, cue in enumerate(cues, 1):
        item = estimate(index, cue, rate, name)
        if item == "zero_length":
            result.skipped_zero_length += 1
        elif item == "empty":
            result.skipped_empty += 1
        else:
            assert isinstance(item, CueTiming)
            result.cues.append(pair_japanese(item, ja_cues) if ja_cues else item)
    return result


def summarise(cues: Sequence[CueTiming], top: int = DEFAULT_TOP) -> dict:
    """Cue count, median ratio, the shares above each of `SHARE_THRESHOLDS` and the `top` cues of the longest ratio.

    Without a cue the median and the shares are None (never a division by zero).
    """
    ratios = [cue.ratio for cue in cues]
    return {
        "cues": len(cues),
        "median_ratio": statistics.median(ratios) if ratios else None,
        "shares": {f"{limit:.1f}": (sum(r > limit for r in ratios) / len(ratios) if ratios else None) for limit in SHARE_THRESHOLDS},
        "longest": [asdict(cue) for cue in sorted(cues, key=lambda cue: (-cue.ratio, cue.index))[: max(top, 0)]],
    }


def report(files: Sequence[FileTiming], top: int = DEFAULT_TOP) -> dict:
    """The summary per file and in total (all estimated cues of all files together)."""
    per_file = [
        {
            "name": file.name,
            "skipped_zero_length": file.skipped_zero_length,
            "skipped_empty": file.skipped_empty,
            **summarise(file.cues, top),
        }
        for file in files
    ]
    everything = [cue for file in files for cue in file.cues]
    total = {
        "name": "total",
        "skipped_zero_length": sum(file.skipped_zero_length for file in files),
        "skipped_empty": sum(file.skipped_empty for file in files),
        **summarise(everything, top),
    }
    return {
        "syllables_per_second_de": SYLLABLES_PER_SECOND_DE,
        "thresholds": list(SHARE_THRESHOLDS),
        "files": per_file,
        "total": total,
    }


def _fmt(value: float | None, digits: int = 2) -> str:
    return "n/a" if value is None else f"{value:.{digits}f}"


def _percent(value: float | None) -> str:
    return "n/a" if value is None else f"{100 * value:.1f} %"


def _cell(text: str) -> str:
    return text.replace("|", "\\|")


def render(data: dict) -> str:
    """The report as markdown."""
    limits = [f"{limit:.1f}" for limit in data["thresholds"]]
    lines = [
        "# Dub timing: German speaking time against the cue slot",
        "",
        (f"Estimate of {data['syllables_per_second_de']} syllables per second (German, "
        "[Pellegrino, Coupé and Marsico 2011](https://doi.org/10.1353/lan.2011.0057)). Ratio = estimated speaking time / "
        "cue slot (end - start); above 1.0 the text does not fit its slot at that rate. Cues with a zero-length slot or "
        "without a syllable are skipped and counted separately."),
        "",
        "| file | cues | skipped (zero length) | skipped (empty) | median ratio | " + " | ".join(f"> {x}" for x in limits) + " |",
        "| --- | ---: | ---: | ---: | ---: | " + " | ".join("---:" for _ in limits) + " |",
    ]
    for entry in [*data["files"], data["total"]]:
        shares = " | ".join(_percent(entry["shares"][x]) for x in limits)
        lines.append(
            f"| {_cell(entry['name'])} | {entry['cues']} | {entry['skipped_zero_length']} | {entry['skipped_empty']} | "
            f"{_fmt(entry['median_ratio'])} | {shares} |"
        )
    for entry in [*data["files"], data["total"]]:
        if not entry["longest"]:
            continue
        lines += ["", f"## Longest ratios: {entry['name']}", ""]
        with_ja = any(cue["ja_text"] is not None for cue in entry["longest"])
        with_file = entry is data["total"]
        header = ["file"] * with_file + ["cue", "text", "slot s", "syllables", "estimate s", "ratio"] + ["ja slot s", "ja text"] * with_ja
        lines += ["| " + " | ".join(header) + " |", "| " + " | ".join("---" for _ in header) + " |"]
        for cue in entry["longest"]:
            row = [_cell(cue["file"])] * with_file + [
                str(cue["index"]), _cell(cue["text"]), _fmt(cue["slot"]), str(cue["syllables"]),
                _fmt(cue["speaking_time"]), _fmt(cue["ratio"]),
            ]
            if with_ja:
                row += [_fmt(cue["ja_slot"]), _cell(cue["ja_text"] or "")]
            lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines) + "\n"


def ja_path(de_path: Path) -> Path | None:
    """The Japanese file that belongs to a German one (`de.srt` -> `ja.srt`, `X.de.srt` -> `X.ja.srt`), if it exists."""
    if de_path.name == "de.srt":
        other = de_path.with_name("ja.srt")
    elif de_path.name.endswith(".de.srt"):
        other = de_path.with_name(de_path.name[: -len("de.srt")] + "ja.srt")
    else:
        return None
    return other if other.is_file() else None


def analyse_file(path: Path, name: str | None = None, rate: float = SYLLABLES_PER_SECOND_DE) -> FileTiming:
    """Read a German SRT (and its Japanese pair, if there is one) and estimate its cues."""
    ja = ja_path(path)
    ja_cues = parse_srt(ja.read_text(encoding="utf-8")) if ja else []
    return analyse(name or path.name, parse_srt(path.read_text(encoding="utf-8")), ja_cues, rate)


def clip_references(clips_dir: Path, names: Sequence[str] | None = None) -> list[tuple[str, Path]]:
    """The `de.srt` of the clip folders (all, or those in `names`), as (clip name, path), sorted by name."""
    found = [(folder.name, folder / "de.srt") for folder in sorted(clips_dir.glob("*")) if (folder / "de.srt").is_file()]
    return [item for item in found if names is None or item[0] in names]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Estimate the German speaking time of each cue against its cue slot.")
    parser.add_argument("srt", nargs="*", type=Path, metavar="DE.SRT", help="German SRT files (default: the clip references)")
    parser.add_argument("--clips", nargs="+", metavar="NAME", help="only these clips of benchmarks/clips (without DE.SRT)")
    parser.add_argument("--top", type=int, default=DEFAULT_TOP, help="longest-ratio cues listed (default: %(default)s)")
    parser.add_argument("--json", type=Path, metavar="FILE", help="also write the report as JSON")
    parser.add_argument("--output", type=Path, metavar="FILE", help="also write the markdown report to this file")
    args = parser.parse_args(argv)
    sources = [(path.name if path.name != "de.srt" else path.parent.name, path) for path in args.srt]
    if not args.srt:
        sources = clip_references(CLIPS_DIR, args.clips)
    if not sources:
        print("no de.srt found", file=sys.stderr)
        return 2
    files = []
    for name, path in sources:
        try:
            files.append(analyse_file(path, name))
        except (OSError, UnicodeDecodeError) as err:
            print(f"cannot read {path}: {err}", file=sys.stderr)
            return 2
    data = report(files, args.top)
    markdown = render(data)
    print(markdown, end="")
    if args.output:
        args.output.write_text(markdown, encoding="utf-8")
    if args.json:
        args.json.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
