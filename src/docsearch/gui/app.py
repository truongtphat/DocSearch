"""Desktop app entry point (``docsearch-gui``, M5-T01).

``main`` creates the ``QApplication`` (never at import time), builds the GUI container, shows the
first-run wizard when it is needed (M5-T08), shows the main window (the search window since
M5-T03) and starts the indexer process. The Settings tab of the window holds the settings
(M14-T05); the AI agents badge opens it on the agents section.
The tray icon, the Ctrl+Alt+F hotkey and close-to-tray are set up here (M5-T09). Quit keeps the
indexer running; only "Quit and stop indexing" in the tray menu stops it.
"""

from __future__ import annotations

import logging
import os
import sys
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QThreadPool
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication, QWidget

from docsearch.common.errors import ConfigError
from docsearch.common.hotkey_text import normalised_hotkey
from docsearch.common.logging import log_uncaught_errors, setup_logging
from docsearch.common.paths import logs_dir
from docsearch.config.loader import load_settings
from docsearch.config.settings import Settings
from docsearch.gui.container import (
    GuiContainer,
    build_archives_view_model,
    build_gui_container,
    build_indexer,
    build_settings_view_model,
    build_tray_view_model,
)
from docsearch.gui.help import UserGuide
from docsearch.gui.icons import app_icon
from docsearch.gui.standard_folders import standard_folders
from docsearch.gui.theme import (
    FontFamilies,
    ThemeController,
    apply_theme,
    apply_theme_fonts,
    load_fonts,
)
from docsearch.gui.tray import DesktopTray
from docsearch.gui.viewmodels.wizard_vm import WizardViewModel, needs_wizard
from docsearch.gui.views.archives_dialog import ArchivesDialog
from docsearch.gui.views.log_bundle_dialog import LogBundleDialog
from docsearch.gui.views.main_window import MainWindow
from docsearch.gui.views.wizard import FirstRunWizard
from docsearch.platform.app_mode import windows_app_mode
from docsearch.platform.hotkey import HotkeyRegistrar, default_registrar
from docsearch.services.diagnostics import log_start
from docsearch.services.metrics import build_metrics_sampler
from docsearch.services.status import default_index_exists

log = logging.getLogger("docsearch.gui")

ENV_CONFIG = "DOCSEARCH_CONFIG"
# Hidden flag of the packaged app: build the main window offscreen and exit (M6-T09).
SMOKE_FLAG = "--smoke"
# Flag of the sign-in autostart entry: start in the tray, window hidden (M6-T10).
TRAY_FLAG = "--tray"
QT_PLATFORM_ENV = "QT_QPA_PLATFORM"
SMOKE_PLATFORM = "offscreen"
SMOKE_POOL_WAIT_MS = 10_000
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
    """Show the wizard when no folder or no index exists; it saves and starts the indexer.

    The wizard is deleted once it has closed: a QWizard still alive when the theme changes is an
    access violation in Qt (M14-T12).
    """
    if not needs_wizard(settings, default_index_exists()):
        return
    vm = WizardViewModel(
        base=settings,
        save=gui.save,
        indexer=gui.indexer,
        catalog=gui.catalog,
        suggested=standard_folders(),
    )
    wizard = FirstRunWizard(vm, gui.catalog)
    wizard.exec()
    wizard.deleteLater()


def _open_archives(parent: QWidget, gui: GuiContainer) -> None:
    """Show the Extract archives dialog; it plans in the background (M9-T10)."""
    vm = build_archives_view_model(gui)
    ArchivesDialog(vm, gui.catalog, parent).exec()


def _open_log_bundle(parent: QWidget, gui: GuiContainer) -> None:
    """Show the Save logs for support dialog of the Log tab (M13-T23)."""
    LogBundleDialog(gui.log_bundle, gui.catalog, parent).exec()


def _make_window(
    gui: GuiContainer,
    on_problems_opened: Callable[[], None],
    on_hotkey_changed: Callable[[str], None] | None = None,
    hide_window: Callable[[], None] | None = None,
    on_theme_changed: Callable[[str], None] | None = None,
) -> MainWindow:
    """The main window wired to the GUI container (M14-T12: the shortcut and Esc hooks; M14-T16:
    the theme hook, which restyles the app when the settings are saved)."""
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
        overview=gui.overview,
        folders=gui.folders,
        on_problems_opened=on_problems_opened,
        on_help=UserGuide(catalog=gui.catalog, actions=gui.actions).open,
        open_archives=lambda parent: _open_archives(parent, gui),
        advanced_open=gui.advanced_open,
        remember_advanced_open=gui.remember_advanced_open,
        folder_pane=gui.folder_pane,
        agents=gui.agents,
        invoices=gui.invoices,
        contracts=gui.contracts,
        passage=gui.passage,
        invoice_passage=gui.invoice_passage,
        log=gui.log,
        on_save_logs=lambda: _open_log_bundle(window, gui),
        settings_factory=lambda: build_settings_view_model(
            gui, on_hotkey_changed, on_theme_changed=on_theme_changed
        ),
        hotkey_text=normalised_hotkey(gui.container.settings.hotkey),
        hide_window=hide_window,
    )
    window.top_bar.badge_clicked.connect(lambda: window.open_settings("agents"))
    return window


