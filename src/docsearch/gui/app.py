"""Desktop app entry point (``docsearch-gui``, M5-T01).

``main`` creates the ``QApplication`` (never at import time), builds the GUI container, shows the
first-run wizard when it is needed (M5-T08), shows the main window (the search window since
M5-T03) and starts the indexer process. The Settings menu opens the settings window (M5-T08).
The tray icon, the Ctrl+Alt+F hotkey and close-to-tray are set up here (M5-T09). Quit keeps the
indexer running; only "Quit and stop indexing" in the tray menu stops it.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from docsearch.common.errors import ConfigError
from docsearch.config.loader import load_settings
from docsearch.config.settings import Settings
from docsearch.gui.container import (
    GuiContainer,
    build_gui_container,
    build_indexer,
    build_settings_view_model,
    build_tray_view_model,
)
from docsearch.gui.tray import DesktopTray
from docsearch.gui.viewmodels.wizard_vm import WizardViewModel, needs_wizard
from docsearch.gui.views.main_window import MainWindow
from docsearch.gui.views.settings import SettingsDialog, add_settings_menu
from docsearch.gui.views.wizard import FirstRunWizard
from docsearch.platform.hotkey import default_registrar
from docsearch.services.status import default_index_exists

ENV_CONFIG = "DOCSEARCH_CONFIG"
EXIT_OK = 0
EXIT_CONFIG = 3  # the same value as the CLI's ExitCode.CONFIG


def _config_path() -> Path | None:
    chosen = os.environ.get(ENV_CONFIG)
    return Path(chosen) if chosen else None


def _application() -> QApplication:
    existing = QApplication.instance()
    if isinstance(existing, QApplication):
        return existing
    return QApplication(sys.argv)


def _run_first_run_wizard(settings: Settings, gui: GuiContainer) -> None:
    """Show the wizard when no folder or no index exists; it saves and starts the indexer."""
    if not needs_wizard(settings, default_index_exists()):
        return
    vm = WizardViewModel(base=settings, save=gui.save, indexer=gui.indexer)
    FirstRunWizard(vm, gui.catalog).exec()


def _open_settings(window: MainWindow, gui: GuiContainer) -> None:
    """Show the settings window, built from the config file as it is now."""
    vm = build_settings_view_model(gui)
    SettingsDialog(vm, gui.catalog, window).exec()


def main() -> int:
    """Run the desktop app until its last window closes. Returns the process exit code."""
    config_file = _config_path()
    try:
        settings = load_settings(config_file)
    except ConfigError as exc:
        sys.stderr.write(f"{exc}\n")
        return EXIT_CONFIG
    app = _application()
    indexer = build_indexer()
    gui = build_gui_container(settings, config_file=config_file, indexer=indexer)
    _run_first_run_wizard(settings, gui)
    try:
        settings = gui.load()
    except ConfigError as exc:
        sys.stderr.write(f"{exc}\n")
        return EXIT_CONFIG
    if settings != gui.container.settings:
        gui = build_gui_container(settings, config_file=config_file, indexer=indexer)
    window = MainWindow(
        gui.search,
        gui.shell,
        gui.catalog,
        preview=gui.preview,
        actions=gui.actions,
        saved=gui.saved,
        activity=gui.activity,
        problems=gui.problems,
        summary=gui.summary,
        # tray_vm is bound below; the lambda defers the lookup until the window is used.
        on_problems_opened=lambda: tray_vm.mark_problems_seen(),  # noqa: PLW0108 - late binding
    )
    add_settings_menu(window, gui.catalog, lambda: _open_settings(window, gui))
    tray = DesktopTray(window, gui.shell, gui.catalog)
    tray_vm = build_tray_view_model(gui, tray)
    if tray.available:
        tray.follow(tray_vm)
    registrar = default_registrar()
    tray.install_hotkey(registrar, app)
    app.aboutToQuit.connect(registrar.unregister)
    window.show()
    gui.shell.start_indexer()
    try:
        return app.exec()
    finally:
        registrar.unregister()
