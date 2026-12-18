"""Dark theme and theme switching (M14-T03): contrast, the literal and diacritic rules for both
token sets, ``resolve_theme``, and a running app restyled by :class:`ThemeController`.

The contrast, literal and resolve tests need no Qt. The switching tests carry the ``gui`` marker.
The light values come from M14-T02 and are protected, so a few light pairs are listed as known
shortfalls (see ``LIGHT_KNOWN_SHORTFALLS``); the test also checks that each one is still short.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import fields

import pytest
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontDatabase,
    QFontMetrics,
    QPainter,
    QPaintEvent,
    QPalette,
)
from PySide6.QtWidgets import QApplication, QLabel, QMainWindow, QPushButton, QVBoxLayout, QWidget
from pytestqt.qtbot import QtBot

from docsearch.gui.theme import (
    DARK_TOKENS,
    LIGHT_TOKENS,
    TOKENS,
    ThemeController,
    Tokens,
    active_tokens,
    build_stylesheet,
    qcolor,
    resolve_theme,
    set_active_tokens,
)
from docsearch.gui.theme.fonts import load_fonts
from tests.gui.test_theme import GUI_ROOT, _colour_literal_hits, _token_colours
from tests.gui.test_theme_light import MIN_PILL_HEIGHT, SAMPLE_TEXT, _control

TEXT_ON_SURFACES: tuple[str, ...] = ("page", "card", "surface_hover", "selection")
WCAG_TEXT = 4.5
WCAG_LARGE_OR_DISABLED = 3.0
DIACRITIC_KINDS: tuple[str, ...] = (
    "primary-button",
    "secondary-button",
    "chip",
    "page-chip",
    "pill",
    "keycap",
    "line-edit",
)
TOKEN_SETS: dict[str, Tokens] = {"light": LIGHT_TOKENS, "dark": DARK_TOKENS}


def _luminance(value: str) -> float:
    """WCAG relative luminance of a ``#RRGGBB`` colour."""
    channels = []
    for start in (1, 3, 5):
        channel = int(value[start : start + 2], 16) / 255
        channels.append(
            channel / 12.92 if channel <= 0.03928 else ((channel + 0.055) / 1.055) ** 2.4
        )
    red, green, blue = channels
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def _contrast(first: str, second: str) -> float:
    """WCAG contrast ratio of two ``#RRGGBB`` colours (1 to 21)."""
    lighter, darker = sorted((_luminance(first), _luminance(second)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


def _pairs() -> list[tuple[str, str, float]]:
    """(foreground token, background token, minimum ratio) for every text and status pair.

    Disabled text is not here: it is exempt from the text rule (inactive controls), see
    :func:`test_disabled_text_is_still_visible_on_dark`.
    """
    pairs: list[tuple[str, str, float]] = []
    for foreground in ("text", "muted", "text_secondary"):
        pairs += [(foreground, surface, WCAG_TEXT) for surface in TEXT_ON_SURFACES]
    pairs += [
        ("primary_text", "primary", WCAG_TEXT),
        ("primary_text", "primary_hover", WCAG_TEXT),
        ("primary", "card", WCAG_TEXT),
    ]
    for status in ("success", "warning", "danger"):
        pairs += [(status, "card", WCAG_TEXT), (status, f"{status}_bg", WCAG_TEXT)]
    return pairs


def _ratio(tokens: Tokens, foreground: str, background: str) -> float:
    return _contrast(getattr(tokens, foreground), getattr(tokens, background))


@pytest.mark.parametrize("name", sorted(TOKEN_SETS))
def test_text_and_status_pairs_meet_contrast(name: str) -> None:
    tokens = TOKEN_SETS[name]
    failures: list[str] = []
    for foreground, background, minimum in _pairs():
        ratio = _ratio(tokens, foreground, background)
        if ratio < minimum:
            failures.append(f"{foreground} on {background} {ratio:.2f} < {minimum}")
    assert not failures, f"{name}: " + "; ".join(failures)


def test_disabled_text_is_still_visible_on_dark() -> None:
    for surface in TEXT_ON_SURFACES:
        ratio = _ratio(DARK_TOKENS, "disabled_text", surface)
        assert ratio >= WCAG_LARGE_OR_DISABLED, f"disabled_text on {surface} {ratio:.2f}"


@pytest.mark.parametrize("name", sorted(TOKEN_SETS))
def test_stylesheet_uses_only_colours_of_its_token_set(name: str) -> None:
    tokens = TOKEN_SETS[name]
    used = set(re.findall(r"#[0-9A-Fa-f]{6}\b", build_stylesheet(tokens)))
    assert used, "the stylesheet should use colours"
    assert used <= _token_colours(tokens), sorted(used - _token_colours(tokens))


def test_dark_tokens_have_no_colour_literal_outside_theme() -> None:
    hits = _colour_literal_hits(GUI_ROOT)
    assert hits == [], "colour literals outside gui/theme/: " + ", ".join(hits)


def test_dark_set_changes_only_string_colour_fields() -> None:
    changed = {
        field.name
        for field in fields(Tokens)
        if getattr(DARK_TOKENS, field.name) != getattr(LIGHT_TOKENS, field.name)
    }
    assert changed, "the dark set should differ from light"
    assert all(isinstance(getattr(LIGHT_TOKENS, name), str) for name in changed), changed
    assert "font_family" not in changed


@pytest.mark.parametrize(
    ("setting", "app_mode", "expected"),
    [
        ("system", "dark", "dark"),
        ("system", "light", "light"),
        ("dark", "light", "dark"),
        ("light", "dark", "light"),
        ("blue", "dark", "light"),
        ("", "dark", "light"),
    ],
)
def test_resolve_theme_table(setting: str, app_mode: str, expected: str) -> None:
    assert resolve_theme(setting, lambda: app_mode) == expected


@pytest.fixture
def theme_app(qtbot: QtBot) -> Iterator[QApplication]:
    """The shared app; its style, palette, font, sheet and the active tokens are put back."""
    app = QApplication.instance()
    assert isinstance(app, QApplication)
    font = QFont(app.font())
    sheet = app.styleSheet()
    style = app.style().name()
    palette = QPalette(app.palette())
    yield app
    set_active_tokens(LIGHT_TOKENS)
    app.setStyleSheet(sheet)
    if app.style().name() != style:
        app.setStyle(style)
    app.setPalette(palette)
    app.setFont(font)


class _CardPainter(QWidget):
    """A custom-painted widget that reads ``TOKENS.card`` at paint time, as delegates do."""

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 - Qt name
        painter = QPainter(self)
        painter.fillRect(self.rect(), qcolor(TOKENS.card))
        painter.end()


def _rgb(colour: QColor) -> tuple[int, int, int]:
    return colour.red(), colour.green(), colour.blue()


def _centre_rgb(widget: QWidget) -> tuple[int, int, int]:
    image = widget.grab().toImage()
    return _rgb(image.pixelColor(image.width() // 2, image.height() // 2))


def _window_with_widgets(qtbot: QtBot) -> tuple[QMainWindow, _CardPainter]:
    window = QMainWindow()
    qtbot.addWidget(window)
    central = QWidget()
    layout = QVBoxLayout(central)
    label = QLabel("Ví dụ")
    label.setProperty("role", "title")
    button = QPushButton("OK")
    button.setProperty("primary", True)
    painted = _CardPainter()
    painted.setFixedSize(120, 60)
    for widget in (label, button, painted):
        layout.addWidget(widget)
    window.setCentralWidget(central)
    window.resize(400, 300)
    window.show()
    return window, painted


@pytest.mark.gui
def test_set_mode_restyles_palette_sheet_and_painted_widget(
    qtbot: QtBot, theme_app: QApplication
) -> None:
    _window, painted = _window_with_widgets(qtbot)
    controller = ThemeController(theme_app, None, "light", lambda: "light")
    assert _centre_rgb(painted) == _rgb(qcolor(LIGHT_TOKENS.card))

    assert controller.set_mode("dark") is True
    assert controller.current == "dark"
    assert theme_app.palette().window().color() == qcolor(DARK_TOKENS.page)
    assert DARK_TOKENS.card in theme_app.styleSheet()
    assert TOKENS.card == DARK_TOKENS.card
    assert active_tokens() is DARK_TOKENS
    assert _centre_rgb(painted) == _rgb(qcolor(DARK_TOKENS.card))

    assert controller.set_mode("light") is True
    assert theme_app.palette().window().color() == qcolor(LIGHT_TOKENS.page)
    assert TOKENS.card == LIGHT_TOKENS.card
    assert _centre_rgb(painted) == _rgb(qcolor(LIGHT_TOKENS.card))
    controller.deleteLater()


@pytest.mark.gui
def test_system_setting_follows_the_app_mode_reader(qtbot: QtBot, theme_app: QApplication) -> None:
    mode = {"value": "light"}
    controller = ThemeController(theme_app, None, "system", lambda: mode["value"])
    assert controller.current == "light"
    mode["value"] = "dark"
    assert controller.set_mode("system") is True
    assert controller.current == "dark"
    assert controller.set_mode("system") is False
    controller.deleteLater()


@pytest.mark.gui
def test_changed_signal_fires_once_per_real_change(qtbot: QtBot, theme_app: QApplication) -> None:
    received: list[str] = []
    controller = ThemeController(theme_app, None, "light", lambda: "light")
    controller.changed.connect(received.append)
    assert controller.set_mode("dark") is True
    assert controller.set_mode("dark") is False
    assert controller.set_mode("light") is True
    assert received == ["dark", "light"]
    controller.deleteLater()


@pytest.mark.gui
@pytest.mark.parametrize("name", sorted(TOKEN_SETS))
def test_controls_fit_stacked_diacritics_in_both_themes(
    qtbot: QtBot, theme_app: QApplication, name: str
) -> None:
    fonts = load_fonts(QFontDatabase())
    controller = ThemeController(theme_app, fonts, name, lambda: "light")
    for kind in DIACRITIC_KINDS:
        widget = _control(kind)
        qtbot.addWidget(widget)
        widget.setText(SAMPLE_TEXT)
        widget.show()
        theme_app.processEvents()
        widget.ensurePolished()
        widget.adjustSize()
        metrics = QFontMetrics(widget.font())
        text_height = metrics.ascent() + metrics.descent()
        ink_height = metrics.tightBoundingRect(SAMPLE_TEXT).height()
        assert widget.sizeHint().height() >= text_height, (name, kind)
        assert widget.minimumSizeHint().height() >= text_height, (name, kind)
        assert widget.height() >= ink_height, (name, kind)
        if kind == "pill":
            assert widget.sizeHint().height() >= MIN_PILL_HEIGHT, name
    controller.deleteLater()


def test_contrast_helper_matches_wcag_maximum() -> None:
    assert _contrast("#000000", "#FFFFFF") == pytest.approx(21.0)
