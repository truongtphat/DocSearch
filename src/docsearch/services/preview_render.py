"""Parts of the page preview that the search preview and the passage preview both use (M15-T24).

Split out of ``preview.py`` so that ``preview.py`` does not grow when a second preview service
needs the same steps: the kind of a file from its content, the checks that the file and the unit
are there, the stored search form of the units, and the text of one text unit. Behaviour is the
one of ``preview.py`` before the split. Never log the text.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from docsearch.common.errors import UnsupportedFileError
from docsearch.domain.enums import FileKind
from docsearch.extractors import ExtractorRegistry
from docsearch.index.db import IndexConnection
from docsearch.index.preview_queries import page_search_forms
from docsearch.scanning.sniff import sniff
from docsearch.services.preview_errors import PreviewError, PreviewMissingError
from docsearch.text.normalize import to_nfc

WORD_KINDS = frozenset({FileKind.DOCX, FileKind.DOC})


def sniffed_kind(path: Path) -> FileKind:
    """The real kind of the file from its content; raises ``PreviewError`` when unsupported."""
    kind = sniff(path).kind
    if kind is FileKind.UNKNOWN:
        raise PreviewError("file type cannot be previewed", path=path)
    return kind


def check_present(path: Path) -> None:
    """Raise ``PreviewMissingError`` when the file is no longer at ``path``."""
    if not path.is_file():
        raise PreviewMissingError("file is no longer at this path", path=path)


def check_unit(unit_number: int, count: int, path: Path) -> None:
    """Raise ``PreviewError`` when ``unit_number`` (1-based) is not one of the ``count`` units."""
    if not 1 <= unit_number <= count:
        raise PreviewError("no such page in the file", path=path)


def stored_forms(connect: Callable[[], IndexConnection], path: Path) -> tuple[tuple[int, str], ...]:
    """``(unit number, stored search form)`` of each unit of the file, in order (index only)."""
    conn = connect()
    try:
        return page_search_forms(conn, path)
    finally:
        conn.close()


def read_text_unit(
    extractors: ExtractorRegistry, kind: FileKind, path: Path, unit_number: int
) -> tuple[int, str]:
    """``(unit count, text)`` of unit ``unit_number`` of a text file, the text in NFC.

    Raises ``PreviewError`` when the file type has no extractor or the unit is not in the file.
    """
    try:
        extractor = extractors.resolve(path, kind)
    except UnsupportedFileError as exc:
        raise PreviewError("file type cannot be previewed", path=path) from exc
    count = 0
    found: str | None = None
    for unit in extractor.iter_pages(path):
        count += 1
        if unit.number == unit_number:
            found = unit.text or ""
    if found is None:
        raise PreviewError("no such unit in the file", path=path)
    return count, to_nfc(found)
