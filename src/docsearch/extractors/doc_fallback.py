"""Legacy ``.doc`` with a fallback chain: Word first, then LibreOffice (M4-T03).

The registry picks the first extractor whose ``can_handle`` is true and never retries, so the
chain lives here. For a DOC file the steps are tried in this order, each only when installed:

1. Word (``DocWordComExtractor``), when Word is installed.
2. LibreOffice (``DocLibreOfficeExtractor``), when ``soffice`` is installed.

A step that raises ``CorruptFileError`` before it has yielded any unit hands the file to the next
step. A failure after a unit was yielded propagates at once: the next step is not tried, so no
unit is yielded twice. ``EncryptedFileError`` is not retried; it propagates from the first step.
When no step is installed, ``can_handle`` is false and the registry raises ``UnsupportedFileError``.

The class subclasses ``DocWordComExtractor`` so that the registry entry is still a Word extractor
for every file type question (kind, unit label, ``isinstance`` checks).
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path

from docsearch.common.errors import CorruptFileError, UnsupportedFileError
from docsearch.domain.enums import FileKind
from docsearch.domain.models import ExtractedPage
from docsearch.extractors.doc_libreoffice import DocLibreOfficeExtractor
from docsearch.extractors.doc_word_com import DocWordComExtractor
from docsearch.platform.libreoffice import LibreOfficeConverter
from docsearch.platform.word_com import WordConverter

Step = Callable[[Path], Iterator[ExtractedPage]]


class FallbackDocExtractor(DocWordComExtractor):
    """Reads ``.doc`` files with Word and, when Word is missing or fails, with LibreOffice."""

    def __init__(
        self,
        word: WordConverter | None = None,
        libreoffice: LibreOfficeConverter | None = None,
    ) -> None:
        super().__init__(word)
        self._libreoffice = DocLibreOfficeExtractor(libreoffice)

    def can_handle(self, path: Path, sniffed: FileKind) -> bool:
        """Accept DOC files when Word or LibreOffice is installed."""
        return sniffed is FileKind.DOC and (
            self._converter.is_available() or self._libreoffice.can_handle(path, sniffed)
        )

    def iter_pages(self, path: Path) -> Iterator[ExtractedPage]:
        """Yield the units from the first installed step that reads the file."""
        steps: list[Step] = []
        if self._converter.is_available():
            steps.append(super().iter_pages)
        if self._libreoffice.can_handle(path, FileKind.DOC):
            steps.append(self._libreoffice.iter_pages)
        if not steps:
            raise UnsupportedFileError("no DOC converter is installed", path=path)
        yield from _first_that_reads(steps, path)


def _first_that_reads(steps: list[Step], path: Path) -> Iterator[ExtractedPage]:
    """Run the steps in order; see the module docstring for when the next step is tried."""
    last = len(steps) - 1
    for index, step in enumerate(steps):
        yielded = False
        try:
            for page in step(path):
                yielded = True
                yield page
        except CorruptFileError:
            if yielded or index == last:
                raise
        else:
            return
