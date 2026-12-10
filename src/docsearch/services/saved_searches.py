"""Saved and recent searches (M5-T06): remember the query, mode and filters, never the results.

Recent searches are recorded after every search that returns; an identical search (same query,
mode and filters) only moves its time forward. The newest :data:`RECENT_LIMIT` recent searches
are kept. Each call opens the index, does one transaction and closes it again, so the indexer
process is never blocked for long. Queries are privacy-sensitive: nothing here logs them.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Protocol

from docsearch.common.errors import DocSearchError
from docsearch.domain.saved_search import SavedSearch, SavedSearchKind
from docsearch.domain.search_spec import FilterSpec, SearchMode, SearchOptions
from docsearch.index.db import IndexConnection
from docsearch.index.saved_searches import SavedSearchRepository
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.services.indexing import open_default_index, utc_now

RECENT_LIMIT = 20
DEFAULT_OPTIONS = SearchOptions()  # the options of today's search (D-080)


class SavedSearchError(DocSearchError):
    """A saved-search request cannot be done. The message holds no query text."""


class InvalidNameError(SavedSearchError):
    """The name of a saved search is empty or only spaces."""


class EmptyQueryError(SavedSearchError):
    """A search without any text cannot be saved."""


class SavedSearchNotFoundError(SavedSearchError):
    """No saved or recent search has the given id (it was deleted, or the id is unknown)."""


class SavedSearchBackend(Protocol):
    """The part of :class:`SavedSearchService` the view model uses."""

    def record_recent(
        self,
        query: str,
        mode: SearchMode,
        filters: FilterSpec | None,
        options: SearchOptions = DEFAULT_OPTIONS,
    ) -> None:
        """Remember a search that ran."""
        ...

    def save(
        self,
        name: str,
        query: str,
        mode: SearchMode,
        filters: FilterSpec | None,
        options: SearchOptions = DEFAULT_OPTIONS,
    ) -> int:
        """Store a named search and return its id."""
        ...

    def list(self, kind: SavedSearchKind) -> tuple[SavedSearch, ...]:
        """The stored searches of ``kind``, in display order."""
        ...

    def rename(self, search_id: int, name: str) -> None:
        """Give a stored search a new name."""
        ...

    def delete(self, search_id: int) -> None:
        """Remove a stored search."""
        ...

    def touch(self, search_id: int) -> None:
        """Mark a stored search as used now (on rerun)."""
        ...


def clean_name(name: str) -> str:
    """The name without surrounding spaces; raise :class:`InvalidNameError` when it is empty."""
    cleaned = name.strip()
    if not cleaned:
        raise InvalidNameError("the search name is empty")
    return cleaned


def _spec(filters: FilterSpec | None) -> FilterSpec:
    return FilterSpec() if filters is None else filters


class SavedSearchService:
    """Recent and saved searches on ``index.db``. ``connect`` and ``clock`` are injected."""

    def __init__(
        self,
        *,
        connect: Callable[[], IndexConnection] = open_default_index,
        clock: Callable[[], datetime] = utc_now,
        recent_limit: int = RECENT_LIMIT,
    ) -> None:
        if recent_limit < 1:
            raise ValueError("recent_limit must be at least 1")
        self._connect = connect
        self._clock = clock
        self._recent_limit = recent_limit

    def record_recent(
        self,
        query: str,
        mode: SearchMode,
        filters: FilterSpec | None,
        options: SearchOptions = DEFAULT_OPTIONS,
    ) -> None:
        """Remember a search that ran. A blank query is not a search and is not recorded.

        Two searches that differ only in their options are two entries (D-080).
        """
        if not query.strip():
            return
        spec = _spec(filters)
        now = self._clock()

        def record(repo: SavedSearchRepository) -> None:
            existing = repo.find_recent(query, mode, spec, options)
            if existing is None:
                repo.insert(
                    SavedSearchKind.RECENT,
                    name=query,
                    query=query,
                    mode=mode,
                    filters=spec,
                    options=options,
                    now=now,
                )
            else:
                repo.touch(existing, now)
            repo.keep_newest_recent(self._recent_limit)

        self._write(record)

    def save(
        self,
        name: str,
        query: str,
        mode: SearchMode,
        filters: FilterSpec | None,
        options: SearchOptions = DEFAULT_OPTIONS,
    ) -> int:
        """Store a named search; return its id. Empty names and empty queries are refused."""
        label = clean_name(name)
        if not query.strip():
            raise EmptyQueryError("the search text is empty")
        spec = _spec(filters)
        now = self._clock()
        return self._write(
            lambda repo: repo.insert(
                SavedSearchKind.SAVED,
                name=label,
                query=query,
                mode=mode,
                filters=spec,
                options=options,
                now=now,
            )
        )

    def list(self, kind: SavedSearchKind) -> tuple[SavedSearch, ...]:
        """The stored searches of ``kind``: saved by name, recent by the newest use first."""
        return self._read(lambda repo: repo.list_by_kind(kind))

    def rename(self, search_id: int, name: str) -> None:
        """Give a stored search a new name; unknown ids raise :class:`SavedSearchNotFoundError`."""
        label = clean_name(name)
        self._write_existing(lambda repo: repo.rename(search_id, label))

    def delete(self, search_id: int) -> None:
        """Remove a stored search; unknown ids raise :class:`SavedSearchNotFoundError`."""
        self._write_existing(lambda repo: repo.delete(search_id))

    def touch(self, search_id: int) -> None:
        """Mark a stored search as used now; unknown ids raise :class:`SavedSearchNotFoundError`."""
        now = self._clock()
        self._write_existing(lambda repo: repo.touch(search_id, now))

    def _write_existing(self, action: Callable[[SavedSearchRepository], bool]) -> None:
        """Run a write that returns False when its row does not exist."""
        if not self._write(action):
            raise SavedSearchNotFoundError("saved search not found")

    def _write[T](self, action: Callable[[SavedSearchRepository], T]) -> T:
        """Run ``action`` in one write transaction on a fresh connection."""
        conn = self._connect()
        try:
            with UnitOfWork(conn) as uow:
                return action(uow.saved)
        finally:
            conn.close()

    def _read[T](self, action: Callable[[SavedSearchRepository], T]) -> T:
        conn = self._connect()
        try:
            return action(SavedSearchRepository(conn))
        finally:
            conn.close()
