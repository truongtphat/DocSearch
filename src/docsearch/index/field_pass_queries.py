"""SQL of the field pass and the status (M15-T07): which files wait, which pages to read.

``UNREAD_FROM`` is the one definition of "a finished file that needs a field read"; the
repository's ``unread`` and the counts here both use it; a PDF linked to an XML is never one
(M15-T27). Reads only, nothing is logged, and no
page text leaves this module except through the page tuples the field pass receives.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from pathlib import Path

from docsearch.domain.enums import FileKind, FileState, TextSource
from docsearch.fields.base import PageText
from docsearch.text.normalize import to_nfc

UNREAD_FROM = (
    "FROM files f LEFT JOIN field_reads r ON r.file_id = f.id "
    "WHERE (f.state = ? OR (f.state = ? AND EXISTS "
    "(SELECT 1 FROM pages p WHERE p.file_id = f.id))) AND f.hash IS NOT NULL "
    "AND (r.file_id IS NULL OR r.content_hash <> f.hash OR r.rules_version < ?) "
    "AND NOT EXISTS (SELECT 1 FROM invoices x WHERE x.pdf_file_id = f.id)"
)
_UNREAD_PARAMS_HEAD = (FileState.COMPLETE.value, FileState.FAILED.value)
_FIRST_PAGES = (
    "SELECT number, text_original, source FROM pages WHERE file_id = ? ORDER BY number LIMIT ?"
)


def unread_params(rules_version: int) -> tuple[str, str, int]:
    """The bound values of ``UNREAD_FROM`` in order (states, then the rules version)."""
    return (*_UNREAD_PARAMS_HEAD, rules_version)


def waiting_count(conn: sqlite3.Connection, rules_version: int) -> int:
    """How many finished files still wait for a read with these rules."""
    row = conn.execute(f"SELECT COUNT(*) {UNREAD_FROM}", unread_params(rules_version)).fetchone()
    return int(str(row[0]))


def failed_count(conn: sqlite3.Connection, rules_version: int) -> int:
    """How many files the last read with these rules failed (their notes say so)."""
    row = conn.execute(
        "SELECT COUNT(*) FROM field_reads WHERE outcome = 'failed' AND rules_version = ?",
        (rules_version,),
    ).fetchone()
    return int(str(row[0]))


def first_pages(
    conn: sqlite3.Connection, file_id: int, limit: int
) -> tuple[tuple[PageText, TextSource], ...]:
    """The first ``limit`` pages of ``file_id`` in order, each with where its text came from.

    The text is given in NFC: the readers need it, and search offsets refer to that form too.
    """
    rows = conn.execute(_FIRST_PAGES, (file_id, limit)).fetchall()
    return tuple(
        (PageText(int(str(row[0])), to_nfc(str(row[1]))), TextSource(str(row[2]))) for row in rows
    )


def pdf_is_linked(conn: sqlite3.Connection, file_id: int) -> bool:
    """True when an invoice with an XML is linked to this file (M15-T27): such a PDF is not read."""
    row = conn.execute(
        "SELECT EXISTS(SELECT 1 FROM invoices WHERE pdf_file_id = ?)", (file_id,)
    ).fetchone()
    return bool(int(str(row[0])))


def offline_file_exists(conn: sqlite3.Connection) -> bool:
    """True when some indexed file is offline, i.e. its source folder is away right now."""
    row = conn.execute(
        "SELECT EXISTS(SELECT 1 FROM files WHERE state = ?)", (FileState.OFFLINE.value,)
    ).fetchone()
    return bool(int(str(row[0])))


_UNREAD_OCR_PDF_PATHS = (
    f"SELECT f.path {UNREAD_FROM} AND f.kind = ? AND EXISTS "
    "(SELECT 1 FROM pages p WHERE p.file_id = f.id AND p.source = ?) ORDER BY f.path"
)


def unread_ocr_pdf_paths(conn: sqlite3.Connection, rules_version: int) -> Iterator[Path]:
    """Paths of the unread PDFs that have an OCR page: a scan whose text may now link an XML.

    Streamed in path order; the rows are read as they are asked for (M15-T29).
    """
    params = (*unread_params(rules_version), FileKind.PDF.value, TextSource.OCR.value)
    for row in conn.execute(_UNREAD_OCR_PDF_PATHS, params):
        yield Path(str(row[0]))
