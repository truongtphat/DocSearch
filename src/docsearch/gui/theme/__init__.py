"""Theme of the desktop app (M8-T01, D-065): the only place with colours, sizes and fonts.

``tokens`` and ``stylesheet`` are plain Python. ``apply`` sets the app style, palette, font and
stylesheet, and :func:`qcolor` / :func:`rgba_color` are the only places that build a ``QColor``
from token values. Nothing outside ``gui/theme/`` may write a colour literal (a test checks it).
M14-T03: ``LIGHT_TOKENS`` and ``DARK_TOKENS`` are the two sets, ``TOKENS`` reads the active one,
and :class:`ThemeController` switches between them at run time. Call :func:`apply_theme` once the
``QApplication`` exists.
"""

from __future__ import annotations

from docsearch.gui.theme.apply import (
    FUSION_STYLE,
    apply_theme,
    apply_theme_fonts,
    build_palette,
    qcolor,
    rgba_color,
)
from docsearch.gui.theme.controller import ThemeController, resolve_theme
from docsearch.gui.theme.dark import DARK_TOKENS
from docsearch.gui.theme.fonts import FONT_FILES, FontFamilies, load_fonts
from docsearch.gui.theme.stylesheet import build_stylesheet
from docsearch.gui.theme.tokens import (
    LIGHT_TOKENS,
    TOKENS,
    Gradient,
    Tokens,
    active_tokens,
    set_active_tokens,
)

__all__ = [
    "DARK_TOKENS",
    "FONT_FILES",
    "FUSION_STYLE",
    "LIGHT_TOKENS",
    "TOKENS",
    "FontFamilies",
    "Gradient",
    "ThemeController",
    "Tokens",
    "active_tokens",
    "apply_theme",
    "apply_theme_fonts",
    "build_palette",
    "build_stylesheet",
    "load_fonts",
    "qcolor",
    "resolve_theme",
    "rgba_color",
    "set_active_tokens",
]
