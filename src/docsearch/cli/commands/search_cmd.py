"""``docsearch search``: find pages in the index and print the hits (M2-T11, M8-T11).

The command parses options, runs the search service, saves the hits for ``docsearch open`` and
prints them. By default the matches are grouped by file (``--group``); ``--no-group`` prints one
entry per page as before. Output follows the requirements example: a summary line, numbered
entries with the matching words highlighted, and a footer. ``--json`` prints the same results as
structured data. Snippets are the only document text printed.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any

import typer
from rich.console import Console
from rich.markup import escape

from docsearch.cli.commands.search_print import (
    _snippet_markup,
    console,
    file_search_to_dict,
    hit_fields,
    ocr_tag,
    print_groups,
    summary_fields,
)
from docsearch.cli.context import get_context, load_container
from docsearch.cli.output import (
    ExitCode,
    exit_code_for,
    print_error,
    print_json,
    print_status,
)
from docsearch.common.errors import DocSearchError
from docsearch.domain.models import CorpusCounts, SearchHit
from docsearch.search.query import FilterSpec, QueryError, SearchMode
from docsearch.services.opening import OpenService
from docsearch.services.search import (
    FILE_TYPES,
    FileSearchResult,
    SearchResult,
    SearchService,
    build_filters,
)

_RANGE_DASH = chr(0x2013)  # en dash between the first and last number shown


def register(app: typer.Typer) -> None:
    """Add the ``search`` command to the root app."""
    app.command("search")(search)


def search(
    ctx: typer.Context,
    query: Annotated[str, typer.Argument(help="Words to search for. Quote a phrase.")],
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
    filters = _filters(folder, file_type)
    if group:
        _grouped(
            container.search,
            container.opening,
            cli.as_json,
            query,
            mode=mode,
            filters=filters,
            page=page,
        )
        return
    result = _run_search(container.search, query, mode, filters, page)
    counts = _run_counts(container.search)
    _remember(container.opening, result)
    if cli.as_json:
        print_json(search_to_dict(result, counts))
    else:
        _print_result(result, counts)


def _grouped(
    service: SearchService,
    opening: OpenService,
    as_json: bool,
    query: str,
    *,
    mode: SearchMode,
    filters: FilterSpec | None,
    page: int,
) -> None:
    result = _run_file_search(service, query, mode, filters, page)
    counts = _run_counts(service)
    _remember_groups(opening, result)
    first = first_number(result.page, result.page_size)
    if as_json:
        print_json(file_search_to_dict(result, counts, first))
    else:
        print_groups(result, counts, first)


def _choose_mode(exact: bool, fuzzy: bool) -> SearchMode:
    if exact and fuzzy:
        print_error("use either --exact or --fuzzy, not both")
        raise typer.Exit(code=ExitCode.USAGE)
    if fuzzy:
        return SearchMode.FUZZY
    return SearchMode.EXACT if exact else SearchMode.NORMAL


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


def _run_search(
    service: SearchService,
    query: str,
    mode: SearchMode,
    filters: FilterSpec | None,
    page: int,
) -> SearchResult:
    return _guarded(lambda: service.search(query, mode=mode, filters=filters, page=page))


def _run_file_search(
    service: SearchService,
    query: str,
    mode: SearchMode,
    filters: FilterSpec | None,
    page: int,
) -> FileSearchResult:
    return _guarded(lambda: service.search_files(query, mode=mode, filters=filters, page=page))


def _search_exit_code(exc: DocSearchError) -> ExitCode:
    if isinstance(exc, QueryError):
        return ExitCode.USAGE
    return exit_code_for(exc)


def _run_counts(service: SearchService) -> CorpusCounts:
    return _guarded(service.corpus_counts)


def _remember(opening: OpenService, result: SearchResult) -> None:
    """Save the hits for ``open``. A failure is reported; the search itself still succeeded."""
    first = first_number(result.page, result.page_size)
    _save_for_open(opening, list(result.hits), first)


def _remember_groups(opening: OpenService, result: FileSearchResult) -> None:
    """Save the best hit of each file, numbered by file, so ``open N`` opens file N."""
    best = [group.best for group in result.groups]
    _save_for_open(opening, best, first_number(result.page, result.page_size))


def _save_for_open(opening: OpenService, hits: list[SearchHit], first: int) -> None:
    try:
        opening.remember(hits, first_number=first)
    except DocSearchError as exc:
        print_status(f"warning: docsearch open will not work for this search: {exc}")


def first_number(page: int, page_size: int) -> int:
    """Number of the first entry on a page; entries are numbered across pages."""
    return (page - 1) * page_size + 1


def _print_result(result: SearchResult, counts: CorpusCounts) -> None:
    out = console()
    word = "result" if result.total == 1 else "results"
    out.print(
        f"Found {result.total:,} {word} in {result.elapsed:.2f} s  "
        f"(searched {counts.files:,} files, {counts.pages:,} pages)"
    )
    if not result.hits:
        out.print("\nNo results on this page." if result.total else "\nNo matches.")
        return
    out.print()
    first = first_number(result.page, result.page_size)
    for offset, hit in enumerate(result.hits):
        _print_hit(out, first + offset, hit)
    out.print()
    out.print(_footer(result))


def _print_hit(out: Console, number: int, hit: SearchHit) -> None:
    unit = f"{hit.unit_label} {hit.unit_number}"
    tag = ocr_tag(hit)
    out.print(f"{number:>2}. {escape(str(hit.file_path))}   {unit:<12}{tag}".rstrip())
    out.print("    ..." + _snippet_markup(hit.snippet, hit.highlights) + "...")


def _footer(result: SearchResult) -> str:
    first = first_number(result.page, result.page_size)
    last = first + len(result.hits) - 1
    text = f"Showing {first}{_RANGE_DASH}{last} of {result.total:,}.  Open: docsearch open 1"
    if last < result.total:
        text += f"   More: --page {result.page + 1}"
    return text


def search_to_dict(result: SearchResult, counts: CorpusCounts) -> dict[str, Any]:
    """The search result as JSON-ready data. Snippets carry the text; nothing else does."""
    first = first_number(result.page, result.page_size)
    return {
        "total": result.total,
        **summary_fields(result.page, result.page_size, result.elapsed, counts),
        "hits": [_hit_to_dict(first + offset, hit) for offset, hit in enumerate(result.hits)],
    }


def _hit_to_dict(number: int, hit: SearchHit) -> dict[str, Any]:
    return {"number": number, **hit_fields(hit)}
