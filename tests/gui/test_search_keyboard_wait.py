"""The keyboard loop of the Search page, part 2 (M14-T12, fix round 1): Enter waits for the
search it starts, Enter and Shift+Enter in the preview, and the Tab order. Same fixtures as
``test_search_keyboard``."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QSystemTrayIcon, QWidget
from pytestqt.qtbot import QtBot

from tests.gui.search_fakes import DeferredRunner
from tests.gui.test_search_keyboard import (
    FILES,
    _Loop,
    _press,
    _shown_with_box_focus,
    loop,  # noqa: F401 - pytest fixture (the loop of test_search_keyboard)
)

pytestmark = pytest.mark.gui


# --- Enter waits for the search when it has to run (fix round 1, item 1) ----------------------
def _deferred_loop(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, total: int = FILES
) -> tuple[_Loop, DeferredRunner]:
    """A loop whose searches wait in the runner until the test releases them, as in the app."""
    monkeypatch.setattr(QSystemTrayIcon, "isSystemTrayAvailable", staticmethod(lambda: True))
    runner = DeferredRunner()
    current = _Loop(qtbot, tmp_path, monkeypatch, runner=runner, total=total)
    qtbot.addWidget(current.host)
    return current, runner


def test_enter_focuses_the_first_row_only_when_the_results_arrive(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    current, runner = _deferred_loop(qtbot, tmp_path, monkeypatch)
    try:
        _shown_with_box_focus(current)
        QTest.keyClicks(current.edit, "hop dong")
        _press(current.edit, Qt.Key.Key_Return)
        assert len(runner.jobs) == 1  # the search is queued, not run

        assert current.host.focusWidget() is current.edit
        runner.run_at(0)

        assert current.host.focusWidget() is current.list_view
        assert current.row() == 0
    finally:
        current.tray.remove_hotkey()


def test_enter_with_old_results_does_not_move_to_them(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    current, runner = _deferred_loop(qtbot, tmp_path, monkeypatch)
    try:
        _shown_with_box_focus(current)
        QTest.keyClicks(current.edit, "hop dong")
        _press(current.edit, Qt.Key.Key_Return)
        runner.run_at(0)  # the old results are shown; the focus is in the list
        current.edit.setFocus()
        QTest.keyClicks(current.edit, " moi")
        assert current.search.pending

        _press(current.edit, Qt.Key.Key_Return)

        assert len(runner.jobs) == 1  # the new text is searched
        assert current.host.focusWidget() is current.edit  # not moved to the old rows
        runner.run_at(0)
        assert current.host.focusWidget() is current.list_view
        assert current.row() == 0
    finally:
        current.tray.remove_hotkey()


def test_typing_before_the_results_arrive_keeps_the_focus_in_the_box(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    current, runner = _deferred_loop(qtbot, tmp_path, monkeypatch)
    try:
        _shown_with_box_focus(current)
        QTest.keyClicks(current.edit, "hop dong")
        _press(current.edit, Qt.Key.Key_Return)
        runner.run_at(0)  # old results shown; the focus is in the list
        current.edit.setFocus()
        QTest.keyClicks(current.edit, " moi")
        _press(current.edit, Qt.Key.Key_Return)  # awaits the new search

        QTest.keyClicks(current.edit, "x")  # typing cancels the wait
        runner.run_at(0)

        assert current.host.focusWidget() is current.edit
    finally:
        current.tray.remove_hotkey()


def test_leaving_the_box_before_the_results_arrive_cancels_the_focus_move(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    current, runner = _deferred_loop(qtbot, tmp_path, monkeypatch)
    try:
        _shown_with_box_focus(current)
        QTest.keyClicks(current.edit, "hop dong")
        _press(current.edit, Qt.Key.Key_Return)
        run_button = current.page._run_button
        run_button.setFocus()  # the focus leaves the box for another control

        runner.run_at(0)

        assert current.rows() == FILES  # the results arrived
        assert current.host.focusWidget() is run_button
    finally:
        current.tray.remove_hotkey()


def test_enter_with_current_results_runs_the_search_and_focuses_row_zero_on_arrival(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Enter always searches (the committed search-page test needs it): one new job, the focus
    stays in the box until its results arrive, then row 0 has the focus."""
    current, runner = _deferred_loop(qtbot, tmp_path, monkeypatch)
    try:
        _shown_with_box_focus(current)
        QTest.keyClicks(current.edit, "hop dong")
        _press(current.edit, Qt.Key.Key_Return)
        runner.run_at(0)
        current.edit.setFocus()

        _press(current.edit, Qt.Key.Key_Return)

        assert len(runner.jobs) == 1  # one new search, though nothing is pending
        assert current.host.focusWidget() is current.edit
        runner.run_at(0)
        assert current.host.focusWidget() is current.list_view
        assert current.row() == 0
    finally:
        current.tray.remove_hotkey()


