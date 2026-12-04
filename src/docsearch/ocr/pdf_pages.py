# PyMuPDF ships without type hints, so mypy reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""Page access shared by the OCR engines: read-only open and 1-based page selection."""

from __future__ import annotations

from pathlib import Path

import pymupdf

from docsearch.ocr.base import OcrError


def open_read_only(pdf: Path) -> pymupdf.Document:
    """Open ``pdf`` for reading. The caller closes the document."""
    try:
        return pymupdf.open(str(pdf))
    except Exception as exc:  # PyMuPDF raises its own error class; re-raised as a DocSearch error
        raise OcrError("cannot open the PDF for OCR", path=pdf) from exc


def select_page(document: pymupdf.Document, page_no: int, pdf: Path) -> pymupdf.Page:
    """Return page ``page_no`` (1-based). Raises ``OcrError`` when it is out of range."""
    if not 1 <= page_no <= document.page_count:
        raise OcrError(f"page {page_no} is out of range", path=pdf)
    return document[page_no - 1]
