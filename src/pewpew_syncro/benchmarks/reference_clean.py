"""Remove the markup of hearing-impaired subtitles (sound hints, speaker names) from reference cues before scoring.

The bench applies it only to clips whose `metadata.json` has `"hearing_impaired_reference": true`; other references are
scored as they are. The rules work on each line of a cue text:

- A line that starts or ends with a music note (♪ ♫ ♬) is dropped, with the lyrics on it: `♪ ... ♪`, `♪～`.
- A bracket group at the start of a line is removed: `（アインズ）`, `(アインズ)`, `［笑い声］`, `[Musik]`, `(lacht)`,
  `(Tür knallt)`, also `【】` and `〔〕`. The rest of the line stays; a line that is empty afterwards is dropped.
- A group counts only if its text has a letter and at most `MAX_HINT_CHARS` characters, so `(1)` stays and a long
  parenthesised sentence is not taken for a hint.
- Brackets that do not start the line stay: `彼は（たぶん）来る`, `Er sagte (leise) nichts`. So do `「」` (dialogue)
  and `《》` (ruby, emphasis, narration): they never mark a hint.
- A speaker label at the start of a line is removed: German `AINZ:` (capitals) or `Ainz:` / `Herr Müller:` (one or two
  capitalised words), Japanese `アインズ：` (katakana, or kanji only, then a colon not followed by a digit).
  A colon inside a sentence stays: `Er sagte: komm`, `Um 12:30 geht es los`, `午後3：30`. Limit: a one-word
  label such as `Achtung:` at the start of a line is taken for a speaker.
- A leading dash of a two-speaker cue is removed (`- `, `– `, `— `, or `－`).
- A cue with no text left is dropped from the reference.
"""

from __future__ import annotations

import re
from dataclasses import replace

from pewpew_syncro.steps.base import Segment

MAX_HINT_CHARS = 30
NOTES = "♪♫♬"

_GROUP = re.compile(
    r"（([^（）]*)）|\(([^()]*)\)|［([^［］]*)］|\[([^\[\]]*)\]|【([^【】]*)】|〔([^〔〕]*)〕"
)
_DASH = re.compile(r"(?:[-–—]\s+|－)")
_LABELS = (
    re.compile(r"[A-ZÄÖÜ][A-ZÄÖÜ0-9 .\-]{0,24}:(?:\s+|$)"),
    re.compile(r"[A-ZÄÖÜ][a-zäöüß]+(?: [A-ZÄÖÜ][a-zäöüß]+)?:(?:\s+|$)"),
    re.compile(r"(?:[ァ-ヶ・ーｦ-ﾟ]{1,12}|[一-鿿々]{1,6})[：:](?!\d)\s*"),
)


def _strip_start(line: str) -> str:
    """One rule applied at the start of `line`: a dash, a bracket group or a speaker label; the line if none fits."""
    if dash := _DASH.match(line):
        return line[dash.end() :]
    if group := _GROUP.match(line):
        inside = next(part for part in group.groups() if part is not None)
        if 0 < len(inside.strip()) <= MAX_HINT_CHARS and any(char.isalpha() for char in inside):
            return line[group.end() :].lstrip()
    for label in _LABELS:
        if match := label.match(line):
            return line[match.end() :]
    return line


def clean_line(line: str) -> str:
    """The line without hint markup, "" when nothing else is left; a line without markup is returned as it is."""
    current = line
    while True:
        probe = current.strip()
        if probe and (probe[0] in NOTES or probe[-1] in NOTES):
            return ""
        shorter = _strip_start(probe)
        if shorter == probe:
            return line if current is line else probe
        current = shorter


def clean_text(text: str) -> str:
    """The cue text without hint markup; "" when nothing is left."""
    return "\n".join(line for line in map(clean_line, text.split("\n")) if line.strip())


def clean_cues(cues: list[Segment]) -> list[Segment]:
    """The cues with cleaned text; a cue that is empty afterwards is dropped."""
    cleaned = [replace(cue, text=clean_text(cue.text)) for cue in cues]
    return [cue for cue in cleaned if cue.text]
