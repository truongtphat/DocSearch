"""The word source of one file (M15-T27): text layer or OCR per page, stamps, stops, errors.

The previewer and the OCR engine are fakes with known words and sizes. The files are real (empty
files of the test folder) so that their size and modification time can be checked.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

import pytest

from docsearch.common.errors import DocSearchError
from docsearch.domain.enums import FileKind, TextSource
from docsearch.domain.models import FileRecord
from docsearch.domain.preview import PageRender, WordBox
from docsearch.fields.base import WordSource
from docsearch.ocr.base import OcrError, OcrSettings, OcrUnavailableError
from docsearch.services.field_words import FieldReadPostponed, FieldWords
from docsearch.services.preview_boxes import PageBoxes
from docsearch.services.preview_layout import LAYOUT_PROBE_WIDTH_PX

LAYER = (WordBox("layer", 1.0, 2.0, 3.0, 4.0),)
OCR = (WordBox("scan", 5.0, 6.0, 7.0, 8.0, confidence=90.0),)
SIZES = {1: (100.0, 200.0), 2: (110.0, 210.0), 3: (120.0, 220.0)}


def _never() -> bool:
    return False


class FakePreviewer:
    """A previewer whose pages have the text-layer words ``LAYER`` and their sizes in ``SIZES``.

    ``on_render`` runs before each render, so a test can change the file or the database then.
    """

    kind = FileKind.PDF

    def __init__(self, layer: tuple[WordBox, ...] = LAYER, *, pages: int = 3) -> None:
        self.layer = layer
        self.pages = pages
        self.rendered: list[tuple[int, int]] = []
        self.on_render: Callable[[], None] | None = None

    def page_count(self, path: Path) -> int:
        return self.pages

    def render(self, path: Path, unit_number: int, width_px: int) -> PageRender:
        self.rendered.append((unit_number, width_px))
        if self.on_render is not None:
            self.on_render()
        width, height = SIZES[unit_number]
        return PageRender(png=b"", width_pt=width, height_pt=height, words=self.layer)


class FakeEngine:
    """A word-box engine that gives ``OCR`` for every page, or raises ``error``."""

    name = "fake"

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.calls: list[int] = []

    def ocr_words(self, pdf: Path, page_no: int, settings: OcrSettings) -> tuple[WordBox, ...]:
        self.calls.append(page_no)
        if self.error is not None:
            raise self.error
        return OCR


def _record(path: Path) -> FileRecord:
    """The record of ``path`` as the index holds it after indexing: its own size and mtime."""
    stat = path.stat()
    return FileRecord(
        path=path, size=stat.st_size, mtime_ns=stat.st_mtime_ns, kind=FileKind.PDF, id=1
    )


def _file(tmp_path: Path) -> Path:
    path = tmp_path / "invoice.pdf"
    path.write_bytes(b"%synthetic")
    return path


def _words(previewer: FakePreviewer, engine: FakeEngine | None) -> FieldWords:
    return FieldWords(previewer, PageBoxes(engine, OcrSettings()))


def _source(
    words: FieldWords,
    record: FileRecord,
    kinds: dict[int, TextSource],
    should_stop: Callable[[], bool] = _never,
) -> WordSource:
    return words.source_for(record, kinds, should_stop)


def test_a_text_page_takes_the_text_layer_and_never_the_engine(tmp_path: Path) -> None:
    path = _file(tmp_path)
    engine = FakeEngine()
    source = _source(
        _words(FakePreviewer(), engine), _record(path), {1: TextSource.TEXT, 2: TextSource.TEXT}
    )

    pages = source((1, 2))

    assert [page.words for page in pages] == [LAYER, LAYER]
    assert engine.calls == []


def test_an_ocr_page_takes_the_engine_although_the_layer_has_words(tmp_path: Path) -> None:
    path = _file(tmp_path)
    engine = FakeEngine()
    source = _source(_words(FakePreviewer(), engine), _record(path), {1: TextSource.OCR})

    (page,) = source((1,))

    assert page.words == OCR
    assert engine.calls == [1]


def test_a_text_page_without_layer_words_gets_no_second_ocr(tmp_path: Path) -> None:
    path = _file(tmp_path)
    engine = FakeEngine()
    source = _source(_words(FakePreviewer(layer=()), engine), _record(path), {1: TextSource.TEXT})

    (page,) = source((1,))

    assert page.words == ()
    assert engine.calls == []


def test_pages_come_in_the_order_asked_with_their_own_sizes(tmp_path: Path) -> None:
    path = _file(tmp_path)
    source = _source(_words(FakePreviewer(), None), _record(path), {})

    pages = source((1, 3))

    assert [(page.number, page.width_pt, page.height_pt) for page in pages] == [
        (1, 100.0, 200.0),
        (3, 120.0, 220.0),
    ]


def test_pages_are_rendered_at_the_probe_width(tmp_path: Path) -> None:
    path = _file(tmp_path)
    previewer = FakePreviewer()

    _source(_words(previewer, None), _record(path), {})((1, 2))

    assert previewer.rendered == [(1, LAYOUT_PROBE_WIDTH_PX), (2, LAYOUT_PROBE_WIDTH_PX)]


def test_a_stop_before_the_second_page_postpones_after_one_ocr(tmp_path: Path) -> None:
    path = _file(tmp_path)
    engine = FakeEngine()
    answers = iter([False, True])
    source = _source(
        _words(FakePreviewer(), engine),
        _record(path),
        {1: TextSource.OCR, 2: TextSource.OCR},
        should_stop=lambda: next(answers),
    )

    with pytest.raises(FieldReadPostponed):
        source((1, 2))

    assert engine.calls == [1]


def test_a_changed_size_postpones_the_read(tmp_path: Path) -> None:
    path = _file(tmp_path)
    record = _record(path)
    path.write_bytes(b"%synthetic and more")

    with pytest.raises(FieldReadPostponed):
        _source(_words(FakePreviewer(), None), record, {})((1,))


def test_a_changed_mtime_postpones_the_read(tmp_path: Path) -> None:
    path = _file(tmp_path)
    record = _record(path)
    later = record.mtime_ns + 5_000_000_000
    os.utime(path, ns=(later, later))

    with pytest.raises(FieldReadPostponed):
        _source(_words(FakePreviewer(), None), record, {})((1,))


def test_a_change_during_the_last_page_postpones_after_it(tmp_path: Path) -> None:
    path = _file(tmp_path)
    previewer = FakePreviewer()
    previewer.on_render = lambda: path.write_bytes(b"%changed while rendering")

    with pytest.raises(FieldReadPostponed):
        _source(_words(previewer, None), _record(path), {})((1,))


def test_a_missing_file_postpones_the_read(tmp_path: Path) -> None:
    path = _file(tmp_path)
    record = _record(path)
    path.unlink()

    with pytest.raises(FieldReadPostponed):
        _source(_words(FakePreviewer(), None), record, {})((1,))


def test_ocr_not_available_postpones_the_read(tmp_path: Path) -> None:
    path = _file(tmp_path)
    engine = FakeEngine(OcrUnavailableError("OCR language data is missing"))

    with pytest.raises(FieldReadPostponed):
        _source(_words(FakePreviewer(), engine), _record(path), {1: TextSource.OCR})((1,))


def test_another_ocr_error_goes_up(tmp_path: Path) -> None:
    path = _file(tmp_path)
    engine = FakeEngine(OcrError("the engine failed"))

    with pytest.raises(OcrError) as caught:
        _source(_words(FakePreviewer(), engine), _record(path), {1: TextSource.OCR})((1,))

    assert not isinstance(caught.value, FieldReadPostponed)


def test_the_postponed_message_holds_no_path(tmp_path: Path) -> None:
    path = _file(tmp_path)
    record = _record(path)
    path.unlink()

    with pytest.raises(DocSearchError) as caught:
        _source(_words(FakePreviewer(), None), record, {})((1,))

    assert str(path) not in str(caught.value)
    assert isinstance(caught.value, FieldReadPostponed)
