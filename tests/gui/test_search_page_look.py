"""The search page with cards (M8-T05): four cards, the primary button, badges, row painting.

The page is built with fake services (fictional paths only). Typing starts no search; the Search
button and Enter each run one search. Badge text and colour come from :func:`badge_for`, and a
row's colours come from the design tokens, so the pixel checks compare against the tokens.
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPalette
from PySide6.QtWidgets import QLabel, QStyle, QStyleOptionViewItem, QWidget
from pytestqt.qtbot import QtBot

from docsearch.domain.enums import FileKind
from docsearch.gui.indexer_process import IndexerProcess
from docsearch.gui.theme import TOKENS
from docsearch.gui.viewmodels.preview_vm import PreviewViewModel
from docsearch.gui.viewmodels.saved_searches_vm import SavedSearchesViewModel
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.viewmodels.shell_vm import ShellViewModel
from docsearch.gui.views.main_window import MainWindow
from docsearch.gui.views.preview_split import split_cards
from docsearch.gui.widgets.card import Card
from docsearch.gui.widgets.result_delegate import ROW_HEIGHT
from docsearch.gui.widgets.row_paint import badge_for
from docsearch.services.daemon import DaemonState
from docsearch.services.status import StatusService
from tests.gui.search_fakes import (
    FakeSearchService,
    FakeStatusSource,
    english_catalog,
    sync_runner,
)
from tests.gui.test_dialog_look import themed  # noqa: F401 - pytest fixture: the real theme
from tests.gui.test_preview_pane import RecordingPreview
from tests.gui.test_saved_searches_vm import FakeSavedService

pytestmark = pytest.mark.gui

ROW_WIDTH = 400
SPLITTER_WIDTH = 1000
SAVED_WIDTH = 220
# (catalog key, token colour, text shown) for every file kind.
BADGES: dict[FileKind, tuple[str, str, str]] = {
    FileKind.PDF: ("kind.badge_pdf", TOKENS.badge_pdf, "PDF"),
    FileKind.DOCX: ("kind.badge_docx", TOKENS.badge_word, "Word"),
    FileKind.DOC: ("kind.badge_doc", TOKENS.badge_word, "Word"),
    FileKind.XLSX: ("kind.badge_xlsx", TOKENS.badge_excel, "Excel"),
    FileKind.EINVOICE: ("kind.badge_einvoice", TOKENS.badge_other, "XML"),
    FileKind.OTHER_XML: ("kind.badge_other_xml", TOKENS.badge_other, "XML"),
    FileKind.UNKNOWN: ("kind.badge_unknown", TOKENS.badge_other, "?"),
}


def _no_launch(args: object) -> None:
    raise AssertionError(f"the search window must not start the indexer: {args!r}")


def _full_window(qtbot: QtBot, language: str = "en") -> tuple[MainWindow, FakeSearchService]:
    """A window whose search page has all four cards: saved searches and preview included."""
    catalog = english_catalog()
    catalog.set_language(language)
    service = FakeSearchService()
    saved_service = FakeSavedService()
    search = SearchViewModel(
        service=service,
        status=FakeStatusSource(),
        index_exists=lambda: True,
        catalog=catalog,
        runner=sync_runner,
        recent=saved_service,
    )
    saved = SavedSearchesViewModel(
        service=saved_service, search=search, index_exists=lambda: True, runner=sync_runner
    )
    preview = PreviewViewModel(service=RecordingPreview(), runner=sync_runner)
    indexer = IndexerProcess(
        launcher=_no_launch, state=lambda: DaemonState.STOPPED, stop=lambda: None
    )
    shell = ShellViewModel(status=StatusService(exists=lambda: False), indexer=indexer)
    window = MainWindow(search, shell, catalog, preview=preview, saved=saved)
    qtbot.addWidget(window)
    window.show()
    return window, service


def _row_option(*, selected: bool) -> QStyleOptionViewItem:
    option = QStyleOptionViewItem()
    option.rect = QRect(0, 0, ROW_WIDTH, ROW_HEIGHT)
    option.font = QFont()
    option.palette = QPalette()
    if selected:
        option.state |= QStyle.StateFlag.State_Selected
    return option


def _paint_first_row(qtbot: QtBot, *, selected: bool) -> QImage:
    window, _service = _full_window(qtbot)
    window.search_page._edit.setText("hop dong")
    window.search_page._run_now()
    image = QImage(ROW_WIDTH, ROW_HEIGHT, QImage.Format.Format_ARGB32)
    image.fill(0xFFFFFFFF)
    painter = QPainter(image)
    try:
        index = window.search_page._list_model.index(0)
        window.search_page._list.itemDelegate().paint(
            painter, _row_option(selected=selected), index
        )
    finally:
        painter.end()
    return image


def _same_colour(actual: QColor, expected: str) -> bool:
    return actual.name() == expected.lower()


def test_search_page_has_four_cards_with_their_titles(qtbot: QtBot) -> None:
    window, _service = _full_window(qtbot)
    cards = window.search_page.findChildren(Card)

    titles = sorted(
        label.text()
        for card in cards
        for label in card.findChildren(QLabel)
        if label.property("role") == "title" and label.text()
    )

    assert len(cards) == 4
    assert titles == sorted(["Searches", "Results", "Preview"])


def test_search_button_and_enter_each_run_one_search_and_typing_runs_none(qtbot: QtBot) -> None:
    window, service = _full_window(qtbot)
    page = window.search_page

    page._edit.setText("hop dong")
    assert service.calls == []

    qtbot.mouseClick(page._run_button, Qt.MouseButton.LeftButton)
    assert len(service.calls) == 1

    qtbot.keyClick(page._edit, Qt.Key.Key_Return)
    assert len(service.calls) == 2


def test_primary_button_is_marked_primary_and_reads_search(qtbot: QtBot) -> None:
    window, _service = _full_window(qtbot)
    button = window.search_page._run_button

    assert button.property("primary") is True
    assert button.text() == "Search"


def test_search_box_has_the_search_role_and_a_36_pixel_minimum_height(qtbot: QtBot) -> None:
    window, _service = _full_window(qtbot)
    edit = window.search_page._edit

    assert edit.property("role") == "search"
    assert edit.minimumHeight() == 36


@pytest.mark.parametrize("kind", list(FileKind))
def test_badge_text_and_colour_for_every_file_kind(kind: FileKind) -> None:
    key, colour = badge_for(kind)
    expected_key, expected_colour, expected_text = BADGES[kind]

    assert (key, colour) == (expected_key, expected_colour)
    assert english_catalog().t(key) == expected_text


def test_selected_row_paints_the_token_selection_and_the_primary_bar(qtbot: QtBot) -> None:
    image = _paint_first_row(qtbot, selected=True)

    assert _same_colour(image.pixelColor(ROW_WIDTH - 1, 1), TOKENS.selection)
    assert _same_colour(image.pixelColor(1, ROW_HEIGHT // 2), TOKENS.primary)


def test_unselected_row_has_no_selection_fill_or_bar(qtbot: QtBot) -> None:
    image = _paint_first_row(qtbot, selected=False)

    assert _same_colour(image.pixelColor(ROW_WIDTH - 1, 1), "#FFFFFF")
    assert not _same_colour(image.pixelColor(1, ROW_HEIGHT // 2), TOKENS.primary)


def test_row_height_hint_is_72_pixels(qtbot: QtBot) -> None:
    window, service = _full_window(qtbot)
    window.search_page._edit.setText("hop dong")
    window.search_page._run_now()
    delegate = window.search_page._list.itemDelegate()
    index = window.search_page._list_model.index(0)

    hint = delegate.sizeHint(_row_option(selected=False), index)

    assert ROW_HEIGHT == 72
    assert hint.height() == 72
    assert len(service.calls) == 1


def test_cards_split_into_a_collapsible_saved_pane_then_results_and_preview(
    qtbot: QtBot,
) -> None:
    splitter = split_cards(QWidget(), QWidget(), QWidget())
    qtbot.addWidget(splitter)
    splitter.resize(SPLITTER_WIDTH, 300)
    splitter.show()
    qtbot.waitExposed(splitter)

    saved, results, preview = splitter.sizes()
    assert splitter.count() == 3
    assert splitter.isCollapsible(0)
    assert saved == SAVED_WIDTH
    assert preview > results


def test_cards_split_without_saved_or_preview_keeps_only_the_results(qtbot: QtBot) -> None:
    splitter = split_cards(None, QWidget(), None)
    qtbot.addWidget(splitter)

    assert splitter.count() == 1


SCREEN_WIDTH_PX = 1280  # the smallest screen the staff laptops use (1366x768, less the frame)


@pytest.mark.usefixtures("themed")
@pytest.mark.parametrize("language", ["vi", "en"])
def test_main_window_fits_a_1280_px_screen_with_the_theme(qtbot: QtBot, language: str) -> None:
    """Every filter control is on the screen at 1280 px: the window's minimum width fits it."""
    window, _service = _full_window(qtbot, language)

    assert window.minimumSizeHint().width() <= SCREEN_WIDTH_PX
    assert window.search_page.filters.minimumSizeHint().width() <= SCREEN_WIDTH_PX
