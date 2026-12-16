"""``docsearch search``: find pages in the index and print the hits (M2-T11, M8-T11).

The command parses options, runs the search service, saves the hits for ``docsearch open`` and
prints them. By default the matches are grouped by file (``--group``); ``--no-group`` prints one
entry per page as before. ``--json`` prints the same results as structured data. Snippets are the
only document text printed, and ``--no-snippets`` drops them.

With no words but a filter (``--type pdf``, ``year:2024``) the command browses the files instead
(M11-T05). The choice is made by the service (``is_browse``); the rules live in services. This
module only chooses which service call to make and which printer to use.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Annotated, Any

import typer

from docsearch.cli.commands.search_browse import browse_to_dict, order_name, print_browse
from docsearch.cli.commands.search_flat import print_flat, search_to_dict
from docsearch.cli.commands.search_print import (
    _snippet_markup,  # noqa: F401 - re-exported: the search tests import it from this module
    file_search_to_dict,
    print_groups,
    query_fields,
    search_options_line,
)
from docsearch.cli.context import get_context, load_container
from docsearch.cli.output import ExitCode, exit_code_for, print_error, print_json, print_status
from docsearch.common.errors import DocSearchError
from docsearch.domain.models import CorpusCounts, SearchHit
from docsearch.domain.search_spec import DEFAULT_MATCH, MatchType, SortOrder
from docsearch.search.engine import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE
from docsearch.search.query import FilterSpec, QueryError, SearchMode
from docsearch.services.opening import OpenService
from docsearch.services.search import (
    FILE_TYPES,
    FileSearchResult,
    SearchResult,
    SearchService,
    build_filters,
)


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


def register(app: typer.Typer) -> None:
    """Add the ``search`` command to the root app."""
    app.command("search")(search)


def search(
    ctx: typer.Context,
    query: Annotated[
        str,
        typer.Argument(
            help="Words to search for. Quote a phrase. With no words, --type or a date "
            "filter lists files instead."
        ),
    ] = "",
    *,
    folder: Annotated[
        Path | None,
        typer.Option("--folder", help="Only search files in this folder and below."),
    ] = None,
    file_type: Annotated[
        str | None,
        typer.Option("--type", help="Only search files of this type: pdf, docx or doc."),
    ] = None,
    exact: Annotated[bool, typer.Option("--exact", help="Accents must match exactly.")] = False,
    fuzzy: Annotated[
        bool, typer.Option("--fuzzy", help="Also find words with OCR typos (exact hits first).")
    ] = False,
    match: Annotated[
        MatchType | None,
        typer.Option(
            "--match",
            case_sensitive=False,
            help="How words combine: phrase (default: the words together, in order), all "
            "(every word, any order), any, prefix (starts with), contains (also inside words).",
        ),
    ] = None,
    sort: Annotated[
        SortOrder,
        typer.Option(
            "--sort",
            case_sensitive=False,
            help="Order: relevance (default), newest or oldest by modified date. "
            "Browsing lists newest first.",
        ),
    ] = SortOrder.RELEVANCE,
    limit: Annotated[
        int,
        typer.Option(
            "--limit",
            min=1,
            max=MAX_PAGE_SIZE,
            help=f"Results per page (1-{MAX_PAGE_SIZE}).",
        ),
    ] = DEFAULT_PAGE_SIZE,
    no_snippets: Annotated[
        bool,
        typer.Option(
            "--no-snippets",
            help="Print no document text: file, page, date, source and OCR confidence only.",
        ),
    ] = False,
    page: Annotated[int, typer.Option("--page", min=1, help="Result page to show.")] = 1,
    group: Annotated[
        bool,
        typer.Option(
            "--group/--no-group",
            help="One entry per file (default), or one entry per page with --no-group.",
        ),
    ] = True,
) -> None:
    """Search the indexed documents. Use `docsearch open N` to open hit N."""
    cli = get_context(ctx)
    container = load_container(ctx)
    mode = _choose_mode(exact, fuzzy)
    request = _Request(
        query=query,
        mode=mode,
        filters=_filters(folder, file_type),
        match=_resolve_match(match, mode),
        match_given=match is not None,
        sort=sort,
        page=page,
        limit=limit,
        snippets=not no_snippets,
    )
    if _guarded(lambda: container.search.is_browse(query, filters=request.filters)):
        _browse(container.search, container.opening, cli.as_json, request)
    elif group:
        _grouped(container.search, container.opening, cli.as_json, request)
    else:
        _flat(container.search, container.opening, cli.as_json, request)


def _flat(service: SearchService, opening: OpenService, as_json: bool, request: _Request) -> None:
    result = _run_search(service, request)
    counts = _run_counts(service)
    first = first_number(result.page, result.page_size)
    _save_for_open(opening, list(result.hits), first)
    if as_json:
        query = _query(request, result.filters, str(request.sort))
        print_json(search_to_dict(result, counts, first, query=query, snippets=request.snippets))
    else:
        options = search_options_line(request.match, request.sort, result.filters)
        print_flat(result, counts, first, options=options, snippets=request.snippets)
    if result.total == 0:  # nothing found: exit 5 after the output (D-083)
        raise typer.Exit(code=ExitCode.NO_RESULTS)


def _grouped(
    service: SearchService, opening: OpenService, as_json: bool, request: _Request
) -> None:
    result = _run_file_search(service, request)
    counts = _run_counts(service)
    first = first_number(result.page, result.page_size)
    _save_for_open(opening, [group.best for group in result.groups], first)
    if as_json:
        query = _query(request, result.filters, str(request.sort))
        data = file_search_to_dict(result, counts, first, query=query, snippets=request.snippets)
        print_json(data)
    else:
        options = search_options_line(request.match, request.sort, result.filters)
        print_groups(result, counts, first, options=options, snippets=request.snippets)
    if result.total_files == 0:  # nothing found: exit 5 after the output (D-083)
        raise typer.Exit(code=ExitCode.NO_RESULTS)


def _browse(service: SearchService, opening: OpenService, as_json: bool, request: _Request) -> None:
    if request.mode is not SearchMode.NORMAL or request.match_given:
        print_error("--match, --exact and --fuzzy need words to search for")
        raise typer.Exit(code=ExitCode.USAGE)
    result = _guarded(
        lambda: service.browse(
            request.query,
            filters=request.filters,
            sort=request.sort,
            page=request.page,
            page_size=request.limit,
        )
    )
    counts = _run_counts(service)
    first = first_number(result.page, result.page_size)
    _remember_safely(lambda: opening.remember_files(result.files, first_number=first))
    if as_json:
        browse_request = replace(request, match=MatchType.ALL)  # a browse has no words (D-093)
        query = _query(browse_request, result.filters, order_name(request.sort))
        print_json(browse_to_dict(result, counts, first, request.sort, query=query))
    else:
        print_browse(result, counts, first, request.sort)
    if result.total == 0:  # nothing found: exit 5 after the output (D-083)
        raise typer.Exit(code=ExitCode.NO_RESULTS)


def _query(request: _Request, filters: FilterSpec, sort: str) -> dict[str, Any]:
    text, mode, match = request.query, request.mode, request.match
    return query_fields(text, mode, match, sort, filters, snippets=request.snippets)


def _choose_mode(exact: bool, fuzzy: bool) -> SearchMode:
    if exact and fuzzy:
        print_error("use either --exact or --fuzzy, not both")
        raise typer.Exit(code=ExitCode.USAGE)
    if fuzzy:
        return SearchMode.FUZZY
    return SearchMode.EXACT if exact else SearchMode.NORMAL


def _resolve_match(given: MatchType | None, mode: SearchMode) -> MatchType:
    """The typed match type; with none, OCR typos (fuzzy) use All words, the rest the default."""
    if given is not None:
        return given
    return MatchType.ALL if mode is SearchMode.FUZZY else DEFAULT_MATCH


def _filters(folder: Path | None, file_type: str | None) -> FilterSpec | None:
    kinds: tuple[str, ...] = ()
    if file_type is not None:
        wanted = file_type.strip().lower().lstrip(".")
        if wanted not in FILE_TYPES:
            print_error("--type must be one of: " + ", ".join(FILE_TYPES))
            raise typer.Exit(code=ExitCode.USAGE)
        kinds = (wanted,)
    folder_text = None if folder is None else str(folder)
    return build_filters(folder=folder_text, kinds=kinds)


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
