"""Classify PDF pages as TEXT, SCANNED or MIXED without rendering or OCR.

Only PyMuPDF's cheap metadata is read: text trace spans (with their render mode), image
placement boxes and the font list. No pixmap is rendered and no whole-document
``get_text("dict")`` is called.

Rules (thresholds come from :class:`docsearch.config.settings.ClassifySettings`):

- ``visible_chars``: non-whitespace characters of spans whose render mode is not 3.
- ``invisible_chars``: non-whitespace characters rendered with mode 3 (invisible). An OCR
  text layer on a page image uses mode 3, so it is counted here.
- ``image_coverage``: sum of the areas of the image boxes clipped to the page, divided by
  the page area, clamped to 1.0. Overlapping images are summed, not unioned (approximation).
- ``visible_chars < min_text_chars`` and (``image_coverage >= mixed_image_coverage`` or
  ``invisible_chars >= min_text_chars``) -> SCANNED.
- ``visible_chars < min_text_chars`` otherwise (blank or nearly empty page) -> TEXT.
- ``visible_chars >= min_text_chars`` and ``image_coverage >= mixed_image_coverage`` -> MIXED.
- Otherwise -> TEXT.

Files are opened read-only and always closed. Pages are processed one at a time.
"""
# PyMuPDF (pymupdf) ships without type hints, so mypy strict reports its calls.
# mypy: disable-error-code="no-untyped-call"

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pymupdf

from docsearch.common.errors import CorruptFileError, EncryptedFileError
from docsearch.common.fs import to_os_path
from docsearch.config.settings import ClassifySettings
from docsearch.domain.enums import PageKind

INVISIBLE_RENDER_MODE = 3
# Text traces on different baselines (origin y, points) start a new line in the page text.
LINE_TOLERANCE = 1.0
_SUBSET_PREFIX = re.compile(r"^[A-Z]{6}\+")


@dataclass(frozen=True, slots=True)
class PageClassification:
    """Counts and kind of one page. Holds no page text."""

    kind: PageKind
    visible_chars: int
    invisible_chars: int
    image_coverage: float
    font_names: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ClassifiedPage:
    """One classified page with its visible text (NFC). Keep only one at a time."""

    number: int
    classification: PageClassification
    text: str


@dataclass(frozen=True, slots=True)
class _PageReading:
    """Everything read from one page in a single pass over its text traces."""

    classification: PageClassification
    text: str


def base_font_name(raw: str) -> str:
    """Return a font name without its subset tag, e.g. ``ABCDEF+Arial`` -> ``Arial``."""
    return _SUBSET_PREFIX.sub("", raw, count=1)


def classify_page(page: pymupdf.Page, settings: ClassifySettings) -> PageClassification:
    """Return the kind and counts of ``page``. Does not keep or return the page text."""
    return _read_page(page, settings).classification


def classify_pdf(path: Path, settings: ClassifySettings) -> Iterator[ClassifiedPage]:
    """Yield every page of the PDF at ``path`` as a :class:`ClassifiedPage`.

    Raises :class:`EncryptedFileError` for password-protected files and
    :class:`CorruptFileError` for files that cannot be opened or whose pages cannot be
    read. The document is closed when the iterator finishes or is closed.
    """
    doc = open_pdf(path)
    try:
        for index in range(doc.page_count):
            yield _classify_index(doc, index, settings, path)
    finally:
        doc.close()


def open_pdf(path: Path) -> Any:
    """Open the PDF at ``path`` read-only and return the PyMuPDF document.

    Raises :class:`EncryptedFileError` for password-protected files and
    :class:`CorruptFileError` for files that cannot be opened or were repaired by MuPDF
    (D-020). The caller must close the returned document.
    """
    try:
        doc = pymupdf.open(to_os_path(path))
    except RuntimeError as exc:  # pymupdf.FileDataError is a RuntimeError subclass
        raise CorruptFileError("PDF cannot be opened", path=path) from exc
    if doc.needs_pass:
        doc.close()
        raise EncryptedFileError("PDF is password-protected", path=path)
    if doc.is_repaired:
        # MuPDF rebuilt a broken cross-reference table; truncated files come out this way
        # and lose pages, so the file is treated as damaged rather than classified.
        doc.close()
        raise CorruptFileError("PDF structure is damaged", path=path)
    return doc


def _classify_index(doc: Any, index: int, settings: ClassifySettings, path: Path) -> ClassifiedPage:
    try:
        reading = _read_page(doc.load_page(index), settings)
    except RuntimeError as exc:
        raise CorruptFileError(f"PDF page {index + 1} cannot be read", path=path) from exc
    return ClassifiedPage(
        number=index + 1, classification=reading.classification, text=reading.text
    )


def _read_page(page: pymupdf.Page, settings: ClassifySettings) -> _PageReading:
    text, visible, invisible = _text_and_counts(page)
    coverage = _image_coverage(page)
    kind = _decide(visible, invisible, coverage, settings)
    classification = PageClassification(
        kind=kind,
        visible_chars=visible,
        invisible_chars=invisible,
        image_coverage=coverage,
        font_names=_font_names(page),
    )
    return _PageReading(classification=classification, text=text)


def _text_and_counts(page: pymupdf.Page) -> tuple[str, int, int]:
    """Return (NFC visible text, visible non-space count, invisible non-space count)."""
    parts: list[str] = []
    visible = 0
    invisible = 0
    prev_y: float | None = None
    for span in page.get_texttrace():
        is_invisible = span["type"] == INVISIBLE_RENDER_MODE
        for code, _glyph, origin, _bbox in span["chars"]:
            if code <= 0:
                continue
            char = chr(code)
            if not char.isspace():
                if is_invisible:
                    invisible += 1
                else:
                    visible += 1
            if is_invisible:
                continue
            y = float(origin[1])
            if prev_y is not None and abs(y - prev_y) > LINE_TOLERANCE:
                parts.append("\n")
            prev_y = y
            parts.append(char)
    text = unicodedata.normalize("NFC", "".join(parts))
    return text, visible, invisible


def _image_coverage(page: pymupdf.Page) -> float:
    page_rect = page.rect
    total = float(page_rect.get_area())
    if total <= 0:
        return 0.0
    covered = 0.0
    for info in page.get_image_info():
        covered += float((pymupdf.Rect(info["bbox"]) & page_rect).get_area())
    return min(1.0, covered / total)


def _decide(visible: int, invisible: int, coverage: float, settings: ClassifySettings) -> PageKind:
    image_heavy = coverage >= settings.mixed_image_coverage
    if visible < settings.min_text_chars:
        if image_heavy or invisible >= settings.min_text_chars:
            return PageKind.SCANNED
        return PageKind.TEXT
    if image_heavy:
        return PageKind.MIXED
    return PageKind.TEXT


def _font_names(page: pymupdf.Page) -> tuple[str, ...]:
    names = {base_font_name(str(font[3])) for font in page.get_fonts()}
    return tuple(sorted(names))
