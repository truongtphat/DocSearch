"""Pages for the indexing service: extractor units become stored ``PageRecord`` values (M2-T08).

``stream_pages`` yields the page records of one file lazily, so the writer consumes them one
at a time and nothing is collected. When the last unit has been read the file is stat-ed
again: if its size or modification time differs from the values the run saw, the generator
raises ``ChangedWhileReadingError``. The writer's transaction then rolls back, so a file that
changed under the reader is never written half-way.

Units without text (scanned pages) produce no record; they are counted, and the file is
marked ``ocr_pending``. OCR itself is milestone M3.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path

from docsearch.common.errors import DocSearchError
from docsearch.common.fs import to_os_path
from docsearch.domain.enums import FileState
from docsearch.domain.models import ExtractedPage, PageRecord
from docsearch.extractors.base import Extractor
from docsearch.text.finance import FinanceTokenizer
from docsearch.text.languages.base import LanguagePack
from docsearch.text.normalize import Normalizer

# (size in bytes, modification time in nanoseconds)
Stamp = tuple[int, int]


class ChangedWhileReadingError(DocSearchError):
    """The file's size or modification time changed while it was being read."""


def file_stamp(path: Path) -> Stamp:
    """Return the current ``(size, mtime_ns)`` of ``path``. Only stat is used; no read."""
    st = Path(to_os_path(path)).stat()
    return st.st_size, st.st_mtime_ns


def verify_stamp(path: Path, expected: Stamp) -> None:
    """Raise ``ChangedWhileReadingError`` unless ``path`` still has the ``expected`` stamp."""
    if file_stamp(path) != expected:
        raise ChangedWhileReadingError("file changed while it was being read", path=path)


@dataclass(slots=True)
class ExtractionProgress:
    """Counts of one file's units, filled in while its pages are streamed."""

    units: int = 0
    scanned: int = 0

    def state(self) -> FileState:
        """``ocr_pending`` when any unit still needs OCR, otherwise ``complete``."""
        return FileState.OCR_PENDING if self.scanned else FileState.COMPLETE


class PageBuilder:
    """Turns one extracted unit into a stored page: NFC text, search form and finance tokens."""

    def __init__(self, normalizer: Normalizer, finance: FinanceTokenizer) -> None:
        self._normalizer = normalizer
        self._finance = finance

    def build(self, unit: ExtractedPage) -> PageRecord | None:
        """Return the page record for ``unit``, or ``None`` when it has no text."""
        if unit.text is None:
            return None
        text = self._normalizer.to_nfc(unit.text)
        return PageRecord(
            number=unit.number,
            text_original=text,
            text_search=self._normalizer.normalize_for_search(text),
            source=unit.source,
            extra_tokens=self._finance.extra_tokens(text),
        )


def make_page_builder(packs: Sequence[LanguagePack]) -> PageBuilder:
    """A page builder for the enabled language packs (shared by pass 1 and pass 2)."""
    return PageBuilder(Normalizer(packs), FinanceTokenizer(packs))


def stream_pages(
    extractor: Extractor,
    path: Path,
    expected: Stamp,
    progress: ExtractionProgress,
    builder: PageBuilder,
) -> Iterator[PageRecord]:
    """Yield the page records of ``path`` one by one, then verify the file did not change.

    ``progress`` counts every unit (with or without text) and every scanned unit. The final
    stat check runs only when the generator is exhausted, so a changed file never yields a
    complete page set.
    """
    for unit in extractor.iter_pages(path):
        progress.units += 1
        if unit.needs_ocr:
            progress.scanned += 1
        record = builder.build(unit)
        if record is not None:
            yield record
    verify_stamp(path, expected)
