"""Query parsing for search: plain words, "phrases" and filters (M2-T09, D-024, D-025).

Plain words are AND-ed. A "quoted phrase" must appear as written. Filters are words such as
`type:pdf`, `folder:"D:\\Tai lieu"` (quote paths with spaces), `year:2024`, `year:2023-2024`,
`date:2024-01-01..2024-03-31`. Any other `key:` word is an ordinary word. A known filter with a
bad value raises :class:`QueryError`. Filters given by the caller (CLI flags) are the base;
inline filters add to `type` and replace the other fields they set.

Finance tokens: a single word is expanded with the tokens the finance tokenizer finds in it
(`15/03/2024` -> `d20240315`, `1.500.000` -> `amt1500000`, and a plain number of 4+ digits such
as `2024` -> `amt2024`). The index stores the same tokens (D-025), so a word matches either
its own text or its token. Phrases are never expanded. Pure functions, no I/O.
Never log the query text.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date
from enum import StrEnum

from docsearch.common.errors import DocSearchError
from docsearch.domain.enums import FileKind
from docsearch.text.finance import FinanceTokenizer
from docsearch.text.normalize import Normalizer, to_nfc

FILTER_KEYS: tuple[str, ...] = ("folder", "type", "year", "date")
_KIND_WORDS: tuple[str, ...] = tuple(
    sorted(kind.value for kind in FileKind if kind is not FileKind.UNKNOWN)
)

_PIECE = re.compile(r'"([^"]*)"?|([^\s"]+)')
_YEAR_RANGE = re.compile(r"(\d{4})(?:-(\d{4}))?")
_DATE_RANGE = re.compile(r"(\d{4}-\d{2}-\d{2})(?:\.\.(\d{4}-\d{2}-\d{2}))?")


class QueryError(DocSearchError):
    """The search text or a filter value is not valid."""


class SearchMode(StrEnum):
    """How a query is matched. NORMAL ignores accents, EXACT keeps them, FUZZY adds typo matches."""

    NORMAL = "normal"
    EXACT = "exact"
    FUZZY = "fuzzy"


@dataclass(frozen=True)
class Term:
    """One search unit, already normalised for its mode.

    ``tokens`` are finance tokens found in a single word; they are alternatives to ``text``.
    Phrases and words in other modes have none.
    """

    text: str
    phrase: bool = False
    tokens: tuple[str, ...] = ()


@dataclass(frozen=True)
class FilterSpec:
    """Filters as plain values (no SQL).

    ``folder`` is a Windows path, backslash separated, without a trailing separator; it matches
    that folder and everything below it. ``kinds`` empty means every type. ``modified_from`` and
    ``modified_to`` are inclusive calendar days of the file's modified time (pages carry no
    document date). Converting days to timestamps is up to the search engine (M2-T10).
    """

    folder: str | None = None
    kinds: tuple[str, ...] = ()
    modified_from: date | None = None
    modified_to: date | None = None


@dataclass(frozen=True)
class Query:
    """A parsed search: terms are AND-ed, filters narrow the files searched."""

    terms: tuple[Term, ...]
    filters: FilterSpec
    mode: SearchMode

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


def _iso_day(text: str) -> date:
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise QueryError("date filter has an invalid calendar date") from None


def _year_bounds(value: str) -> tuple[date, date]:
    match = _YEAR_RANGE.fullmatch(value.strip())
    if match is None:
        raise QueryError("year filter must be YYYY or YYYY-YYYY")
    first = int(match.group(1))
    last = int(match.group(2) or first)
    if first > last:
        raise QueryError("year filter range starts after it ends")
    return _iso_day(f"{first:04d}-01-01"), _iso_day(f"{last:04d}-12-31")


def _date_bounds(value: str) -> tuple[date, date]:
    match = _DATE_RANGE.fullmatch(value.strip())
    if match is None:
        raise QueryError("date filter must be YYYY-MM-DD or YYYY-MM-DD..YYYY-MM-DD")
    start = _iso_day(match.group(1))
    end = _iso_day(match.group(2) or match.group(1))
    if start > end:
        raise QueryError("date filter range starts after it ends")
    return start, end


def _apply_filter(spec: FilterSpec, key: str, value: str) -> FilterSpec:
    if key == "type":
        return replace(spec, kinds=_union(spec.kinds, _kind(value)))
    if key == "folder":
        return replace(spec, folder=normalize_folder(value))
    start, end = _year_bounds(value) if key == "year" else _date_bounds(value)
    return replace(spec, modified_from=start, modified_to=end)


class QueryParser:
    """Turns the text of the search box into a :class:`Query`.

    Built once with the enabled packs' normalizer and finance tokenizer (constructor
    injection). Parsing is pure: the same text and settings always give the same query.
    """

    def __init__(self, normalizer: Normalizer, finance: FinanceTokenizer) -> None:
        self._normalizer = normalizer
        self._finance = finance

    def parse(
        self,
        text: str,
        *,
        mode: SearchMode = SearchMode.NORMAL,
        filters: FilterSpec | None = None,
    ) -> Query:
        """Parse search text. ``filters`` are the caller's base (e.g. CLI flags)."""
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
                    spec = _apply_filter(spec, key, value)
                    continue
                term = self._word_term(piece.text, mode)
            if term is not None:
                terms.append(term)
        return Query(terms=tuple(terms), filters=spec, mode=mode)

    def _word_term(self, raw: str, mode: SearchMode) -> Term | None:
        text = self._normalizer.normalize_query(raw, exact=mode is SearchMode.EXACT)
        if not _has_letter_or_digit(text):
            return None
        tokens: tuple[str, ...] = ()
        if mode is not SearchMode.EXACT:
            tokens = tuple(tok for tok in self._finance.tokens(raw) if tok != text)
        return Term(text=text, tokens=tokens)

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
