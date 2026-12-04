"""``docsearch search``: find pages in the index and print the hits (M2-T11).

The command parses options, runs the search service, saves the hits for ``docsearch open`` and
prints them. Output follows the requirements example: a summary line, numbered hits with the
matching words highlighted, and a footer. ``--json`` prints the same hits as structured data.
Snippets are the only document text printed.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Annotated, Any

import typer
from rich.console import Console
from rich.markup import escape

from docsearch.cli.context import get_context, load_container
from docsearch.cli.output import (
    ExitCode,
    exit_code_for,
    print_error,
    print_json,
    print_status,
)
from docsearch.common.errors import DocSearchError
from docsearch.domain.enums import TextSource
from docsearch.domain.models import CorpusCounts, SearchHit
from docsearch.ocr.confidence import ocr_label
from docsearch.search.query import FilterSpec, QueryError, SearchMode
from docsearch.services.opening import OpenService
from docsearch.services.search import SearchResult, SearchService

FILE_TYPES: tuple[str, ...] = ("pdf", "docx", "doc")
_HIGHLIGHT_OPEN = "[bold yellow]"
_HIGHLIGHT_CLOSE = "[/bold yellow]"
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
) -> None:
    """Search the indexed documents. Use `docsearch open N` to open hit N."""
    cli = get_context(ctx)
    container = load_container(ctx)
    mode = _choose_mode(exact, fuzzy)
    filters = _filters(folder, file_type)
    result = _run_search(container.search, query, mode, filters, page)
    counts = _run_counts(container.search)
    _remember(container.opening, result)
    if cli.as_json:
        print_json(search_to_dict(result, counts))
    else:
        _print_result(result, counts)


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
    if folder is None and not kinds:
        return None
    folder_text = None if folder is None else str(folder)
    return FilterSpec(folder=folder_text, kinds=kinds)


def _run_search(
    service: SearchService,
    query: str,
    mode: SearchMode,
    filters: FilterSpec | None,
    page: int,
) -> SearchResult:
    try:
        return service.search(query, mode=mode, filters=filters, page=page)
    except DocSearchError as exc:
        print_error(str(exc))
        raise typer.Exit(code=_search_exit_code(exc)) from exc


def _search_exit_code(exc: DocSearchError) -> ExitCode:
    if isinstance(exc, QueryError):
        return ExitCode.USAGE
    return exit_code_for(exc)


def _run_counts(service: SearchService) -> CorpusCounts:
    try:
        return service.corpus_counts()
    except DocSearchError as exc:
        print_error(str(exc))
        raise typer.Exit(code=exit_code_for(exc)) from exc


def _remember(opening: OpenService, result: SearchResult) -> None:
    """Save the hits for ``open``. A failure is reported; the search itself still succeeded."""
    try:
        opening.remember(result.hits, first_number=_first_number(result))
    except DocSearchError as exc:
        print_status(f"warning: docsearch open will not work for this search: {exc}")


def _first_number(result: SearchResult) -> int:
    return (result.page - 1) * result.page_size + 1


def _print_result(result: SearchResult, counts: CorpusCounts) -> None:
    console = _console()
    word = "result" if result.total == 1 else "results"
    console.print(
        f"Found {result.total:,} {word} in {result.elapsed:.2f} s  "
        f"(searched {counts.files:,} files, {counts.pages:,} pages)"
    )
    if not result.hits:
        console.print("\nNo results on this page." if result.total else "\nNo matches.")
        return
    console.print()
    first = _first_number(result)
    for offset, hit in enumerate(result.hits):
        _print_hit(console, first + offset, hit)
    console.print()
    console.print(_footer(result))


def _console() -> Console:
    """Plain console: no highlighting of its own, no emoji codes, no hard wrapping."""
    return Console(highlight=False, emoji=False, soft_wrap=True)


def _print_hit(console: Console, number: int, hit: SearchHit) -> None:
    unit = f"{hit.unit_label} {hit.unit_number}"
    tag = _ocr_tag(hit)
    console.print(f"{number:>2}. {escape(str(hit.file_path))}   {unit:<12}{tag}".rstrip())
    console.print("    ..." + _snippet_markup(hit.snippet, hit.highlights) + "...")


def _ocr_tag(hit: SearchHit) -> str:
    """``[OCR 91%]`` for text read by OCR; nothing for text taken from the file itself."""
    if hit.source is not TextSource.OCR:
        return ""
    if hit.ocr_confidence is None:
        return escape("[OCR]")
    return escape(ocr_label(hit.ocr_confidence))


def _footer(result: SearchResult) -> str:
    first = _first_number(result)
    last = first + len(result.hits) - 1
    text = f"Showing {first}{_RANGE_DASH}{last} of {result.total:,}.  Open: docsearch open 1"
    if last < result.total:
        text += f"   More: --page {result.page + 1}"
    return text


def _single_line(text: str) -> str:
    """Replace each line break or tab by one space, so highlight offsets stay valid."""
    return "".join(" " if char.isspace() else char for char in text)


def _snippet_markup(snippet: str, highlights: Sequence[tuple[int, int]]) -> str:
    """The snippet as Rich markup: every text piece escaped, highlighted spans styled."""
    clean = _single_line(snippet)
    parts: list[str] = []
    cursor = 0
    for start, end in sorted(highlights):
        if start < cursor or end > len(clean) or start >= end:
            continue
        parts.append(escape(clean[cursor:start]))
        parts.append(_HIGHLIGHT_OPEN + escape(clean[start:end]) + _HIGHLIGHT_CLOSE)
        cursor = end
    parts.append(escape(clean[cursor:]))
    return "".join(parts)


def search_to_dict(result: SearchResult, counts: CorpusCounts) -> dict[str, Any]:
    """The search result as JSON-ready data. Snippets carry the text; nothing else does."""
    first = _first_number(result)
    return {
        "total": result.total,
        "page": result.page,
        "page_size": result.page_size,
        "elapsed_seconds": round(result.elapsed, 4),
        "searched_files": counts.files,
        "searched_pages": counts.pages,
        "hits": [_hit_to_dict(first + offset, hit) for offset, hit in enumerate(result.hits)],
    }


def _hit_to_dict(number: int, hit: SearchHit) -> dict[str, Any]:
    confidence = None if hit.ocr_confidence is None else round(hit.ocr_confidence, 4)
    return {
        "number": number,
        "path": str(hit.file_path),
        "kind": str(hit.kind),
        "unit_label": hit.unit_label,
        "unit_number": hit.unit_number,
        "snippet": hit.snippet,
        "highlights": [[start, end] for start, end in hit.highlights],
        "source": str(hit.source),
        "ocr_confidence": confidence,
        "score": round(hit.score, 6),
    }
