"""Export of search results to an Excel workbook (M5-T05).

``ExportService.export_xlsx`` runs the search again, page by page, and streams one row per hit
into a write-only ``openpyxl`` workbook, so the memory use does not grow with the result count.
The workbook is written to ``<target>.tmp`` and renamed when complete; a failed export leaves no
temporary file behind. An existing target is only replaced when ``overwrite`` is asked for.

Cell text is plain (the snippet without markup). Text that Excel would read as a formula
(starting with ``=``, ``+``, ``-`` or ``@``) gets a leading apostrophe, and characters that are
not allowed in a workbook are replaced by a space. Source files are never opened: the
modification time comes from ``stat``.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from datetime import datetime
from pathlib import Path
from typing import Protocol

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.utils import get_column_letter

from docsearch.common.errors import DocSearchError
from docsearch.domain.models import SearchHit
from docsearch.domain.search_spec import DEFAULT_MATCH, Period, SearchOptions, SortOrder
from docsearch.search.engine import MAX_PAGE_SIZE
from docsearch.search.query import FilterSpec, MatchType, SearchMode
from docsearch.services.search import SearchResult

DEFAULT_LIMIT = 100_000
SHEET_TITLE = "Results"
HEADERS: tuple[str, ...] = ("File", "Folder", "Page/Section", "Snippet", "Modified")
COLUMN_WIDTHS: tuple[int, ...] = (36, 60, 14, 80, 18)
FORMULA_PREFIXES = ("=", "+", "-", "@")
TEMP_SUFFIX = ".tmp"


class ExportError(DocSearchError):
    """The results could not be written to the workbook."""


class TargetExistsError(ExportError):
    """The target file exists and replacing it was not asked for."""


class HitSource(Protocol):
    """The part of ``SearchService`` the export uses."""

    def search(
        self,
        text: str,
        *,
        mode: SearchMode = SearchMode.NORMAL,
        filters: FilterSpec | None = None,
        page: int = 1,
        page_size: int = MAX_PAGE_SIZE,
        match: MatchType = DEFAULT_MATCH,
        sort: SortOrder = SortOrder.RELEVANCE,
        period: Period | None = None,
    ) -> SearchResult:
        """One page of hits; raises ``DocSearchError`` subclasses on bad input."""
        ...


def modified_time(path: Path) -> datetime | None:
    """Local modification time of ``path`` from ``stat``; ``None`` when it cannot be read."""
    try:
        return datetime.fromtimestamp(path.stat().st_mtime)
    except OSError:
        return None


def cell_text(value: str) -> str:
    """Make ``value`` safe as a workbook text cell: no formula, no illegal characters."""
    cleaned: str = ILLEGAL_CHARACTERS_RE.sub(" ", value)
    if cleaned.startswith(FORMULA_PREFIXES):
        return "'" + cleaned
    return cleaned


def write_workbook(target: Path, *, overwrite: bool, fill: Callable[[Workbook], int]) -> int:
    """Fill a write-only workbook with ``fill`` and save it to ``target`` through ``<target>.tmp``.

    ``fill`` adds the sheets and returns the rows it wrote. Raises :class:`TargetExistsError`
    when ``target`` exists and ``overwrite`` is False, and :class:`ExportError` when the
    workbook cannot be saved. The temporary file never outlives the call.
    """
    if target.exists() and not overwrite:
        raise TargetExistsError("the file already exists", path=target)
    temp = target.with_name(target.name + TEMP_SUFFIX)
    try:
        workbook = Workbook(write_only=True)
        rows = fill(workbook)
        _save(workbook, temp, target)
        return rows
    finally:
        temp.unlink(missing_ok=True)


def _save(workbook: Workbook, temp: Path, target: Path) -> None:
    try:
        workbook.save(temp)
        temp.replace(target)
    except OSError as exc:
        raise ExportError("the workbook could not be written", path=target) from exc


class ExportService:
    """Writes every hit of a search to an ``.xlsx`` file. Collaborators are injected."""

    def __init__(
        self,
        search: HitSource,
        *,
        modified_of: Callable[[Path], datetime | None] = modified_time,
    ) -> None:
        self._search = search
        self._modified_of = modified_of

    def export_xlsx(
        self,
        text: str,
        target: Path,
        *,
        mode: SearchMode = SearchMode.NORMAL,
        filters: FilterSpec | None = None,
        limit: int = DEFAULT_LIMIT,
        overwrite: bool = False,
        match: MatchType = DEFAULT_MATCH,
        sort: SortOrder = SortOrder.RELEVANCE,
        period: Period | None = None,
    ) -> int:
        """Write the hits of ``text`` (at most ``limit``) to ``target``; returns the rows written.

        ``match``, ``sort`` and ``period`` are the search options of D-080; the defaults are
        today's search. Raises :class:`TargetExistsError` when ``target`` exists and
        ``overwrite`` is False, :class:`ExportError` when the workbook cannot be written, and
        the search's own ``DocSearchError`` for a bad query.
        """
        options = SearchOptions(match=match, sort=sort, period=period)
        return write_workbook(
            target,
            overwrite=overwrite,
            fill=lambda workbook: self._fill(
                workbook, text=text, mode=mode, filters=filters, limit=limit, options=options
            ),
        )

    def _fill(
        self,
        workbook: Workbook,
        *,
        text: str,
        mode: SearchMode,
        filters: FilterSpec | None,
        limit: int,
        options: SearchOptions,
    ) -> int:
        sheet = workbook.create_sheet(SHEET_TITLE)
        for column, width in enumerate(COLUMN_WIDTHS, start=1):
            sheet.column_dimensions[get_column_letter(column)].width = width
        sheet.append(list(HEADERS))
        rows = 0
        for hit in self._iter_hits(text, mode, filters, limit, options):
            sheet.append(self._row(hit))
            rows += 1
        return rows

    def _iter_hits(
        self,
        text: str,
        mode: SearchMode,
        filters: FilterSpec | None,
        limit: int,
        options: SearchOptions,
    ) -> Iterator[SearchHit]:
        """Every hit of the search, one page of ``MAX_PAGE_SIZE`` at a time, up to ``limit``."""
        page = 1
        yielded = 0
        while yielded < limit:
            result = self._search.search(
                text,
                mode=mode,
                filters=filters,
                page=page,
                page_size=MAX_PAGE_SIZE,
                match=options.match,
                sort=options.sort,
                period=options.period,
            )
            for hit in result.hits:
                if yielded >= limit:
                    return
                yield hit
                yielded += 1
            if not result.hits or page * MAX_PAGE_SIZE >= result.total:
                return
            page += 1

    def _row(self, hit: SearchHit) -> tuple[str | datetime | None, ...]:
        return (
            cell_text(hit.file_path.name),
            cell_text(str(hit.file_path.parent)),
            cell_text(f"{hit.unit_label} {hit.unit_number}"),
            cell_text(hit.snippet),
            self._modified_of(hit.file_path),
        )
