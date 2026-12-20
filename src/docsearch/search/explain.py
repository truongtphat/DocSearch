"""What a search looked for, as the user typed it (M14-T07). Pure functions, no I/O.

``explain_query`` sorts the words of a parsed query into the groups of ``SearchExplanation``:
words, amounts, dates, codes, and the words also searched with OCR-typo tolerance. Filter words
(``type:pdf``, ``year:2024``) are not in it: ``word_pieces`` drops them, as the parser does. The
amount and date groups follow the rule of the parser: a finance token is used only when the match
uses tokens (D-071). Never log the text passed in.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence

from docsearch.domain.search_explain import SearchExplanation
from docsearch.search.fuzzy import is_fuzzy_word
from docsearch.search.query import FILTER_KEYS, MatchType, Query, SearchMode
from docsearch.text.finance import FinanceTokenizer
from docsearch.text.normalize import Normalizer, to_nfc
from docsearch.text.query_pieces import QueryPiece, query_pieces
from docsearch.text.snippet import split_words

_AMOUNT = re.compile(r"amt\d+")
_DATE = re.compile(r"d\d{8}")
_TOKEN_MATCHES: frozenset[MatchType] = frozenset({MatchType.ALL, MatchType.ANY, MatchType.PHRASE})


def word_pieces(text: str) -> tuple[QueryPiece, ...]:
    """The pieces of a search text that are words or phrases: filter words are left out.

    A known filter (``key:value``) takes the value after it. ``folder:"D:\\Tai lieu"`` takes the
    quoted piece after ``folder:``, as the parser does.
    """
    pieces = query_pieces(to_nfc(text))
    kept: list[QueryPiece] = []
    index = 0
    while index < len(pieces):
        piece = pieces[index]
        index += 1
        if not piece.quoted and _is_filter(piece.text):
            if piece.text.partition(":")[2] == "" and index < len(pieces) and pieces[index].quoted:
                index += 1
            continue
        kept.append(piece)
    return tuple(kept)


def _is_filter(word: str) -> bool:
    key, sep, _value = word.partition(":")
    return bool(sep) and key.lower() in FILTER_KEYS


def typo_words(word: str) -> tuple[str, ...]:
    """The word itself when OCR-typo matching searches it: a single word of four letters or more.

    Phrases and short words are exact only (M3-T10), so they give nothing. This is the
    ``ocr_variants`` callable the service passes; it lists the words, it never expands them.
    """
    if " " in word or not is_fuzzy_word(word):
        return ()
    return (word,)


def explain_query(
    query: Query,
    pieces: Sequence[QueryPiece],
    tokenizer: FinanceTokenizer,
    normalizer: Normalizer,
    ocr_variants: Callable[[str], Sequence[str]],
) -> SearchExplanation:
    """The groups of ``SearchExplanation`` for a parsed query and its pieces.

    ``pieces`` come from :func:`word_pieces`. ``ocr_variants`` is :func:`typo_words` in the service.
    """
    use_tokens = query.mode is not SearchMode.EXACT and query.match in _TOKEN_MATCHES
    groups: dict[str, list[str]] = {"word": [], "amount": [], "date": [], "code": []}
    for piece in pieces:
        if not any(ch.isalnum() for ch in piece.text):
            continue
        text = to_nfc(piece.text)
        groups[_group_of(piece, tokenizer, normalizer, use_tokens)].append(text)
    words = tuple(groups["word"])
    variants: list[str] = []
    if query.mode is SearchMode.FUZZY:
        variants = [variant for word in words for variant in ocr_variants(word)]
    return SearchExplanation(
        words=words,
        unaccented=_unaccented(words, normalizer),
        amounts=tuple(groups["amount"]),
        dates=tuple(groups["date"]),
        codes=tuple(groups["code"]),
        ocr_variants=tuple(dict.fromkeys(variants)),
    )


def _group_of(
    piece: QueryPiece,
    tokenizer: FinanceTokenizer,
    normalizer: Normalizer,
    use_tokens: bool,
) -> str:
    """Which group a piece goes to: amount, date, code or word (a phrase is always a word)."""
    if piece.quoted:
        return "word"
    if use_tokens:
        tokens = tokenizer.word_tokens(piece.text)
        if any(_AMOUNT.fullmatch(token) for token in tokens):
            return "amount"
        if not piece.text.isalnum() and any(_DATE.fullmatch(t) for t in tokens):
            return "date"
    if len(split_words(normalizer.normalize_for_search(piece.text))) > 1:
        return "code"
    return "word"


def _unaccented(words: Sequence[str], normalizer: Normalizer) -> tuple[str, ...]:
    """The accent-less form of each word that differs from it (case is not a difference)."""
    found: list[str] = []
    for word in words:
        plain = normalizer.normalize_query(word)
        if plain != " ".join(to_nfc(word).casefold().split()):
            found.append(plain)
    return tuple(dict.fromkeys(found))
