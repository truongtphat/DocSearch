# PyMuPDF renders its OCR through Tesseract; its stubs are untyped, so mypy reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""PyMuPDF OCR engine: one page in, its recognised text out, from one OCR pass.

The PDF is opened read-only and closed in ``finally``. The page object is held in a local
variable for as long as its text page is used, because PyMuPDF invalidates pages whose
document has been garbage-collected. Only the page being processed is in memory.
"""

from __future__ import annotations

from pathlib import Path

import pymupdf

from docsearch.domain.preview import WordBox
from docsearch.ocr.base import (
    OcrError,
    OcrResult,
    OcrSettings,
    OcrUnavailableError,
    check_language_data,
)
from docsearch.ocr.pdf_pages import open_read_only, select_page


class PymupdfOcrEngine:
    """OCR through PyMuPDF's bundled Tesseract binding."""

    name: str = "pymupdf"

    def ocr_page(self, pdf: Path, page_no: int, settings: OcrSettings) -> OcrResult:
        """OCR page ``page_no`` (1-based) of ``pdf``.

        Raises ``OcrUnavailableError`` when Tesseract or a language file is missing and
        ``OcrError`` for any other failure (unreadable PDF, page out of range, OCR error).
        """
        tessdata = _tessdata_folder(settings)
        check_language_data(tessdata, settings.languages)
        document = open_read_only(pdf)
        try:
            page = select_page(document, page_no, pdf)
            return _ocr_result(page, page_no, settings)
        finally:
            document.close()

    def ocr_words(self, pdf: Path, page_no: int, settings: OcrSettings) -> tuple[WordBox, ...]:
        """Words of page ``page_no`` with their rectangles in points (M5-T04).

        Same OCR pass as :meth:`ocr_page`, read with ``get_text("words")``. The PDF is only read.
        """
        tessdata = _tessdata_folder(settings)
        check_language_data(tessdata, settings.languages)
        document = open_read_only(pdf)
        try:
            page = select_page(document, page_no, pdf)
            return _word_boxes(page, page_no, settings, _tessdata_arg(settings))
        finally:
            document.close()


def _tessdata_folder(settings: OcrSettings) -> Path:
    """The folder that holds the language files: the setting, else PyMuPDF's TESSDATA_PREFIX."""
    if settings.tessdata_dir is not None:
        return settings.tessdata_dir
    try:
        return Path(pymupdf.get_tessdata())
    except RuntimeError as exc:
        raise OcrUnavailableError("Tesseract language data folder not found") from exc


def _tessdata_arg(settings: OcrSettings) -> str | None:
    return None if settings.tessdata_dir is None else str(settings.tessdata_dir)


def _word_boxes(
    page: pymupdf.Page, page_no: int, settings: OcrSettings, tessdata: str | None
) -> tuple[WordBox, ...]:
    """Word rectangles in the displayed page space, as ``extractors`` gives them (M5-T04)."""
    try:
        textpage = page.get_textpage_ocr(
            language=settings.languages, dpi=settings.dpi, full=True, tessdata=tessdata
        )
        rows = page.get_text("words", textpage=textpage)
    except Exception as exc:  # PyMuPDF raises its own error class; re-raised as a DocSearch error
        raise OcrError(f"OCR failed on page {page_no}") from exc
    matrix = page.rotation_matrix
    boxes: list[WordBox] = []
    for row in rows:
        rect = pymupdf.Rect(row[0], row[1], row[2], row[3]) * matrix
        boxes.append(
            WordBox(
                text=str(row[4]),
                x0=float(rect.x0),
                y0=float(rect.y0),
                x1=float(rect.x1),
                y1=float(rect.y1),
            )
        )
    return tuple(boxes)


def _ocr_result(page: pymupdf.Page, page_no: int, settings: OcrSettings) -> OcrResult:
    tessdata = None if settings.tessdata_dir is None else str(settings.tessdata_dir)
    text = _ocr_text(page, page_no, settings, tessdata)
    pdf_bytes: bytes | None = None
    if settings.want_pdf_page:
        # Decision needed: this is a second Tesseract pass (pdfocr_tobytes runs its own OCR).
        pdf_bytes = _searchable_pdf(page, page_no, settings, tessdata)
    # PyMuPDF's OCR gives no per-word confidence (checked on the OCR text page), so None.
    return OcrResult(text=text, mean_confidence=None, pdf_page_bytes=pdf_bytes)


def _ocr_text(page: pymupdf.Page, page_no: int, settings: OcrSettings, tessdata: str | None) -> str:
    try:
        textpage = page.get_textpage_ocr(
            language=settings.languages, dpi=settings.dpi, full=True, tessdata=tessdata
        )
        text: str = page.get_text("text", textpage=textpage)
    except Exception as exc:  # PyMuPDF raises its own error class; re-raised as a DocSearch error
        raise OcrError(f"OCR failed on page {page_no}") from exc
    return text


def _searchable_pdf(
    page: pymupdf.Page, page_no: int, settings: OcrSettings, tessdata: str | None
) -> bytes:
    """A one-page PDF with an invisible text layer.

    PyMuPDF's ``pdfocr_tobytes`` runs its own Tesseract pass, so requesting this output costs a
    second OCR pass on the page (accepted; the text pass is unchanged).
    """
    try:
        pixmap = page.get_pixmap(dpi=settings.dpi)
        pdf_bytes: bytes = pixmap.pdfocr_tobytes(language=settings.languages, tessdata=tessdata)
    except Exception as exc:  # PyMuPDF raises its own error class; re-raised as a DocSearch error
        raise OcrError(f"searchable PDF failed for page {page_no}") from exc
    return pdf_bytes
