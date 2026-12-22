"""The log window (M14-T15): its own non-modal window, its title, and reads only while it is shown.

The log is the fake of ``test_log_vm``; the window is the real :class:`LogWindow`. Nothing here
opens a file or the index. Messages are fictional.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from pytestqt.qtbot import QtBot

from docsearch.gui.viewmodels.log_vm import LogViewModel
from docsearch.gui.views.log_window import LogWindow
from tests.gui.search_fakes import english_catalog, sync_runner
from tests.gui.test_log_vm import TODAY, FakeLogSource, entry

pytestmark = pytest.mark.gui

FOLDER = Path("fictional-logs")


def _window(qtbot: QtBot, source: FakeLogSource) -> LogWindow:
    catalog = english_catalog()
    vm = LogViewModel(source, catalog, runner=sync_runner, today=lambda: TODAY, folder=FOLDER)
    window = LogWindow(vm, catalog, lambda: None)
    qtbot.addWidget(window)
    return window


def test_the_log_window_is_a_non_modal_top_level_window_titled_log(qtbot: QtBot) -> None:
    window = _window(qtbot, FakeLogSource({TODAY: [entry(1, "Indexed folder")]}))

    assert window.isWindow()
    assert window.windowModality() == Qt.WindowModality.NonModal
    assert window.windowTitle() == "Log"


def test_the_title_follows_the_language(qtbot: QtBot) -> None:
    catalog = english_catalog()
    vm = LogViewModel(
        FakeLogSource({TODAY: []}), catalog, runner=sync_runner, today=lambda: TODAY, folder=FOLDER
    )
    window = LogWindow(vm, catalog)
    qtbot.addWidget(window)

    catalog.set_language("vi")

    assert window.windowTitle() == catalog.t("log.title")
    assert window.windowTitle() != "Log"


def test_the_log_is_read_and_followed_only_while_the_window_is_shown(qtbot: QtBot) -> None:
    source = FakeLogSource({TODAY: [entry(1, "Indexed folder")]})
    window = _window(qtbot, source)
    view = window.log_view()
    assert not view.timer_active
    assert len(source.tail_calls) + len(source.since_calls) == 0

    window.show()
    assert view.timer_active
    reads_shown = len(source.tail_calls) + len(source.since_calls)
    assert reads_shown >= 1

    window.hide()
    assert not view.timer_active
    view.poll()
    assert len(source.tail_calls) + len(source.since_calls) == reads_shown


def test_dispose_stops_the_timer_and_the_title_no_longer_follows(qtbot: QtBot) -> None:
    catalog = english_catalog()
    source = FakeLogSource({TODAY: [entry(1, "Indexed folder")]})
    vm = LogViewModel(source, catalog, runner=sync_runner, today=lambda: TODAY, folder=FOLDER)
    window = LogWindow(vm, catalog)
    qtbot.addWidget(window)
    window.show()

    window.dispose()
    catalog.set_language("vi")

    assert not window.log_view().timer_active
    assert window.windowTitle() == "Log"
