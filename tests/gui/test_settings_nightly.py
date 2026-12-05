"""Nightly check in the settings (M6-T03): the task follows the saved settings.

The schedule is a fake that records its calls. The dialog test runs offscreen like the other
settings view tests.
"""

from __future__ import annotations

from typing import Any

import pytest
from PySide6.QtWidgets import QCheckBox, QDialogButtonBox, QLineEdit
from pytestqt.qtbot import QtBot

from docsearch.config.settings import Settings
from docsearch.gui.viewmodels.settings_vm import (
    ERROR_NIGHTLY_TIME,
    ERROR_SCHEDULE,
    SettingsViewModel,
)
from docsearch.gui.views.settings import SettingsDialog
from docsearch.platform.scheduler import ScheduleError
from tests.gui.search_fakes import english_catalog
from tests.gui.test_settings_vm import FakeIndexer, FakeMaintenance, FakeSave, Log

pytestmark = pytest.mark.gui


class FakeSchedule:
    def __init__(self, *, fail: bool = False) -> None:
        self.calls: list[tuple[str, str]] = []
        self._fail = fail

    def register(self, at: str) -> None:
        self.calls.append(("register", at))
        if self._fail:
            raise ScheduleError("the nightly task could not be registered")

    def unregister(self) -> None:
        self.calls.append(("unregister", ""))


def _vm(
    *,
    base: Settings | None = None,
    schedule: FakeSchedule | None = None,
) -> tuple[SettingsViewModel, FakeSave, FakeSchedule]:
    shared = Log()
    save = FakeSave(shared)
    fake_schedule = FakeSchedule() if schedule is None else schedule
    vm = SettingsViewModel(
        base=Settings() if base is None else base,
        save=save,
        indexer=FakeIndexer(shared),
        maintenance=FakeMaintenance(shared),
        catalog=english_catalog(),
        schedule=fake_schedule,
    )
    return vm, save, fake_schedule


def test_nightly_check_is_off_and_at_two_by_default() -> None:
    vm, _save, _schedule = _vm()

    assert vm.nightly_enabled is False
    assert vm.nightly_time == "02:00"


def test_turning_the_nightly_check_on_registers_the_task_at_the_chosen_time() -> None:
    vm, save, schedule = _vm()
    vm.set_nightly_enabled(True)
    vm.set_nightly_time("03:30")

    outcome = vm.apply()

    assert outcome.error is None
    assert schedule.calls == [("register", "03:30")]
    assert save.saved[-1].nightly_enabled is True
    assert save.saved[-1].nightly_time == "03:30"


def test_turning_the_nightly_check_off_removes_the_task() -> None:
    vm, save, schedule = _vm(base=Settings(nightly_enabled=True))
    vm.set_nightly_enabled(False)

    outcome = vm.apply()

    assert outcome.error is None
    assert schedule.calls == [("unregister", "")]
    assert save.saved[-1].nightly_enabled is False


def test_a_change_to_other_settings_leaves_the_task_alone() -> None:
    vm, save, schedule = _vm(base=Settings(nightly_enabled=True, nightly_time="02:00"))
    vm.set_notifications(False)

    outcome = vm.apply()

    assert outcome.changed == ("notifications",)
    assert schedule.calls == []
    assert save.saved[-1].notifications is False


@pytest.mark.parametrize("text", ["25:00", "2:00", "noon", ""])
def test_a_bad_nightly_time_is_refused_and_nothing_changes(text: str) -> None:
    vm, save, schedule = _vm()
    vm.set_nightly_enabled(True)
    vm.set_nightly_time(text)

    outcome = vm.apply()

    assert ERROR_NIGHTLY_TIME in vm.validate()
    assert outcome.error == ERROR_NIGHTLY_TIME
    assert schedule.calls == []
    assert save.saved == []


def test_a_failed_task_change_saves_nothing_so_the_user_can_retry() -> None:
    schedule = FakeSchedule(fail=True)
    vm, save, _ = _vm(schedule=schedule)
    vm.set_nightly_enabled(True)

    outcome = vm.apply()

    assert outcome.error == ERROR_SCHEDULE
    assert save.saved == []


def test_the_dialog_shows_the_nightly_settings_and_saves_the_checkbox(qtbot: QtBot) -> None:
    catalog = english_catalog()
    vm, save, schedule = _vm(base=Settings(nightly_time="04:15"))
    dialog = SettingsDialog(vm, catalog)
    qtbot.addWidget(dialog)
    checkbox = _find_checkbox(dialog, catalog.t("settings.nightly"))
    assert checkbox.isChecked() is False
    assert _nightly_time_field(dialog).text() == "04:15"

    checkbox.setChecked(True)
    _click_ok(dialog)

    assert schedule.calls == [("register", "04:15")]
    assert save.saved[-1].nightly_enabled is True


def _find_checkbox(dialog: Any, text: str) -> QCheckBox:
    for box in dialog.findChildren(QCheckBox):
        if box.text() == text:
            return box
    raise AssertionError(f"no checkbox with the text {text!r}")


def _nightly_time_field(dialog: Any) -> QLineEdit:
    for field in dialog.findChildren(QLineEdit):
        if field.maxLength() == 5:
            return field
    raise AssertionError("no time field for the nightly check")


def _click_ok(dialog: Any) -> None:
    dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Ok).click()
