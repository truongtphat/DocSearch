"""Folding and OCR-tolerant word matching for the document readers (M15-T04). Pure, no I/O.

``fold`` removes accents and lower-cases a text without changing its length, so an offset in the
folded text is an offset in the NFC original. ``contains_words`` matches a phrase whose words come
in order and next to each other, allowing the errors OCR makes: one wrong, missing or extra
character in a word of 4+ letters; for shorter words only the OCR confusions (0/o, 1/l/i, 5/s,
8/b). Never log the text passed in.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Final

from docsearch.text.languages import builtin_packs
from docsearch.text.normalize import Normalizer, to_nfc

MIN_LONG_WORD: Final = 4

_NORMALIZER: Final = Normalizer(builtin_packs())
_WORD_RE: Final = re.compile(r"\w+")
_OCR_CONFUSIONS: Final = str.maketrans({"0": "o", "1": "l", "i": "l", "5": "s", "8": "b"})


class _FoldTable(dict[int, str]):
    """The folded form of each character, worked out once: the rules fold the same lines often.

    Holds single characters only, never document text.
    """

    def __missing__(self, code: int) -> str:
        folded = _NORMALIZER.normalize_for_search(chr(code))
        self[code] = folded
        return folded


_FOLD_TABLE: Final = _FoldTable()


def fold(text: str) -> str:
    """Accents removed, lower case, fold map applied. Same length as the NFC input."""
    return to_nfc(text).translate(_FOLD_TABLE)


def tokens(text: str) -> list[str]:
    """The words of the folded text: runs of letters and digits."""
    return _WORD_RE.findall(fold(text))


def _one_edit_apart(a: str, b: str) -> bool:
    """True when ``a`` and ``b`` differ by at most one substitution, insertion or deletion."""
    if a == b:
        return True
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) > len(b):
        a, b = b, a
    i = 0
    while i < len(a) and a[i] == b[i]:
        i += 1
    if len(a) == len(b):
        return a[i + 1 :] == b[i + 1 :]
    return a[i:] == b[i + 1 :]


def same_word(phrase_word: str, line_word: str) -> bool:
    """One phrase word against one line word, with the tolerance described in the module."""
    if len(phrase_word) >= MIN_LONG_WORD:
        return _one_edit_apart(phrase_word, line_word)
    return phrase_word.translate(_OCR_CONFUSIONS) == line_word.translate(_OCR_CONFUSIONS)


def _matches_at(words: list[str], phrase: list[str], start: int) -> bool:
    if not phrase or start + len(phrase) > len(words):
        return False
    return all(same_word(p, words[start + k]) for k, p in enumerate(phrase))


def _phrase_hits(line: str, phrase: str) -> Iterator[tuple[int, int]]:
    """Each place where ``phrase`` matches ``line``, as ``(start, end)`` offsets in the line."""
    folded = fold(line)
    runs = [(m.start(), m.end()) for m in _WORD_RE.finditer(folded)]
    words = [folded[s:e] for s, e in runs]
    target = tokens(phrase)
    if not target:
        return
    head = len(target[0])
    for start, word in enumerate(words):
        # A word can match only when its length is within one of the phrase word (see same_word).
        if abs(len(word) - head) <= 1 and _matches_at(words, target, start):
            yield runs[start][0], runs[start + len(target) - 1][1]


def find_words(line: str, phrase: str) -> tuple[int, int] | None:
    """Offsets ``(start, end)`` of the first place ``phrase`` matches ``line``, or None.

    The offsets are the same in the NFC original, because ``fold`` keeps the length.
    """
    return next(_phrase_hits(line, phrase), None)


def phrase_hits(line: str, phrase: str) -> tuple[tuple[int, int], ...]:
    """Offsets of every place where ``phrase`` matches ``line``, in order."""
    return tuple(_phrase_hits(line, phrase))


def contains_words(line: str, phrase: str) -> bool:
    """True when the words of ``phrase`` appear in ``line`` in order and next to each other."""
    return find_words(line, phrase) is not None


def starts_with_words(line: str, phrase: str) -> bool:
    """As ``contains_words``, but the phrase must be the first words of the line."""
    return _matches_at(tokens(line), tokens(phrase), 0)


def starts_with_any(line: str, phrases: tuple[str, ...]) -> bool:
    """True when the line starts with one of ``phrases``."""
    return any(starts_with_words(line, phrase) for phrase in phrases)


def word_hits(line: str, phrase: str) -> int:
    """How many words of ``phrase`` occur somewhere in ``line`` (each word counted once)."""
    line_words = tokens(line)
    return sum(1 for word in tokens(phrase) if any(same_word(word, w) for w in line_words))
