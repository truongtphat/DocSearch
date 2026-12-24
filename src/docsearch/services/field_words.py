"""The word source of one file for the field pass (M15-T27): word boxes of the pages asked for.

A page whose stored text came from OCR takes its words from the OCR engine, also when the PDF has
a text layer (that layer was judged unusable). Any other page takes the words of its text layer,
even when there are none: no second OCR is run for it. The size of each page comes from a render
at the smallest width the previewer allows. Before each page, and once after the last one, the
file's ``(size, mtime_ns)`` must equal the stamp in the record, so boxes always belong to the text
that was indexed. A stop request is asked once per page. Nothing here is stored or logged.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path

from docsearch.common.errors import DocSearchError
from docsearch.domain.enums import TextSource
from docsearch.domain.models import FileRecord
from docsearch.domain.preview import WordBox
from docsearch.extractors import PagePreviewer
from docsearch.fields.base import PageWords, WordSource
from docsearch.ocr.base import OcrUnavailableError
from docsearch.services.indexing_pages import file_stamp
from docsearch.services.preview_boxes import PageBoxes
from docsearch.services.preview_layout import LAYOUT_PROBE_WIDTH_PX


class FieldReadPostponed(DocSearchError):  # noqa: N818 - the name is fixed by the M15-T27 brief
    """The file cannot be read now: it changed or is missing, a stop was asked, or OCR is off.

    The file keeps its old record and stays unread for the next pass. The message holds no path
    and no document text.
    """


class FieldWords:
    """Makes the word source of one file: the previewer for sizes and text, the boxes for OCR."""

    def __init__(self, previewer: PagePreviewer, boxes: PageBoxes) -> None:
        self._previewer = previewer
        self._boxes = boxes

    def source_for(
        self,
        record: FileRecord,
        page_sources: Mapping[int, TextSource],
        should_stop: Callable[[], bool],
    ) -> WordSource:
        """The word source of ``record``; ``page_sources`` says where each page's text came from."""

        def source(numbers: tuple[int, ...]) -> tuple[PageWords, ...]:
            pages: list[PageWords] = []
            for number in numbers:
                _check_stamp(record)
                if should_stop():
                    raise FieldReadPostponed("the field pass was asked to stop")
                pages.append(self._page(record.path, number, page_sources.get(number)))
            _check_stamp(record)
            return tuple(pages)

        return source

    def _page(self, path: Path, number: int, source: TextSource | None) -> PageWords:
        """The words of one page: OCR for an OCR page, else its text layer, with its size."""
        try:
            render = self._previewer.render(path, number, LAYOUT_PROBE_WIDTH_PX)
            words = self._ocr_words(path, number) if source is TextSource.OCR else render.words
        except OcrUnavailableError as exc:
            raise FieldReadPostponed("OCR is not available") from exc
        except OSError as exc:
            raise FieldReadPostponed("the file cannot be read") from exc
        return PageWords(number, words, render.width_pt, render.height_pt)

    def _ocr_words(self, path: Path, number: int) -> tuple[WordBox, ...]:
        return self._boxes.boxes(path, number)


def _check_stamp(record: FileRecord) -> None:
    """Raise ``FieldReadPostponed`` unless the file still has the size and mtime of its record."""
    try:
        stamp = file_stamp(record.path)
    except OSError as exc:
        raise FieldReadPostponed("the file is missing or cannot be read") from exc
    if stamp != (record.size, record.mtime_ns):
        raise FieldReadPostponed("the file changed since it was indexed")
