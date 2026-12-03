"""Text normalisation for search: NFC, accent stripping, case, pack fold maps (D-004).

Every output is built one input character at a time, so `len(out) == len(to_nfc(text))`
always holds. Search offsets therefore map straight back onto the NFC original text.
Pure functions, no I/O. Never log the text that is passed in.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Mapping, Sequence

from docsearch.text.languages.base import LanguagePack, merge_fold_maps

_MARK_CATEGORY = "Mn"
_SPACE = " "


def to_nfc(text: str) -> str:
    """Canonical composition (NFC). Search offsets refer to this form."""
    return unicodedata.normalize("NFC", text)


def _strip_mark(ch: str) -> str:
    """Base letter of a precomposed character, when it differs only by combining marks.

    `ệ` -> `e`, `ư` -> `u`. Characters whose decomposition is not base + marks (Hangul
    syllables, for example) are returned unchanged.
    """
    decomposed = unicodedata.normalize("NFD", ch)
    if len(decomposed) > 1 and all(
        unicodedata.category(mark) == _MARK_CATEGORY for mark in decomposed[1:]
    ):
        return decomposed[0]
    return ch


def _lower_char(ch: str) -> str:
    """Lower-case one character. Characters whose lower case has two characters stay as they are."""
    lowered = ch.lower()
    return lowered if len(lowered) == 1 else ch


class Normalizer:
    """Search normalisation driven by the fold maps of the enabled language packs.

    Build it once at startup from the enabled packs (`Normalizer(packs)`). Fold rules are
    validated then: each fold maps one character to one character, and no two packs disagree.
    """

    def __init__(self, packs: Sequence[LanguagePack]) -> None:
        self._fold: Mapping[str, str] = merge_fold_maps(packs)

    def to_nfc(self, text: str) -> str:
        """Canonical composition (NFC)."""
        return to_nfc(text)

    def fold_accents(self, text: str) -> str:
        """Remove accents and apply the fold maps. Case is kept, so offsets and capitals survive."""
        return "".join(self._fold_char(_strip_mark(ch)) for ch in to_nfc(text))

    def normalize_for_search(self, text: str, *, keep_accents: bool = False) -> str:
        """Index and search form: NFC, accents stripped, lower case, fold maps applied.

        With ``keep_accents`` (the ``--exact`` search) only NFC and lower case are applied.
        """
        nfc = to_nfc(text)
        if keep_accents:
            return "".join(_lower_char(ch) for ch in nfc)
        return "".join(self._fold_char(_lower_char(_strip_mark(ch))) for ch in nfc)

    def normalize_query(self, text: str, *, exact: bool = False) -> str:
        """Search form of a user query: normalised like the index, whitespace collapsed."""
        normalised = self.normalize_for_search(text, keep_accents=exact)
        return _SPACE.join(normalised.split())

    def _fold_char(self, ch: str) -> str:
        """Apply the fold map to one character. Capitals keep their capital when the target
        is a single character, so `Đ` -> `D`."""
        target = self._fold.get(ch)
        if target is None:
            return ch
        if ch.isupper():
            upper = target.upper()
            if len(upper) == 1:
                return upper
        return target
