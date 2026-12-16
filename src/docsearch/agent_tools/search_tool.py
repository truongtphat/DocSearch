"""The ``search_documents`` tool: words, filters and browse over the index (M12-T02).

Clients with file details get the hits without text. Clients with text access also get the
highlighted snippet, wrapped as document content. A query with no words and a filter lists
files (a browse), and a browse never carries text.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from pathlib import Path, PureWindowsPath
from typing import Final

from docsearch.agent_tools.base import (
    DEFAULT_LIMIT,
    MAX_LIMIT,
    ToolInputError,
    ToolResult,
    whole_argument,
)
from docsearch.agent_tools.shaping import browsed_details, hit_details, hit_with_text
from docsearch.domain.agent import AgentAccess
from docsearch.domain.search_spec import DEFAULT_MATCH, FilterSpec, MatchType, Period, SortOrder
from docsearch.services.search import FILE_TYPES, SearchService, build_filters

MAX_QUERY_CHARS: Final = 500
MAX_FOLDER_CHARS: Final = 500
MAX_PAGE: Final = 10000
_DATE_FORM: Final = re.compile(r"\d{4}-\d{2}-\d{2}")
_FOLDER_MESSAGE: Final = "folder must be a folder below an indexed folder, as shown in results"
_NO_ROOTS_MESSAGE: Final = "no indexed folders are set up"
_PERIOD_MESSAGE: Final = "use period or from/to, not both"


def _schema() -> dict[str, object]:
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "query": {
                "type": "string",
                "maxLength": MAX_QUERY_CHARS,
                "description": "Words to find. Leave empty with a filter to list files.",
            },
            "match": {
                "type": "string",
                "enum": [value.value for value in MatchType],
                "description": (
                    "How the words combine: phrase (default: together, in order), all, any, "
                    "prefix or contains."
                ),
            },
            "period": {
                "type": "string",
                "enum": [value.value for value in Period],
                "description": "Quick modified-date period, such as this-year. Not with from/to.",
            },
            "from": {
                "type": "string",
                "maxLength": 10,
                "description": "First modified day, as YYYY-MM-DD.",
            },
            "to": {
                "type": "string",
                "maxLength": 10,
                "description": "Last modified day, as YYYY-MM-DD.",
            },
            "type": {
                "type": "string",
                "enum": list(FILE_TYPES),
                "description": "Only files of this type: pdf, docx or doc.",
            },
            "folder": {
                "type": "string",
                "maxLength": MAX_FOLDER_CHARS,
                "description": "A folder below an indexed folder, as shown in results.",
            },
            "indexed_folder": {
                "type": "integer",
                "minimum": 1,
                "description": "Number of the indexed folder to search, from 1 (default).",
            },
            "sort": {
                "type": "string",
                "enum": [value.value for value in SortOrder],
                "description": "Order: relevance (default), newest or oldest.",
            },
            "limit": {
                "type": "integer",
                "minimum": 1,
                "maximum": MAX_LIMIT,
                "default": DEFAULT_LIMIT,
                "description": f"Results per call, from 1 to {MAX_LIMIT}.",
            },
            "page": {
                "type": "integer",
                "minimum": 1,
                "maximum": MAX_PAGE,
                "default": 1,
                "description": "Page of results, starting at 1.",
            },
        },
    }


@dataclass(frozen=True, slots=True)
class _Request:
    """Checked arguments of one search call."""

    query: str
    filters: FilterSpec | None
    period: Period | None
    match: MatchType
    sort: SortOrder
    page: int
    limit: int


class SearchDocumentsTool:
    """Search, or browse by filter, over the index. Implements ``Tool`` (base.py)."""

    name: str = "search_documents"
    description: str = (
        "Search the indexed documents for words, or list files by folder, type or date when "
        "the query is empty. Returns file details only (name, folder, page, date) unless the "
        "user allowed document text, in which case it also returns highlighted snippets."
    )

    def __init__(
        self,
        search: SearchService,
        roots: Sequence[Path],
    ) -> None:
        self._search = search
        self._roots = tuple(roots)

    def input_schema(self) -> Mapping[str, object]:
        """The JSON Schema of the arguments."""
        return _schema()

    def available(self, access: AgentAccess) -> bool:
        """Listed and callable for file details and for document text."""
        return access is not AgentAccess.NONE

    def run(self, arguments: Mapping[str, object], access: AgentAccess) -> ToolResult:
        """Browse when the query has no words and a filter is set; otherwise search."""
        request = _request(arguments, self._roots)
        if self._search.is_browse(request.query, filters=request.filters, period=request.period):
            return self._browse(request)
        return self._hits(request, access)

    def _browse(self, request: _Request) -> ToolResult:
        result = self._search.browse(
            request.query,
            filters=request.filters,
            period=request.period,
            sort=request.sort,
            page=request.page,
            page_size=request.limit,
        )
        files = [browsed_details(file, self._roots) for file in result.files]
        data: dict[str, object] = {
            "browse": True,
            "total_files": result.total,
            "page": result.page,
            "page_size": result.page_size,
            "files": files,
        }
        return ToolResult(data=data, count=len(files), text_returned=False)

    def _hits(self, request: _Request, access: AgentAccess) -> ToolResult:
        result = self._search.search(
            request.query,
            filters=request.filters,
            match=request.match,
            sort=request.sort,
            period=request.period,
            page=request.page,
            page_size=request.limit,
        )
        with_text = access is AgentAccess.TEXT
        shaped = [
            hit_with_text(hit, self._roots) if with_text else hit_details(hit, self._roots)
            for hit in result.hits
        ]
        data: dict[str, object] = {
            "browse": False,
            "total": result.total,
            "page": result.page,
            "page_size": result.page_size,
            "hits": shaped,
        }
        text_returned = with_text and any(hit.snippet for hit in result.hits)
        return ToolResult(data=data, count=len(shaped), text_returned=text_returned)


def _request(arguments: Mapping[str, object], roots: Sequence[Path]) -> _Request:
    """Check the arguments in the order of the rules, and turn them into service values."""
    from_day = _iso_day(arguments, "from")
    to_day = _iso_day(arguments, "to")
    period = _enum(Period, arguments, "period")
    if period is not None and (from_day is not None or to_day is not None):
        raise ToolInputError(_PERIOD_MESSAGE)
    folder = _folder_text(arguments, roots)
    kinds = (str(arguments["type"]),) if "type" in arguments else ()
    return _Request(
        query=_text(arguments, "query"),
        filters=build_filters(
            folder=folder, kinds=kinds, modified_from=from_day, modified_to=to_day
        ),
        period=period,
        match=_enum(MatchType, arguments, "match") or DEFAULT_MATCH,
        sort=_enum(SortOrder, arguments, "sort") or SortOrder.RELEVANCE,
        page=whole_argument(arguments, "page", 1),
        limit=whole_argument(arguments, "limit", DEFAULT_LIMIT),
    )


def _text(arguments: Mapping[str, object], key: str) -> str:
    value = arguments.get(key, "")
    return value if isinstance(value, str) else ""


def _enum[E: StrEnum](enum_type: type[E], arguments: Mapping[str, object], key: str) -> E | None:
    """The enum member named by an argument, or ``None`` when the argument is absent."""
    if key not in arguments:
        return None
    return enum_type(str(arguments[key]))


def _iso_day(arguments: Mapping[str, object], key: str) -> date | None:
    """A ``YYYY-MM-DD`` argument as a calendar day, or ``None`` when absent."""
    if key not in arguments:
        return None
    text = arguments[key]
    if not isinstance(text, str) or not _DATE_FORM.fullmatch(text):
        raise ToolInputError(f"{key} must be a date like 2024-03-31")
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise ToolInputError(f"{key} must be a date like 2024-03-31") from None


def _folder_text(arguments: Mapping[str, object], roots: Sequence[Path]) -> str | None:
    """The folder filter as a full Windows path below the chosen indexed folder, or ``None``."""
    folder = _text(arguments, "folder")
    if not folder and "indexed_folder" not in arguments:
        return None
    if folder:
        _check_folder(folder)
    if not roots:
        raise ToolInputError(_NO_ROOTS_MESSAGE)
    number = whole_argument(arguments, "indexed_folder", 1)
    if number > len(roots):
        raise ToolInputError(f"indexed_folder must be between 1 and {len(roots)}")
    root = PureWindowsPath(str(roots[number - 1]))
    return str(root / folder) if folder else str(root)


def _check_folder(folder: str) -> None:
    """A folder must be relative to an indexed folder: no drive, no root, no ``..`` part."""
    path = PureWindowsPath(folder)
    if path.drive or path.is_absolute() or folder.startswith(("\\", "/")) or ".." in path.parts:
        raise ToolInputError(_FOLDER_MESSAGE)
