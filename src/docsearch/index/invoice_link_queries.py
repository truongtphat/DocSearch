"""SQL for linking e-invoices to their PDFs (M13-T07).

Functions over one connection, called by ``invoice_repository`` and by the linker. Folder
matches use a LIKE prefix (escaped with ``!``) and then an exact parent check in Python, so a
folder's sub-folders never count as its files. The MATCH text comes from the caller (the
services layer quotes terms); this module only runs it. Nothing here logs.
"""

from __future__ import annotations

import os
import sqlite3
from collections.abc import Iterator
from pathlib import Path

from docsearch.domain.enums import FileKind, FileState
from docsearch.domain.invoice import PdfLink

_ESCAPE = "!"
_PDF_BY_PATH = (
    "SELECT id FROM files WHERE path COLLATE NOCASE = ? COLLATE NOCASE AND kind = ? "
    "AND state <> ? ORDER BY path = ? DESC, id LIMIT 1"
)
_PDFS_IN_FOLDER = (
    "SELECT id, path FROM files WHERE kind = ? AND state <> ? AND path LIKE ? ESCAPE '!' "
    "ORDER BY path"
)
_INVOICES_IN_FOLDER = (
    "SELECT i.id, i.file_id, f.path, i.serial, i.number, i.seller_tax_key "
    "FROM invoices i JOIN files f ON f.id = i.file_id "
    "WHERE f.path LIKE ? ESCAPE '!' ORDER BY i.id"
)
_OPEN_IN_FOLDER = (
    "SELECT f.path FROM invoices i JOIN files f ON f.id = i.file_id "
    "WHERE f.path LIKE ? ESCAPE '!' AND i.pdf_link IN (?, ?)"
)
_PAGE_HAS_MATCH = (
    "SELECT 1 FROM pages_fts JOIN pages ON pages.id = pages_fts.rowid "
    "WHERE pages_fts MATCH ? AND pages.file_id = ? LIMIT 1"
)


def _folder_pattern(folder: Path) -> str:
    """LIKE pattern matching every path below ``folder`` (its files and sub-folders)."""
    base = str(folder)
    if not base.endswith(os.sep):
        base += os.sep
    escaped = base.replace(_ESCAPE, _ESCAPE * 2).replace("%", _ESCAPE + "%")
    return escaped.replace("_", _ESCAPE + "_") + "%"


def _is_in_folder(path: str, folder: Path) -> bool:
    return Path(path).parent == folder


def pdf_by_path(conn: sqlite3.Connection, path: Path) -> int | None:
    """Id of the PDF row at ``path`` (case-insensitive, an exact-case match first), or None."""
    text = str(path)
    row = conn.execute(
        _PDF_BY_PATH, (text, FileKind.PDF.value, FileState.FAILED.value, text)
    ).fetchone()
    return None if row is None else int(str(row[0]))


def pdfs_in_folder(conn: sqlite3.Connection, folder: Path) -> list[tuple[int, Path]]:
    """``(file id, path)`` of the PDF rows whose parent is exactly ``folder``."""
    rows = conn.execute(
        _PDFS_IN_FOLDER,
        (FileKind.PDF.value, FileState.FAILED.value, _folder_pattern(folder)),
    ).fetchall()
    found: list[tuple[int, Path]] = []
    for row in rows:
        text = str(row[1])
        if _is_in_folder(text, folder):
            found.append((int(str(row[0])), Path(text)))
    return found


def invoices_in_folder(
    conn: sqlite3.Connection, folder: Path
) -> Iterator[tuple[int, int, Path, str, str, str | None]]:
    """Invoices whose XML file is directly in ``folder``, as ``(invoice id, file id, path,
    serial, number, seller tax key)``, ordered by invoice id. The rows are streamed."""
    cursor = conn.execute(_INVOICES_IN_FOLDER, (_folder_pattern(folder),))
    for row in cursor:
        text = str(row[2])
        if not _is_in_folder(text, folder):
            continue
        key = None if row[5] is None else str(row[5])
        yield (int(str(row[0])), int(str(row[1])), Path(text), str(row[3]), str(row[4]), key)


def set_link(
    conn: sqlite3.Connection, invoice_id: int, pdf_file_id: int | None, link: PdfLink
) -> None:
    """Store the linked PDF (None for none or several) and how it was found."""
    conn.execute(
        "UPDATE invoices SET pdf_file_id = ?, pdf_link = ? WHERE id = ?",
        (pdf_file_id, link.value, invoice_id),
    )


def pdf_has_match(conn: sqlite3.Connection, file_id: int, match: str) -> bool:
    """True when some page of the file matches the FTS ``match`` expression (pages_fts)."""
    row = conn.execute(_PAGE_HAS_MATCH, (match, file_id)).fetchone()
    return row is not None


def open_invoice_in_folder(conn: sqlite3.Connection, folder: Path) -> bool:
    """True when an invoice whose XML is directly in ``folder`` has no PDF linked (none or several).

    Such a folder may get a link from a scan whose text has just arrived (M15-T29). The rows are
    read to the end, so no statement is left open on the connection.
    """
    cursor = conn.execute(
        _OPEN_IN_FOLDER,
        (_folder_pattern(folder), PdfLink.NONE.value, PdfLink.SEVERAL.value),
    )
    found = False
    for row in cursor:
        found = found or _is_in_folder(str(row[0]), folder)
    return found
