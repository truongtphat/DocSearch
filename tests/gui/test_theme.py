"""Theme of the desktop app (M8-T01): tokens, stylesheet, font, tray colours, no literals.

The colour-literal scan reads the source files, so it needs no Qt and runs in the default suite.
The Qt tests carry the ``gui`` marker like the other desktop tests.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import FrozenInstanceError, fields
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtCore import QtMsgType, qInstallMessageHandler
from PySide6.QtGui import QFont, QPalette
from PySide6.QtWidgets import QApplication, QFrame, QLineEdit, QPushButton
from pytestqt.qtbot import QtBot

from docsearch.gui import icons
from docsearch.gui.theme import (
    TOKENS,
    Gradient,
    Tokens,
    apply_theme,
    build_palette,
    build_stylesheet,
    qcolor,
)
from docsearch.gui.viewmodels.tray_vm import TrayState

HEX_COLOUR = re.compile(r"#[0-9A-Fa-f]{6}\b")
COLOUR_PATTERNS = (
    HEX_COLOUR,
    re.compile(r"QColor\(\s*\d"),
    re.compile(r"Qt\.GlobalColor\.(?!transparent)"),
)
REPO_ROOT = Path(__file__).resolve().parents[2]
GUI_ROOT = REPO_ROOT / "src" / "docsearch" / "gui"
THEME_DIR = "theme"


def _token_colours(tokens: Tokens) -> set[str]:
    """Every colour value a :class:`Tokens` holds, gradients and chart colours included."""
    values: set[str] = set()
    for field in fields(tokens):
        value = getattr(tokens, field.name)
        if isinstance(value, str):
            values.add(value)
        elif isinstance(value, Gradient):
            values.update((value.start, value.end))
        elif isinstance(value, tuple):
            values.update(item for item in value if isinstance(item, str))
    return values


def _colour_literal_hits(root: Path) -> list[str]:
    """``file:line`` of every colour literal under ``root``, outside the theme package."""
    hits: list[str] = []
    for path in sorted(root.rglob("*.py")):
        relative = path.relative_to(root)
        if relative.parts[0] == THEME_DIR:
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        for number, line in enumerate(lines, start=1):
            if any(pattern.search(line) for pattern in COLOUR_PATTERNS):
                hits.append(f"{path.relative_to(REPO_ROOT).as_posix()}:{number}")
    return hits


@pytest.fixture
def app_style(qtbot: QtBot) -> Iterator[QApplication]:
    """The shared application; its style, palette, font and sheet are put back after the test."""
    app = QApplication.instance()
    assert isinstance(app, QApplication)
    font = QFont(app.font())
    sheet = app.styleSheet()
    style = app.style().name()
    palette = QPalette(app.palette())
    yield app
    app.setStyleSheet(sheet)
    # Setting a style replaces the style object; live widgets then crash, so set it only on change.
    if app.style().name() != style:
        app.setStyle(style)
    app.setPalette(palette)
    app.setFont(font)


@pytest.mark.gui
def test_palette_roles_come_from_tokens(qtbot: QtBot, app_style: QApplication) -> None:
    apply_theme(app_style)
    palette = app_style.palette()
    assert palette.color(QPalette.ColorRole.Window) == qcolor(TOKENS.page)
    assert palette.color(QPalette.ColorRole.Base) == qcolor(TOKENS.card)
    assert palette.color(QPalette.ColorRole.Text) == qcolor(TOKENS.text)
    assert palette.color(QPalette.ColorRole.Highlight) == qcolor(TOKENS.selection)
    assert palette.color(QPalette.ColorRole.Button) == qcolor(TOKENS.card)


def test_build_palette_disabled_text_is_muted() -> None:
    palette = build_palette(TOKENS)
    disabled = palette.color(QPalette.ColorGroup.Disabled, QPalette.ColorRole.WindowText)
    assert disabled == qcolor(TOKENS.muted)


@pytest.mark.gui
def test_apply_theme_uses_fusion(qtbot: QtBot, app_style: QApplication) -> None:
    apply_theme(app_style)
    # With a stylesheet set, Qt answers style() with its own wrapper whose name is empty, so the
    # base style is read with the sheet cleared (the palette and the sheet are set again after).
    app_style.setStyleSheet("")
    assert app_style.style().name().lower() == "fusion"


def test_stylesheet_uses_only_token_colours() -> None:
    allowed = _token_colours(TOKENS)
    used = set(HEX_COLOUR.findall(build_stylesheet(TOKENS)))
    assert used, "the stylesheet should use colours"
    assert used <= allowed, f"colours not in the tokens: {sorted(used - allowed)}"


@pytest.mark.gui
def test_stylesheet_parses_without_qt_warnings(qtbot: QtBot, app_style: QApplication) -> None:
    messages: list[str] = []

    def record(mode: QtMsgType, context: Any, message: str) -> None:
        messages.append(message)

    previous = qInstallMessageHandler(record)
    try:
        apply_theme(app_style)
        card = QFrame()
        card.setProperty("card", True)
        button = QPushButton("OK")
        button.setProperty("primary", True)
        field = QLineEdit()
        for widget in (card, button, field):
            qtbot.addWidget(widget)
            widget.show()
        app_style.processEvents()
    finally:
        qInstallMessageHandler(previous)
    assert not [message for message in messages if "Could not parse" in message]


@pytest.mark.gui
def test_apply_theme_sets_font_family(qtbot: QtBot, app_style: QApplication) -> None:
    apply_theme(app_style)
    assert app_style.font().family() == TOKENS.font_family
    assert app_style.font().pointSize() == TOKENS.font_size_pt
    assert app_style.styleSheet() == build_stylesheet(TOKENS)


def test_no_colour_literals_outside_theme() -> None:
    hits = _colour_literal_hits(GUI_ROOT)
    assert hits == [], "colour literals outside gui/theme/: " + ", ".join(hits)


@pytest.mark.gui
def test_tray_icon_colours_come_from_tokens(qtbot: QtBot) -> None:
    expected = {
        TrayState.IDLE: TOKENS.tray_idle,
        TrayState.WORKING: TOKENS.tray_working,
        TrayState.PAUSED: TOKENS.tray_paused,
        TrayState.PROBLEM: TOKENS.tray_problem,
    }
    assert dict(icons.COLOURS) == expected
    centre_x, centre_y = icons.DOT_CENTRE
    images = []
    for state in TrayState:
        image = icons.state_icon(state).pixmap(icons.ICON_SIZE, icons.ICON_SIZE).toImage()
        drawn = image.pixelColor(centre_x, centre_y).getRgb()[:3]
        assert drawn == qcolor(icons.COLOURS[state]).getRgb()[:3], state
        images.append(image)
    for index, first in enumerate(images):
        for second in images[index + 1 :]:
            assert first != second, "two tray states share one icon"


def test_tokens_cannot_be_changed_at_run_time() -> None:
    with pytest.raises(FrozenInstanceError):
        setattr(TOKENS, "page", "#000000")  # noqa: B010 - a constant attribute set on purpose
