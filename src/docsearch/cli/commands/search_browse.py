"""Printing and JSON for a browse: the files listed when a search has no words (M11-T05).

``search_cmd`` decides when a browse runs. This module shows its result: a summary line, the
options in use (dates only), one numbered entry per file and the footer, or the same data as
JSON. A browse shows file names, kinds and dates, never document text.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from rich.console import Console
from rich.markup import escape

from docsearch.cli.commands.search_print import (
    _plural,
    browse_options_line,
    console,
    summary_fields,
)
from docsearch.domain.models import CorpusCounts
from docsearch.domain.search_spec import BrowsedFile, SortOrder
from docsearch.services.search import BrowseResult

_NS_PER_SECOND = 1_000_000_000  # the same unit as ``files.mtime_ns`` (see search/engine.py)
_RANGE_DASH = chr(0x2013)  # en dash between the first and last number shown


def _local_date(mtime_ns: int) -> date:
    """Local calendar day of a file's modified time."""
    return datetime.fromtimestamp(mtime_ns // _NS_PER_SECOND).date()


def _order_text(sort: SortOrder) -> str:
    return "oldest first" if sort is SortOrder.OLDEST else "newest first"


def _order_name(sort: SortOrder) -> str:
    return "oldest" if sort is SortOrder.OLDEST else "newest"


def print_browse(result: BrowseResult, counts: CorpusCounts, first: int, sort: SortOrder) -> None:
    """Print the summary, the options in use, one entry per file and the footer."""
    out = console()
    out.print(_header(result, sort))
    options = browse_options_line(result.filters)
    if options:
        out.print(options)
    if not result.files:
        out.print(
            "\nNo results on this page." if result.total else "\nNo files match these filters."
        )
        return
    out.print()
    for offset, file in enumerate(result.files):
        _print_file(out, first + offset, file)
    out.print()
    out.print(_footer(result, first))


def _header(result: BrowseResult, sort: SortOrder) -> str:
    files = f"{result.total:,} {_plural(result.total, 'file')}"
    return f"Found {files} in {result.elapsed:.2f} s  (browse: no words, {_order_text(sort)})"


def _print_file(out: Console, number: int, file: BrowsedFile) -> None:
    modified = _local_date(file.mtime_ns).isoformat()
    out.print(f"{number:>2}. {escape(str(file.path))}   {file.kind} · modified {modified}")


def _footer(result: BrowseResult, first: int) -> str:
    last = first + len(result.files) - 1
    noun = _plural(result.total, "file")
    text = f"Showing {first}{_RANGE_DASH}{last} of {result.total:,} {noun}.  Open: docsearch open 1"
    if last < result.total:
        text += f"   More: --page {result.page + 1}"
    return text


def browse_to_dict(
    result: BrowseResult, counts: CorpusCounts, first: int, sort: SortOrder
) -> dict[str, Any]:
    """The browse as JSON-ready data: file names and dates, no text fields."""
    return {
        "browse": True,
        "total_files": result.total,
        **summary_fields(result.page, result.page_size, result.elapsed, counts),
        "sort": _order_name(sort),
        "files": [_file_to_dict(first + offset, file) for offset, file in enumerate(result.files)],
    }


def _file_to_dict(number: int, file: BrowsedFile) -> dict[str, Any]:
    return {
        "number": number,
        "path": str(file.path),
        "kind": str(file.kind),
        "modified": _local_date(file.mtime_ns).isoformat(),
        "page_count": file.page_count,
    }
