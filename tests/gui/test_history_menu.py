"""The ▾ history menu beside the search box (M14-T26, step 1): every stored recent search, delete
one of them, tooltips, the error line, ampersands in texts, and the keyboard.

The searches are synthetic ("query N", "Contracts"); the service is the in-memory fake of the
saved-search tests, so nothing here reads an index or a document.
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QToolButton
from pytestqt.qtbot import QtBot

from docsearch.common.errors import DocSearchError
from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import HISTORY_BUTTON
from docsearch.gui.viewmodels.saved_searches_vm import (
    ERROR_SAVED,
    SavedSearchesViewModel,
    recent_label,
    tooltip,
)
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.views.search_page import SearchPage
from docsearch.search.query import FilterSpec, SearchMode
from tests.gui.search_fakes import english_catalog, sync_runner
from tests.gui.search_header_support import KindedService, make_page, make_search
from tests.gui.test_saved_searches_vm import FakeSavedService

pytestmark = pytest.mark.gui

TAB_PRESSES_LIMIT = 10  # enough to reach the button from the box if it is in the Tab order
STORED_RECENT = 12  # more than the eight the old column showed; the service keeps twenty


@pytest.fixture
def catalog() -> Catalog:
    return english_catalog()


class Parts:
    """A search page with a real saved-search view model over the in-memory service."""

    def __init__(self, qtbot: QtBot, catalog: Catalog) -> None:
        self.service = FakeSavedService()
        search: SearchViewModel = make_search(KindedService(), catalog)
        self.search = search
        self.saved = SavedSearchesViewModel(
            service=self.service, search=search, index_exists=lambda: True, runner=sync_runner
        )
        self.page: SearchPage = make_page(qtbot, search, catalog, saved=self.saved)
        self.catalog = catalog

    def menu(self) -> QMenu:
        """The history menu, filled as it is when the user opens it."""
        button = self.button()
        menu = button.menu()
        assert isinstance(menu, QMenu)
        self.saved.refresh()
        menu.aboutToShow.emit()
        return menu

    def button(self) -> QToolButton:
        matches = [
            item
            for item in self.page.findChildren(QToolButton)
            if item.objectName() == HISTORY_BUTTON
        ]
        assert len(matches) == 1
        return matches[0]


def _labels(menu: QMenu) -> list[str]:
    return [action.text() for action in menu.actions() if not action.isSeparator()]


def _action(menu: QMenu, text: str) -> QAction:
    matches = [action for action in menu.actions() if action.text() == text]
    assert len(matches) == 1, text
    return matches[0]


def _submenu(menu: QMenu, text: str) -> QMenu:
    submenu = _action(menu, text).menu()
    assert isinstance(submenu, QMenu)
    return submenu


def test_the_menu_lists_every_stored_recent_search_not_only_eight(
    qtbot: QtBot, catalog: Catalog
) -> None:
    parts = Parts(qtbot, catalog)
    queries = [f"query {number}" for number in range(STORED_RECENT)]
    for query in queries:
        parts.service.record_recent(query, SearchMode.NORMAL, None)

    labels = _labels(parts.menu())

    assert all(query in labels for query in queries)


def test_delete_recent_lists_the_recent_searches_and_asks_before_deleting(
    qtbot: QtBot, catalog: Catalog, monkeypatch: pytest.MonkeyPatch
) -> None:
    parts = Parts(qtbot, catalog)
    parts.service.record_recent("first query", SearchMode.NORMAL, None)
    parts.service.record_recent("second query", SearchMode.NORMAL, None)
    asked: list[str] = []

    def answer_no(*args: object, **kwargs: object) -> QMessageBox.StandardButton:
        asked.append("question")
        return QMessageBox.StandardButton.No

    monkeypatch.setattr(QMessageBox, "question", answer_no)
    submenu = _submenu(parts.menu(), catalog.t("saved.delete_recent"))
    assert _labels(submenu) == ["second query", "first query"]

    _action(submenu, "first query").trigger()

    assert asked == ["question"]
    assert len(parts.service.rows) == 2

    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    submenu = _submenu(parts.menu(), catalog.t("saved.delete_recent"))
    _action(submenu, "first query").trigger()

    assert [row.query for row in parts.service.rows.values()] == ["second query"]


def test_no_delete_recent_submenu_when_there_are_no_recent_searches(
    qtbot: QtBot, catalog: Catalog
) -> None:
    parts = Parts(qtbot, catalog)

    labels = _labels(parts.menu())

    assert catalog.t("saved.delete_recent") not in labels


def test_recent_and_saved_entries_carry_their_tooltips(qtbot: QtBot, catalog: Catalog) -> None:
    parts = Parts(qtbot, catalog)
    parts.service.record_recent("recent query", SearchMode.NORMAL, FilterSpec(kinds=("pdf",)))
    parts.service.save("Contracts", "contract query", SearchMode.NORMAL, None)
    menu = parts.menu()
    recent = parts.saved.recent[0]
    saved = parts.saved.saved[0]

    assert menu.toolTipsVisible()
    assert _action(menu, recent_label(recent, catalog.t)).toolTip() == tooltip(recent, catalog.t)
    submenu = _submenu(menu, "Contracts")
    assert submenu.menuAction().toolTip() == tooltip(saved, catalog.t)
    assert "contract query" in submenu.menuAction().toolTip()


def test_a_read_error_is_the_first_line_of_the_menu_and_disabled(
    qtbot: QtBot, catalog: Catalog
) -> None:
    parts = Parts(qtbot, catalog)
    parts.service.fail_with = DocSearchError("cannot read")
    parts.saved.refresh()

    menu = parts.menu()
    first = menu.actions()[0]

    assert parts.saved.error == ERROR_SAVED
    assert first.text() == catalog.t(ERROR_SAVED)
    assert not first.isEnabled()


def test_the_menu_has_no_error_line_without_an_error(qtbot: QtBot, catalog: Catalog) -> None:
    parts = Parts(qtbot, catalog)

    menu = parts.menu()

    assert catalog.t(ERROR_SAVED) not in _labels(menu)


def test_an_ampersand_in_a_search_text_is_shown_and_not_a_shortcut(
    qtbot: QtBot, catalog: Catalog
) -> None:
    parts = Parts(qtbot, catalog)
    parts.service.record_recent("Q&A rules", SearchMode.NORMAL, None)
    parts.service.save("R&D", "research", SearchMode.NORMAL, None)

    menu = parts.menu()

    recent = _action(menu, "Q&&A rules")
    assert recent.iconText() == "Q&A rules"
    assert _submenu(menu, "R&&D").title() == "R&&D"


def test_the_history_button_takes_the_keyboard_and_opens_the_menu(
    qtbot: QtBot, catalog: Catalog
) -> None:
    parts = Parts(qtbot, catalog)
    button = parts.button()
    parts.page.show()

    assert button.focusPolicy() == Qt.FocusPolicy.StrongFocus
    qtbot.keyClick(button, Qt.Key.Key_Space)

    menu = button.menu()
    assert isinstance(menu, QMenu)
    assert menu.isVisible()
    menu.close()


def test_tab_from_the_search_box_reaches_the_history_button(qtbot: QtBot, catalog: Catalog) -> None:
    parts = Parts(qtbot, catalog)
    button = parts.button()
    window = parts.page.window()
    with qtbot.waitActive(window):  # only an active window has a focus widget
        window.activateWindow()
    parts.page._edit.setFocus()

    for _ in range(TAB_PRESSES_LIMIT):
        if button.hasFocus():
            break
        qtbot.keyClick(QApplication.focusWidget(), Qt.Key.Key_Tab)

    assert button.hasFocus()
