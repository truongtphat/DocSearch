"""The request of one ``search`` run and the service calls it makes (M14-T07 split).

Moved out of ``search_cmd`` so that the command module stays small: the request object, the
guarded service calls (a ``DocSearchError`` is printed and ends the command), the save for
``open`` and the numbering of the entries. ``search_cmd`` imports these names.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import typer

from docsearch.cli.output import ExitCode, exit_code_for, print_error, print_status
from docsearch.common.errors import DocSearchError
from docsearch.domain.models import CorpusCounts, SearchHit
from docsearch.domain.search_spec import MatchType, SortOrder
from docsearch.search.query import FilterSpec, QueryError, SearchMode
from docsearch.services.opening import OpenService
from docsearch.services.search import SearchService
from docsearch.services.search_results import FileSearchResult, SearchResult


@dataclass(frozen=True, slots=True)
class _Request:
    """The options of one ``search`` run, as the command read them."""

    query: str
    mode: SearchMode
    filters: FilterSpec | None
    match: MatchType  # resolved: the given value, else the default for the mode (D-093)
    match_given: bool  # True when --match was typed; a browse refuses it
    sort: SortOrder
    page: int
    limit: int
    snippets: bool


def _guarded[T](run: Callable[[], T]) -> T:
    """Run a service call; a :class:`DocSearchError` is printed and ends the command."""
    try:
        return run()
    except DocSearchError as exc:
        print_error(str(exc))
        raise typer.Exit(code=_search_exit_code(exc)) from exc


def _run_search(service: SearchService, request: _Request) -> SearchResult:
    return _guarded(
        lambda: service.search(
            request.query,
            mode=request.mode,
            filters=request.filters,
            page=request.page,
            page_size=request.limit,
            match=request.match,
            sort=request.sort,
        )
    )


def _run_file_search(service: SearchService, request: _Request) -> FileSearchResult:
    return _guarded(
        lambda: service.search_files(
            request.query,
            mode=request.mode,
            filters=request.filters,
            page=request.page,
            page_size=request.limit,
            match=request.match,
            sort=request.sort,
        )
    )


def _search_exit_code(exc: DocSearchError) -> ExitCode:
    if isinstance(exc, QueryError):
        return ExitCode.USAGE
    return exit_code_for(exc)


def _run_counts(service: SearchService) -> CorpusCounts:
    return _guarded(service.corpus_counts)


def _save_for_open(opening: OpenService, hits: list[SearchHit], first: int) -> None:
    """Save the hits shown for ``open``, numbered from ``first``."""
    _remember_safely(lambda: opening.remember(hits, first_number=first))


def _remember_safely(save: Callable[[], None]) -> None:
    """Run a save for ``open``. A failure is reported; the search itself still succeeded."""
    try:
        save()
    except DocSearchError as exc:
        print_status(f"warning: docsearch open will not work for this search: {exc}")


def first_number(page: int, page_size: int) -> int:
    """Number of the first entry on a page; entries are numbered across pages."""
    return (page - 1) * page_size + 1
