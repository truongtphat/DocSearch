"""Main window: debounce, filters through the controls, banner, messages, the row tag (M5-T03)."""

from __future__ import annotations

from datetime import date

import pytest
from PySide6.QtCore import QDate, QEvent, QRect, Qt
from PySide6.QtGui import QFont, QImage, QKeyEvent, QPainter, QPalette
from PySide6.QtWidgets import QStyleOptionViewItem
from pytestqt.qtbot import QtBot

from docsearch.domain.enums import FileKind
from docsearch.gui.i18n import Catalog
from docsearch.gui.indexer_process import IndexerProcess
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.viewmodels.shell_vm import ShellViewModel
from docsearch.gui.views.main_window import DEBOUNCE_MS, MODES, MainWindow
from docsearch.gui.widgets.result_list import ROW_HEIGHT, TAG_COLOR
from docsearch.search.query import QueryError, SearchMode
from docsearch.services.daemon import DaemonState
from docsearch.services.status import StatusService
from tests.gui.search_fakes import (
    FakeSearchService,
    FakeStatusSource,
    english_catalog,
    incomplete_report,
    sync_runner,
)

pytestmark = pytest.mark.gui


def _no_launch(args: object) -> None:
    raise AssertionError(f"the search window must not start the indexer: {args!r}")


def _window(
    qtbot: QtBot,
    service: FakeSearchService | None = None,
    *,
    status: FakeStatusSource | None = None,
    catalog: Catalog | None = None,
) -> tuple[MainWindow, FakeSearchService, SearchViewModel]:
    text = english_catalog() if catalog is None else catalog
    fake = FakeSearchService() if service is None else service
    search = SearchViewModel(
        service=fake,
        status=status or FakeStatusSource(),
        index_exists=lambda: True,
        catalog=text,
        runner=sync_runner,
    )
    indexer = IndexerProcess(
        launcher=_no_launch, state=lambda: DaemonState.STOPPED, stop=lambda: None
    )
    shell = ShellViewModel(status=StatusService(exists=lambda: False), indexer=indexer)
    window = MainWindow(search, shell, text)
    qtbot.addWidget(window)
    window.show()
    return window, fake, search


def test_typing_starts_one_search_after_the_pause_not_one_per_key(qtbot: QtBot) -> None:
    window, service, _search = _window(qtbot)

    qtbot.keyClicks(window._edit, "hop dong")

    assert service.calls == []  # still inside the debounce window
    qtbot.waitUntil(lambda: len(service.calls) >= 1, timeout=DEBOUNCE_MS * 20)
    qtbot.wait(DEBOUNCE_MS * 2)
    assert [call.text for call in service.calls] == ["hop dong"]


def test_enter_searches_at_once_and_cancels_the_pending_search(qtbot: QtBot) -> None:
    window, service, _search = _window(qtbot)
    qtbot.keyClicks(window._edit, "abc")

    qtbot.keyClick(window._edit, Qt.Key.Key_Return)
    assert len(service.calls) == 1
    qtbot.wait(DEBOUNCE_MS * 2)

    assert len(service.calls) == 1


def test_mode_choice_runs_the_search_with_that_mode(qtbot: QtBot) -> None:
    window, service, _search = _window(qtbot)
    window._edit.setText("abc")

    window._mode.setCurrentIndex(MODES.index(SearchMode.FUZZY))

    assert len(service.calls) == 1
    assert service.calls[-1].mode is SearchMode.FUZZY


def test_type_box_sends_the_type_filter(qtbot: QtBot) -> None:
    window, service, _search = _window(qtbot)
    window._edit.setText("abc")

    window._pdf.setChecked(True)

    assert service.calls[-1].filters is not None
    assert service.calls[-1].filters.kinds == ("pdf",)


def test_word_box_sends_both_word_kinds(qtbot: QtBot) -> None:
    window, service, _search = _window(qtbot)
    window._edit.setText("abc")

    window._word.setChecked(True)

    assert service.calls[-1].filters is not None
    assert service.calls[-1].filters.kinds == (FileKind.DOCX.value, FileKind.DOC.value)


