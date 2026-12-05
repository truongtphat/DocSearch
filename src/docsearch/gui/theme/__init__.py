"""Theme of the desktop app (M8-T01, D-065): the only place with colours, sizes and fonts.

``tokens`` and ``stylesheet`` are plain Python. This package adds the Qt parts: :func:`apply_theme`
sets the app font and stylesheet, and :func:`qcolor` / :func:`rgba_color` are the only places that
build a ``QColor`` from token values. Nothing outside ``gui/theme/`` may write a colour literal
(a test checks it). Call :func:`apply_theme` once the ``QApplication`` exists.
"""

from __future__ import annotations

from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import QApplication

from docsearch.gui.theme.stylesheet import build_stylesheet
from docsearch.gui.theme.tokens import TOKENS, Gradient, Tokens

__all__ = [
    "TOKENS",
    "Gradient",
    "Tokens",
    "apply_theme",
    "build_stylesheet",
    "qcolor",
    "rgba_color",
]


def apply_theme(app: QApplication, tokens: Tokens = TOKENS) -> None:
    """Set the app font and the stylesheet built from ``tokens``."""
    app.setFont(QFont(tokens.font_family, tokens.font_size_pt))
    app.setStyleSheet(build_stylesheet(tokens))


def qcolor(value: str) -> QColor:
    """A ``QColor`` for a ``"#RRGGBB"`` token value."""
    return QColor(value)


def rgba_color(rgba: tuple[int, int, int, int]) -> QColor:
    """A ``QColor`` for an ``(red, green, blue, alpha)`` token value."""
    red, green, blue, alpha = rgba
    return QColor(red, green, blue, alpha)
