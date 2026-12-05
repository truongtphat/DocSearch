"""XLSX extractor: one unit per visible worksheet (M7-T01).

A sheet's text is its title on the first line, then one line per non-empty row (the non-empty
cell texts joined by tabs). A sheet longer than ``docx_text.MAX_UNIT_CHARS`` is split at row
boundaries into consecutive units. Hidden and very hidden sheets and sheets without any text
produce no unit. Cell text follows the rules in ``cell_text``; it is never normalised for search.

Memory: sheets are read in streaming mode (``read_only=True``, ``values_only=True``). One sheet
is held as text at a time; the workbook is never loaded whole. A sheet stops being read after
``MAX_CELLS_PER_SHEET`` non-empty cells, with a warning that carries the reason code only.

Errors: a damaged package raises ``CorruptFileError``; a password-protected workbook (an OLE
container) raises ``EncryptedFileError``. Messages never contain cell text.
"""

from __future__ import annotations

import logging
import math
import xml.etree.ElementTree as ET
import zipfile
import zlib
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, datetime, time
from pathlib import Path
from typing import Any, BinaryIO

import openpyxl
from openpyxl.utils.exceptions import InvalidFileException

from docsearch.common.errors import CorruptFileError, EncryptedFileError, FileLockedError
from docsearch.common.fs import open_readonly
from docsearch.domain.enums import FileKind, TextSource
from docsearch.domain.models import ExtractedPage
from docsearch.extractors import docx_text
from docsearch.text.normalize import to_nfc

MAX_CELLS_PER_SHEET = 200_000
SHEET_TRUNCATED = "sheet_truncated"
OLE2_MAGIC = bytes.fromhex("D0CF11E0A1B11AE1")
ERROR_LITERALS = frozenset({"#N/A", "#DIV/0!", "#VALUE!", "#REF!", "#NAME?", "#NUM!", "#NULL!"})
VISIBLE_STATE = "visible"
# openpyxl reports a package without a workbook part as a plain OSError.
_READ_ERRORS = (
    zipfile.BadZipFile,
    KeyError,
    InvalidFileException,
    ET.ParseError,
    zlib.error,
    NotImplementedError,
    OSError,
)
log = logging.getLogger(__name__)


class XlsxExtractor:
    """Reads ``.xlsx`` workbooks sheet by sheet (sniffed as XLSX)."""

    kind: FileKind = FileKind.XLSX
    unit_label: str = "sheet"

    def can_handle(self, path: Path, sniffed: FileKind) -> bool:
        """Accept every file whose sniffed kind is XLSX."""
        del path  # the decision is made from the package content, not the name
        return sniffed is FileKind.XLSX

    def iter_pages(self, path: Path) -> Iterator[ExtractedPage]:
        """Yield one :class:`ExtractedPage` per unit (or part of a long sheet), in order."""
        with open_readonly(path) as handle:
            _refuse_encrypted(handle, path)
            with _unreadable_as_corrupt(path):
                workbook = openpyxl.load_workbook(handle, read_only=True, data_only=True)
            try:
                with _unreadable_as_corrupt(path):
                    yield from _numbered_pages(workbook, path)
            finally:
                workbook.close()


@contextmanager
def _unreadable_as_corrupt(path: Path) -> Iterator[None]:
    """Map a read failure to ``CorruptFileError``; a lock held by another program stays a lock."""
    try:
        yield
    except PermissionError as exc:
        raise FileLockedError("file is locked by another program", path=path) from exc
    except _READ_ERRORS as exc:
        raise CorruptFileError("XLSX cannot be read", path=path) from exc


def _refuse_encrypted(handle: BinaryIO, path: Path) -> None:
    """Raise ``EncryptedFileError`` for an OLE container (encrypted OOXML); rewind otherwise."""
    head = handle.read(len(OLE2_MAGIC))
    handle.seek(0)
    if head == OLE2_MAGIC:
        raise EncryptedFileError("XLSX is password-protected", path=path)


def cell_text(value: object) -> str | None:
    """Text of one cell value, or ``None`` when the cell contributes nothing.

    Strings keep their content (only trailing spaces go). Booleans are ``TRUE``/``FALSE``;
    whole numbers have no decimal point; other numbers use ``repr``. Dates are ``DD/MM/YYYY``
    with `` HH:MM`` added when the time is not midnight; times are ``HH:MM:SS``. Error values,
    empty strings, empty cells and anything else are skipped.
    """
    if value is None:
        return None
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, str):
        return _string_text(value)
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return _float_text(value)
    return _temporal_text(value)


def _temporal_text(value: object) -> str | None:
    if isinstance(value, datetime):
        return _datetime_text(value)
    if isinstance(value, date):
        return _date_text(value)
    if isinstance(value, time):
        return f"{value.hour:02d}:{value.minute:02d}:{value.second:02d}"
    return None


def _string_text(value: str) -> str | None:
    if value in ERROR_LITERALS:
        return None
    text = value.rstrip(" ")
    return text or None


def _float_text(value: float) -> str | None:
    if not math.isfinite(value):
        return None
    if value.is_integer():
        return str(int(value))
    return repr(value)


def _date_text(value: date) -> str:
    return f"{value.day:02d}/{value.month:02d}/{value.year:04d}"


def _datetime_text(value: datetime) -> str:
    text = _date_text(value)
    if value.time() == time():
        return text
    return f"{text} {value.hour:02d}:{value.minute:02d}"


def _numbered_pages(workbook: Any, path: Path) -> Iterator[ExtractedPage]:
    """Units of every visible sheet in workbook order, numbered consecutively from 1."""
    number = 0
    for sheet in workbook.worksheets:
        if getattr(sheet, "sheet_state", VISIBLE_STATE) != VISIBLE_STATE:
            continue
        lines = list(_sheet_lines(sheet, path))
        if not lines:
            continue
        text = to_nfc("\n".join([sheet.title, *lines]))
        for part in docx_text.split_long(text):
            number += 1
            yield ExtractedPage(
                number=number,
                text=part,
                source=TextSource.TEXT,
                needs_ocr=False,
                legacy_font=False,
            )


def _sheet_lines(sheet: Any, path: Path) -> Iterator[str]:
    """One line per row that has text; stops early at the per-sheet cell limit."""
    cells = 0
    for values in sheet.iter_rows(values_only=True):
        row = [text for text in map(cell_text, values) if text is not None]
        if not row:
            continue
        cells += len(row)
        yield "\t".join(row)
        if cells >= MAX_CELLS_PER_SHEET:
            log.warning("%s: %s", SHEET_TRUNCATED, path)
            return
