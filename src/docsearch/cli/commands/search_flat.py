"""Printing and JSON for ``docsearch search --no-group``: one entry per page (M11-T05).

``search_cmd`` decides which view to show. This module renders the flat view: the summary line,
the options in use, one numbered entry per page with its snippet (none with ``--no-snippets``) and
the footer. The JSON carries the same hits. The grouped view lives in ``search_print``.
"""

from __future__ import annotations

from typing import Any

from rich.console import Console
from rich.markup import escape

from docsearch.cli.commands.search_json import query_with_explanation
from docsearch.cli.commands.search_print import (
    _snippet_markup,
    console,
    envelope,
    hit_fields,
    ocr_tag,
    print_searching_for,
    summary_fields,
)
from docsearch.domain.models import CorpusCounts, SearchHit
from docsearch.services.search import SearchResult

_RANGE_DASH = chr(0x2013)  # en dash between the first and last number shown


def print_flat(
    result: SearchResult,
    counts: CorpusCounts,
    first: int,
    *,
    options: str | None,
    snippets: bool,
) -> None:
    """Print the summary, the options in use, one entry per hit and the footer."""
    out = console()
    word = "result" if result.total == 1 else "results"
    out.print(
        f"Found {result.total:,} {word} in {result.elapsed:.2f} s  "
        f"(searched {counts.files:,} files, {counts.pages:,} pages)"
    )
    if options:
        out.print(options)
    print_searching_for(out, result.explanation)
    if not result.hits:
        out.print("\nNo results on this page." if result.total else "\nNo matches.")
        return
    out.print()
    for offset, hit in enumerate(result.hits):
        _print_hit(out, first + offset, hit, snippets)
    out.print()
    out.print(_footer(result, first))


def _print_hit(out: Console, number: int, hit: SearchHit, snippets: bool) -> None:
    unit = f"{hit.unit_label} {hit.unit_number}"
    tag = ocr_tag(hit)
    out.print(f"{number:>2}. {escape(str(hit.file_path))}   {unit:<12}{tag}".rstrip())
    if snippets:
        out.print("    ..." + _snippet_markup(hit.snippet, hit.highlights) + "...")


def _footer(result: SearchResult, first: int) -> str:
    last = first + len(result.hits) - 1
    text = f"Showing {first}{_RANGE_DASH}{last} of {result.total:,}.  Open: docsearch open 1"
    if last < result.total:
        text += f"   More: --page {result.page + 1}"
    return text


def search_to_dict(
    result: SearchResult,
    counts: CorpusCounts,
    first: int,
    *,
    query: dict[str, Any],
    snippets: bool = True,
) -> dict[str, Any]:
    """The search result as JSON-ready data. Snippets carry the text; nothing else does."""
    return {
        **envelope("pages", query_with_explanation(query, result.explanation)),
        "total": result.total,
        **summary_fields(result.page, result.page_size, result.elapsed, counts),
        "hits": [
            _hit_to_dict(first + offset, hit, snippets) for offset, hit in enumerate(result.hits)
        ],
    }


def _hit_to_dict(number: int, hit: SearchHit, snippets: bool) -> dict[str, Any]:
    return {"number": number, **hit_fields(hit, snippets=snippets)}
