"""Search mode and filters as plain values, shared by every layer (moved from ``search/query.py``).

They live in ``domain`` so that saved searches (M5-T06) can hold them without ``domain`` or
``index`` importing the search package. ``search/query.py`` re-exports both names.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from pathlib import Path
from typing import Final

from docsearch.domain.enums import FileKind, FileState


class SearchMode(StrEnum):
    """How a query is matched. NORMAL ignores accents, EXACT keeps them, FUZZY adds typo matches."""

    NORMAL = "normal"
    EXACT = "exact"
    FUZZY = "fuzzy"


class MatchType(StrEnum):
    """How the words of a query combine (D-080). The default is PHRASE (D-093)."""

    ALL = "all"  # every word (AND)
    ANY = "any"  # at least one word (OR)
    PHRASE = "phrase"  # the whole text as one phrase
    PREFIX = "prefix"  # words that start with each typed word
    CONTAINS = "contains"  # the typed text anywhere, also inside a word (trigram table)


# D-093: the typed words together, in order. The one place that spells the default match type.
DEFAULT_MATCH: Final = MatchType.PHRASE


class SortOrder(StrEnum):
    """Order of results (D-080). RELEVANCE is the default; a browse treats it as NEWEST."""

    RELEVANCE = "relevance"
    NEWEST = "newest"
    OLDEST = "oldest"


class Period(StrEnum):
    """Quick periods on the file's modified date (D-080). Calendar year; Q1 = Jan-Mar."""

    TODAY = "today"
    LAST_7_DAYS = "last-7-days"
    THIS_MONTH = "this-month"
    LAST_MONTH = "last-month"
    THIS_QUARTER = "this-quarter"
    LAST_QUARTER = "last-quarter"
    THIS_YEAR = "this-year"
    LAST_YEAR = "last-year"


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

    @property
    def is_empty(self) -> bool:
        """True when no filter narrows the files: every folder, type and date is allowed."""
        return (
            self.folder is None
            and self.kinds == ()
            and self.modified_from is None
            and self.modified_to is None
        )


@dataclass(frozen=True, slots=True)
class BrowsedFile:
    """One file listed by a browse (no words): no page, no snippet (M11-T03)."""

    file_id: int
    path: Path
    kind: FileKind
    mtime_ns: int
    state: FileState
    page_count: int | None


@dataclass(frozen=True, slots=True)
class SearchOptions:
    """The options of a search besides its text, mode and filters (D-080).

    The defaults are the search as typed: the exact phrase (DEFAULT_MATCH, D-093), relevance
    order, no quick period.
    """

    match: MatchType = DEFAULT_MATCH
    sort: SortOrder = SortOrder.RELEVANCE
    period: Period | None = None
