"""The "Save logs for support" dialog and its Log tab button (M13-T23), with Qt.

The service is a fake that records the calls; the chooser is replaced by a function that returns a
chosen path or None. Paths and file names are synthetic and live in the test's own folder.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import cast

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLabel, QPushButton, QRadioButton, QWidget
from pytestqt.qtbot import QtBot

from docsearch.gui import app as gui_app
from docsearch.gui.container import GuiContainer
from docsearch.gui.i18n import Catalog, load_catalog
from docsearch.gui.viewmodels.background import run_now
from docsearch.gui.viewmodels.log_bundle_vm import LogBundleViewModel
from docsearch.gui.viewmodels.log_vm import LogViewModel
from docsearch.gui.views import log_bundle_dialog
from docsearch.gui.views.log_bundle_dialog import LogBundleDialog
from docsearch.gui.views.log_toolbar import LogToolbar
from docsearch.services.log_bundle import (
    REASON_CANNOT_WRITE,
    REASON_NO_LOGS,
    BundleResult,
    LogBundleError,
)
from tests.gui.search_fakes import english_catalog, sync_runner
from tests.gui.test_log_vm import FakeLogSource

pytestmark = pytest.mark.gui

TODAY = date(2026, 12, 18)
TARGET = Path("fictional-out") / "docsearch-logs-2026-12-18.zip"


@dataclass
class FakeBundleService:
    """Records every save; ``error`` is raised instead of saving."""

    error: LogBundleError | None = None
    calls: list[tuple[Path, int, bool]] = field(default_factory=list)

    def save(self, target: Path, days: int = 7, *, overwrite: bool = False) -> BundleResult:
        self.calls.append((target, days, overwrite))
        if self.error is not None:
            raise self.error
        return BundleResult(path=target, files=2, bytes=1234)


def _vm(service: FakeBundleService, catalog: Catalog) -> LogBundleViewModel:
    return LogBundleViewModel(service, catalog, sync_runner, today=lambda: TODAY)


def _dialog(qtbot: QtBot, vm: LogBundleViewModel, catalog: Catalog) -> LogBundleDialog:
    dialog = LogBundleDialog(vm, catalog)
    qtbot.addWidget(dialog)
    dialog.show()
    return dialog


def _button(dialog: QWidget, text: str) -> QPushButton:
    for button in dialog.findChildren(QPushButton):
        if button.text() == text:
            return button
    raise AssertionError(f"no push button reads {text!r}")


def _radio(dialog: QWidget, text: str) -> QRadioButton:
    for radio in dialog.findChildren(QRadioButton):
        if radio.text() == text:
            return radio
    raise AssertionError(f"no radio button reads {text!r}")


def _has_label(dialog: QWidget, text: str) -> bool:
    return any(label.text() == text for label in dialog.findChildren(QLabel))


def _choose(monkeypatch: pytest.MonkeyPatch, target: Path | None) -> list[QWidget]:
    """Replace the chooser; returns the list that gets the parent of every call."""
    asked: list[QWidget] = []

    def chooser(parent: QWidget, vm: LogBundleViewModel) -> Path | None:
        asked.append(parent)
        return target

    monkeypatch.setattr(log_bundle_dialog, "ask_bundle_target", chooser)
    return asked


def test_day_choices_are_one_seven_and_thirty(qtbot: QtBot) -> None:
    catalog = english_catalog()
    vm = _vm(FakeBundleService(), catalog)
    dialog = _dialog(qtbot, vm, catalog)

    assert [days for days, _label in vm.day_options()] == [1, 7, 30]
    assert _radio(dialog, "Today only").isChecked() is False
    assert _radio(dialog, "The last 7 days").isChecked() is True
    _radio(dialog, "The last 30 days").click()
    assert vm.days == 30
    _radio(dialog, "Today only").click()
    assert vm.days == 1


def test_save_passes_the_chosen_days_and_shows_the_path(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    catalog = english_catalog()
    service = FakeBundleService()
    vm = _vm(service, catalog)
    dialog = _dialog(qtbot, vm, catalog)
    _radio(dialog, "The last 30 days").click()
    asked = _choose(monkeypatch, TARGET)

    _button(dialog, "Save…").click()

    assert asked == [dialog]
    assert service.calls == [(TARGET, 30, True)]
    assert _has_label(dialog, f"The log was saved to {TARGET}")


def test_cancelled_chooser_saves_nothing(qtbot: QtBot, monkeypatch: pytest.MonkeyPatch) -> None:
    catalog = english_catalog()
    service = FakeBundleService()
    dialog = _dialog(qtbot, _vm(service, catalog), catalog)
    _choose(monkeypatch, None)

    _button(dialog, "Save…").click()

    assert service.calls == []


def test_no_logs_shows_the_empty_text(qtbot: QtBot, monkeypatch: pytest.MonkeyPatch) -> None:
    catalog = english_catalog()
    service = FakeBundleService(error=LogBundleError(REASON_NO_LOGS, "none"))
    dialog = _dialog(qtbot, _vm(service, catalog), catalog)
    _choose(monkeypatch, TARGET)

    _button(dialog, "Save…").click()

    assert _has_label(dialog, "There is no log in this period to save.")


def test_unwritable_target_shows_the_failed_text(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    catalog = english_catalog()
    service = FakeBundleService(error=LogBundleError(REASON_CANNOT_WRITE, "denied"))
    dialog = _dialog(qtbot, _vm(service, catalog), catalog)
    _choose(monkeypatch, TARGET)

    _button(dialog, "Save…").click()

    assert _has_label(dialog, "The log could not be saved.")


def test_warning_text_is_shown_in_both_languages(qtbot: QtBot) -> None:
    catalog = load_catalog()
    catalog.set_language("en")
    dialog = _dialog(qtbot, _vm(FakeBundleService(), catalog), catalog)
    en_text = (
        "The log holds the names of your files and folders. Send it only to someone you trust."
    )
    assert _has_label(dialog, en_text)

    catalog.set_language("vi")
    vi_text = catalog.t("log.save_warning")
    assert vi_text != en_text
    assert _has_label(dialog, vi_text)


def test_escape_closes_the_dialog(qtbot: QtBot) -> None:
    catalog = english_catalog()
    dialog = _dialog(qtbot, _vm(FakeBundleService(), catalog), catalog)

    QTest.keyClick(dialog, Qt.Key.Key_Escape)

    assert not dialog.isVisible()


def test_log_tab_button_passes_the_open_request(qtbot: QtBot) -> None:
    catalog = english_catalog()
    log_source = FakeLogSource({TODAY: []})
    log_vm = LogViewModel(log_source, catalog, run_now, today=lambda: TODAY)
    opened: list[str] = []
    toolbar = LogToolbar(log_vm, catalog, lambda: opened.append("save"))
    qtbot.addWidget(toolbar)

    _button(toolbar, "Save for support").click()

    assert opened == ["save"]


def test_log_bundle_button_opens_the_dialog_with_the_window_as_parent(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    catalog = english_catalog()
    vm = _vm(FakeBundleService(), catalog)
    opened: list[tuple[LogBundleViewModel, QWidget | None]] = []

    class RecordingDialog:
        def __init__(self, bundle: LogBundleViewModel, _catalog: Catalog, parent: QWidget) -> None:
            opened.append((bundle, parent))

        def exec(self) -> int:
            return 0

    @dataclass
    class FakeGui:
        log_bundle: LogBundleViewModel
        catalog: Catalog

    monkeypatch.setattr(gui_app, "LogBundleDialog", RecordingDialog)
    parent = QWidget()
    qtbot.addWidget(parent)
    gui = cast(GuiContainer, FakeGui(log_bundle=vm, catalog=catalog))

    gui_app._open_log_bundle(parent, gui)

    assert opened == [(vm, parent)]
