"""The main window draws the view model's state and refreshes on its timer (M5-T01)."""

from __future__ import annotations

import pytest
from pytestqt.qtbot import QtBot

from docsearch.domain.enums import FileState
from docsearch.domain.status import OcrProgress, StatusReport
from docsearch.gui.i18n import Catalog, load_catalog
from docsearch.gui.indexer_process import IndexerProcess
from docsearch.gui.viewmodels.shell_vm import ShellViewModel
from docsearch.gui.views.shell_window import REFRESH_MS, ShellWindow
from docsearch.services.daemon import DaemonState

pytestmark = pytest.mark.gui


class CountingStatus:
    """Reports one more complete file on every call; ``indexed`` is switched off on demand."""

    def __init__(self, indexed: bool = True) -> None:
        self.calls = 0
        self.indexed = indexed

    def snapshot(self) -> StatusReport:
        self.calls += 1
        if not self.indexed:
            return StatusReport(indexed=False)
        return StatusReport(
            indexed=True,
            files_by_state={FileState.COMPLETE: self.calls},
            ocr=OcrProgress(total=2, done=0),
        )


def _english() -> Catalog:
    catalog = load_catalog()
    catalog.set_language("en")
    return catalog


def _no_launch(args: object) -> None:
    raise AssertionError(f"the window must not start the indexer: {args!r}")


def _shell(status: CountingStatus) -> ShellViewModel:
    indexer = IndexerProcess(
        launcher=_no_launch,
        state=lambda: DaemonState.STOPPED,
        stop=lambda: None,
    )
    # CountingStatus is a duck-typed stand-in for StatusService (only snapshot is used).
    return ShellViewModel(status=status, indexer=indexer)  # type: ignore[arg-type]


def test_window_has_title_and_shows_the_no_index_line(qtbot: QtBot) -> None:
    window = ShellWindow(_shell(CountingStatus(indexed=False)), _english())
    qtbot.addWidget(window)
    window.show()

    assert window.windowTitle() == "DocSearch"
    assert window.isVisible()
    assert window.status_text().startswith("No files read yet")


def test_timer_tick_refreshes_the_status_label(qtbot: QtBot) -> None:
    status = CountingStatus()
    window = ShellWindow(_shell(status), _english())
    qtbot.addWidget(window)
    window.show()

    qtbot.waitUntil(lambda: status.calls >= 1, timeout=REFRESH_MS * 3)

    qtbot.waitUntil(
        lambda: "Files complete: 1 of 1" in window.status_text(), timeout=REFRESH_MS * 3
    )
