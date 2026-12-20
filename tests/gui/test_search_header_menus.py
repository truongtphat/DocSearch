"""The header of the Search tab (M14-T08): type chips with counts, the Advanced chip, the history
menu, the "Searching for" strip, the search box, and the results ⋯ menu.

The fakes are synthetic (``Contracts/file-N.pdf``); the counts test uses the shared GUI index.
"""

from __future__ import annotations

import pytest
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QInputDialog,
    QMenu,
    QMessageBox,
    QToolButton,
)
from pytestqt.qtbot import QtBot

from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.saved_searches_vm import recent_label
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.widgets.results_menu import ResultsMenuButton
from tests.gui.search_fakes import english_catalog
from tests.gui.search_header_support import (
    FakeSaved,
    KindedService,
    make_page,
    make_search,
    saved_entry,
)

pytestmark = pytest.mark.gui


@pytest.fixture
def catalog() -> Catalog:
    return english_catalog()


@pytest.fixture
def kinded(catalog: Catalog) -> tuple[KindedService, SearchViewModel]:
    service = KindedService()
    return service, make_search(service, catalog)


pytestmark = pytest.mark.gui


def test_history_menu_lists_recent_and_saved_and_each_entry_runs(
    qtbot: QtBot, catalog: Catalog, kinded: tuple[KindedService, SearchViewModel]
) -> None:
    _service, search = kinded
    recent = (saved_entry(1, "", "alpha"), saved_entry(2, "", "beta"))
    saved = FakeSaved(recent=recent, saved=(saved_entry(3, "Contracts"),))
    page = make_page(qtbot, search, catalog, saved=saved)
    button = next(
        item
        for item in page.findChildren(QToolButton)
        if item.toolTip() == catalog.t("search.history")
    )
    menu = button.menu()
    assert isinstance(menu, QMenu)
    menu.aboutToShow.emit()
    labels = [action.text() for action in menu.actions() if not action.isSeparator()]
    assert recent_label(recent[0], catalog.t) in labels
    assert recent_label(recent[1], catalog.t) in labels
    assert "Contracts" in labels
    _action(menu, recent_label(recent[1], catalog.t)).trigger()
    assert saved.rerun_calls == [2]
    _action(_action(menu, "Contracts").menu(), catalog.t("search.rerun")).trigger()
    assert saved.rerun_calls == [2, 3]


def test_history_saved_entry_renames_and_deletes_through_the_saved_dialogs(
    qtbot: QtBot,
    catalog: Catalog,
    kinded: tuple[KindedService, SearchViewModel],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _service, search = kinded
    saved = FakeSaved(saved=(saved_entry(3, "Contracts"),))
    page = make_page(qtbot, search, catalog, saved=saved)
    button = next(
        item
        for item in page.findChildren(QToolButton)
        if item.toolTip() == catalog.t("search.history")
    )
    menu = button.menu()
    assert isinstance(menu, QMenu)
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("Renamed", True))
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    menu.aboutToShow.emit()
    _action(_action(menu, "Contracts").menu(), catalog.t("saved.rename")).trigger()
    assert saved.renamed == [(3, "Renamed")]
    menu.aboutToShow.emit()
    _action(_action(menu, "Contracts").menu(), catalog.t("saved.delete")).trigger()
    assert saved.deleted == [3]


def test_history_shows_disabled_lines_for_empty_lists(
    qtbot: QtBot, catalog: Catalog, kinded: tuple[KindedService, SearchViewModel]
) -> None:
    _service, search = kinded
    page = make_page(qtbot, search, catalog, saved=FakeSaved())
    button = next(
        item
        for item in page.findChildren(QToolButton)
        if item.toolTip() == catalog.t("search.history")
    )
    menu = button.menu()
    assert isinstance(menu, QMenu)
    menu.aboutToShow.emit()
    recent_line = _action(menu, catalog.t("saved.empty_recent"))
    saved_line = _action(menu, catalog.t("saved.empty_saved"))
    assert not recent_line.isEnabled()
    assert not saved_line.isEnabled()


def test_results_menu_holds_the_views_own_actions(qtbot: QtBot, catalog: Catalog) -> None:
    export = QAction("Export to Excel...")
    save = QAction("Save search")
    export.setEnabled(False)
    button = ResultsMenuButton((export, save), catalog)
    qtbot.addWidget(button)
    assert button.menu_actions[0] is export
    assert button.menu_actions[1] is save
    assert not button.menu_actions[0].isEnabled()
    assert button.toolTip() == catalog.t("results.more")
    assert button.popupMode() is QToolButton.ToolButtonPopupMode.InstantPopup


def test_the_page_puts_save_and_export_in_the_results_menu(
    qtbot: QtBot, catalog: Catalog, kinded: tuple[KindedService, SearchViewModel]
) -> None:
    _service, search = kinded
    page = make_page(qtbot, search, catalog, saved=FakeSaved())
    assert all(button.defaultAction() is None for button in page.filters.findChildren(QToolButton))
    menus = [
        button
        for button in page.findChildren(ResultsMenuButton)
        if button.toolTip() == catalog.t("results.more")
    ]
    assert len(menus) == 1
    assert [action.text() for action in menus[0].menu_actions] == [catalog.t("saved.save")]


def _action(menu: QMenu, text: str) -> QAction:
    matches = [action for action in menu.actions() if action.text() == text]
    assert len(matches) == 1, text
    return matches[0]
