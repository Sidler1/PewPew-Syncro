"""A cheap rule that tells vocalizations (shouts, gasps, laughs) from speech by the recognised text.

Conservative: only short, kana-only text qualifies; everything else, and any question mark, stays speech.
"""

from __future__ import annotations

SPEECH = "speech"
VOCALIZATION = "vocalization"

MAX_KANA = 10
_PUNCTUATION = set("…・、。！!〜~？?　 .,")
_STRETCH = set("ーっッ")
# A repeated base character counts when it is a vowel (あー, おお) or occurs this often (ははは).
_VOWELS = set("あうお")
_MIN_REPEATS = 3
_INTERJECTIONS = (
    "くっ", "ぐっ", "ぐあ", "ぐわ", "うわ", "わあ", "ひっ", "ふん", "ふっ", "ちっ", "はあ", "ふう",
    "きゃあ", "ぎゃあ", "うおお", "うわあ", "ううう",
)


def _hiragana(text: str) -> str:
    """Katakana as hiragana and the small vowels ぁぃぅぇぉ as normal ones."""
    out = []
    for char in text:
        if "ァ" <= char <= "ヶ":
            char = chr(ord(char) - 0x60)
        if char in "ぁぃぅぇぉ":
            char = chr(ord(char) + 1)
        out.append(char)
    return "".join(out)


def _key(kana: str) -> str:
    """Without stretch marks, a final っ and repeated vowels: `うわああっ` -> `うわあ`."""
    out: list[str] = []
    for char in _hiragana(kana):
        if char != "ー" and not (out and out[-1] == char and char in "あいうえお"):
            out.append(char)
    return "".join(out).rstrip("っ")


_KEYS = {_key(word) for word in _INTERJECTIONS}


def _is_kana(char: str) -> bool:
    return "ぁ" <= char <= "ゖ" or "ァ" <= char <= "ヶ" or char == "ー"


def classify(text: str) -> str:
    """`VOCALIZATION` for a short kana-only shout, gasp or laugh, else `SPEECH`.

    Vocalizations are known interjections (くっ, うわ, ぐあ, はぁ, きゃあ ...), stretched or repeated
    vowels (あー, ああっ) and a repeated laugh (ははは). Kanji, other scripts, a question mark ("はぁ？" is
    "Huh?"), a single mora and any ordinary word stay speech.
    """
    text = text.strip()
    kana = "".join(char for char in text if char not in _PUNCTUATION)
    if not kana or len(kana) > MAX_KANA:
        return SPEECH
    if any(char in "？?" for char in text) or not all(_is_kana(char) for char in kana):
        return SPEECH
    if len(kana) >= 2 and _key(kana) in _KEYS:
        return VOCALIZATION
    base = {char for char in _hiragana(kana) if char not in _STRETCH}
    if len(kana) >= 2 and len(base) == 1:
        (char,) = base
        if char in _VOWELS or _hiragana(kana).count(char) >= _MIN_REPEATS:
            return VOCALIZATION
    return SPEECH
