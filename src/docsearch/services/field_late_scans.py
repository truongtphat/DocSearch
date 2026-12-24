"""Late scans (M15-T29): a scan whose OCR text arrives after its XML was linked is linked now.

The XML of an invoice is linked to its PDF when the index is updated. A scan of that invoice gets
its text only when OCR has read it, which can be later. So at the start of a field pass, before the
first file is read, the folders of the unread PDFs that have an OCR page, and that hold an invoice
without a linked PDF, are relinked. A scan linked this way is not read (``pdf_is_linked``).

The folders are collected first, so no statement is open while a link is written. ``should_stop``
is asked before each folder; a stop leaves the rest for the next pass. Logs carry counts only.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path

from docsearch.index.db import IndexConnection
from docsearch.index.field_pass_queries import unread_ocr_pdf_paths
from docsearch.index.invoice_link_queries import open_invoice_in_folder
from docsearch.services.invoice_links import InvoiceLinker

log = logging.getLogger("docsearch.services.fields")


def late_scan_folders(conn: IndexConnection, rules_version: int) -> list[Path]:
    """The folders that hold an unread OCR PDF and an invoice without a linked PDF, in order.

    One query gives the unread OCR PDFs; only their folders are kept, so the memory grows with
    the folders, not with the files. With no such PDF this is one cheap query.
    """
    folders: dict[Path, None] = {}
    for path in unread_ocr_pdf_paths(conn, rules_version):
        folders.setdefault(path.parent, None)
    return [folder for folder in folders if open_invoice_in_folder(conn, folder)]


def relink_late_scans(
    conn: IndexConnection,
    links: InvoiceLinker,
    rules_version: int,
    should_stop: Callable[[], bool],
) -> int:
    """Relink the late-scan folders; returns how many invoices were relinked.

    A stop request ends the loop before the next folder; the folders not yet relinked wait for
    the next pass.
    """
    folders = late_scan_folders(conn, rules_version)
    relinked = 0
    for folder in folders:
        if should_stop():
            break
        relinked += links.relink_folders(conn, [folder])
    if folders:
        log.info("late scans relinked: %d invoices in %d folders", relinked, len(folders))
    return relinked
