"""Words of a preview query and the word boxes to mark (M8-T14, split out of ``preview.py``).

``wanted_from_query`` turns the words of a search into the search form the index stores: text in
double quotes is one phrase, a word with separators (a code) is one sequence. ``marked_boxes``
picks the boxes of a page to highlight: a phrase or code is marked only where its words follow
each other, even across boxes (D-061). ``highlight_for`` turns a box into page fractions. Pure
functions, no I/O. Never log the text.

M14-T07 adds the kinds of the highlights: ``classify_word`` says whether a page word is the word
typed (EXACT) or matched after normalising (NORMALIZED); ``highlight_kinds`` gives one kind per
marked box, and a phrase or code is EXACT only when every word of its run is.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field

from docsearch.domain.preview import Highlight, WordBox
from docsearch.domain.search_explain import MatchKind
from docsearch.text.normalize import Normalizer, to_nfc
from docsearch.text.query_pieces import query_pieces, typed_words
from docsearch.text.snippet import marked_indexes, split_terms, split_words

_EDGE_PUNCTUATION = re.compile(r"^[\W_]+|[\W_]+$")


@dataclass(frozen=True)
class Wanted:
    """What to mark: single words, and word sequences that must appear together (search form).

    ``typed`` holds the words as the user typed them (NFC, casefolded, accents kept). It is not
    part of the comparison: two ``Wanted`` with the same search form are equal.
    """

    words: frozenset[str]
    sequences: frozenset[tuple[str, ...]]
    typed: frozenset[str] = field(default=frozenset(), compare=False)


def wanted_from_query(words: Sequence[str], normalizer: Normalizer) -> Wanted:
    """The query in search form, as the index stores it. Text in double quotes is one
    phrase; a word with separators (a code) is one sequence."""
    pieces = [piece.text for text in words for piece in query_pieces(text)]
    terms = [normalizer.normalize_for_search(piece) for piece in pieces]
    single, sequences = split_terms(terms)
    return Wanted(single, sequences, typed=typed_words(pieces))


def classify_word(box_text: str, typed: frozenset[str]) -> MatchKind:
    """EXACT when the text, NFC and casefolded with its outer punctuation removed, is a typed
    piece, or when every word in it was typed (a phrase of typed words is exact).

    Accents count: ``thanh`` is not the typed ``thành``. Case does not count.
    """
    folded = _EDGE_PUNCTUATION.sub("", " ".join(to_nfc(box_text).casefold().split()))
    words = split_words(folded)
    exact = folded in typed or (bool(words) and all(word in typed for word in words))
    return MatchKind.EXACT if exact else MatchKind.NORMALIZED


def box_token_owners(
    boxes: Sequence[WordBox], normalizer: Normalizer
) -> tuple[list[str], list[int]]:
    """The words of the boxes in search form, and the index of the box each word comes from."""
    tokens: list[str] = []
    owner: list[int] = []
    for index, box in enumerate(boxes):
        for token in split_words(normalizer.normalize_for_search(box.text)):
            tokens.append(token)
            owner.append(index)
    return tokens, owner


def _sequence_owners(
    boxes: Sequence[WordBox], sequences: frozenset[tuple[str, ...]], normalizer: Normalizer
) -> list[list[int]]:
    """For each run of a sequence on the page, the indexes of the boxes its words come from."""
    tokens, owner = box_token_owners(boxes, normalizer)
    runs: list[list[int]] = []
    for sequence in sequences:
        size = len(sequence)
        for start in range(len(tokens) - size + 1):
            if tuple(tokens[start : start + size]) == sequence:
                runs.append(owner[start : start + size])
    return runs


def highlight_kinds(
    boxes: Sequence[WordBox], marked: set[int], wanted: Wanted, normalizer: Normalizer
) -> tuple[MatchKind, ...]:
    """The kind of each marked box, in box order. A box of a run that has a folded word is
    NORMALIZED too: a phrase is exact only when all its words are typed as written."""
    kinds = {index: classify_word(boxes[index].text, wanted.typed) for index in marked}
    for run in _sequence_owners(boxes, wanted.sequences, normalizer):
        if any(kinds.get(index) is MatchKind.NORMALIZED for index in run):
            for index in run:
                kinds[index] = MatchKind.NORMALIZED
    return tuple(kinds[index] for index in sorted(marked))


def marked_boxes(boxes: Sequence[WordBox], wanted: Wanted, normalizer: Normalizer) -> set[int]:
    """Indexes of the boxes to highlight. A phrase or code is marked only where its words
    follow each other, even across boxes (D-061). ``normalizer`` gives the search form of
    each box text, as the index does."""
    tokens, owner = box_token_owners(boxes, normalizer)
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
