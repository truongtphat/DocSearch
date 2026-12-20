"""Pieces of a search text, and the words the user typed (M14-T07).

Text in double quotes is one piece (a phrase); the other pieces are separated by whitespace. The
query parser, the preview and the search explanation all split text here, so the rule lives once.
``typed_words`` gives the typed words in the form the match is checked against: NFC, casefolded,
accents kept. Pure functions, no I/O. Never log the text passed in.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

from docsearch.text.normalize import to_nfc
from docsearch.text.snippet import split_words

_PIECE = re.compile(r'"([^"]*)"?|([^\s"]+)')


@dataclass(frozen=True, slots=True)
class QueryPiece:
    """One piece of a search text: a word, or the text of a quoted phrase (without quotes)."""

    text: str
    quoted: bool


def query_pieces(text: str) -> tuple[QueryPiece, ...]:
    """Split on whitespace; a double quote starts a phrase that runs to the next quote."""
    pieces: list[QueryPiece] = []
    for match in _PIECE.finditer(text):
        if match.group(1) is not None:
            pieces.append(QueryPiece(match.group(1), quoted=True))
        else:
            pieces.append(QueryPiece(match.group(2), quoted=False))
    return tuple(pieces)


def typed_words(pieces: Iterable[str]) -> frozenset[str]:
    """The typed pieces and the words in them, NFC and casefolded, accents kept.

    A piece is kept whole (a phrase or a code) and each of its words is kept too, so a word of a
    phrase is recognised on its own.
    """
    found: set[str] = set()
    for piece in pieces:
        folded = " ".join(to_nfc(piece).casefold().split())
        if folded:
            found.add(folded)
        found.update(split_words(folded))
    return frozenset(found)
