"""Theme of the desktop app (M8-T01, D-065): the only place with colours, sizes and fonts.

``tokens`` and ``stylesheet`` are plain Python. This package adds the Qt parts: :func:`apply_theme`
sets the app font and stylesheet, and :func:`qcolor` / :func:`rgba_color` are the only places that
build a ``QColor`` from token values. Nothing outside ``gui/theme/`` may write a colour literal
(a test checks it). Call :func:`apply_theme` once the ``QApplication`` exists.
"""

from __future__ import annotations

from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication

from docsearch.gui.theme.fonts import FONT_FILES, FontFamilies, load_fonts
from docsearch.gui.theme.stylesheet import build_stylesheet
from docsearch.gui.theme.tokens import TOKENS, Gradient, Tokens

__all__ = [
    "FONT_FILES",
    "TOKENS",
    "FontFamilies",
    "Gradient",
    "Tokens",
    "apply_theme",
    "apply_theme_fonts",
    "build_palette",
    "build_stylesheet",
    "load_fonts",
    "qcolor",
    "rgba_color",
]


FUSION_STYLE = "Fusion"


def apply_theme(
    app: QApplication, tokens: Tokens = TOKENS, fonts: FontFamilies | None = None
) -> None:
    """Set the Fusion style, the token palette, the app font and the stylesheet from ``tokens``.

    The style comes first: setting a style resets the palette, and the stylesheet paints over both.
    With the palette set, Windows dark mode does not leave dark areas where no colour is set.
    ``fonts`` are the families returned by :func:`load_fonts`; without them the single
    ``tokens.font_family`` is used (the app then calls :func:`apply_theme_fonts`).
    """
    app.setStyle(FUSION_STYLE)
    app.setPalette(build_palette(tokens))
    app.setFont(_app_font(tokens, fonts))
    app.setStyleSheet(build_stylesheet(tokens, fonts))


def apply_theme_fonts(app: QApplication, fonts: FontFamilies, tokens: Tokens = TOKENS) -> None:
    """Switch the app font and the stylesheet to the loaded bundled families (M14-T02)."""
    app.setFont(_app_font(tokens, fonts))
    app.setStyleSheet(build_stylesheet(tokens, fonts))


def _app_font(tokens: Tokens, fonts: FontFamilies | None) -> QFont:
    """The application font: the body family at the body pixel size, or the one family as before."""
    if fonts is None:
        return QFont(tokens.font_family, tokens.font_size_pt)
    font = QFont(fonts.numbers)
    font.setPixelSize(tokens.type_body_px)
    return font


def build_palette(tokens: Tokens = TOKENS) -> QPalette:
    """A palette whose roles are the token colours, in every colour group."""
    palette = QPalette()
    roles = _palette_roles(tokens)
    for role, value in roles.items():
        palette.setColor(QPalette.ColorGroup.All, role, qcolor(value))
    disabled = {
        QPalette.ColorRole.WindowText: tokens.muted,
        QPalette.ColorRole.Text: tokens.muted,
        QPalette.ColorRole.ButtonText: tokens.muted,
    }
    for role, value in disabled.items():
        palette.setColor(QPalette.ColorGroup.Disabled, role, qcolor(value))
    return palette


def _palette_roles(tokens: Tokens) -> dict[QPalette.ColorRole, str]:
    """The role-to-token mapping of the palette (every group gets the same colours)."""
    role = QPalette.ColorRole
    return {
        role.Window: tokens.page,
        role.WindowText: tokens.text,
        role.Base: tokens.card,
        role.AlternateBase: tokens.page,
        role.Text: tokens.text,
        role.PlaceholderText: tokens.muted,
        role.Button: tokens.card,
        role.ButtonText: tokens.text,
        role.Highlight: tokens.selection,
        role.HighlightedText: tokens.text,
        role.ToolTipBase: tokens.card,
        role.ToolTipText: tokens.text,
        role.Link: tokens.primary,
        role.BrightText: tokens.danger,
    }


def qcolor(value: str) -> QColor:
    """A ``QColor`` for a ``"#RRGGBB"`` token value."""
    return QColor(value)


def rgba_color(rgba: tuple[int, int, int, int]) -> QColor:
    """A ``QColor`` for an ``(red, green, blue, alpha)`` token value."""
    red, green, blue, alpha = rgba
    return QColor(red, green, blue, alpha)
