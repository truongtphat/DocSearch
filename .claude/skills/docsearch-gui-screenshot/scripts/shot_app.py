"""The Qt application, the theme and the quiet logs of the screenshot tool (M14-T20 split).

The start-up order is the app's: the base style, the bundled fonts, then the theme controller.
Dark mode forces the Qt colour scheme before any widget exists. Nothing here reads a user file.
"""

from __future__ import annotations

import logging
import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication

from docsearch.config.settings import Settings
from docsearch.gui.theme import (
    ThemeController,
    apply_theme,
    apply_theme_fonts,
    load_fonts,
)
from docsearch.platform.app_mode import windows_app_mode


def _quiet_library_logs() -> None:
    """Stop the ``docsearch`` log lines: they carry temp paths, and the corrupt file is expected.

    The indexer warns about the corrupt sample file on every run; the warning would print a path
    inside the temp folder, which this tool never shows. The failure itself is still in the index.
    """
    logging.getLogger("docsearch").setLevel(logging.CRITICAL)


def _nothing() -> None:
    """The problems hook of the screenshot window: there is no tray."""


def _application(dark: bool) -> QApplication:
    """The one Qt application; in dark mode the colour scheme is forced before any widget."""
    app = QApplication.instance()
    if not isinstance(app, QApplication):
        app = QApplication(sys.argv[:1])
    if dark:
        app.styleHints().setColorScheme(Qt.ColorScheme.Dark)
    return app


def apply_app_theme(app: QApplication, settings: Settings) -> ThemeController:
    """The start-up order of the app: base style, bundled fonts, then the theme (M14-T01/T03)."""
    apply_theme(app)
    fonts = load_fonts(QFontDatabase())
    apply_theme_fonts(app, fonts)
    return ThemeController(app, fonts, settings.theme, windows_app_mode)
