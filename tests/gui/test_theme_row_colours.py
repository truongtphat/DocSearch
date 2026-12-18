"""Row and badge inks follow the active theme at paint time (M14-T03 fix round).

The search rows, the grouped rows, the badges and the log severities used to read TOKENS once at
import, so they kept the light colours in dark mode. They now read the colour when they draw.
"""

from __future__ import annotations

import pytest
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from docsearch.gui.theme import DARK_TOKENS, LIGHT_TOKENS, ThemeController, qcolor
from docsearch.gui.viewmodels.log_rows import LogRow
from docsearch.gui.views.log_table import _colour_of
from docsearch.gui.widgets import row_paint
from docsearch.gui.widgets.row_paint import (
    RowStyles,
    badge_ink,
    folder_colour,
    tag_colour,
    text_colour,
)
from tests.gui.test_theme_dark import theme_app  # noqa: F401 - the shared app fixture


def _app() -> QApplication:
    app = QApplication.instance()
    assert isinstance(app, QApplication)
    return app


@pytest.mark.gui
@pytest.mark.usefixtures("theme_app")
def test_row_inks_read_the_active_theme(qtbot: QtBot) -> None:
    controller = ThemeController(_app(), None, "dark", lambda: "light")
    styles = RowStyles.of(QFont())
    assert styles.plain.color == qcolor(DARK_TOKENS.text)
    assert styles.muted.color == qcolor(DARK_TOKENS.muted)
    assert text_colour() == qcolor(DARK_TOKENS.text)
    assert folder_colour() == qcolor(DARK_TOKENS.muted)
    assert tag_colour() == qcolor(DARK_TOKENS.warning)
    assert badge_ink() == qcolor(DARK_TOKENS.primary_text)
    assert qcolor(DARK_TOKENS.warning) == row_paint.TAG_COLOR

    controller.set_mode("light")
    assert RowStyles.of(QFont()).plain.color == qcolor(LIGHT_TOKENS.text)
    assert tag_colour() == qcolor(LIGHT_TOKENS.warning)
    controller.deleteLater()


@pytest.mark.gui
@pytest.mark.usefixtures("theme_app")
def test_log_severity_colour_follows_the_theme(qtbot: QtBot) -> None:
    controller = ThemeController(_app(), None, "dark", lambda: "light")
    error_row = LogRow(
        time="00:00:00", program="cli", level="ERROR", message="x", severity="error", entry=0
    )
    assert _colour_of(error_row) == DARK_TOKENS.danger
    controller.set_mode("light")
    assert _colour_of(error_row) == LIGHT_TOKENS.danger
    controller.deleteLater()
