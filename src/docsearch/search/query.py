"""Query parsing for search: plain words, "phrases" and filters (M2-T09, D-024, D-025).

Plain words are AND-ed. A "quoted phrase" must appear as written. Filters are words such as
`type:pdf`, `folder:"D:\\Tai lieu"` (quote paths with spaces), `year:2024`, `year:2023-2024`,
`date:2024-01-01..2024-03-31`. Any other `key:` word is an ordinary word. A known filter with a
bad value raises :class:`QueryError`. Filters given by the caller (CLI flags) are the base;
inline filters add to `type` and replace the other fields they set.

Finance tokens: a single word is expanded with the tokens the finance tokenizer finds in it
(`15/03/2024` -> `d20240315`, `1.500.000` -> `amt1500000`, and a plain number of 4+ digits such
as `2024` -> `amt2024`). The index stores the same tokens (D-025), so a word matches either
its own text or its token. Only a word that is wholly a finance value is expanded (D-071): in
`HĐ.01.XY1234567890` or `ABC.2024` the value is a fragment and its token would match
unrelated pages. Phrases are never expanded. Pure functions, no I/O.
Never log the query text.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import date

from docsearch.domain.enums import FileKind
from docsearch.domain.search_spec import DEFAULT_MATCH
from docsearch.domain.search_spec import FilterSpec as FilterSpec  # noqa: PLC0414 - re-export
from docsearch.domain.search_spec import MatchType as MatchType  # noqa: PLC0414 - re-export
from docsearch.domain.search_spec import Period as Period  # noqa: PLC0414 - re-export
from docsearch.domain.search_spec import SearchMode as SearchMode  # noqa: PLC0414 - re-export
from docsearch.search.errors import QueryError as QueryError  # noqa: PLC0414 - re-export
from docsearch.search.periods import date_bounds, year_bounds
from docsearch.text.finance import FinanceTokenizer
from docsearch.text.normalize import Normalizer, to_nfc

# SearchMode and FilterSpec live in ``domain`` (M5-T06) and are re-exported here under their names.
FILTER_KEYS: tuple[str, ...] = ("folder", "type", "year", "date")
_KIND_WORDS: tuple[str, ...] = tuple(
    sorted(kind.value for kind in FileKind if kind is not FileKind.UNKNOWN)
)

_PIECE = re.compile(r'"([^"]*)"?|([^\s"]+)')
# Shortest word a 'starts with' search accepts (letters or digits), and shortest text a
# 'contains' search accepts (characters). Shorter ones match too much or nothing (D-080).
PREFIX_MIN_CHARS = 2
CONTAINS_MIN_CHARS = 3


@dataclass(frozen=True)
class Term:
    """One search unit, already normalised for its mode.

    ``tokens`` are finance tokens found in a single word; they are alternatives to ``text``.
    Phrases and words in other modes have none. ``prefix`` is True for a word that matches the
    start of a page word (M11-T01); it is written with a trailing ``*`` in the MATCH text.
    """

    text: str
    phrase: bool = False
    tokens: tuple[str, ...] = ()
    prefix: bool = False


@dataclass(frozen=True)
class Query:
    """A parsed search: terms are AND-ed, filters narrow the files searched."""

    terms: tuple[Term, ...]
    filters: FilterSpec
    mode: SearchMode
    match: MatchType = DEFAULT_MATCH

    @property
    def is_empty(self) -> bool:
        """True when there is no word or phrase left to search for."""
        return not self.terms


@dataclass(frozen=True)
class _Piece:
    text: str
    quoted: bool


def _pieces(text: str) -> list[_Piece]:
    """Split on whitespace; a double quote starts a phrase that runs to the next quote."""
    pieces: list[_Piece] = []
    for match in _PIECE.finditer(text):
        if match.group(1) is not None:
            pieces.append(_Piece(match.group(1), quoted=True))
        else:
            pieces.append(_Piece(match.group(2), quoted=False))
    return pieces


def _has_letter_or_digit(text: str) -> bool:
    return any(ch.isalnum() for ch in text)


def _split_filter(word: str) -> tuple[str, str] | None:
    """(key, value) for a known filter word, else None (the word is plain text)."""
    key, sep, value = word.partition(":")
    if not sep or key.lower() not in FILTER_KEYS:
        return None
    return key.lower(), value


def _alnum_count(text: str) -> int:
    return sum(1 for ch in text if ch.isalnum())


def _check_combination(mode: SearchMode, match: MatchType) -> None:
    """Refuse the match types that cannot run with this accent or typo mode (D-080)."""
    if match is MatchType.CONTAINS and mode is SearchMode.EXACT:
        raise QueryError("'contains' ignores accents; it cannot be combined with exact accents")
    if mode is SearchMode.FUZZY and match is not MatchType.ALL:
        raise QueryError("OCR typo matching works only with 'all words'")


def _check_lengths(terms: Sequence[Term], match: MatchType) -> None:
    """Refuse words too short for the match type: a prefix needs 2 letters, contains 3 chars."""
    for term in terms:
        if term.prefix and _alnum_count(term.text) < PREFIX_MIN_CHARS:
            raise QueryError("'starts with' needs at least 2 letters per word")
        if match is MatchType.CONTAINS and len(term.text) < CONTAINS_MIN_CHARS:
            raise QueryError("'contains' needs at least 3 characters per word")


def _finish_terms(terms: list[Term], match: MatchType) -> tuple[Term, ...]:
    """The terms of a query after the match type's rules.

    PHRASE joins two or more words into one phrase (D-093). A single word stays as it is, with its
    finance tokens, because a phrase of one word is that word (D-093).
    """
    if match is MatchType.PHRASE:
        if len(terms) == 1:
            return tuple(terms)
        if not terms:
            return ()
        return (Term(text=" ".join(term.text for term in terms), phrase=True),)
    _check_lengths(terms, match)
    return tuple(terms)


def _union(existing: tuple[str, ...], new: str) -> tuple[str, ...]:
    return tuple(dict.fromkeys((*existing, new)))


def _kind(value: str) -> str:
    kind = value.strip().lower().lstrip(".")
    if kind not in _KIND_WORDS:
        raise QueryError("type filter must be one of: " + ", ".join(_KIND_WORDS))
    return kind


def normalize_folder(value: str) -> str:
    """A folder filter as stored: NFC, backslash separated, no trailing separator."""
    cleaned = to_nfc(value).strip().replace("/", "\\").rstrip("\\")
    if not cleaned:
        raise QueryError("folder filter needs a folder")
    return cleaned


def _apply_filter(spec: FilterSpec, key: str, value: str, today: Callable[[], date]) -> FilterSpec:
    """``today`` is called only for a ``date:`` value (quick periods need it)."""
    if key == "type":
        return replace(spec, kinds=_union(spec.kinds, _kind(value)))
    if key == "folder":
        return replace(spec, folder=normalize_folder(value))
    if key == "year":
        start, end = year_bounds(value)
    else:
        start, end = date_bounds(value, today())
    return replace(spec, modified_from=start, modified_to=end)


class QueryParser:
    """Turns the text of the search box into a :class:`Query`.

    Built once with the enabled packs' normalizer and finance tokenizer (constructor
    injection). Parsing is pure: the same text and settings always give the same query.
    """

    def __init__(
        self,
        normalizer: Normalizer,
        finance: FinanceTokenizer,
        *,
        today: Callable[[], date] = date.today,
    ) -> None:
        self._normalizer = normalizer
        self._finance = finance
        self._today = today

    def parse(
        self,
        text: str,
        *,
        mode: SearchMode = SearchMode.NORMAL,
        filters: FilterSpec | None = None,
        match: MatchType = DEFAULT_MATCH,
    ) -> Query:
        """Parse search text. ``filters`` are the caller's base (e.g. CLI flags).

        ``match`` says how the words combine (D-080, default D-093). Filters are parsed the same
        way for all.
        """
        _check_combination(mode, match)
        terms: list[Term] = []
        spec = filters if filters is not None else FilterSpec()
        pieces = _pieces(to_nfc(text))
        index = 0
        while index < len(pieces):
            piece = pieces[index]
            index += 1
            if piece.quoted:
                term = self._phrase_term(piece.text, mode)
            else:
                filter_word = _split_filter(piece.text)
                if filter_word is not None:
                    key, value = filter_word
                    value, index = _filter_value(value, pieces, index)
                    spec = _apply_filter(spec, key, value, self._today)
                    continue
                term = self._word_term(piece.text, mode, match)
            if term is not None:
                terms.append(term)
        return Query(terms=_finish_terms(terms, match), filters=spec, mode=mode, match=match)

    def _word_term(self, raw: str, mode: SearchMode, match: MatchType) -> Term | None:
        text = self._normalizer.normalize_query(raw, exact=mode is SearchMode.EXACT)
        if not _has_letter_or_digit(text):
            return None
        tokens: tuple[str, ...] = ()
        if mode is not SearchMode.EXACT and match in (
            MatchType.ALL,
            MatchType.ANY,
            MatchType.PHRASE,
        ):
            tokens = tuple(tok for tok in self._finance.word_tokens(raw) if tok != text)
        return Term(text=text, tokens=tokens, prefix=match is MatchType.PREFIX)

    def _phrase_term(self, raw: str, mode: SearchMode) -> Term | None:
        text = self._normalizer.normalize_query(raw, exact=mode is SearchMode.EXACT)
        if not _has_letter_or_digit(text):
            return None
        return Term(text=text, phrase=True)


def _filter_value(value: str, pieces: Sequence[_Piece], index: int) -> tuple[str, int]:
    """A filter value, or the quoted piece after `folder:` (`folder:"D:\\Tai lieu"`)."""
    if value == "" and index < len(pieces) and pieces[index].quoted:
        return pieces[index].text, index + 1
    return value, index
