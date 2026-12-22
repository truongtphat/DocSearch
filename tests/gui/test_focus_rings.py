"""Focus rings (M14-T12): every control of the keyboard loop shows a focus ring in both themes.

The check reads the stylesheet text (no pixels): each control class has a ``:focus`` rule whose
border uses the ``focus_ring`` token of the theme.
"""

from __future__ import annotations

import re

import pytest

from docsearch.gui.theme import DARK_TOKENS, LIGHT_TOKENS
from docsearch.gui.theme.stylesheet import build_stylesheet
from docsearch.gui.theme.tokens import Tokens

pytestmark = pytest.mark.gui

FOCUSABLE_CONTROLS = ("QPushButton", "QLineEdit", "QComboBox", "QListView")


def _focus_rule(sheet: str, selector: str, colour: str) -> bool:
    """True when a ``selector:focus`` rule sets its border to the ring colour."""
    pattern = rf"{re.escape(selector)}:focus[^{{]*\{{[^}}]*border:[^;}}]*{re.escape(colour)}"
    return re.search(pattern, sheet) is not None


@pytest.mark.parametrize("tokens", [LIGHT_TOKENS, DARK_TOKENS], ids=["light", "dark"])
@pytest.mark.parametrize("control", FOCUSABLE_CONTROLS)
def test_each_control_class_has_a_focus_ring_in_both_themes(tokens: Tokens, control: str) -> None:
    sheet = build_stylesheet(tokens)

    assert _focus_rule(sheet, control, tokens.focus_ring)


def test_the_focus_ring_is_a_token_of_both_themes() -> None:
    assert LIGHT_TOKENS.focus_ring.startswith("#")
    assert DARK_TOKENS.focus_ring.startswith("#")
    assert LIGHT_TOKENS.focus_ring != DARK_TOKENS.focus_ring
