"""The problem table is readable, and opening the problems lands on their card (M14-T15)."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QApplication, QScrollArea, QTableView
from pytestqt.qtbot import QtBot

from docsearch.domain.enums import FailureReason
from docsearch.domain.status import Problem
from docsearch.gui.viewmodels.problems_vm import CARD_PAGE_SIZE, ProblemsViewModel
from docsearch.gui.views.attention_card import AttentionCard
from docsearch.gui.views.main_window import TAB_SEARCH
from docsearch.gui.widgets.problem_list import PATH_COLUMN, ProblemListWidget
from tests.gui.search_fakes import english_catalog, sync_runner
from tests.gui.test_app_shell import _window
from tests.gui.test_theme_dark import theme_app  # noqa: F401 - fixture used by name

pytestmark = pytest.mark.gui

LONG = Path("D:/Shared documents/Sample company/Accounting/2024/Quarter one/Incoming")


class ManyProblems:
    """A source of twelve failed files in one deep folder."""

    rows = tuple(
        Problem(file_id=n, path=LONG / f"sample-{n:02}.pdf", reason=FailureReason.CORRUPT)
        for n in range(12)
    )

    def problems(self, limit: int, offset: int) -> tuple[Problem, ...]:
        return self.rows[offset : offset + limit]

    def problem_count(self) -> int:
        return len(self.rows)

    def retry(self, file_id: int) -> None:
        raise AssertionError("nothing is retried here")

    def retry_all(self) -> int:
        raise AssertionError("nothing is retried here")


class Shower:
    def open_file(self, path: Path, page: int, *, in_folder: bool = False) -> object:
        raise AssertionError("nothing is opened here")


def _list(qtbot: QtBot) -> tuple[ProblemListWidget, QTableView]:
    problems = ProblemsViewModel(
        ManyProblems(), runner=sync_runner, page_size=CARD_PAGE_SIZE, files=Shower()
    )
    widget = ProblemListWidget(problems, english_catalog(), framed=False)
    qtbot.addWidget(widget)
    widget.resize(900, 700)
    widget.refresh()
    widget.show()
    qtbot.waitExposed(widget)
    table = widget.findChild(QTableView)
    assert table is not None
    return widget, table


def test_a_long_path_keeps_its_file_name_and_has_the_full_path_as_tooltip(
    qtbot: QtBot,
    theme_app: QApplication,  # noqa: F811 - pytest fixture
) -> None:
    _widget, table = _list(qtbot)

    index = table.model().index(0, PATH_COLUMN)
    assert table.textElideMode() == Qt.TextElideMode.ElideLeft
    assert index.data(Qt.ItemDataRole.ToolTipRole) == str(LONG / "sample-00.pdf")
    assert table.columnWidth(PATH_COLUMN) == max(table.columnWidth(c) for c in range(4))


def test_the_buttons_fit_their_rows_and_show_their_whole_text(
    qtbot: QtBot,
    theme_app: QApplication,  # noqa: F811 - pytest fixture
) -> None:
    widget, table = _list(qtbot)

    for buttons in (widget.retry_buttons(), widget.open_buttons()):
        assert len(buttons) == CARD_PAGE_SIZE
        for row, button in enumerate(buttons):
            top = table.rowViewportPosition(row)
            assert top <= button.y()
            assert button.geometry().bottom() < top + table.rowHeight(row)
            assert button.width() >= button.sizeHint().width()
    assert not table.verticalScrollBar().isVisible()


def test_open_activity_puts_the_problems_card_at_the_top_of_the_view(qtbot: QtBot) -> None:
    window, _shell = _window(qtbot, with_overview=True)
    window.resize(1000, 420)
    window.show_tab(TAB_SEARCH)

    window.open_activity()

    card = window.findChild(AttentionCard)
    assert card is not None
    area = next(a for a in window.findChildren(QScrollArea) if a.isAncestorOf(card))
    bar = area.verticalScrollBar()

    def landed() -> bool:
        top = card.mapTo(area.viewport(), QPoint(0, 0)).y()
        return 0 <= top <= 40 or bar.value() == bar.maximum() > 0

    qtbot.waitUntil(landed, timeout=3000)
