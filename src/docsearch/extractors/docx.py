"""DOCX extractor: one unit per body section (Word has no fixed pages).

Body sections stream from ``docx_text.iter_sections``. Headers and footers are added to the
end of unit 1 and footnotes and endnotes to the end of the last unit, so one unit is held back
until the next one is known (the last unit can then take the notes). The rules are in
``docs/plan/briefs/M4/M4-T01.md``: exact text, dense numbers, no normalisation except NFC.

Errors: a damaged ZIP, a missing ``word/document.xml``, bad XML or an oversized part raise
``CorruptFileError`` with the path. Messages never contain document text.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
import zipfile
import zlib
from collections.abc import Iterator
from pathlib import Path

from docsearch.common.errors import CorruptFileError
from docsearch.common.fs import open_readonly
from docsearch.domain.enums import FileKind, TextSource
from docsearch.domain.models import ExtractedPage
from docsearch.extractors import docx_text
from docsearch.text.normalize import to_nfc

HEADER_FOOTER_PREFIXES = ("word/header", "word/footer")
_READ_ERRORS = (zipfile.BadZipFile, zlib.error, NotImplementedError, ET.ParseError)


class DocxExtractor:
    """Reads ``.docx`` files (sniffed as DOCX) section by section."""

    kind: FileKind = FileKind.DOCX
    unit_label: str = "section"

    def can_handle(self, path: Path, sniffed: FileKind) -> bool:
        """Accept every file whose sniffed kind is DOCX."""
        del path  # the decision is made from the ZIP content, not the name
        return sniffed is FileKind.DOCX

    def iter_pages(self, path: Path) -> Iterator[ExtractedPage]:
        """Yield one :class:`ExtractedPage` per unit (or part of a long unit), in order."""
        with open_readonly(path) as handle:
            try:
                with zipfile.ZipFile(handle) as archive:
                    yield from _numbered_pages(archive)
            except _READ_ERRORS as exc:
                raise CorruptFileError("DOCX cannot be read", path=path) from exc
            except CorruptFileError as exc:
                raise CorruptFileError(exc.message, path=path) from exc


def _numbered_pages(archive: zipfile.ZipFile) -> Iterator[ExtractedPage]:
    number = 0
    for text in _unit_texts(archive):
        for part in docx_text.split_long(to_nfc(text)):
            number += 1
            yield ExtractedPage(
                number=number,
                text=part,
                source=TextSource.TEXT,
                needs_ocr=False,
                legacy_font=False,
            )


def _unit_texts(archive: zipfile.ZipFile) -> Iterator[str]:
    """Unit texts before NFC and splitting. Unit 1 gets headers, the last unit gets notes."""
    head = _header_footer_lines(archive)
    pending: list[str] | None = None
    for lines in docx_text.iter_sections(archive):
        if pending is None:
            pending = lines + head  # headers and footers close unit 1
        else:
            yield "\n".join(pending)
            pending = lines
    if pending is None:
        pending = head
    yield "\n".join(pending + _note_lines(archive))


def _header_footer_lines(archive: zipfile.ZipFile) -> list[str]:
    """Lines of every header and footer part (sorted by name), duplicates dropped."""
    members = sorted(
        name
        for name in archive.namelist()
        if name.startswith(HEADER_FOOTER_PREFIXES) and name.endswith(".xml")
    )
    seen: set[str] = set()
    lines: list[str] = []
    for member in members:
        for line in docx_text.story_lines(archive, member):
            if line not in seen:
                seen.add(line)
                lines.append(line)
    return lines


def _note_lines(archive: zipfile.ZipFile) -> list[str]:
    """Footnote lines, then endnote lines; a part that is absent contributes nothing."""
    present = set(archive.namelist())
    lines: list[str] = []
    for member in docx_text.NOTE_MEMBERS:
        if member in present:
            lines.extend(docx_text.note_lines(archive, member))
    return lines
