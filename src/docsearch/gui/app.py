"""Desktop app entry point (``docsearch-gui``, M5-T01).

``main`` creates the ``QApplication`` (never at import time), builds the GUI container, shows
the main window (the search window since M5-T03) and starts the indexer process. The indexer is
stopped when the app quits.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from docsearch.common.errors import ConfigError
from docsearch.config.loader import load_settings
from docsearch.gui.container import build_gui_container
from docsearch.gui.views.main_window import MainWindow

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


def main() -> int:
    """Run the desktop app until its last window closes. Returns the process exit code."""
    try:
        settings = load_settings(_config_path())
    except ConfigError as exc:
        sys.stderr.write(f"{exc}\n")
        return EXIT_CONFIG
    app = _application()
    gui = build_gui_container(settings)
    window = MainWindow(
        gui.search,
        gui.shell,
        gui.catalog,
        preview=gui.preview,
        actions=gui.actions,
        saved=gui.saved,
        activity=gui.activity,
        problems=gui.problems,
    )
    app.aboutToQuit.connect(gui.shell.stop_indexer)
    window.show()
    gui.shell.start_indexer()
    return app.exec()
