"""The guard that keeps a window of one test from working during the next one."""

from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QWidget
from pytestqt.qtbot import QtBot

from tests.gui.leftover_timers import stop_leftover_timers


def test_the_timers_of_a_window_that_is_still_alive_are_stopped(qtbot: QtBot) -> None:
    stop_leftover_timers()  # whatever other tests left
    window = QWidget()
    child = QWidget(window)
    timers = [QTimer(window), QTimer(child)]
    for timer in timers:
        timer.start(1000)

    assert stop_leftover_timers() == 2

    assert not any(timer.isActive() for timer in timers)
    window.deleteLater()
