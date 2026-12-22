"""The global shortcut in Settings (M14-T12): the key box and its Clear button, the view model's
validation and save, and the change reaching the tray without a restart."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import pytest
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QApplication, QMainWindow, QPushButton, QSystemTrayIcon
from pytestqt.qtbot import QtBot

from docsearch.common.errors import ConfigError
from docsearch.config.loader import load_settings, write_settings
from docsearch.config.settings import Settings
from docsearch.domain.status import StatusReport
from docsearch.gui.i18n import Catalog
from docsearch.gui.tray import DesktopTray
from docsearch.gui.viewmodels.settings_vm import ERROR_HOTKEY, SettingsViewModel
from docsearch.gui.viewmodels.shell_vm import ShellState
from docsearch.gui.views.settings_general import GeneralSection, sequence_to_text, text_to_sequence
from docsearch.services.daemon import DaemonState
from docsearch.services.maintenance import DeleteReport, RebuildEstimate
from tests.gui.search_fakes import english_catalog


class _NoIndexer:
    def start(self) -> None:
        """Not used by the hotkey tests."""

    def stop(self) -> None:
        """Not used by the hotkey tests."""


class _NoMaintenance:
    """The hotkey never touches the index; any call here is a test error."""

    def estimate_rebuild(self, roots: tuple[Path, ...]) -> RebuildEstimate:
        raise AssertionError("the hotkey tests do not estimate the index")

    def rebuild_index(self, roots: tuple[Path, ...]) -> None:
        raise AssertionError("the hotkey tests do not rebuild the index")

    def delete_index(self, roots: tuple[Path, ...]) -> DeleteReport:
        raise AssertionError("the hotkey tests do not delete the index")


class _Saves:
    """Records what the view model saved; ``fail`` makes the save raise like a read-only file."""

    def __init__(self, *, fail: bool = False) -> None:
        self.saved: list[Settings] = []
        self._fail = fail

    def __call__(self, settings: Settings) -> None:
        if self._fail:
            raise ConfigError("cannot write config file")
        self.saved.append(settings)


def _vm(
    *,
    base: Settings | None = None,
    saves: _Saves | None = None,
    on_changed: Callable[[str], None] | None = None,
    catalog: Catalog | None = None,
) -> SettingsViewModel:
    return SettingsViewModel(
        base=Settings() if base is None else base,
        save=saves or _Saves(),
        indexer=_NoIndexer(),
        maintenance=_NoMaintenance(),
        catalog=english_catalog() if catalog is None else catalog,
        on_hotkey_changed=on_changed,
    )


# --- the key box: Qt sequence <-> text --------------------------------------------------------


def test_a_recorded_sequence_becomes_the_text_form() -> None:
    assert sequence_to_text(QKeySequence("Ctrl+Alt+F")) == "Ctrl+Alt+F"


def test_the_windows_key_is_written_as_win() -> None:
    assert sequence_to_text(QKeySequence("Meta+Q")) == "Win+Q"


def test_an_empty_sequence_is_an_empty_text() -> None:
    assert sequence_to_text(QKeySequence()) == ""


def test_a_multi_chord_sequence_keeps_its_comma_so_it_is_refused() -> None:
    assert "," in sequence_to_text(QKeySequence("Ctrl+A, B"))


def test_text_is_shown_back_in_the_box_as_the_same_chord() -> None:
    assert text_to_sequence("Win+Q") == QKeySequence("Meta+Q")


# --- the view model -------------------------------------------------------------------------


def test_an_unusable_shortcut_is_refused_by_apply_and_nothing_is_saved() -> None:
    saves = _Saves()
    vm = _vm(saves=saves)
    vm.set_hotkey("Shift+F")

    outcome = vm.apply()

    assert ERROR_HOTKEY in vm.validate()
    assert outcome.error == ERROR_HOTKEY
    assert saves.saved == []


def test_a_new_shortcut_is_saved_and_reported_to_the_callback() -> None:
    saves = _Saves()
    seen: list[str] = []
    vm = _vm(saves=saves, on_changed=seen.append)
    vm.set_hotkey("Ctrl+Shift+F5")

    outcome = vm.apply()

    assert outcome.error is None
    assert outcome.changed == ("hotkey",)
    assert outcome.restarted is False
    assert saves.saved[0].hotkey == "Ctrl+Shift+F5"
    assert seen == ["Ctrl+Shift+F5"]


def test_an_unchanged_shortcut_does_not_call_the_callback() -> None:
    seen: list[str] = []
    vm = _vm(base=Settings(), on_changed=seen.append)
    vm.set_hotkey("Ctrl+Alt+F")

    assert vm.apply().changed == ()
    assert seen == []


def test_clearing_the_shortcut_saves_an_empty_text() -> None:
    saves = _Saves()
    seen: list[str] = []
    vm = _vm(saves=saves, on_changed=seen.append)
    vm.set_hotkey("")

    assert vm.apply().error is None
    assert saves.saved[0].hotkey == ""
    assert seen == [""]


def test_a_failed_save_does_not_call_the_callback() -> None:
    seen: list[str] = []
    vm = _vm(saves=_Saves(fail=True), on_changed=seen.append)
    vm.set_hotkey("Win+Q")

    assert vm.apply().error is not None
    assert seen == []


def test_the_saved_shortcut_round_trips_through_the_config_file(tmp_path: Path) -> None:
    target = tmp_path / "config.toml"
    vm = _vm(saves=_Saves())
    vm.set_hotkey("Alt+F12")
    write_settings(replace(Settings(), hotkey=vm.hotkey), target)

    assert load_settings(target).hotkey == "Alt+F12"


# --- the Settings (General) line ------------------------------------------------------------


class _Host(QMainWindow):
    """Only a parent for the section; the test keeps it alive with the section."""


def _section(qtbot: QtBot, vm: SettingsViewModel) -> tuple[GeneralSection, QMainWindow]:
    host = _Host()
    qtbot.addWidget(host)
    section = GeneralSection(vm, english_catalog(), host, show=lambda _key: None)
    section.apply_texts()
    return section, host


def _button(section: GeneralSection, text: str) -> QPushButton:
    for button in section.findChildren(QPushButton):
        if button.text() == text:
            return button
    raise AssertionError(f"no button {text!r}")


def test_the_box_shows_the_saved_shortcut_and_no_hint(qtbot: QtBot) -> None:
    vm = _vm(base=replace(Settings(), hotkey="Ctrl+Alt+F"))
    section, _host = _section(qtbot, vm)

    section.reload_values()

    assert section._hotkey.keySequence() == QKeySequence("Ctrl+Alt+F")
    assert section._hotkey_hint.text() == ""


def test_recording_a_key_in_the_box_sets_the_view_model(qtbot: QtBot) -> None:
    vm = _vm()
    section, _host = _section(qtbot, vm)

    section._hotkey.setKeySequence(QKeySequence("Ctrl+Shift+F5"))

    assert vm.hotkey == "Ctrl+Shift+F5"


def test_the_clear_button_empties_the_box_and_shows_the_no_shortcut_hint(qtbot: QtBot) -> None:
    vm = _vm(base=replace(Settings(), hotkey="Ctrl+Alt+F"))
    section, _host = _section(qtbot, vm)
    section.reload_values()

    _button(section, english_catalog().t("settings.hotkey_clear")).click()

    assert vm.hotkey == ""
    assert section._hotkey.keySequence().isEmpty()
    assert section._hotkey_hint.text() == english_catalog().t("settings.hotkey_none")


# --- the change reaches the tray without a restart -------------------------------------------


class _Registrar:
    """Records what the tray asks the system to register; every key is free."""

    def __init__(self) -> None:
        self.active: tuple[int, int] | None = None

    def register(self, modifiers: int, vk: int, callback: Callable[[], None]) -> bool:
        self.active = (modifiers, vk)
        return True

    def unregister(self) -> None:
        self.active = None

    def handle(self, message: int) -> bool:
        return False


class _TrayShell:
    @property
    def state(self) -> ShellState:
        return ShellState(status=StatusReport(indexed=False), daemon=DaemonState.STOPPED)

    def pause_ocr(self) -> None:
        """Not used here."""

    def resume_ocr(self) -> None:
        """Not used here."""

    def update_now(self) -> None:
        """Not used here."""

    def stop_indexer(self) -> None:
        """Not used here."""


@pytest.fixture
def no_system_tray(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(QSystemTrayIcon, "isSystemTrayAvailable", staticmethod(lambda: False))


def test_a_saved_change_re_registers_the_shortcut_without_a_restart(
    qtbot: QtBot, no_system_tray: None
) -> None:
    window = _Host()
    qtbot.addWidget(window)
    registrar = _Registrar()
    app = QApplication.instance()
    assert isinstance(app, QApplication)
    tray = DesktopTray(window, _TrayShell(), english_catalog())
    tray.install_hotkey(registrar, app)
    vm = _vm(on_changed=tray.set_hotkey)
    vm.set_hotkey("Ctrl+Shift+F5")

    vm.apply()

    assert registrar.active == (0x4006, 0x74)
    tray.remove_hotkey()


def test_a_saved_shortcut_typed_in_lower_case_is_shown_and_kept_by_reload(
    qtbot: QtBot, tmp_path: Path
) -> None:
    """A file with "win+q" loads as "Win+Q"; opening Settings (reload_values) keeps that text."""
    target = tmp_path / "config.toml"
    target.write_text('hotkey = "win+q"\n', encoding="utf-8")
    vm = _vm(base=load_settings(target))
    section, _host = _section(qtbot, vm)

    section.reload_values()

    assert vm.hotkey == "Win+Q"
    assert sequence_to_text(section._hotkey.keySequence()) == "Win+Q"
    assert section._hotkey_hint.text() == ""
