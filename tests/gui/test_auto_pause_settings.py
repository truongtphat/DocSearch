"""Settings for auto-pause (M6-T04): the view model values, validation, and the dialog checkbox.

Fakes come from ``test_settings_vm``, the same helpers the other settings tests use.
"""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QCheckBox, QDialog, QDialogButtonBox, QLabel, QSpinBox
from pytestqt.qtbot import QtBot

from docsearch.config.settings import Settings
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.settings_vm import ERROR_AUTO_PAUSE_CPU, SettingsViewModel
from docsearch.gui.views.settings import SettingsDialog
from tests.gui.search_fakes import english_catalog
from tests.gui.test_settings_vm import FakeIndexer, FakeMaintenance, FakeSave, Log


def _vm(base: Settings | None = None) -> tuple[SettingsViewModel, FakeSave]:
    shared = Log()
    save = FakeSave(shared)
    vm = SettingsViewModel(
        base=Settings() if base is None else base,
        save=save,
        indexer=FakeIndexer(shared),
        maintenance=FakeMaintenance(shared),
        catalog=english_catalog(),
    )
    return vm, save


def _find(parent: Any, kind: type, text: str) -> Any:
    for widget in parent.findChildren(kind):
        if widget.text() == text:
            return widget
    raise AssertionError(f"no {kind.__name__} with the text {text!r}")


def _dialog(qtbot: QtBot, base: Settings) -> tuple[SettingsDialog, FakeSave, Catalog]:
    save = FakeSave(Log())
    catalog = english_catalog()
    vm = SettingsViewModel(
        base=base,
        save=save,
        indexer=FakeIndexer(Log()),
        maintenance=FakeMaintenance(Log()),
        catalog=catalog,
    )
    dialog = SettingsDialog(vm, catalog)
    qtbot.addWidget(dialog)
    return dialog, save, catalog


def test_auto_pause_is_off_and_at_seventy_by_default() -> None:
    vm, _save = _vm()
    assert vm.auto_pause is False
    assert vm.auto_pause_cpu == 70


def test_auto_pause_change_is_saved_without_restart() -> None:
    vm, save = _vm(Settings())
    vm.set_auto_pause(True)
    vm.set_auto_pause_cpu(50)
    outcome = vm.apply()
    assert outcome.restarted is False
    assert set(outcome.changed) == {"auto_pause", "auto_pause_cpu_percent"}
    assert save.saved[-1].auto_pause is True
    assert save.saved[-1].auto_pause_cpu_percent == 50


def test_cpu_limit_out_of_range_is_refused_and_not_saved() -> None:
    vm, save = _vm(Settings())
    vm.set_auto_pause_cpu(5)
    assert vm.validate() == (ERROR_AUTO_PAUSE_CPU,)
    outcome = vm.apply()
    assert outcome.error == ERROR_AUTO_PAUSE_CPU
    assert save.saved == []


def test_cpu_limit_boundaries_are_valid() -> None:
    vm, _save = _vm(Settings())
    for value in (10, 100):
        vm.set_auto_pause_cpu(value)
        assert vm.validate() == ()
    vm.set_auto_pause_cpu(101)
    assert vm.validate() == (ERROR_AUTO_PAUSE_CPU,)


def test_dialog_shows_the_saved_auto_pause_values(qtbot: QtBot) -> None:
    dialog, _save, catalog = _dialog(qtbot, Settings(auto_pause=True, auto_pause_cpu_percent=40))
    checkbox = _find(dialog, QCheckBox, catalog.t("settings.auto_pause"))
    assert checkbox.isChecked() is True
    spin = dialog.findChildren(QSpinBox)
    assert 40 in [box.value() for box in spin]


def test_dialog_checkbox_change_is_saved(qtbot: QtBot) -> None:
    dialog, save, catalog = _dialog(qtbot, Settings(auto_pause=False))
    _find(dialog, QCheckBox, catalog.t("settings.auto_pause")).click()
    buttons = dialog.findChild(QDialogButtonBox)
    assert buttons is not None
    buttons.button(QDialogButtonBox.StandardButton.Ok).click()
    assert len(save.saved) == 1
    assert save.saved[0].auto_pause is True
    assert dialog.result() == QDialog.DialogCode.Accepted


def test_dialog_has_a_label_for_the_cpu_limit(qtbot: QtBot) -> None:
    dialog, _save, catalog = _dialog(qtbot, Settings())
    labels = [label.text() for label in dialog.findChildren(QLabel)]
    assert catalog.t("settings.auto_pause_cpu") in labels
