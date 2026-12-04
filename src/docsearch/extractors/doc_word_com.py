"""Legacy ``.doc`` files read through Microsoft Word (M4-T02).

``WordConverter`` saves a temporary ``.docx`` copy of the file and ``DocxExtractor`` reads that
copy (see ``doc_convert.py``), so the units and the text rules are the same as for ``.docx``.
The temporary folder is removed when the generator ends, including when it is closed early.
The extractor never starts a process itself: all Word work is in ``platform/word_com.py``.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from docsearch.domain.enums import FileKind
from docsearch.domain.models import ExtractedPage
from docsearch.extractors.doc_convert import converted_units
from docsearch.platform.word_com import WordConverter


class DocWordComExtractor:
    """Reads ``.doc`` files (sniffed as DOC) by converting them with Word."""

    kind: FileKind = FileKind.DOC
    unit_label: str = "section"

    def __init__(self, converter: WordConverter | None = None) -> None:
        self._converter = WordConverter() if converter is None else converter

    def can_handle(self, path: Path, sniffed: FileKind) -> bool:
        """Accept DOC files only when Word is installed."""
        del path  # the decision is made from the sniffed kind and the Word installation
        return sniffed is FileKind.DOC and self._converter.is_available()

    def iter_pages(self, path: Path) -> Iterator[ExtractedPage]:
        """Convert with Word to a temporary ``.docx`` and yield its units in order."""
        yield from converted_units(self._converter.convert_to_docx, path)
