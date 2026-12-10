"""Printing for ``docsearch search`` in grouped form, one entry per file (M8-T11).

``search_cmd`` decides which view to show. This module renders the grouped view and holds the
text helpers both views share: the console, the OCR tag and the highlighted snippet. Snippets
are the only document text printed.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime
from typing import Any

from rich.console import Console
from rich.markup import escape

from docsearch.cli.output import JSON_SCHEMA_VERSION
from docsearch.domain.enums import TextSource
from docsearch.domain.models import CorpusCounts, FileGroup, SearchHit
from docsearch.domain.search_spec import FilterSpec, MatchType, SearchMode, SortOrder
from docsearch.ocr.confidence import ocr_label
from docsearch.services.search import FileSearchResult

_NS_PER_SECOND = 1_000_000_000  # the same unit as ``files.mtime_ns`` (see search/engine.py)
_HIGHLIGHT_OPEN = "[bold yellow]"
_HIGHLIGHT_CLOSE = "[/bold yellow]"
_RANGE_DASH = chr(0x2013)  # en dash between the first and last number shown
_ELLIPSIS = chr(0x2026)
# Unit numbers listed on a group line; the rest are counted as "(+N)".
MAX_UNITS_LISTED = 10


def console() -> Console:
    """Plain console: no highlighting of its own, no emoji codes, no hard wrapping."""
    return Console(highlight=False, emoji=False, soft_wrap=True)


def local_date(mtime_ns: int) -> date:
    """Local calendar day of a file's modified time (moved here from search_browse, M11-T06)."""
    return datetime.fromtimestamp(mtime_ns // _NS_PER_SECOND).date()


def query_fields(
    text: str, mode: SearchMode, match: MatchType, sort: str, filters: FilterSpec, *, snippets: bool
) -> dict[str, Any]:
    """The ``query`` object of the JSON: what was asked and the filters actually used."""
    dates = (filters.modified_from, filters.modified_to)
    return {
        "text": text,
        "mode": str(mode),
        "match": str(match),
        "sort": sort,
        "folder": filters.folder,
        "kinds": list(filters.kinds),
        "modified_from": None if dates[0] is None else dates[0].isoformat(),
        "modified_to": None if dates[1] is None else dates[1].isoformat(),
        "snippets": snippets,
    }


def envelope(view: str, query: dict[str, Any]) -> dict[str, Any]:
    """The keys every search view starts with: schema version, view name and the query."""
    return {"schema_version": JSON_SCHEMA_VERSION, "view": view, "query": query}


def ocr_tag(hit: SearchHit) -> str:
    """``[OCR 91%]`` for text read by OCR; nothing for text taken from the file itself."""
    if hit.source is not TextSource.OCR:
        return ""
    if hit.ocr_confidence is None:
        return escape("[OCR]")
    return escape(ocr_label(hit.ocr_confidence))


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


_MATCH_TEXT: dict[MatchType, str] = {
    MatchType.ANY: "any word",
    MatchType.PHRASE: "exact phrase",
    MatchType.PREFIX: "starts with",
    MatchType.CONTAINS: "contains",
}
_SORT_TEXT: dict[SortOrder, str] = {
    SortOrder.NEWEST: "newest first",
    SortOrder.OLDEST: "oldest first",
}


def match_text(match: MatchType) -> str | None:
    """Text for a match type other than the default (all words); ``None`` for the default."""
    return _MATCH_TEXT.get(match)


def sort_text(sort: SortOrder) -> str | None:
    """Text for a sort order other than the default (relevance); ``None`` for the default."""
    return _SORT_TEXT.get(sort)


def date_text(filters: FilterSpec) -> str | None:
    """``modified 2024-01-01 to 2024-06-30``, or one open side; ``None`` when no date is set."""
    start, end = filters.modified_from, filters.modified_to
    if start is not None and end is not None:
        return f"modified {start.isoformat()} {_RANGE_DASH} {end.isoformat()}"
    if start is not None:
        return f"modified from {start.isoformat()}"
    if end is not None:
        return f"modified until {end.isoformat()}"
    return None


def _options_text(parts: Sequence[str | None]) -> str | None:
    shown = [part for part in parts if part]
    return "Options: " + " · ".join(shown) if shown else None


def search_options_line(match: MatchType, sort: SortOrder, filters: FilterSpec) -> str | None:
    """``Options: any word · newest first · modified …``; ``None`` when every option is default."""
    return _options_text([match_text(match), sort_text(sort), date_text(filters)])


def browse_options_line(filters: FilterSpec) -> str | None:
    """The options line of a browse: only the dates (the match and the order are not options)."""
    return _options_text([date_text(filters)])


def hit_fields(hit: SearchHit, *, snippets: bool = True) -> dict[str, Any]:
    """One hit as JSON-ready data, without a number (the per-page list adds one).

    With ``snippets`` false no document text is kept: ``snippet`` is null, ``highlights`` empty.
    """
    confidence = None if hit.ocr_confidence is None else round(hit.ocr_confidence, 4)
    return {
        "path": str(hit.file_path),
        "file_name": hit.file_path.name,
        "folder": str(hit.file_path.parent),
        "modified": local_date(hit.file_mtime_ns).isoformat(),
        "kind": str(hit.kind),
        "unit_label": hit.unit_label,
        "unit_number": hit.unit_number,
        "snippet": hit.snippet if snippets else None,
        "highlights": [[start, end] for start, end in hit.highlights] if snippets else [],
        "source": str(hit.source),
        "ocr_confidence": confidence,
        "score": round(hit.score, 6),
    }


def summary_fields(
    page: int, page_size: int, elapsed: float, counts: CorpusCounts
) -> dict[str, Any]:
    """Paging, timing and corpus size of a search, as JSON-ready data (both views)."""
    return {
        "page": page,
        "page_size": page_size,
        "elapsed_seconds": round(elapsed, 4),
        "searched_files": counts.files,
        "searched_pages": counts.pages,
    }


def file_search_to_dict(
    result: FileSearchResult,
    counts: CorpusCounts,
    first: int,
    *,
    query: dict[str, Any],
    snippets: bool = True,
) -> dict[str, Any]:
    """The grouped search as JSON-ready data: one entry per file, hits inside it."""
    return {
        **envelope("files", query),
        "total_files": result.total_files,
        "total_hits": result.total_hits,
        **summary_fields(result.page, result.page_size, result.elapsed, counts),
        "files": [
            _file_to_dict(first + offset, group, snippets)
            for offset, group in enumerate(result.groups)
        ],
    }


def _file_to_dict(number: int, group: FileGroup, snippets: bool) -> dict[str, Any]:
    return {
        "number": number,
        "path": str(group.file_path),
        "file_name": group.file_path.name,
        "folder": str(group.file_path.parent),
        "modified": local_date(group.best.file_mtime_ns).isoformat(),
        "kind": str(group.kind),
        "hit_count": group.hit_count,
        "units": list(group.units),
        "best_unit": group.best.unit_number,
        "hits": [hit_fields(hit, snippets=snippets) for hit in group.hits],
    }


def print_groups(
    result: FileSearchResult,
    counts: CorpusCounts,
    first: int,
    *,
    options: str | None = None,
    snippets: bool = True,
) -> None:
    """Print the header, the options in use, one entry per file on the page, and the footer."""
    out = console()
    out.print(_header(result, counts))
    if options:
        out.print(options)
    if not result.groups:
        out.print("\nNo results on this page." if result.total_files else "\nNo matches.")
        return
    out.print()
    for offset, group in enumerate(result.groups):
        _print_group(out, first + offset, group, snippets)
        out.print()
    out.print(_footer(result, first))


def _plural(count: int, word: str) -> str:
    return word if count == 1 else word + "s"


def _match_word(count: int) -> str:
    return "match" if count == 1 else "matches"


def _header(result: FileSearchResult, counts: CorpusCounts) -> str:
    files = f"{result.total_files:,} {_plural(result.total_files, 'file')}"
    pages = f"{result.total_hits:,} {_plural(result.total_hits, 'page')}"
    return (
        f"Found {files} ({pages}) in {result.elapsed:.2f} s  "
        f"(searched {counts.files:,} files, {counts.pages:,} pages)"
    )


def _print_group(out: Console, number: int, group: FileGroup, snippets: bool) -> None:
    out.print(_group_line(number, group))
    for hit in group.hits:
        unit = f"    {hit.unit_label} {hit.unit_number}"
        out.print(unit + "  ..." + _hit_snippet(hit) + "..." if snippets else unit)


def _group_line(number: int, group: FileGroup) -> str:
    """``  1. path   2 matches · pages 25, 27`` plus the OCR tag of the best hit."""
    matches = f"{group.hit_count} {_match_word(group.hit_count)}"
    label = group.best.unit_label
    units = _unit_text(_plural(len(group.units), label), group.units)
    tag = ocr_tag(group.best)
    line = f"{number:>2}. {escape(str(group.file_path))}   {matches} · {units}{tag}"
    return line.rstrip()


def _unit_text(label: str, units: Sequence[int]) -> str:
    """``pages 25, 27`` listing at most ``MAX_UNITS_LISTED`` numbers, then ``… (+N)``."""
    shown = ", ".join(str(unit) for unit in units[:MAX_UNITS_LISTED])
    text = f"{label} {shown}"
    if len(units) > MAX_UNITS_LISTED:
        text += f", {_ELLIPSIS} (+{len(units) - MAX_UNITS_LISTED})"
    return text


def _hit_snippet(hit: SearchHit) -> str:
    return _snippet_markup(hit.snippet, hit.highlights)


def _footer(result: FileSearchResult, first: int) -> str:
    last = first + len(result.groups) - 1
    noun = _plural(result.total_files, "file")
    text = (
        f"Showing {first}{_RANGE_DASH}{last} of {result.total_files:,} {noun}.  "
        "Open: docsearch open 1"
    )
    if last < result.total_files:
        text += f"   More: --page {result.page + 1}"
    return text
