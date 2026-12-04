"""Read a legacy ``.doc`` through a converter that writes a ``.docx`` copy (M4-T02, M4-T03).

Shared by ``DocWordComExtractor`` (Word) and ``DocLibreOfficeExtractor`` (LibreOffice). The
converter writes a temporary ``.docx`` and ``DocxExtractor`` reads that copy, so the units and
the text rules are the same for every converter. The temporary folder is removed when the
generator ends, including when it is closed early. No process is started here.
"""

from __future__ import annotations

import tempfile
from collections.abc import Callable, Iterator
from pathlib import Path

from docsearch.common.errors import CorruptFileError
from docsearch.domain.models import ExtractedPage
from docsearch.extractors.docx import DocxExtractor
from docsearch.platform.office_convert import ConversionError

CONVERTED_NAME = "converted.docx"
ConvertFn = Callable[[Path, Path], None]


def converted_units(convert: ConvertFn, path: Path) -> Iterator[ExtractedPage]:
    """Convert ``path`` to a temporary ``.docx`` with ``convert`` and yield its units in order.

    A conversion failure raises ``CorruptFileError`` with the original path. Nothing is yielded
    when the conversion fails.
    """
    with tempfile.TemporaryDirectory(prefix="docsearch-doc-") as folder:
        target = Path(folder) / CONVERTED_NAME
        _convert(convert, path, target)
        yield from _docx_units(path, target)


def _convert(convert: ConvertFn, path: Path, target: Path) -> None:
    try:
        convert(path, target)
    except ConversionError as exc:
        raise CorruptFileError("DOC cannot be read", path=path) from exc


def _docx_units(path: Path, target: Path) -> Iterator[ExtractedPage]:
    """Units of the converted copy, reported against the original path."""
    try:
        yield from DocxExtractor().iter_pages(target)
    except CorruptFileError as exc:
        raise CorruptFileError(exc.message, path=path) from exc
