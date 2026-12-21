"""Feature baseline, part 6 (M14-T23): archives plan, first-run wizard, tray and hotkey.

The archives plan runs the real archive service on a fictional ZIP folder; the wizard writes a real
config file; the hot key uses a fake registrar, so no global key is taken. Features are reached
through ``baseline_locators``.
"""

from __future__ import annotations

import json
import zipfile
from datetime import UTC, datetime
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication, QMainWindow, QSystemTrayIcon
from pytestqt.qtbot import QtBot
from typer.testing import CliRunner

from docsearch.cli.app import app
from docsearch.config.loader import load_settings, write_settings
from docsearch.config.settings import Settings
from docsearch.domain.enums import RunKind
from docsearch.domain.models import RunSummary
from docsearch.domain.status import OcrProgress, StatusReport
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.archives_vm import ArchivesStage
from docsearch.gui.viewmodels.shell_vm import ShellState
from docsearch.gui.viewmodels.tray_vm import TrayState
from docsearch.services.alerts import AlertState
from docsearch.services.daemon import DaemonState
from tests.gui.baseline_locators import locate
from tests.gui.search_fakes import (
    english_catalog,
)

pytestmark = pytest.mark.gui


pytestmark = pytest.mark.gui


build_gui_container = locate("gui_container")


build_archives_view_model = locate("archives_build")


WizardViewModel = locate("wizard_vm")


needs_wizard = locate("wizard_needed")


TrayWidget = locate("tray_widget")


MENU_TEXT_KEYS = locate("tray_menu_keys")


HOTKEY_KEY = locate("hotkey_key")


HOTKEY_MODIFIERS = locate("hotkey_modifiers")


tray_notices = locate("tray_notices")


WAIT_MS = 10_000


NOTIFY_FINISHED = "notify.finished"
NOW = datetime(2026, 12, 18, 9, 0, tzinfo=UTC)
# "pause" is not in the map: its text is Pause or Resume, set by the tray from the shell state.


EXPECTED_MENU = {"open", "update", "quit", "quit_stop"}


# --- settings ------------------------------------------------------------------------------


def _write_archive_folder(folder: Path) -> Path:
    """One fictional ZIP with two entries; nothing is extracted by planning."""
    folder.mkdir(parents=True)
    with zipfile.ZipFile(folder / "alpha.zip", "w") as archive:
        archive.writestr("notes/alpha.txt", "synthetic alpha text")
        archive.writestr("beta.txt", "synthetic beta text")
    return folder


def test_archives_plan_matches_the_cli(qtbot: QtBot, tmp_path: Path) -> None:
    gui_folder = _write_archive_folder(tmp_path / "gui-docs")
    cli_folder = _write_archive_folder(tmp_path / "cli-docs")
    config_file = tmp_path / "config.toml"
    settings = Settings(roots=(gui_folder,), ui_language="en")
    write_settings(settings, config_file)
    gui = build_gui_container(settings, config_file=config_file)
    vm = build_archives_view_model(gui)
    vm.start_plan()
    qtbot.waitUntil(lambda: vm.stage is ArchivesStage.READY, timeout=WAIT_MS)

    assert vm.plan is not None
    gui_counts = {action.value: count for action, count in vm.plan.counts_by_action().items()}
    assert sum(gui_counts.values()) > 0, "the ZIP is in the plan"

    result = CliRunner().invoke(app, ["--json", "extract-archives", "--yes", str(cli_folder)])
    cli_counts = json.loads(result.stdout)["plan"]["counts"]
    assert gui_counts == cli_counts


# --- wizard --------------------------------------------------------------------------------


class StartLog:
    """Counts the indexer starts the wizard asks for."""

    def __init__(self) -> None:
        self.starts = 0

    def start(self) -> None:
        self.starts += 1

    def stop(self) -> None:
        raise AssertionError("the wizard does not stop the indexer")


def test_wizard_writes_the_folders_and_starts(tmp_path: Path) -> None:
    config = tmp_path / "config.toml"
    documents = tmp_path / "Documents"
    desktop = tmp_path / "Desktop"
    documents.mkdir()
    desktop.mkdir()
    assert needs_wizard(Settings(), index_exists=False) is True

    indexer = StartLog()
    vm = WizardViewModel(
        base=Settings(ui_language="en"),
        save=lambda settings: write_settings(settings, config),
        indexer=indexer,
    )
    assert vm.can_finish is False
    assert vm.add(documents) is None
    assert vm.add(desktop) is None

    assert vm.finish() is True

    saved = load_settings(config)
    assert saved.roots == (documents, desktop)
    assert indexer.starts == 1
    assert needs_wizard(saved, index_exists=True) is False


# --- tray and hotkey -----------------------------------------------------------------------


class FakeRegistrar:
    """Records the hot key registration; ``accept`` decides whether the key is free."""

    def __init__(self, *, accept: bool) -> None:
        self.accept = accept
        self.registered: list[tuple[int, int]] = []

    def register(self, modifiers: int, vk: int, callback: object) -> bool:
        self.registered.append((modifiers, vk))
        return self.accept

    def unregister(self) -> None:
        self.registered.clear()

    def handle(self, message: int) -> bool:
        return False


class TrayShellStub:
    """What the tray asks of the shell: the state and the three controls."""

    def __init__(self) -> None:
        self.state = ShellState(status=StatusReport(indexed=True), daemon=DaemonState.STOPPED)

    def pause_ocr(self) -> None:
        return None

    def resume_ocr(self) -> None:
        return None

    def update_now(self) -> None:
        return None

    def stop_indexer(self) -> None:
        return None


class TrayHost(QMainWindow):
    """A plain main window with the hook the tray calls (``show_search``)."""

    def __init__(self) -> None:
        super().__init__()
        self.search_shown = 0

    def show_search(self) -> None:
        self.search_shown += 1


def test_tray_menu_hotkey_and_completion_notice(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(QSystemTrayIcon, "isSystemTrayAvailable", staticmethod(lambda: True))
    catalog: Catalog = english_catalog()
    window = TrayHost()
    qtbot.addWidget(window)
    tray = TrayWidget(window, TrayShellStub(), catalog)

    assert tray.available is True
    assert set(MENU_TEXT_KEYS) == EXPECTED_MENU
    assert all(catalog.t(key) for key in MENU_TEXT_KEYS.values())
    assert catalog.t("control.pause") and catalog.t("control.resume")

    registrar = FakeRegistrar(accept=True)
    assert tray.install_hotkey(registrar, QApplication.instance()) is True
    assert registrar.registered == [(HOTKEY_MODIFIERS, HOTKEY_KEY)]

    taken = FakeRegistrar(accept=False)
    assert tray.install_hotkey(taken, QApplication.instance()) is False
    assert window.statusBar().currentMessage() != ""
    tray.remove_hotkey()

    run = RunSummary(
        kind=RunKind.NIGHTLY,
        started=NOW,
        finished=NOW,
        new=2,
        changed=1,
        deleted=0,
        failed=0,
    )
    notices = tray_notices(
        TrayState.WORKING,
        TrayState.IDLE,
        StatusReport(indexed=True, last_run=run, ocr=OcrProgress(total=0, done=0)),
        AlertState(),
    )
    assert [notice.body_key for notice in notices] == [NOTIFY_FINISHED]
    assert notices[0].params == {"new": "2", "changed": "1", "deleted": "0"}


# --- invoices ------------------------------------------------------------------------------
