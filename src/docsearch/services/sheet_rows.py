"""Worksheet helpers shared by the Excel exports: invoices (M13-T08) and contracts (M15-T09).

``add_sheet`` creates a titled sheet with its headers and column widths, ``text_cell`` makes an
optional text safe as a cell (``cell_text``), and ``stream_pages`` walks a paged list one page at
a time, so the memory does not grow with the row count.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator
from typing import Protocol

from openpyxl import Workbook
from openpyxl.utils import get_column_letter

from docsearch.domain.document_fields import DocumentField, FieldValue
from docsearch.services.export import cell_text

CELL_LIMIT = 32767  # the longest text an Excel cell holds


class SheetRows(Protocol):
    """The part of a write-only worksheet the exports use."""

    def append(self, row: Iterable[object]) -> None:
        """Add one row."""
        ...


def add_sheet(
    workbook: Workbook, title: str, headers: tuple[str, ...], widths: tuple[int, ...]
) -> SheetRows:
    """A new sheet with the column widths and the header row."""
    sheet = workbook.create_sheet(title)
    for column, width in enumerate(widths, start=1):
        sheet.column_dimensions[get_column_letter(column)].width = width
    sheet.append(list(headers))
    rows: SheetRows = sheet
    return rows


def text_cell(value: str | None) -> str | None:
    """``cell_text`` of a text, and None stays None (an empty cell)."""
    return None if value is None else cell_text(value)


def _typed(value: FieldValue | None) -> object:
    """A date or number stays typed; text goes through ``cell_text``; a rejected value is empty."""
    if isinstance(value, str):
        return cell_text(value)
    return value


def field_cells(number: int, field: DocumentField) -> tuple[object, ...]:
    """The cells of one field of a document record: its owner's number, then the field's values."""
    read = field.read
    return (
        number,
        cell_text(read.name),
        read.index,
        _typed(field.effective),
        field.state.value,
        read.level.value,
        read.page,
        cell_text(read.raw)[:CELL_LIMIT],
    )


def stream_pages[T](fetch: Callable[[int], tuple[tuple[T, ...], int]]) -> Iterator[T]:
    """Every item of a paged list in order. ``fetch(offset)`` gives one page and the total.

    The caller binds the page size inside ``fetch``. Stops at the first empty page or when the
    offset reaches the total.
    """
    offset = 0
    while True:
        items, total = fetch(offset)
        yield from items
        offset += len(items)
        if not items or offset >= total:
            return
