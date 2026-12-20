"""What a search returns: one page of hits or of file groups (M2-T10, M8-T11).

Moved out of ``services/search.py`` so that the service stays small. ``services/search.py``
re-exports both classes, so existing imports keep working. Plain data, no I/O.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from docsearch.domain.models import FileGroup, SearchHit
from docsearch.domain.search_explain import SearchExplanation
from docsearch.domain.search_spec import FilterSpec


@dataclass(frozen=True, slots=True)
class SearchResult:
    """One page of hits for a search.

    Attributes:
        hits: Hits on the requested page, best first.
        total: Number of matching pages over all pages.
        page: 1-based page number.
        page_size: Hits per page.
        elapsed: Seconds the search took (database time).
        filters: The filters used, dates after any period or inline ``date:`` (M11-T05).
        explanation: What the search looked for (M14-T07); ``None`` for a browse.
    """

    hits: tuple[SearchHit, ...]
    total: int
    page: int
    page_size: int
    elapsed: float
    filters: FilterSpec = field(default_factory=FilterSpec)
    explanation: SearchExplanation | None = None


@dataclass(frozen=True, slots=True)
class FileSearchResult:
    """One page of file groups for a search (M8-T11).

    Attributes:
        groups: Files on the requested page, in rank order.
        total_files: Number of files with a match, over all pages.
        total_hits: Number of matching pages over all pages (the total of ``SearchResult``).
        page: 1-based page number.
        page_size: Files per page.
        elapsed: Seconds the search took (database time).
        filters: The filters used, dates after any period or inline ``date:`` (M11-T05).
        explanation: What the search looked for (M14-T07); ``None`` for a browse.
    """

    groups: tuple[FileGroup, ...]
    total_files: int
    total_hits: int
    page: int
    page_size: int
    elapsed: float
    filters: FilterSpec = field(default_factory=FilterSpec)
    explanation: SearchExplanation | None = None
