# PyMuPDF ships without type hints, so mypy reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""Assemble a searchable copy of a scanned PDF (M3-T09, D-002).

Every page of the source is written in order: a page with an OCR'd one-page PDF in
``page_bytes`` is replaced by that page, any other page is copied as it is from the source.
The source is opened read-only and never written. The output goes to ``<dest>.tmp`` first and
is moved into place with ``os.replace``, so a failure leaves no partial copy behind.
"""

from __future__ import annotations

import contextlib
from collections.abc import Mapping
from pathlib import Path

import pymupdf

from docsearch.common.errors import DocSearchError
from docsearch.ocr.pdf_pages import open_read_only

TMP_SUFFIX = ".tmp"


class CopyError(DocSearchError):
    """The searchable copy could not be assembled; no copy file was written."""


def build_searchable_copy(source_pdf: Path, page_bytes: Mapping[int, Path], dest: Path) -> None:
    """Write ``dest``: the pages of ``source_pdf``, with OCR'd pages from ``page_bytes``.

    ``page_bytes`` maps a 1-based page number to a one-page PDF file. Raises ``CopyError``
    (or ``DocSearchError`` from the source reader) when the copy cannot be made; ``dest`` is
    then left as it was and no ``.tmp`` file remains.
    """
    tmp = dest.with_suffix(TMP_SUFFIX)
    try:
        _write_copy(source_pdf, page_bytes, tmp)
        tmp.replace(dest)
    except DocSearchError:
        _remove_quietly(tmp)
        raise
    except OSError as exc:
        _remove_quietly(tmp)
        raise CopyError("the searchable copy cannot be written", path=dest) from exc


def _write_copy(source_pdf: Path, page_bytes: Mapping[int, Path], tmp: Path) -> None:
    source = open_read_only(source_pdf)
    try:
        out = _assemble(source, page_bytes, source_pdf)
        try:
            _save(out, tmp, source_pdf)
        finally:
            out.close()
    finally:
        source.close()


def _assemble(
    source: pymupdf.Document, page_bytes: Mapping[int, Path], source_pdf: Path
) -> pymupdf.Document:
    """A new document with one page per source page, one page at a time."""
    if source.page_count < 1:
        raise CopyError("the source has no pages", path=source_pdf)
    out = pymupdf.open()
    try:
        for number in range(1, source.page_count + 1):
            _append_page(out, source, number, page_bytes.get(number), source_pdf)
    except BaseException:
        out.close()
        raise
    return out


def _append_page(
    out: pymupdf.Document,
    source: pymupdf.Document,
    number: int,
    ocr_page: Path | None,
    source_pdf: Path,
) -> None:
    if ocr_page is None:
        _insert(out, source, number, source_pdf)
        return
    try:
        one_page = pymupdf.open(str(ocr_page))
    except Exception as exc:  # PyMuPDF raises its own error class; re-raised as a DocSearch error
        raise CopyError(f"OCR page {number} is not a readable PDF", path=source_pdf) from exc
    try:
        if one_page.page_count != 1:
            raise CopyError(f"OCR page {number} must be a one-page PDF", path=source_pdf)
        _insert(out, one_page, None, source_pdf)
    finally:
        one_page.close()


def _insert(
    out: pymupdf.Document, pages: pymupdf.Document, number: int | None, source_pdf: Path
) -> None:
    """Insert one page (``number``, 1-based) of ``pages``, or all of it when ``number`` is None."""
    try:
        if number is None:
            out.insert_pdf(pages)
        else:
            out.insert_pdf(pages, from_page=number - 1, to_page=number - 1)
    except Exception as exc:  # PyMuPDF raises its own error class; re-raised as a DocSearch error
        raise CopyError("a page cannot be copied", path=source_pdf) from exc


def _save(out: pymupdf.Document, tmp: Path, source_pdf: Path) -> None:
    try:
        out.save(str(tmp), garbage=3, deflate=True)
    except Exception as exc:  # PyMuPDF raises its own error class; re-raised as a DocSearch error
        raise CopyError("the searchable copy cannot be saved", path=source_pdf) from exc


def _remove_quietly(path: Path) -> None:
    with contextlib.suppress(FileNotFoundError):
        path.unlink()