def test_enter_when_the_search_finds_nothing_keeps_the_focus_in_the_box(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    current, runner = _deferred_loop(qtbot, tmp_path, monkeypatch, total=0)
    try:
        _shown_with_box_focus(current)
        QTest.keyClicks(current.edit, "khong co")
        _press(current.edit, Qt.Key.Key_Return)

        runner.run_at(0)

        assert current.rows() == 0
        assert current.host.focusWidget() is current.edit
    finally:
        current.tray.remove_hotkey()


# --- Enter and Shift+Enter between matches (fix round 1, item 5) -----------------------------
def test_enter_and_shift_enter_in_the_preview_move_between_matches(
    qtbot: QtBot,
    loop: _Loop,  # noqa: F811 - pytest fixture from test_search_keyboard
) -> None:
    _shown_with_box_focus(loop)
    QTest.keyClicks(loop.edit, "hop dong")
    _press(loop.edit, Qt.Key.Key_Return)
    _press(loop.list_view, Qt.Key.Key_Right)  # expand; the first hit is shown in the preview
    _press(loop.list_view, Qt.Key.Key_Down)
    shown_view = _shown_preview_view(loop)
    shown_view.setFocus()
    before = loop.preview.highlight_index

    _press(shown_view, Qt.Key.Key_Return)  # the next match, as F3 does
    after_enter = loop.preview.highlight_index
    assert after_enter != before
    _press(shown_view, Qt.Key.Key_F3, Qt.KeyboardModifier.ShiftModifier)
    assert loop.preview.highlight_index == before
    _press(shown_view, Qt.Key.Key_Enter)
    assert loop.preview.highlight_index == after_enter
    _press(shown_view, Qt.Key.Key_Return, Qt.KeyboardModifier.ShiftModifier)  # the previous match
    assert loop.preview.highlight_index == before
    assert loop.opened == []  # the preview's keys never open a file


def test_shift_enter_in_the_list_does_not_open_the_hit(
    qtbot: QtBot,
    loop: _Loop,  # noqa: F811 - pytest fixture from test_search_keyboard
) -> None:
    _shown_with_box_focus(loop)
    QTest.keyClicks(loop.edit, "hop dong")
    _press(loop.edit, Qt.Key.Key_Return)
    _press(loop.list_view, Qt.Key.Key_Right)  # expand: the first hit is the row below
    _press(loop.list_view, Qt.Key.Key_Down)
    rows = loop.rows()

    _press(loop.list_view, Qt.Key.Key_Return, Qt.KeyboardModifier.ShiftModifier)

    assert loop.opened == []
    assert loop.rows() == rows


# --- Tab order of the Search page (fix round 1, item 3) ----------------------------------------
def test_tab_walks_the_box_filters_list_toolbar_and_preview_in_this_order(
    qtbot: QtBot,
    loop: _Loop,  # noqa: F811 - pytest fixture from test_search_keyboard
) -> None:
    _shown_with_box_focus(loop)
    QTest.keyClicks(loop.edit, "hop dong")
    _press(loop.edit, Qt.Key.Key_Return)  # the results show the list; it is hidden while empty
    stops: list[QWidget] = []
    widget = loop.edit.nextInFocusChain()
    while widget is not loop.edit and len(stops) < 500:
        if widget.focusPolicy() != Qt.FocusPolicy.NoFocus and widget.isVisibleTo(loop.host):
            stops.append(widget)
        widget = widget.nextInFocusChain()
    *toolbar_buttons, page_view, text_view = loop.page._preview.focus_chain()

    assert loop.edit not in stops
    assert stops.index(loop.page.filters.toggle_button) < stops.index(loop.list_view)
    assert stops.index(loop.list_view) < stops.index(toolbar_buttons[0])
    shown_view = _shown_preview_view(loop)
    assert shown_view in (page_view, text_view)
    assert stops.index(toolbar_buttons[-1]) < stops.index(shown_view)


def _shown_preview_view(current: _Loop) -> QWidget:
    """The page view or the text view of the preview, whichever the preview shows now."""
    _page_view, text_view = current.page._preview.focus_chain()[-2:]
    return next(view for view in (_page_view, text_view) if view.isVisibleTo(current.host))