def run_smoke(config_file: Path | None = None) -> int:
    """Build the main window offscreen, then exit (the ``--smoke`` flag, M6-T09).

    Used by ``scripts/build.ps1`` on the packaged app. It shows no wizard, starts no indexer
    and changes no settings. Returns ``EXIT_OK`` when the window was built and shown.
    """
    os.environ.setdefault(QT_PLATFORM_ENV, SMOKE_PLATFORM)
    try:
        settings = load_settings(config_file)
    except ConfigError as exc:
        sys.stderr.write(f"{exc}\n")
        return EXIT_CONFIG
    app = _application()
    fonts = _load_app_fonts()
    apply_theme(app)
    apply_theme_fonts(app, fonts)
    app.setWindowIcon(app_icon())
    _start_theme(app, fonts, settings)
    gui = build_gui_container(settings, config_file=config_file, indexer=build_indexer())
    window = _make_window(gui, on_problems_opened=_nothing)
    window.show()
    # Let the start-up jobs finish and deliver their results before the window is closed.
    QThreadPool.globalInstance().waitForDone(SMOKE_POOL_WAIT_MS)
    app.processEvents()
    window.close()
    app.processEvents()
    return EXIT_OK


def _start_theme(app: QApplication, fonts: FontFamilies, settings: Settings) -> ThemeController:
    """Apply the ``theme`` setting (M14-T03); the controller is a child of ``app``."""
    return ThemeController(app, fonts, settings.theme, windows_app_mode)


def _theme_hook(theme: ThemeController) -> Callable[[str], None]:
    """The Settings tab's theme hook: on Save, on the UI thread, the app restyles at once."""

    def changed(mode: str) -> None:
        theme.set_mode(mode)

    return changed


def _load_app_fonts() -> FontFamilies:
    """Register the bundled fonts once, before the theme (M14-T01). Never raises.

    The returned families are passed to :func:`apply_theme` (M14-T02).
    """
    return load_fonts(QFontDatabase())


def _write_error(text: str) -> None:
    """Write to stderr when there is one (the packaged desktop program has no console)."""
    if sys.stderr is not None:
        sys.stderr.write(text)


def _nothing() -> None:
    """The problems hook of the smoke window: there is no tray."""


def _start_hotkey(tray: DesktopTray, window: MainWindow, app: QApplication) -> HotkeyRegistrar:
    """Register the saved shortcut, show it in the footer and unregister it on quit (M14-T12)."""
    registrar = default_registrar()
    tray.install_hotkey(registrar, app)
    window.set_hotkey_text(tray.active_hotkey())
    app.aboutToQuit.connect(registrar.unregister)
    return registrar


def start_hidden(argv: list[str], tray_available: bool) -> bool:
    """True when the window stays hidden at start: ``--tray`` was given and a tray icon exists."""
    return TRAY_FLAG in argv and tray_available


def main() -> int:
    """Run the desktop app until its last window closes. Returns the process exit code."""
    if SMOKE_FLAG in sys.argv[1:]:
        return run_smoke(_config_path())
    setup_logging(logs_dir())
    log_uncaught_errors()
    config_file = _config_path()
    try:
        settings = load_settings(config_file)
    except ConfigError as exc:
        log.error("settings cannot be read: %s", exc)
        _write_error(f"{exc}\n")
        return EXIT_CONFIG
    app = _application()
    fonts = _load_app_fonts()
    apply_theme(app)
    apply_theme_fonts(app, fonts)
    app.setWindowIcon(app_icon())
    theme = _start_theme(app, fonts, settings)
    indexer = build_indexer()
    gui = build_gui_container(settings, config_file=config_file, indexer=indexer)
    _run_first_run_wizard(settings, gui)
    try:
        settings = gui.load()
    except ConfigError as exc:
        log.error("settings cannot be read: %s", exc)
        _write_error(f"{exc}\n")
        return EXIT_CONFIG
    log_start("desktop app", settings, config_file)
    if settings != gui.container.settings:
        gui = build_gui_container(settings, config_file=config_file, indexer=indexer)

    def _mark_problems_seen() -> None:
        # tray_vm is bound below; the call happens only once the window is in use.
        tray_vm.mark_problems_seen()

    def _hotkey_changed(text: str) -> None:
        # tray and window are bound below; the Settings window calls this only once they exist.
        tray.set_hotkey(text)
        window.set_hotkey_text(tray.active_hotkey())

    def _hide_window() -> None:
        # Esc in an empty search box: the tray is bound below, before any key can reach it.
        tray.hide_window()

    window = _make_window(
        gui, _mark_problems_seen, _hotkey_changed, _hide_window, _theme_hook(theme)
    )
    tray = DesktopTray(window, gui.shell, gui.catalog, hotkey_text=lambda: settings.hotkey)
    tray_vm = build_tray_view_model(gui, tray)
    if tray.available:
        tray.follow(tray_vm)
    registrar = _start_hotkey(tray, window, app)
    if not start_hidden(sys.argv[1:], tray.available):
        window.show()
    gui.shell.start_indexer()
    # The app's own memory and CPU; the indexer it starts logs its own (M10-T07).
    metrics = build_metrics_sampler("desktop-app", include_children=False)
    metrics.start()
    try:
        return app.exec()
    finally:
        metrics.stop()
        registrar.unregister()
