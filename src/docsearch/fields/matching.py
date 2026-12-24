"""Folding and OCR-tolerant word matching for the document readers (M15-T04). Pure, no I/O.

``fold`` removes accents and lower-cases a text without changing its length, so an offset in the
folded text is an offset in the NFC original. ``contains_words`` matches a phrase whose words come
in order and next to each other, allowing the errors OCR makes: one wrong, missing or extra
character in a word of 4+ letters; for shorter words only the OCR confusions (0/o, 1/l/i, 5/s,
8/b). Never log the text passed in.
"""

from __future__ import annotations

import functools
import re
from collections.abc import Iterator, Sequence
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


def _matches_at(words: Sequence[str], phrase: Sequence[str], start: int) -> bool:
    if not phrase or start + len(phrase) > len(words):
        return False
    return all(same_word(p, words[start + k]) for k, p in enumerate(phrase))


@functools.lru_cache(maxsize=1024)
def _phrase_words(phrase: str) -> tuple[str, ...]:
    """The words of a phrase. Phrases are the fixed wordings of the rules, never document text."""
    return tuple(tokens(phrase))


class _LineWords:
    """The words of one line, split and folded once however many phrases are looked for."""

    def __init__(self, line: str) -> None:
        folded = fold(line)
        self._runs = [match.span() for match in _WORD_RE.finditer(folded)]
        self._words = [folded[start:end] for start, end in self._runs]
        self._places: dict[str, list[int]] = {}
        for index, word in enumerate(self._words):
            self._places.setdefault(word.translate(_OCR_CONFUSIONS), []).append(index)

    @property
    def words(self) -> list[str]:
        """The folded words of the line, in order."""
        return self._words

    def _starts(self, first: str) -> Sequence[int]:
        """The places where a phrase that begins with ``first`` may begin."""
        if len(first) < MIN_LONG_WORD:
            return self._places.get(first.translate(_OCR_CONFUSIONS), ())
        # A long word matches only a word whose length differs by at most one (see same_word).
        length = len(first)
        return [i for i, word in enumerate(self._words) if -1 <= len(word) - length <= 1]

    def hits(self, phrase: str) -> Iterator[tuple[int, int]]:
        """Each place where ``phrase`` matches, as ``(start, end)`` offsets in the line."""
        target = _phrase_words(phrase)
        if not target:
            return
        for start in self._starts(target[0]):
            if _matches_at(self._words, target, start):
                yield self._runs[start][0], self._runs[start + len(target) - 1][1]


def _deletions(word: str) -> set[str]:
    """The word and every word made by deleting one of its letters: two words are one edit apart
    only when they share one of these, so the index below finds the candidates of a long word."""
    return {word, *(word[:i] + word[i + 1 :] for i in range(len(word)))}


_WordIndex = tuple[dict[str, tuple[int, ...]], dict[str, tuple[int, ...]]]


def _add_word(
    short: dict[str, list[int]], long_: dict[str, list[int]], word: str, pos: int
) -> None:
    """Files a phrase's edge word under its spelling (short) or its deletions (long)."""
    if len(word) < MIN_LONG_WORD:
        short.setdefault(word.translate(_OCR_CONFUSIONS), []).append(pos)
    else:
        for variant in _deletions(word):
            long_.setdefault(variant, []).append(pos)


@functools.lru_cache(maxsize=64)
def _edge_index(phrases: tuple[str, ...]) -> tuple[_WordIndex, _WordIndex]:
    """The phrases by their first word and by their last word (see ``_add_word``). A phrase can
    only match a line that holds both; the candidates are checked by ``hits``."""
    first: tuple[dict[str, list[int]], dict[str, list[int]]] = ({}, {})
    last: tuple[dict[str, list[int]], dict[str, list[int]]] = ({}, {})
    for position, phrase in enumerate(phrases):
        target = _phrase_words(phrase)
        if target:
            _add_word(*first, target[0], position)
            _add_word(*last, target[-1], position)
    return _frozen(first), _frozen(last)


def _frozen(index: tuple[dict[str, list[int]], dict[str, list[int]]]) -> _WordIndex:
    return {k: tuple(v) for k, v in index[0].items()}, {k: tuple(v) for k, v in index[1].items()}


def _lookup(index: _WordIndex, word: str) -> set[int]:
    """The phrases whose edge word may be ``word`` (same rule as ``same_word``)."""
    short, long_ = index
    found = set(short.get(word.translate(_OCR_CONFUSIONS), ()))
    for variant in _deletions(word):
        found.update(long_.get(variant, ()))
    return found


def _possible_phrases(words: _LineWords, phrases: tuple[str, ...]) -> set[int]:
    """The indices of the phrases whose first word and last word may both match a word of the
    line."""
    first, last = _edge_index(phrases)
    starts: set[int] = set()
    ends: set[int] = set()
    for word in set(words.words):
        starts |= _lookup(first, word)
        ends |= _lookup(last, word)
    return starts & ends


def phrase_hits(line: str, phrases: Sequence[str]) -> Iterator[tuple[str, int, int]]:
    """``(phrase, start, end)`` of every match in ``line``, phrase by phrase, in line order.

    The offsets are the same in the NFC original, because ``fold`` keeps the length. Only the
    phrases whose first word can match a word of the line are tried (the same answers, faster).
    """
    words = _LineWords(line)
    key = tuple(phrases)
    possible = _possible_phrases(words, key)
    for index in sorted(possible):
        phrase = key[index]
        for start, end in words.hits(phrase):
            yield phrase, start, end


def contains_words(line: str, phrase: str) -> bool:
    """True when the words of ``phrase`` appear in ``line`` in order and next to each other."""
    return next(_LineWords(line).hits(phrase), None) is not None


def starts_with_words(line: str, phrase: str) -> bool:
    """As ``contains_words``, but the phrase must be the first words of the line."""
    return _starts_with(tokens(line), phrase)


def starts_with_any(line: str, phrases: tuple[str, ...]) -> bool:
    """True when the line starts with one of ``phrases``."""
    words = tokens(line)
    return any(_starts_with(words, phrase) for phrase in phrases)


def _starts_with(words: Sequence[str], phrase: str) -> bool:
    return _matches_at(words, _phrase_words(phrase), 0)


def word_hits(line: str, phrase: str) -> int:
    """How many words of ``phrase`` occur somewhere in ``line`` (each word counted once)."""
    line_words = tokens(line)
    return sum(1 for word in _phrase_words(phrase) if any(same_word(word, w) for w in line_words))
