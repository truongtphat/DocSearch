"""Words of a preview query and the word boxes to mark (M8-T14, split out of ``preview.py``).

``wanted_from_query`` turns the words of a search into the search form the index stores: text in
double quotes is one phrase, a word with separators (a code) is one sequence. ``marked_boxes``
picks the boxes of a page to highlight: a phrase or code is marked only where its words follow
each other, even across boxes (D-061). ``highlight_for`` turns a box into page fractions. Pure
functions, no I/O. Never log the text.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from docsearch.domain.preview import Highlight, WordBox
from docsearch.text.normalize import Normalizer
from docsearch.text.snippet import marked_indexes, split_terms, split_words

_PIECE = re.compile(r'"([^"]*)"?|([^\s"]+)')


@dataclass(frozen=True)
class Wanted:
    """What to mark: single words, and word sequences that must appear together (search form)."""

    words: frozenset[str]
    sequences: frozenset[tuple[str, ...]]


def wanted_from_query(words: Sequence[str], normalizer: Normalizer) -> Wanted:
    """The query in search form, as the index stores it. Text in double quotes is one
    phrase; a word with separators (a code) is one sequence."""
    terms = [
        normalizer.normalize_for_search(match.group(1) or match.group(2) or "")
        for text in words
        for match in _PIECE.finditer(text)
    ]
    single, sequences = split_terms(terms)
    return Wanted(single, sequences)


def marked_boxes(boxes: Sequence[WordBox], wanted: Wanted, normalizer: Normalizer) -> set[int]:
    """Indexes of the boxes to highlight. A phrase or code is marked only where its words
    follow each other, even across boxes (D-061). ``normalizer`` gives the search form of
    each box text, as the index does."""
    tokens: list[str] = []
    owner: list[int] = []
    for index, box in enumerate(boxes):
        for token in split_words(normalizer.normalize_for_search(box.text)):
            tokens.append(token)
            owner.append(index)
    marked = marked_indexes(tokens, wanted.words, wanted.sequences)
    return {owner[position] for position in marked}


def highlight_for(box: WordBox, width_pt: float, height_pt: float) -> Highlight:
    """The rectangle of ``box`` as fractions of the page (``width_pt`` x ``height_pt``)."""
    return Highlight(
        x0=_clamp(box.x0 / width_pt),
        y0=_clamp(box.y0 / height_pt),
        x1=_clamp(box.x1 / width_pt),
        y1=_clamp(box.y1 / height_pt),
    )


def _clamp(value: float) -> float:
    return min(1.0, max(0.0, value))
