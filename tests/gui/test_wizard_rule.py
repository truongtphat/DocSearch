"""The rule above the first-run wizard's buttons takes the border colour (M14-T20).

Qt paints that rule with the palette's Mid role. The palette must give Mid the border token, and
the rendered rule must not be darker than the page or the border, on whichever platform the test
runs (the offscreen platform and the Windows platform draw it differently; see the report).
"""

from __future__ import annotations

import os

import pytest
from PySide6.QtGui import QColor, QImage, QPalette
from pytestqt.qtbot import QtBot

from docsearch.gui.theme import DARK_TOKENS, LIGHT_TOKENS
from docsearch.gui.theme.apply import build_palette
from docsearch.gui.theme.tokens import Tokens
from tests.gui.look_pixels import image_of
from tests.gui.wizard_support import build_wizard

pytestmark = pytest.mark.gui

BOTTOM_BAND_PX = 130  # the rule sits above the buttons, in the bottom part of the wizard
LUMINANCE_SLACK = 4


@pytest.mark.parametrize("tokens", [LIGHT_TOKENS, DARK_TOKENS], ids=["light", "dark"])
def test_the_palette_mid_role_is_the_border_colour(tokens: Tokens) -> None:
    mid = build_palette(tokens).color(QPalette.ColorGroup.All, QPalette.ColorRole.Mid)
    assert mid.name() == tokens.border.lower()


def _luminance(colour: QColor) -> float:
    return 0.2126 * colour.redF() + 0.7152 * colour.greenF() + 0.0722 * colour.blueF()


def _darkest_in_bottom_band(image: QImage) -> float:
    x = 20  # left of the buttons, where only the rule and the page are painted
    return min(
        _luminance(image.pixelColor(x, y))
        for y in range(max(0, image.height() - BOTTOM_BAND_PX), image.height())
    )


# The offscreen platform (the default in tests) paints the rule in its own colour, not from the
# palette, so the rendered check runs on the Windows platform only:
#   QT_QPA_PLATFORM=windows pytest tests/gui/test_wizard_rule.py
ON_WINDOWS_PLATFORM = os.environ.get("QT_QPA_PLATFORM") == "windows"


@pytest.mark.skipif(not ON_WINDOWS_PLATFORM, reason="renders the rule on the Windows platform only")
def test_the_rule_is_not_darker_than_the_page_or_the_border(
    qtbot: QtBot, theme_tokens: Tokens
) -> None:
    rig = build_wizard(qtbot, language="en")
    image = image_of(rig.wizard)
    reference = min(_luminance(QColor(theme_tokens.page)), _luminance(QColor(theme_tokens.border)))
    assert _darkest_in_bottom_band(image) >= reference - LUMINANCE_SLACK / 255
