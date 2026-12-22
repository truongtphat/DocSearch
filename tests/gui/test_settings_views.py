"""Wizard and settings windows (M5-T08), offscreen: the buttons drive the view models.

The view models run on fakes (no index, no process). Dialogs are never run with ``exec``; the
tests click the buttons and answer the confirmation questions with monkeypatched functions.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QLabel,
    QMessageBox,
    QPushButton,
    QWizard,
)
from pytestqt.qtbot import QtBot

from docsearch.config.settings import Settings
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.settings_vm import SettingsViewModel
from docsearch.gui.viewmodels.wizard_vm import WizardViewModel
from docsearch.gui.views.settings import SettingsDialog
from docsearch.gui.views.top_bar import TopBar
from docsearch.gui.views.wizard import FirstRunWizard
from docsearch.services.maintenance import RebuildEstimate
from tests.gui.search_fakes import english_catalog
from tests.gui.test_settings_vm import FakeIndexer, FakeMaintenance, FakeSave, Log

pytestmark = pytest.mark.gui


class _Answers:
    """Records the questions asked and gives one fixed answer."""

    def __init__(self, answer: QMessageBox.StandardButton) -> None:
        self.answer = answer
        self.questions: list[str] = []

    def __call__(self, *args: Any) -> QMessageBox.StandardButton:
        self.questions.append(str(args[2]))
        return self.answer


def _find(parent: Any, kind: type, text: str) -> Any:
    for widget in parent.findChildren(kind):
        if widget.text() == text:
            return widget
    raise AssertionError(f"no {kind.__name__} with the text {text!r}")


def _ok(dialog: SettingsDialog) -> None:
    dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Ok).click()


def _cancel(dialog: SettingsDialog) -> None:
    dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Cancel).click()


def _settings_dialog(
    qtbot: QtBot,
    *,
    base: Settings | None = None,
    maintenance: FakeMaintenance | None = None,
    log: Log | None = None,
) -> tuple[SettingsDialog, FakeSave, Log, Catalog]:
    shared = Log() if log is None else log
    save = FakeSave(shared)
    catalog = english_catalog()
    vm = SettingsViewModel(
        base=Settings() if base is None else base,
        save=save,
        indexer=FakeIndexer(shared),
        maintenance=FakeMaintenance(shared) if maintenance is None else maintenance,
        catalog=catalog,
    )
    dialog = SettingsDialog(vm, catalog)
    qtbot.addWidget(dialog)
    return dialog, save, shared, catalog


def test_wizard_adds_a_folder_and_finish_saves_and_starts(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    contracts = tmp_path / "Contracts"
    contracts.mkdir()
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_a, **_k: str(contracts))
    catalog = english_catalog()
    log = Log()
    saved: list[Path] = []

    def save(settings: Settings) -> None:
        saved.extend(settings.roots)

    vm = WizardViewModel(base=Settings(), save=save, indexer=FakeIndexer(log))
    wizard = FirstRunWizard(vm, catalog)
    qtbot.addWidget(wizard)
    wizard.next()
    assert wizard.page(1).isComplete() is False
    _find(wizard, QPushButton, catalog.t("wizard.add")).click()
    assert vm.roots == (contracts,)
    assert wizard.page(1).isComplete() is True
    wizard.accept()
    assert wizard.result() == QDialog.DialogCode.Accepted
    assert saved == [contracts]
    assert log.calls == ["start"]


def test_wizard_without_folders_stays_open(qtbot: QtBot) -> None:
    log = Log()
    vm = WizardViewModel(base=Settings(), save=lambda _s: None, indexer=FakeIndexer(log))
    wizard = FirstRunWizard(vm, english_catalog())
    qtbot.addWidget(wizard)
    wizard.accept()
    assert wizard.result() != QDialog.DialogCode.Accepted
    assert log.calls == []


def test_wizard_shows_the_refusal_text_for_a_missing_folder(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    missing = tmp_path / "missing"
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_a, **_k: str(missing))
    catalog = english_catalog()
    vm = WizardViewModel(base=Settings(), save=lambda _s: None, indexer=FakeIndexer(Log()))
    wizard = FirstRunWizard(vm, catalog)
    qtbot.addWidget(wizard)
    wizard.next()
    _find(wizard, QPushButton, catalog.t("wizard.add")).click()
    assert vm.roots == ()
    labels = [label.text() for label in wizard.findChildren(QLabel)]
    assert catalog.t("folder.missing") in labels


def test_settings_ok_writes_the_changed_value(qtbot: QtBot) -> None:
    dialog, save, _log, catalog = _settings_dialog(qtbot)
    _ok(dialog)
    assert save.saved == []  # nothing changed, nothing written
    _find(dialog, QCheckBox, catalog.t("settings.notifications")).click()
    _ok(dialog)
    assert len(save.saved) == 1
    assert save.saved[0].notifications is False
    assert dialog.result() == QDialog.DialogCode.Accepted


def test_startup_check_checkbox_shows_the_setting_and_saves_its_change(qtbot: QtBot) -> None:
    dialog, save, _log, catalog = _settings_dialog(qtbot, base=Settings(startup_check=True))
    checkbox = _find(dialog, QCheckBox, catalog.t("settings.startup_check"))
    assert checkbox.isChecked() is True
    checkbox.click()
    _ok(dialog)
    assert len(save.saved) == 1
    assert save.saved[0].startup_check is False


def test_watch_folders_checkbox_shows_the_setting_and_saves_its_change(qtbot: QtBot) -> None:
    dialog, save, _log, catalog = _settings_dialog(qtbot, base=Settings(watch_folders=True))
    checkbox = _find(dialog, QCheckBox, catalog.t("settings.watch_folders"))
    assert checkbox.isChecked() is True
    checkbox.click()
    _ok(dialog)
    assert save.saved[0].watch_folders is False


def test_settings_cancel_writes_nothing(qtbot: QtBot) -> None:
    dialog, save, log, catalog = _settings_dialog(qtbot)
    _find(dialog, QCheckBox, catalog.t("settings.notifications")).click()
    _cancel(dialog)
    assert save.saved == []
    assert log.calls == []


def test_rebuild_shows_the_estimate_and_does_nothing_on_no(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    log = Log()
    estimate = RebuildEstimate(files=3, pages=800, hours=14.0)
    dialog, _save, _log, catalog = _settings_dialog(
        qtbot,
        base=Settings(roots=(Path("D:/Contracts"),)),
        maintenance=FakeMaintenance(log, estimate),
        log=log,
    )
    answers = _Answers(QMessageBox.StandardButton.No)
    monkeypatch.setattr(QMessageBox, "question", answers)
    _find(dialog, QPushButton, catalog.t("settings.rebuild")).click()
    assert len(answers.questions) == 1
    assert "About 14 hours" in answers.questions[0]
    assert log.calls == []


def test_rebuild_runs_stop_rebuild_start_on_yes(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    log = Log()
    dialog, _save, _log, catalog = _settings_dialog(
        qtbot, base=Settings(roots=(Path("D:/Contracts"),)), log=log
    )
    answers = _Answers(QMessageBox.StandardButton.Yes)
    monkeypatch.setattr(QMessageBox, "question", answers)
    _find(dialog, QPushButton, catalog.t("settings.rebuild")).click()
    assert log.calls == ["stop", "rebuild", "start"]
    # No estimate was available, so the question says so instead of inventing a number.
    assert catalog.t("rebuild.unknown") in answers.questions[0]


def test_delete_asks_first_and_stops_the_indexer_on_yes(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    log = Log()
    dialog, _save, _log, catalog = _settings_dialog(qtbot, log=log)
    monkeypatch.setattr(QMessageBox, "question", _Answers(QMessageBox.StandardButton.No))
    _find(dialog, QPushButton, catalog.t("settings.delete")).click()
    assert log.calls == []
    answers = _Answers(QMessageBox.StandardButton.Yes)
    monkeypatch.setattr(QMessageBox, "question", answers)
    _find(dialog, QPushButton, catalog.t("settings.delete")).click()
    assert log.calls == ["stop", "delete"]
    assert "never changed or deleted" in answers.questions[0]


def test_settings_button_calls_the_opener(qtbot: QtBot) -> None:
    # M14-T05 locator edit: the gear button is gone; the Settings tab button reports the tab.
    catalog = english_catalog()
    top_bar = TopBar(catalog)
    qtbot.addWidget(top_bar)
    top_bar.add_tab("settings", "tab.settings")
    opened: list[str] = []
    top_bar.tab_chosen.connect(opened.append)
    top_bar.tab_button("settings").click()
    assert opened == ["settings"]
    assert top_bar.tab_button("settings").text() == catalog.t("tab.settings")


def test_wizard_has_two_pages_and_a_start_button(qtbot: QtBot) -> None:
    catalog = english_catalog()
    vm = WizardViewModel(base=Settings(), save=lambda _s: None, indexer=FakeIndexer(Log()))
    wizard = FirstRunWizard(vm, catalog)
    qtbot.addWidget(wizard)
    assert len(wizard.pageIds()) == 3
    assert wizard.button(QWizard.WizardButton.FinishButton).text() == catalog.t("wizard.start")
