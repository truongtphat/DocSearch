"""The "Đọc bản quét" card of the Overview (M14-T14): the queue lines, the hidden rule and the
Pause / Resume button, with a fake shell.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime

import pytest
from PySide6.QtWidgets import QLabel, QProgressBar
from pytestqt.qtbot import QtBot

from docsearch.domain.status import OcrProgress, StatusReport
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.activity_vm import format_eta
from docsearch.gui.viewmodels.shell_vm import ShellState
from docsearch.gui.views.ocr_card import OcrCard, ocr_lines
from docsearch.gui.widgets.buttons import ActionButton
from docsearch.services.daemon import DaemonState
from tests.gui.search_fakes import english_catalog

pytestmark = pytest.mark.gui

T0 = datetime(2026, 1, 10, 9, 0, tzinfo=UTC)


class FakeShell:
    """Holds the last state and counts the pause and resume requests."""

    def __init__(self, ocr: OcrProgress, daemon: DaemonState = DaemonState.RUNNING) -> None:
        self._state = ShellState(status=StatusReport(indexed=True, ocr=ocr), daemon=daemon)
        self._subscribers: list[Callable[[ShellState], None]] = []
        self.pauses = 0
        self.resumes = 0
        self.starts = 0

    @property
    def state(self) -> ShellState:
        return self._state

    def subscribe(self, callback: Callable[[ShellState], None]) -> Callable[[], None]:
        self._subscribers.append(callback)
        return lambda: self._subscribers.remove(callback)

    def pause_ocr(self) -> None:
        self.pauses += 1

    def resume_ocr(self) -> None:
        self.resumes += 1

    def start_indexer(self) -> None:
        self.starts += 1

    def publish(self, ocr: OcrProgress) -> None:
        self._state = ShellState(
            status=StatusReport(indexed=True, ocr=ocr), daemon=DaemonState.RUNNING
        )
        for callback in tuple(self._subscribers):
            callback(self._state)


def _card(qtbot: QtBot, shell: FakeShell, catalog: Catalog) -> OcrCard:
    card = OcrCard(shell, catalog)
    qtbot.addWidget(card)
    return card


def _buttons(card: OcrCard) -> list[ActionButton]:
    return card.findChildren(ActionButton)


def test_card_is_hidden_until_a_page_was_queued(qtbot: QtBot) -> None:
    card = _card(qtbot, FakeShell(OcrProgress()), english_catalog())

    assert card.isHidden()
    assert ocr_lines(OcrProgress(), english_catalog()) == ()


def test_progress_line_shows_the_pages_done_and_the_time_left(qtbot: QtBot) -> None:
    catalog = english_catalog()
    ocr = OcrProgress(done=4, total=10, failed=0, pages_per_minute=2.0, eta_seconds=180)
    card = _card(qtbot, FakeShell(ocr), catalog)
    card.show()

    expected = catalog.t("status.reading", done="4", total="10", eta=format_eta(180, catalog))
    assert ocr_lines(ocr, catalog)[0] == expected
    assert not card.isHidden()


def test_failed_pages_speed_and_the_unavailable_reason_are_lines(qtbot: QtBot) -> None:
    catalog = english_catalog()
    ocr = OcrProgress(
        done=4, total=10, failed=1, pages_per_minute=2.5, unavailable="tesseract_missing"
    )

    lines = ocr_lines(ocr, catalog)

    assert catalog.t("overview.ocr_failed", count="1") in lines
    assert catalog.t("overview.ocr_rate", rate="2.5") in lines
    assert catalog.t("overview.ocr_unavailable", reason="tesseract_missing") in lines


def test_finished_queue_says_nothing_is_waiting(qtbot: QtBot) -> None:
    catalog = english_catalog()
    ocr = OcrProgress(done=10, total=10)

    assert ocr_lines(ocr, catalog)[0] == catalog.t("status.idle")


def test_the_card_follows_the_shell_reads(qtbot: QtBot) -> None:
    catalog = english_catalog()
    shell = FakeShell(OcrProgress(done=1, total=10))
    card = _card(qtbot, shell, catalog)

    shell.publish(OcrProgress(done=7, total=10))

    (bar,) = card.findChildren(QProgressBar)
    assert bar.value() == 7
    (lines,) = [label for label in card.findChildren(QLabel) if label.property("role") == "muted"]
    assert lines.text() == catalog.t("status.reading_no_eta", done="7", total="10")


def test_pause_then_resume_calls_the_shell(qtbot: QtBot) -> None:
    catalog = english_catalog()
    shell = FakeShell(OcrProgress(done=1, total=10))
    card = _card(qtbot, shell, catalog)
    (toggle,) = _buttons(card)
    assert toggle.text() == catalog.t("overview.ocr_pause")

    toggle.click()
    assert shell.pauses == 1
    assert shell.resumes == 0

    shell.publish(OcrProgress(done=1, total=10, paused=True))
    assert toggle.text() == catalog.t("overview.ocr_resume")
    toggle.click()
    assert shell.resumes == 1


def test_a_stopped_indexer_is_not_shown_as_reading_and_resume_starts_it(qtbot: QtBot) -> None:
    catalog = english_catalog()
    ocr = OcrProgress(done=1, total=10, pages_per_minute=2.0, eta_seconds=60)
    shell = FakeShell(ocr, DaemonState.STOPPED)
    card = _card(qtbot, shell, catalog)

    (lines,) = [label for label in card.findChildren(QLabel) if label.property("role") == "muted"]
    assert lines.text() == catalog.t("overview.ocr_stopped", done="1", total="10")
    (toggle,) = _buttons(card)
    assert toggle.text() == catalog.t("overview.ocr_resume")
    toggle.click()
    assert (shell.starts, shell.resumes, shell.pauses) == (1, 0, 0)
