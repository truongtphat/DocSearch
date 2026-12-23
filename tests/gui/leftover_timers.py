"""Stops the timers of windows a test left behind."""

from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication


def stop_leftover_timers() -> int:
    """Stop every running timer inside a window that is still alive; returns how many."""
    if QApplication.instance() is None:
        return 0
    timers = {
        timer
        for window in QApplication.topLevelWidgets()
        for timer in window.findChildren(QTimer)
        if timer.isActive()
    }
    for timer in timers:
        timer.stop()
    return len(timers)
