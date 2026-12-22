"""Light look of the app (M14-T02): token values, type scale, font families, control rules.

Colour checks read the token table, so they need no Qt. The font and widget checks carry the
``gui`` marker and use the bundled fonts, so a stacked Vietnamese diacritic can be measured.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import FrozenInstanceError, fields

import pytest
from PySide6.QtGui import QFont, QFontDatabase, QFontMetrics, QPalette
from PySide6.QtWidgets import QApplication, QLabel, QLineEdit, QPushButton
from pytestqt.qtbot import QtBot

from docsearch.gui.theme import (
    TOKENS,
    Tokens,
    apply_theme,
    apply_theme_fonts,
    build_stylesheet,
    load_fonts,
)
from docsearch.gui.theme.families import family_stack, font_families
from docsearch.gui.theme.fonts import FALLBACK_FAMILY, FontFamilies

HEX = re.compile(r"#[0-9A-Fa-f]{6}\b")
SAMPLE_TEXT = "Ệ ổ ữ ậ ặ"
MIN_PILL_HEIGHT = 24

# Plan section 2.1 (and the M14-T02 brief): every colour of the light look.
LIGHT_COLOURS: dict[str, str] = {
    "page": "#F4F7FA",
    "card": "#FFFFFF",
    "surface_hover": "#EEF2F6",
    "border": "#E2E8F0",
    "border_strong": "#CBD5E1",
    "text": "#0F172A",
    "text_secondary": "#475569",
    "muted": "#5A6A80",
    "disabled_text": "#94A3B8",
    "primary": "#1A73E8",
    "primary_hover": "#1557B0",
    "primary_pressed": "#174EA6",
    "primary_text": "#FFFFFF",
    "selection": "#E8F0FE",
    "highlight_exact": "#FFF3A1",
    "highlight_exact_border": "#EAB308",
    "highlight_normalized": "#BFDBFE",
    "highlight_normalized_border": "#1A73E8",
    "success": "#15803D",
    "success_bg": "#DCFCE7",
    "warning": "#B45309",
    "warning_bg": "#FEF3C7",
    "warning_border": "#FDE68A",
    "danger": "#B91C1C",
    "danger_bg": "#FEE2E2",
    "danger_border": "#FECACA",
}

# Type scale (px, weight, line-height factor) of plan section 3.
TYPE_SCALE: dict[str, tuple[int, int, float]] = {
    "title": (18, 600, 1.3),
    "search": (15, 400, 1.4),
    "result": (14, 600, 1.4),
    "body": (13, 400, 1.45),
    "meta": (12, 400, 1.4),
    "badge": (11, 500, 1.35),
}

# Control heights and radii (plan sections 3 and 4.1).
SIZES: dict[str, int] = {
    "radius": 8,
    "control_radius": 6,
    "pill_radius": 999,
    "chip_radius": 4,
    "button_height": 34,
    "button_small_height": 30,
    "chip_height": 28,
    "page_chip_height": 22,
    "pill_min_height": 24,
}

# Every field the app read before M14-T02 (``rg "TOKENS\.|tokens\."`` in gui/): names kept.
OLD_TOKEN_NAMES: tuple[str, ...] = (
    "page",
    "card",
    "border",
    "text",
    "muted",
    "disabled_text",
    "primary",
    "primary_hover",
    "primary_text",
    "selection",
    "danger",
    "warning",
    "purple",
    "blue",
    "green",
    "orange",
    "chart",
    "tray_idle",
    "tray_working",
    "tray_paused",
    "tray_problem",
    "icon_dot_ring",
    "badge_pdf",
    "badge_word",
    "badge_excel",
    "badge_other",
    "highlight_rgba",
    "current_rgba",
    "radius",
    "gap",
    "padding",
    "font_family",
    "font_size_pt",
    "title_size_pt",
    "tile_number_size_pt",
    "dialog_min_width",
    "dialog_min_height",
    "help_width",
    "help_height",
    "wizard_min_width",
    "wizard_min_height",
)

VARIANT_SELECTORS: tuple[str, ...] = (
    'QPushButton[primary="true"]',
    'QPushButton[variant="ghost"]',
    'QPushButton[variant="danger"]',
    'QPushButton[role="chip"]',
    'QPushButton[role="page-chip"]',
    'QLabel[role="keycap"]',
    'QLabel[role="pill"][tone="success"]',
    'QLabel[role="pill"][tone="warning"]',
    'QLabel[role="pill"][tone="danger"]',
    "QPushButton:focus",
    "QLineEdit:focus",
    "QComboBox:focus",
)


def _colour_fields(tokens: Tokens) -> dict[str, str]:
    """The string-valued colour fields of the token set (gradients and charts excluded)."""
    return {
        field.name: getattr(tokens, field.name)
        for field in fields(tokens)
        if isinstance(getattr(tokens, field.name), str)
    }


def _rule_block(sheet: str, selector: str) -> str:
    """The body of the first rule whose selector line starts with ``selector``."""
    match = re.search(rf"(?:^|, ){re.escape(selector)}[^{{]*\{{([^}}]*)\}}", sheet, re.MULTILINE)
    assert match is not None, f"no rule for {selector}"
    return match.group(1)


@pytest.fixture
def app_theme(qtbot: QtBot) -> Iterator[QApplication]:
    """The shared application; its style, palette, font and sheet are put back after the test."""
    app = QApplication.instance()
    assert isinstance(app, QApplication)
    font = QFont(app.font())
    sheet = app.styleSheet()
    style = app.style().name()
    palette = QPalette(app.palette())
    yield app
    app.setStyleSheet(sheet)
    if app.style().name() != style:
        app.setStyle(style)
    app.setPalette(palette)
    app.setFont(font)


@pytest.fixture
def real_fonts(qtbot: QtBot) -> FontFamilies:
    """The bundled fonts registered with Qt; the families the theme uses in the app."""
    return load_fonts(QFontDatabase())


def test_light_token_values() -> None:
    for name, expected in LIGHT_COLOURS.items():
        assert getattr(TOKENS, name) == expected, name


def test_every_colour_token_is_a_hex_value() -> None:
    colours = _colour_fields(TOKENS)
    colours.pop("font_family")
    for name, value in colours.items():
        assert HEX.fullmatch(value), f"{name} is {value!r}"


def test_type_scale_and_sizes_are_tokens() -> None:
    for role, (size, weight, line) in TYPE_SCALE.items():
        assert getattr(TOKENS, f"type_{role}_px") == size, role
        assert getattr(TOKENS, f"type_{role}_weight") == weight, role
        assert getattr(TOKENS, f"type_{role}_line") == line, role
    for name, value in SIZES.items():
        assert getattr(TOKENS, name) == value, name
    assert TOKENS.space == (4, 8, 12, 16, 20, 24)
    assert all(step % 4 == 0 for step in TOKENS.space)


def test_old_token_names_still_exist() -> None:
    names = {field.name for field in fields(Tokens)}
    assert set(OLD_TOKEN_NAMES) <= names


def test_font_families_are_plain_tuples() -> None:
    assert TOKENS.font_heading == ("Be Vietnam Pro", "Segoe UI Variable", "Segoe UI")
    assert TOKENS.font_body == ("Inter", "Be Vietnam Pro", "Segoe UI")
    assert TOKENS.font_mono == ("Cascadia Mono", "Consolas")


def test_light_tokens_are_frozen() -> None:
    with pytest.raises(FrozenInstanceError):
        setattr(TOKENS, "space", (4,))  # noqa: B010 - a constant attribute set on purpose


def test_family_stack_helper() -> None:
    assert family_stack("Inter", ("Be Vietnam Pro", "Segoe UI")) == (
        '"Inter", "Be Vietnam Pro", "Segoe UI"'
    )
    assert family_stack("Segoe UI", ("Segoe UI", "Inter")) == '"Segoe UI", "Inter"'
    assert family_stack("Consolas") == '"Consolas"'
    assert family_stack("", ("Inter",)) == '"Inter"'


def test_font_families_without_fonts_use_the_single_family() -> None:
    families = font_families(TOKENS, None)
    assert families.heading == families.body == '"Segoe UI"'
    assert families.mono == '"Cascadia Mono", "Consolas"'


def test_stylesheet_uses_bundled_families_in_title_and_base_rules() -> None:
    bundled = FontFamilies(ui="Be Vietnam Pro", numbers="Inter", loaded=(), missing=())
    sheet = build_stylesheet(TOKENS, bundled)
    title = _rule_block(sheet, 'QLabel[role="title"]')
    assert 'font-family: "Be Vietnam Pro", "Segoe UI Variable", "Segoe UI"' in title
    assert "font-size: 18px" in title
    base = _rule_block(sheet, "QWidget")
    assert 'font-family: "Inter", "Be Vietnam Pro", "Segoe UI"' in base
    assert "font-size: 13px" in base


def test_stylesheet_falls_back_to_segoe_ui() -> None:
    fallback = FontFamilies(ui=FALLBACK_FAMILY, numbers=FALLBACK_FAMILY, loaded=(), missing=())
    sheet = build_stylesheet(TOKENS, fallback)
    assert 'font-family: "Segoe UI"' in _rule_block(sheet, 'QLabel[role="title"]')
    assert _rule_block(sheet, "QWidget").count('font-family: "Segoe UI"') == 1


@pytest.mark.gui
def test_apply_theme_uses_bundled_families(app_theme: QApplication) -> None:
    bundled = FontFamilies(ui="Be Vietnam Pro", numbers="Inter", loaded=(), missing=())
    apply_theme(app_theme, fonts=bundled)
    assert app_theme.font().family() == "Inter"
    assert app_theme.font().pixelSize() == TOKENS.type_body_px
    assert app_theme.styleSheet() == build_stylesheet(TOKENS, bundled)


@pytest.mark.gui
def test_apply_theme_without_fonts_keeps_the_single_family(app_theme: QApplication) -> None:
    apply_theme(app_theme)
    assert app_theme.font().family() == TOKENS.font_family
    assert app_theme.font().pointSize() == TOKENS.font_size_pt
    assert app_theme.styleSheet() == build_stylesheet(TOKENS)


def test_stylesheet_has_variant_rules() -> None:
    sheet = build_stylesheet(TOKENS)
    allowed = set(_colour_fields(TOKENS).values())
    allowed.update(TOKENS.chart)
    for selector in VARIANT_SELECTORS:
        block = _rule_block(sheet, selector)
        used = set(HEX.findall(block))
        assert used <= allowed, f"{selector} uses {sorted(used - allowed)}"
    assert f"border-radius: {TOKENS.chip_height // 2}px" in _rule_block(
        sheet, 'QPushButton[role="chip"]'
    )
    assert "border-radius: 4px" in _rule_block(sheet, 'QPushButton[role="page-chip"]')
    assert "min-height: 24px" in _rule_block(sheet, 'QLabel[role="pill"]')
    assert "min-height: 34px" in _rule_block(sheet, "QPushButton")


def test_focus_ring_is_two_pixels_of_primary() -> None:
    sheet = build_stylesheet(TOKENS)
    for selector in ("QLineEdit:focus", "QComboBox:focus", "QPushButton:focus"):
        block = _rule_block(sheet, selector)
        assert f"border: 2px solid {TOKENS.primary}" in block, selector


@pytest.mark.gui
@pytest.mark.parametrize(
    "kind",
    ("primary-button", "secondary-button", "chip", "page-chip", "pill", "keycap", "line-edit"),
)
def test_controls_fit_stacked_diacritics(
    qtbot: QtBot, app_theme: QApplication, real_fonts: FontFamilies, kind: str
) -> None:
    apply_theme(app_theme, fonts=real_fonts)
    widget = _control(kind)
    qtbot.addWidget(widget)
    widget.setText(SAMPLE_TEXT)
    widget.show()
    app_theme.processEvents()
    widget.ensurePolished()
    widget.adjustSize()
    metrics = QFontMetrics(widget.font())
    text_height = metrics.ascent() + metrics.descent()
    ink_height = metrics.tightBoundingRect(SAMPLE_TEXT).height()
    assert widget.sizeHint().height() >= text_height, kind
    assert widget.minimumSizeHint().height() >= text_height, kind
    assert widget.height() >= ink_height, kind
    if kind == "pill":
        assert widget.sizeHint().height() >= MIN_PILL_HEIGHT
        assert widget.height() >= MIN_PILL_HEIGHT


BUTTON_PROPERTIES: dict[str, dict[str, object]] = {
    "primary-button": {"primary": True},
    "secondary-button": {},
    "chip": {"role": "chip"},
    "page-chip": {"role": "page-chip", "active": True},
}
LABEL_PROPERTIES: dict[str, dict[str, object]] = {
    "pill": {"role": "pill", "tone": "success"},
    "keycap": {"role": "keycap"},
}


def _control(kind: str) -> QPushButton | QLabel | QLineEdit:
    """A widget of one control kind, with the properties the app sets on it."""
    if kind in BUTTON_PROPERTIES:
        button = QPushButton()
        button.setCheckable(kind == "chip")
        button.setChecked(kind == "chip")
        _set_properties(button, BUTTON_PROPERTIES[kind])
        return button
    if kind in LABEL_PROPERTIES:
        label = QLabel()
        _set_properties(label, LABEL_PROPERTIES[kind])
        return label
    return QLineEdit()


def _set_properties(widget: QPushButton | QLabel, properties: dict[str, object]) -> None:
    for name, value in properties.items():
        widget.setProperty(name, value)


def test_apply_theme_fonts_switches_font_and_sheet(app_theme: QApplication) -> None:
    fonts = FontFamilies("Be Vietnam Pro", "Inter", (), ())
    apply_theme(app_theme)
    apply_theme_fonts(app_theme, fonts)

    assert app_theme.font().family() == "Inter"
    assert app_theme.font().pixelSize() == TOKENS.type_body_px
    assert '"Be Vietnam Pro"' in app_theme.styleSheet()
