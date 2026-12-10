"""A saved or recent search: the query definition, never its results (M5-T06)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum

from docsearch.domain.search_spec import FilterSpec, SearchMode, SearchOptions


class SavedSearchKind(StrEnum):
    """``saved`` is named by the user; ``recent`` is a search that ran (its name is the query)."""

    SAVED = "saved"
    RECENT = "recent"


@dataclass(frozen=True, slots=True)
class SavedSearch:
    """One stored search. ``created_at`` and ``last_used_at`` are timezone-aware UTC times."""

    id: int
    name: str
    kind: SavedSearchKind
    query: str
    mode: SearchMode
    filters: FilterSpec
    created_at: datetime
    last_used_at: datetime
    options: SearchOptions = field(default_factory=SearchOptions)