def test_date_box_sends_the_from_day_and_none_for_any(qtbot: QtBot) -> None:
    window, service, _search = _window(qtbot)
    window._edit.setText("abc")

    window._from.setDate(QDate(2024, 1, 1))
    assert service.calls[-1].filters is not None
    assert service.calls[-1].filters.modified_from == date(2024, 1, 1)
    assert service.calls[-1].filters.modified_to is None

    window._from.setDate(window._from.minimumDate())
    assert service.calls[-1].filters is None


def test_banner_shows_while_ocr_has_pages_left(qtbot: QtBot) -> None:
    window, _service, _search = _window(qtbot, status=FakeStatusSource(incomplete_report(3)))

    assert not window._banner.isHidden()
    assert "3 files" in window._banner.text()


def test_banner_is_hidden_when_the_index_is_complete(qtbot: QtBot) -> None:
    window, _service, _search = _window(qtbot)

    assert window._banner.isHidden()


def test_status_bar_shows_the_file_count_and_the_indexer_line(qtbot: QtBot) -> None:
    window, _service, _search = _window(qtbot)

    assert window._searched_label.text() == "5 files searched, 50 pages"
    assert window._status_label.text().startswith("No index yet")


def test_result_summary_message_and_no_message_for_an_empty_query(qtbot: QtBot) -> None:
    window, _service, _search = _window(qtbot, FakeSearchService(total=3))
    window._edit.setText("abc")
    window._run_now()
    assert window._message.text() == "Found 3 results in 0.02 s"

    window._edit.setText("")
    window._run_now()
    assert window._message.text() == ""


def test_no_hit_message_when_the_search_finds_nothing(qtbot: QtBot) -> None:
    window, _service, _search = _window(qtbot, FakeSearchService(total=0))
    window._edit.setText("abc")
    window._run_now()

    assert window._message.text() == "No matches."


def test_query_error_is_shown_as_translated_text(qtbot: QtBot) -> None:
    window, _service, _search = _window(qtbot, FakeSearchService(error=QueryError("bad")))

    window._edit.setText("type:xls")
    window._run_now()

    assert window._message.text() == "The search text or a filter is not valid."


def test_changing_the_language_retranslates_the_window(qtbot: QtBot) -> None:
    catalog = english_catalog()
    window, _service, _search = _window(qtbot, catalog=catalog)

    catalog.set_language("vi")

    assert window._edit.placeholderText() == "Nhập từ cần tìm"
    assert window.windowTitle() == "DocSearch"


def test_down_key_in_the_search_box_is_taken_to_move_into_the_list(qtbot: QtBot) -> None:
    window, _service, _search = _window(qtbot)
    down = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Down, Qt.KeyboardModifier.NoModifier)
    other = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_A, Qt.KeyboardModifier.NoModifier)

    assert window.eventFilter(window._edit, down) is True
    assert window.eventFilter(window._edit, other) is False


def _paint_first_row(qtbot: QtBot, *, needs_ocr: bool) -> QImage:
    service = FakeSearchService(total=1, needs_ocr=needs_ocr)
    window, _service, _search = _window(qtbot, service)
    window._edit.setText("hop dong")
    window._run_now()
    image = QImage(400, ROW_HEIGHT, QImage.Format.Format_ARGB32)
    image.fill(0xFFFFFFFF)
    option = QStyleOptionViewItem()
    option.rect = QRect(0, 0, 400, ROW_HEIGHT)
    option.font = QFont()
    option.palette = QPalette()
    painter = QPainter(image)
    try:
        window._list.itemDelegate().paint(painter, option, window._list_model.index(0))
    finally:
        painter.end()
    return image


def _count_pixels(image: QImage, rgb: tuple[int, int, int]) -> int:
    count = 0
    for x in range(image.width()):
        for y in range(image.height()):
            color = image.pixelColor(x, y)
            if (color.red(), color.green(), color.blue()) == rgb:
                count += 1
    return count


def test_row_of_a_file_still_waiting_for_ocr_shows_not_fully_read_yet(qtbot: QtBot) -> None:
    tag = (TAG_COLOR.red(), TAG_COLOR.green(), TAG_COLOR.blue())

    waiting = _paint_first_row(qtbot, needs_ocr=True)
    complete = _paint_first_row(qtbot, needs_ocr=False)

    assert _count_pixels(waiting, tag) > 0
    assert _count_pixels(complete, tag) == 0
