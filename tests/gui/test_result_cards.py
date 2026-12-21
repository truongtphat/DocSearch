"""Result cards of the grouped list (M14-T10), offscreen: the summary, the page chips, the active
chip, the click on a chip, and the card's size and painting at 100, 125 and 150 % text.

The fake service answers with fictional files (``Contracts/card-N.pdf``); nothing reads an index.
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import QModelIndex, QRect
from PySide6.QtGui import QColor, QFont, QFontMetrics, QImage, QPainter, QPalette
from PySide6.QtWidgets import QStyleOptionViewItem
from pytestqt.qtbot import QtBot

from docsearch.domain.enums import FileKind, TextSource
from docsearch.domain.models import FileGroup, SearchHit
from docsearch.domain.search_spec import Period, SortOrder
from docsearch.gui.indexer_process import IndexerProcess
from docsearch.gui.viewmodels.preview_vm import PreviewViewModel
from docsearch.gui.viewmodels.result_model import PAGE_SIZE
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.viewmodels.shell_vm import ShellViewModel
from docsearch.gui.views.main_window import MainWindow
from docsearch.gui.widgets.card_paint import (
    CatalogChipMetrics,
    card_chips,
    card_row_height,
    summary_text,
)
from docsearch.gui.widgets.chip_layout import CHIPS_SHOWN
from docsearch.gui.widgets.result_delegate import HitDelegate
from docsearch.gui.widgets.row_paint import ARROW_ZONE_PX, PADDING_Y
from docsearch.search.query import FilterSpec, MatchType, SearchMode
from docsearch.services.daemon import DaemonState
from docsearch.services.search import FileSearchResult
from docsearch.services.status import StatusService
from tests.gui.search_fakes import (
    FICTIONAL_FOLDER,
    FakeStatusSource,
    SearchCall,
    english_catalog,
    sync_runner,
)
from tests.gui.test_grouped_list import GroupedService
from tests.gui.test_preview_pane import RecordingPreview

pytestmark = pytest.mark.gui

WIDTH = 640
WINDOW_WIDTH = 1800
WINDOW_HEIGHT = 1000
BASE_POINT_SIZE = 9.0
WHITE = "#ffffff"
SENTINEL = "#ff00ff"
TWELVE_UNITS = tuple(range(1, 13))
FILE_UNITS = ((25, 27), (1, 2, 3), TWELVE_UNITS)
TWELVE_FILE_ROW = 2


def _group(number: int, units: tuple[int, ...], source: TextSource = TextSource.TEXT) -> FileGroup:
    """A file with one hit per unit; the best hit is the last one."""
    path = FICTIONAL_FOLDER / f"card-{number}.pdf"
    hits = tuple(
        SearchHit(
            file_path=path,
            kind=FileKind.PDF,
            unit_label="page",
            unit_number=unit,
            snippet="Total amount 500 units",
            highlights=((6, 12),),
            source=source,
            ocr_confidence=None,
            score=1.0,
        )
        for unit in units
    )
    return FileGroup(
        file_path=path,
        kind=FileKind.PDF,
        needs_ocr=False,
        hit_count=len(units),
        units=units,
        best=hits[-1],
        hits=hits,
        score=1.0,
    )


def _groups(source: TextSource = TextSource.TEXT) -> tuple[FileGroup, ...]:
    return tuple(_group(number, units, source) for number, units in enumerate(FILE_UNITS, start=1))


class CardService(GroupedService):
    """Answers the grouped search with the given file groups, all on one page."""

    def __init__(self, groups: tuple[FileGroup, ...]) -> None:
        super().__init__(total=len(groups))
        self._groups = groups

    def search_files(
        self,
        text: str,
        *,
        mode: SearchMode = SearchMode.NORMAL,
        filters: FilterSpec | None = None,
        page: int = 1,
        page_size: int = PAGE_SIZE,
        match: MatchType = MatchType.ALL,
        sort: SortOrder = SortOrder.RELEVANCE,
        period: Period | None = None,
    ) -> FileSearchResult:
        """The given groups; ``file_calls`` records the search like the grouped service does."""
        self.file_calls.append(SearchCall(text, mode, filters, page, page_size))
        total_hits = sum(group.hit_count for group in self._groups)
        return FileSearchResult(
            groups=self._groups,
            total_files=len(self._groups),
            total_hits=total_hits,
            page=page,
            page_size=page_size,
            elapsed=0.01,
        )


def _no_launch(args: object) -> None:
    raise AssertionError(f"the search window must not start the indexer: {args!r}")


def _window(qtbot: QtBot, groups: tuple[FileGroup, ...]) -> tuple[MainWindow, RecordingPreview]:
    catalog = english_catalog()
    search = SearchViewModel(
        service=CardService(groups),
        status=FakeStatusSource(),
        index_exists=lambda: True,
        catalog=catalog,
        runner=sync_runner,
        grouped=True,
    )
    recording = RecordingPreview()
    preview = PreviewViewModel(service=recording, runner=sync_runner)
    indexer = IndexerProcess(
        launcher=_no_launch, state=lambda: DaemonState.STOPPED, stop=lambda: None
    )
    shell = ShellViewModel(status=StatusService(exists=lambda: False), indexer=indexer)
    window = MainWindow(search, shell, catalog, preview=preview)
    qtbot.addWidget(window)
    window.resize(WINDOW_WIDTH, WINDOW_HEIGHT)
    window.show()
    qtbot.waitExposed(window)
    search.set_query("test result")
    search.run()
    return window, recording


def _scaled_font(scale: float) -> QFont:
    font = QFont()
    font.setPointSizeF(BASE_POINT_SIZE * scale)
    return font


def _option(rect: QRect, font: QFont) -> QStyleOptionViewItem:
    option = QStyleOptionViewItem()
    option.rect = rect
    option.font = font
    option.palette = QPalette()
    return option


def _paint_row(
    delegate: HitDelegate, index: QModelIndex, rect: QRect, font: QFont, canvas: QImage
) -> None:
    """Paint the row ``index`` into ``canvas`` at ``rect``."""
    painter = QPainter(canvas)
    try:
        delegate.paint(painter, _option(rect, font), index)
    finally:
        painter.end()


def _white_canvas(width: int, height: int) -> QImage:
    canvas = QImage(width, height, QImage.Format.Format_ARGB32)
    canvas.fill(QColor(WHITE))
    return canvas


def _is(colour: QColor, hex_value: str) -> bool:
    return colour.name() == hex_value.lower()


def test_summary_is_the_number_of_matching_units_of_the_file(qtbot: QtBot) -> None:
    window, _recording = _window(qtbot, _groups())
    entry = window.search_page._list_model.entry_at(TWELVE_FILE_ROW)
    assert entry is not None and entry.group is not None

    text = summary_text(english_catalog(), entry.group)

    assert text == "Found 12 pages"
    assert entry.group.hit_count == len(TWELVE_UNITS)


def test_chips_are_the_first_eight_units_and_the_rest_is_counted() -> None:
    group = _group(3, TWELVE_UNITS)
    font = _scaled_font(1.0)
    rect = QRect(0, 0, 900, card_row_height(font))

    layout = card_chips(rect, font, group, english_catalog(), None)

    assert tuple(chip.unit for chip in layout.chips) == TWELVE_UNITS[:CHIPS_SHOWN]
    assert layout.hidden == len(TWELVE_UNITS) - CHIPS_SHOWN
    metrics = CatalogChipMetrics(english_catalog(), font, "page")
    assert metrics.chip_text(1) == "Page 1"
    assert metrics.more_text(layout.hidden) == "+4"


def test_chips_stay_inside_a_narrow_card() -> None:
    group = _group(3, TWELVE_UNITS)
    font = _scaled_font(1.5)
    rect = QRect(0, 0, 260, card_row_height(font))

    layout = card_chips(rect, font, group, english_catalog(), None)

    assert layout.hidden > 0
    right_edge = rect.right() - ARROW_ZONE_PX
    assert all(chip.rect.right() <= right_edge for chip in layout.chips)
    assert all(chip.rect.bottom() < rect.bottom() for chip in layout.chips)


@pytest.mark.parametrize("scale", [1.0, 1.25, 1.5])
def test_card_has_at_least_four_text_lines_at_each_scale(scale: float) -> None:
    font = _scaled_font(scale)
    line = QFontMetrics(font).height() + 2

    assert card_row_height(font) >= 4 * line


@pytest.mark.parametrize("scale", [1.0, 1.25, 1.5])
def test_nothing_is_painted_outside_the_card_at_each_scale(qtbot: QtBot, scale: float) -> None:
    window, _recording = _window(qtbot, _groups())
    font = _scaled_font(scale)
    rect = QRect(12, 12, WIDTH, card_row_height(font))
    canvas = QImage(WIDTH + 24, rect.height() + 24, QImage.Format.Format_ARGB32)
    canvas.fill(QColor(SENTINEL))
    painter = QPainter(canvas)
    painter.fillRect(rect, QColor(WHITE))
    painter.end()

    _paint_row(
        window.search_page._delegate,
        window.search_page._list_model.index(TWELVE_FILE_ROW),
        rect,
        font,
        canvas,
    )

    for x in range(canvas.width()):
        assert _is(canvas.pixelColor(x, rect.top() - 1), SENTINEL)
        assert _is(canvas.pixelColor(x, rect.bottom() + 1), SENTINEL)
    for y in range(canvas.height()):
        assert _is(canvas.pixelColor(rect.left() - 1, y), SENTINEL)
        assert _is(canvas.pixelColor(rect.right() + 1, y), SENTINEL)
    for y in range(rect.bottom() - PADDING_Y + 3, rect.bottom() + 1):
        for x in range(rect.left(), rect.right() + 1):
            assert _is(canvas.pixelColor(x, y), WHITE), f"ink in the bottom padding at {x}, {y}"
