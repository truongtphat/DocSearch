"""Legacy ``.doc`` files read through LibreOffice (M4-T03).

``LibreOfficeConverter`` writes a temporary ``.docx`` copy and ``converted_units`` (shared with
the Word extractor) reads it, so the units and the text rules are the same as for ``.docx``.
Used alone, this extractor accepts DOC files only when ``soffice`` is installed. In the shipped
chain it is the second step of ``FallbackDocExtractor`` (see ``doc_fallback.py``).
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from docsearch.domain.enums import FileKind
from docsearch.domain.models import ExtractedPage
from docsearch.extractors.doc_convert import converted_units
from docsearch.platform.libreoffice import LibreOfficeConverter


class DocLibreOfficeExtractor:
    """Reads ``.doc`` files (sniffed as DOC) by converting them with LibreOffice."""

    kind: FileKind = FileKind.DOC
    unit_label: str = "section"

    def __init__(self, converter: LibreOfficeConverter | None = None) -> None:
        self._converter = LibreOfficeConverter() if converter is None else converter

    def can_handle(self, path: Path, sniffed: FileKind) -> bool:
        """Accept DOC files only when LibreOffice is installed."""
        del path  # the decision is made from the sniffed kind and the installation
        return sniffed is FileKind.DOC and self._converter.is_available()

    def iter_pages(self, path: Path) -> Iterator[ExtractedPage]:
        """Convert with LibreOffice to a temporary ``.docx`` and yield its units in order."""
        yield from converted_units(self._converter.convert_to_docx, path)
