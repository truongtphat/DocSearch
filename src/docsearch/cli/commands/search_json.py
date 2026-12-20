"""JSON-ready data of a search: the query object, the hits and the file groups (M14-T07 split).

Moved out of ``search_print`` so that the printers stay small. ``search_print`` re-exports these
names, so existing imports keep working. Snippets are the only document text in the output.
"""

from __future__ import annotations

from typing import Any

from docsearch.cli.output import JSON_SCHEMA_VERSION
from docsearch.common.dates import local_date
from docsearch.domain.models import CorpusCounts, FileGroup, SearchHit
from docsearch.domain.search_explain import SearchExplanation, explanation_to_dict
from docsearch.domain.search_spec import FilterSpec, MatchType, SearchMode
from docsearch.services.search_results import FileSearchResult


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
        "highlight_kinds": [str(kind) for kind in hit.highlight_kinds],
    }


def query_with_explanation(
    query: dict[str, Any], explanation: SearchExplanation | None
) -> dict[str, Any]:
    """The ``query`` object with its ``explanation`` key: the groups, or ``null`` for a browse.

    The key is always there, so every view has the same ``query`` keys (M14-T07).
    """
    value = None if explanation is None else explanation_to_dict(explanation)
    return {**query, "explanation": value}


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
        **envelope("files", query_with_explanation(query, result.explanation)),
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
