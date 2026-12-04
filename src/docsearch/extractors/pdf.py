"""PDF extractor: one unit per page, reading-order text, scanned pages sent to OCR.

Each page is classified first (``pdf_classify.classify_page``) so that scanned pages skip
text extraction and come out as ``needs_ocr=True, text=None``. Text pages are read from the
text layer with ``get_text("dict")`` in reading order; each line is one line of output, and
line-break hyphens are joined (``text.linebreaks``). The classifier's own text is not used
for output (D-020).

A page in a legacy font (VNI, TCVN3) is decoded to Unicode (M4-T04).

The file is opened by ``pdf_classify.open_pdf``; the document is closed when the generator
finishes or is closed. Pages are processed one at a time.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from docsearch.common.errors import CorruptFileError
from docsearch.config.settings import ClassifySettings
from docsearch.domain.enums import FileKind, PageKind, TextSource
from docsearch.domain.models import ExtractedPage
from docsearch.extractors.pdf_classify import classify_page, open_pdf
from docsearch.text.languages.vi.legacy_fonts import convert_if_legacy
from docsearch.text.linebreaks import join_hyphenated_lines

# PyMuPDF block type of text blocks in ``get_text("dict")``; image blocks have type 1.
TEXT_BLOCK = 0


class PdfExtractor:
    """Reads PDF files page by page. Constructor injection: ``settings`` drives classification."""

    kind: FileKind = FileKind.PDF
    unit_label: str = "page"

    def __init__(self, settings: ClassifySettings | None = None) -> None:
        self._settings = ClassifySettings() if settings is None else settings

    def can_handle(self, path: Path, sniffed: FileKind) -> bool:
        """Accept every file whose sniffed kind is PDF."""
        del path  # the decision is made from the magic bytes, not the name
        return sniffed is FileKind.PDF

    def iter_pages(self, path: Path) -> Iterator[ExtractedPage]:
        """Yield one :class:`ExtractedPage` per PDF page, in page order.

        Raises :class:`EncryptedFileError` or :class:`CorruptFileError` (see ``open_pdf``)
        and :class:`CorruptFileError` for a page that cannot be read.
        """
        doc = open_pdf(path)
        try:
            for index in range(doc.page_count):
                yield self._extract_page(doc, index, path)
        finally:
            doc.close()

    def _extract_page(self, doc: Any, index: int, path: Path) -> ExtractedPage:
        number = index + 1
        try:
            page = doc.load_page(index)
            classification = classify_page(page, self._settings)
            text = None if classification.kind is PageKind.SCANNED else page_text(page)
        except RuntimeError as exc:  # PyMuPDF raises RuntimeError for damaged pages
            raise CorruptFileError(f"PDF page {number} cannot be read", path=path) from exc
        legacy = False
        if text is not None:
            text, legacy = convert_if_legacy(text, classification.font_names)
        return ExtractedPage(
            number=number,
            text=text,
            source=TextSource.TEXT,
            needs_ocr=text is None,
            legacy_font=legacy,
        )


def page_text(page: Any) -> str:
    """Return the NFC text of ``page``: one line per text line, reading order, hyphens joined."""
    data: dict[str, Any] = page.get_text("dict", sort=True)
    lines = [
        "".join(str(span["text"]) for span in line["spans"])
        for block in data["blocks"]
        if block["type"] == TEXT_BLOCK
        for line in block["lines"]
    ]
    return unicodedata.normalize("NFC", "\n".join(join_hyphenated_lines(lines)))
