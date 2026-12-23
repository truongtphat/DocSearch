"""Shared parts of the owner's field check sheet (M15-T03): error, rows, names and value text.

The sheet is an ``.xlsx`` the owner fills in on real documents. Values are written and read as
text: a date is ``DD/MM/YYYY`` (ISO is accepted when reading), an amount is a plain number or
uses ``.`` or ``,`` as thousands and decimal separators. An ambiguous amount such as ``1.250``
is thousands only for VND. ``FieldSheetError`` names the sheet, row and column and never the
content of a cell.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Final

from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE

from docsearch.common.errors import DocSearchError
from docsearch.domain.document_fields import DocumentRecord, FieldValue, RecordSource

# The readers moved to text/typed_values (M15-T10); VND stays importable from here too.
from docsearch.text.typed_values import (
    VND,  # noqa: F401 (re-exported, not used in this module)
    parse_amount,
    parse_date,
)

REAL_GROUP: Final = "real"
DOCUMENTS_SHEET: Final = "Documents"
FIELDS_SHEET: Final = "Fields"
HELP_SHEET: Final = "Help"
DOCUMENT_HEADERS: Final = ("File", "Source", "Type", "Checked")
FIELD_HEADERS: Final = (
    "File",
    "Field",
    "Index",
    "Page",
    "As written",
    "Read value",
    "Right?",
    "Correct value",
)
PARTY_FIELDS: Final = ("party_role", "party_name", "party_tax_code")
AMOUNT_FIELDS: Final = frozenset({"contract_value", "subtotal", "vat_total", "total"})
CURRENCY_FIELD: Final = "currency"
TEXT_FORMAT: Final = "@"
MAX_CELL_CHARS: Final = 32767
FORMULA_START: Final = "=+-@"


class FieldSheetError(DocSearchError):
    """The owner's check sheet cannot be written or read. Names the place, never the content."""


@dataclass(frozen=True, slots=True)
class SheetDocument:
    """One file for the sheet.

    Attributes:
        file: Path relative to the real-data folder, with ``/`` separators.
        source: Where the page text came from.
        record: What DocSearch read; None before a reader exists (the rows are then blank).
    """

    file: str
    source: RecordSource
    record: DocumentRecord | None


def clean_text(text: str) -> str:
    """Replace characters Excel cannot store (control characters) by a space."""
    cleaned: str = ILLEGAL_CHARACTERS_RE.sub(" ", text)
    return cleaned


def sheet_error(sheet: str, row: int, column: str, reason: str) -> FieldSheetError:
    """A sheet error that names the sheet, row and column only."""
    return FieldSheetError(f"sheet {sheet}, row {row}, column {column}: {reason}")


def kind_of(name: str) -> str:
    """Value kind of a field by its name: ``date``, ``amount`` or ``text``."""
    if name.endswith("_date"):
        return "date"
    if name in AMOUNT_FIELDS:
        return "amount"
    return "text"


def format_value(value: FieldValue) -> str:
    """The text the sheet shows for a value: ``DD/MM/YYYY``, a plain amount, or the text."""
    if isinstance(value, Decimal):
        return format(value.normalize(), "f")
    if isinstance(value, date):
        return f"{value.day:02d}/{value.month:02d}/{value.year:04d}"
    return value


def parse_value(name: str, text: str, currency: str | None) -> FieldValue:
    """Parse a non-blank cell into the type its field name asks for."""
    kind = kind_of(name)
    if kind == "date":
        return parse_date(text)
    if kind == "amount":
        return parse_amount(text, currency)
    return text.strip()


def formula_safe(text: str) -> bool:
    """Whether a text starts with a character Excel would read as a formula or sign."""
    return text[:1] in FORMULA_START and text != ""
