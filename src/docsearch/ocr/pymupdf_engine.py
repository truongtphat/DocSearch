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

from docsearch.ocr.base import OcrError, OcrResult, OcrSettings, OcrUnavailableError

LANGUAGE_SEPARATOR = "+"
TRAINED_DATA_SUFFIX = ".traineddata"


class PymupdfOcrEngine:
    """OCR through PyMuPDF's bundled Tesseract binding."""

    name: str = "pymupdf"

    def ocr_page(self, pdf: Path, page_no: int, settings: OcrSettings) -> OcrResult:
        """OCR page ``page_no`` (1-based) of ``pdf``.

        Raises ``OcrUnavailableError`` when Tesseract or a language file is missing and
        ``OcrError`` for any other failure (unreadable PDF, page out of range, OCR error).
        """
        tessdata = _tessdata_folder(settings)
        _check_language_data(tessdata, settings.languages)
        document = _open_read_only(pdf)
        try:
            page = _select_page(document, page_no, pdf)
            return _ocr_result(page, page_no, settings)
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


def _check_language_data(tessdata: Path, languages: str) -> None:
    """Raise ``OcrUnavailableError`` naming the first language whose data file is missing."""
    for code in languages.split(LANGUAGE_SEPARATOR):
        if not code:
            raise OcrError("OCR language string has an empty code")
        if not (tessdata / f"{code}{TRAINED_DATA_SUFFIX}").is_file():
            raise OcrUnavailableError(f"OCR language data for {code!r} is missing")


def _open_read_only(pdf: Path) -> pymupdf.Document:
    try:
        return pymupdf.open(str(pdf))
    except Exception as exc:  # PyMuPDF raises its own error class; re-raised as a DocSearch error
        raise OcrError("cannot open the PDF for OCR", path=pdf) from exc


def _select_page(document: pymupdf.Document, page_no: int, pdf: Path) -> pymupdf.Page:
    if not 1 <= page_no <= document.page_count:
        raise OcrError(f"page {page_no} is out of range", path=pdf)
    return document[page_no - 1]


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
