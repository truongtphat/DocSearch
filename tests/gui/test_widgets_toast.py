"""Toast (M14-T04): bottom-right placement, hide timer, replacement, repositioning, no focus.

The hide timer is an injected real ``QTimer`` that is never waited on: the tests check its
interval and fire its ``timeout`` signal.
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QLabel, QLineEdit, QWidget
from pytestqt.qtbot import QtBot

from docsearch.gui.widgets.toast import MARGIN_PX, Toast
from tests.gui.test_theme_dark import theme_app  # noqa: F401 - fixture named in pytestmark

pytestmark = [pytest.mark.gui, pytest.mark.usefixtures("theme_app")]

PARENT_WIDTH = 400
PARENT_HEIGHT = 300


def _window(qtbot: QtBot, width: int = PARENT_WIDTH, height: int = PARENT_HEIGHT) -> QWidget:
    window = QWidget()
    qtbot.addWidget(window)
    window.resize(width, height)
    window.show()
    qtbot.waitExposed(window)
    return window


def _toast(window: QWidget, timers: list[QTimer]) -> Toast:
    def factory() -> QTimer:
        timer = QTimer()
        timers.append(timer)
        return timer

    return Toast(window, timer_factory=factory)


def test_message_is_empty_and_hidden_before_the_first_show(qtbot: QtBot) -> None:
    window = _window(qtbot)
    toast = _toast(window, [])
    assert toast.message == ""
    assert toast.isHidden()


def test_shows_bottom_right_with_a_16_px_margin(qtbot: QtBot) -> None:
    window = _window(qtbot)
    toast = _toast(window, [])
    toast.show_message("Saved")
    assert toast.isVisible()
    assert toast.message == "Saved"
    assert toast.x() + toast.width() == PARENT_WIDTH - MARGIN_PX
    assert toast.y() + toast.height() == PARENT_HEIGHT - MARGIN_PX


def test_hides_after_2_5_seconds_with_a_fake_timer(qtbot: QtBot) -> None:
    timers: list[QTimer] = []
    window = _window(qtbot)
    toast = _toast(window, timers)
    toast.show_message("Saved")
    timer = timers[0]
    assert timer.isSingleShot()
    assert timer.interval() == 2500
    assert timer.isActive()
    timer.timeout.emit()
    assert toast.isHidden()


def test_second_message_replaces_the_first_and_restarts_the_timer(qtbot: QtBot) -> None:
    timers: list[QTimer] = []
    window = _window(qtbot)
    toast = _toast(window, timers)
    toast.show_message("First")
    toast.show_message("Second")
    assert toast.message == "Second"
    assert len(toast.findChildren(QLabel)) == 1
    assert timers[0].isActive()


def test_resizing_the_parent_repositions_the_toast(qtbot: QtBot) -> None:
    window = _window(qtbot)
    toast = _toast(window, [])
    toast.show_message("Saved")
    window.resize(500, 400)
    qtbot.waitUntil(lambda: toast.x() + toast.width() == 500 - MARGIN_PX, timeout=2000)
    assert toast.y() + toast.height() == 400 - MARGIN_PX


def test_toast_is_a_child_not_a_window(qtbot: QtBot) -> None:
    window = _window(qtbot)
    toast = _toast(window, [])
    assert toast.parentWidget() is window
    assert not toast.isWindow()


def test_showing_a_message_does_not_take_focus(qtbot: QtBot) -> None:
    window = _window(qtbot)
    line = QLineEdit(window)
    line.show()
    window.activateWindow()
    qtbot.waitUntil(window.isActiveWindow, timeout=2000)
    line.setFocus()
    qtbot.waitUntil(line.hasFocus, timeout=2000)
    toast = _toast(window, [])
    toast.show_message("Saved")
    assert window.focusWidget() is line
    assert toast.focusPolicy() == Qt.FocusPolicy.NoFocus


def test_mouse_events_pass_through(qtbot: QtBot) -> None:
    window = _window(qtbot)
    toast = _toast(window, [])
    assert toast.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    assert toast.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
