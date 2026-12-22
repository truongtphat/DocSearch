"""The keyboard loop of the Search page (M14-T12), driven with real key events and no mouse.

The search and the preview are real view models over fake services (fictional files, two hits
each); the actions record what Enter opens. The window is a plain host; the tray is the real
``DesktopTray`` with the fake shell of ``test_tray_widget``.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLineEdit, QMainWindow, QPushButton, QSystemTrayIcon, QWidget
from pytestqt.qtbot import QtBot

from docsearch.domain.models import SearchHit
from docsearch.gui.tray import DesktopTray
from docsearch.gui.viewmodels.preview_vm import PreviewViewModel
from docsearch.gui.viewmodels.search_vm import Runner, SearchViewModel
from docsearch.gui.views.search_page import SearchPage
from docsearch.gui.widgets.result_list_view import ResultListView
from tests.gui.search_fakes import FakeStatusSource, english_catalog, sync_runner
from tests.gui.test_actions import FakeCopies, Rig
from tests.gui.test_grouped_list import UNITS, GroupedService
from tests.gui.test_preview_toolbar import FakePreview
from tests.gui.test_tray_widget import FakeShell

pytestmark = pytest.mark.gui

FILES = 3


class _Host(QMainWindow):
    """The window: it switches to the Search tab (here: focuses the box) when the tray shows it."""

    page: SearchPage

    def show_search(self) -> None:
        self.page.focus_search()


class _Loop:
    """Everything one keyboard test needs, wired the way the app wires it."""

    def __init__(
        self,
        qtbot: QtBot,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        *,
        runner: Runner = sync_runner,
        total: int = FILES,
    ) -> None:
        self.opened: list[SearchHit] = []
        catalog = english_catalog()
        self.search = SearchViewModel(
            service=GroupedService(total=total),
            status=FakeStatusSource(),
            index_exists=lambda: True,
            catalog=catalog,
            runner=runner,
            grouped=True,
        )
        self.preview = PreviewViewModel(service=FakePreview(matches_on_page=2), runner=sync_runner)
        rig = Rig(tmp_path, copies=FakeCopies({}), active=None)
        monkeypatch.setattr(rig.model, "open_at_page", self.opened.append)
        self.host = _Host()
        qtbot.addWidget(self.host)
        self.page = SearchPage(
            self.search,
            catalog,
            self.host,
            preview=self.preview,
            actions=rig.model,
            hide_window=self._hide,
        )
        self.host.page = self.page
        self.host.setCentralWidget(self.page)
        self.tray = DesktopTray(self.host, FakeShell(), catalog)
        self.host.resize(1100, 700)
        self.host.show()
        qtbot.waitExposed(self.host)

    def _hide(self) -> None:
        self.tray.hide_window()

    @property
    def edit(self) -> QLineEdit:
        return self.page._edit

    @property
    def list_view(self) -> ResultListView:
        return self.page._list

    def rows(self) -> int:
        return self.list_view.model().rowCount()

    def row(self) -> int:
        return self.list_view.currentIndex().row()


@pytest.fixture
def loop(qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[_Loop]:
    monkeypatch.setattr(QSystemTrayIcon, "isSystemTrayAvailable", staticmethod(lambda: True))
    current = _Loop(qtbot, tmp_path, monkeypatch)
    yield current
    current.tray.remove_hotkey()


def _shown_with_box_focus(loop: _Loop) -> None:
    """Show the window the way the shortcut does. The box is the window's focus widget; the
    keyboard focus itself needs the window to be the foreground one, which a test run is not."""
    loop.tray.show_window()
    assert loop.host.isVisible()
    assert loop.host.focusWidget() is loop.edit


def _press(
    widget: QWidget, key: Qt.Key, modifier: Qt.KeyboardModifier = Qt.KeyboardModifier.NoModifier
) -> None:
    QTest.keyClick(widget, key, modifier)


def test_the_keyboard_loop_from_the_shortcut_to_hiding_the_window(
    qtbot: QtBot, loop: _Loop
) -> None:
    """Shortcut, type, Enter, arrows, Enter opens at the page, F3, Esc, Esc: keyboard only."""
    _shown_with_box_focus(loop)

    QTest.keyClicks(loop.edit, "hop dong")
    assert loop.search.query == "hop dong"
    assert loop.rows() == 0  # typing starts no search

    _press(loop.edit, Qt.Key.Key_Return)
    assert loop.host.focusWidget() is loop.list_view
    assert loop.row() == 0

    _press(loop.list_view, Qt.Key.Key_Down)
    assert loop.row() == 1
    _press(loop.list_view, Qt.Key.Key_Up)
    assert loop.row() == 0

    _press(loop.list_view, Qt.Key.Key_Return)  # a collapsed file row expands
    assert loop.rows() == FILES + len(UNITS)  # one file open: its two hits under it

    _press(loop.list_view, Qt.Key.Key_Down)  # the first hit under the first file
    _press(loop.list_view, Qt.Key.Key_Return)
    assert [hit.unit_number for hit in loop.opened] == [UNITS[0]]

    before = loop.preview.highlight_index
    _press(loop.list_view, Qt.Key.Key_F3)
    assert loop.preview.highlight_index == before + 1
    _press(loop.list_view, Qt.Key.Key_F3, Qt.KeyboardModifier.ShiftModifier)
    assert loop.preview.highlight_index == before

    _press(loop.list_view, Qt.Key.Key_Escape)
    assert loop.host.focusWidget() is loop.edit
    _press(loop.edit, Qt.Key.Key_Escape)
    assert loop.edit.text() == ""
    assert loop.host.isVisible()
    _press(loop.edit, Qt.Key.Key_Escape)
    assert not loop.host.isVisible()

    _shown_with_box_focus(loop)


def test_a_shown_window_selects_the_query_text(qtbot: QtBot, loop: _Loop) -> None:
    loop.edit.setText("hop dong")
    _shown_with_box_focus(loop)

    assert loop.edit.selectedText() == "hop dong"


def test_enter_on_a_file_row_that_is_expanded_opens_its_first_hit(
    qtbot: QtBot, loop: _Loop
) -> None:
    _shown_with_box_focus(loop)
    QTest.keyClicks(loop.edit, "hop dong")
    _press(loop.edit, Qt.Key.Key_Return)
    _press(loop.list_view, Qt.Key.Key_Return)  # expand

    _press(loop.list_view, Qt.Key.Key_Return)  # the second Enter opens the first hit

    assert len(loop.opened) == 1
    assert loop.opened[0].unit_number == UNITS[0]
    assert loop.rows() == FILES + len(UNITS)  # one file open: its two hits under it


def test_up_on_the_first_row_goes_back_to_the_box(qtbot: QtBot, loop: _Loop) -> None:
    _shown_with_box_focus(loop)
    QTest.keyClicks(loop.edit, "hop dong")
    _press(loop.edit, Qt.Key.Key_Return)

    _press(loop.list_view, Qt.Key.Key_Up)

    assert loop.host.focusWidget() is loop.edit


def test_escape_in_the_list_moves_to_the_box_and_does_not_hide(qtbot: QtBot, loop: _Loop) -> None:
    _shown_with_box_focus(loop)
    QTest.keyClicks(loop.edit, "hop dong")
    _press(loop.edit, Qt.Key.Key_Return)

    _press(loop.list_view, Qt.Key.Key_Escape)

    assert loop.host.focusWidget() is loop.edit
    assert loop.edit.text() == "hop dong"
    assert loop.host.isVisible()


def test_f3_works_while_the_focus_is_in_the_box(qtbot: QtBot, loop: _Loop) -> None:
    _shown_with_box_focus(loop)
    QTest.keyClicks(loop.edit, "hop dong")
    _press(loop.edit, Qt.Key.Key_Return)
    _press(loop.list_view, Qt.Key.Key_Right)  # expand; the first hit is shown in the preview
    _press(loop.list_view, Qt.Key.Key_Down)
    before = loop.preview.highlight_index

    _press(loop.edit, Qt.Key.Key_F3)

    assert loop.preview.highlight_index == before + 1


def test_without_a_tray_escape_minimises_the_window(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(QSystemTrayIcon, "isSystemTrayAvailable", staticmethod(lambda: False))
    current = _Loop(qtbot, tmp_path, monkeypatch)
    try:
        _press(current.edit, Qt.Key.Key_Escape)

        assert current.host.isMinimized()
    finally:
        current.tray.remove_hotkey()


def test_the_primary_preview_button_shows_the_enter_key_as_its_tooltip(loop: _Loop) -> None:
    catalog = english_catalog()
    button = next(
        button
        for button in loop.page.findChildren(QPushButton)
        if button.text() == catalog.t("preview.open_page")
    )

    assert button.toolTip() == "Enter"
