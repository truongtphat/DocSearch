"""Legacy ``.doc`` files read through Microsoft Word (M4-T02).

``WordConverter`` saves a temporary ``.docx`` copy of the file and ``DocxExtractor`` reads that
copy, so the units and the text rules are the same as for ``.docx``. The temporary folder is
removed when the generator ends, including when it is closed early. The extractor never starts
a process itself: all Word work is in ``platform/word_com.py``.
"""

from __future__ import annotations

import tempfile
from collections.abc import Iterator
from pathlib import Path

from docsearch.common.errors import CorruptFileError
from docsearch.domain.enums import FileKind
from docsearch.domain.models import ExtractedPage
from docsearch.extractors.docx import DocxExtractor
from docsearch.platform.word_com import ConversionError, WordConverter

CONVERTED_NAME = "converted.docx"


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
        """Convert to a temporary ``.docx`` and yield its units in order."""
        with tempfile.TemporaryDirectory(prefix="docsearch-doc-") as folder:
            target = Path(folder) / CONVERTED_NAME
            self._convert(path, target)
            yield from _docx_units(path, target)

    def _convert(self, path: Path, target: Path) -> None:
        try:
            self._converter.convert_to_docx(path, target)
        except ConversionError as exc:
            raise CorruptFileError("DOC cannot be read", path=path) from exc


def _docx_units(path: Path, target: Path) -> Iterator[ExtractedPage]:
    """Units of the converted copy, reported against the original path."""
    try:
        yield from DocxExtractor().iter_pages(target)
    except CorruptFileError as exc:
        raise CorruptFileError(exc.message, path=path) from exc
