"""Stylesheet rules of the drop-down lists, the number boxes and the tab panes (M14-T20).

A drop-down or a number box keeps the Fusion frame and the grey 3-D corner unless a rule says
otherwise. These rules remove that corner and give a number box the border and radius of a text
box (its field rule is in ``stylesheet_controls``, its focus ring in ``stylesheet_focus``). The
arrows are small chevron pictures of ``gui/resources/icons``: Qt draws no arrow for a styled part,
and a border triangle comes out as a bar. The picture set follows ``Tokens.chevron_set``.
"""

from __future__ import annotations

from docsearch.gui.icon_files import icon_folder
from docsearch.gui.theme.tokens import Tokens

DROP_DOWN_WIDTH_PX = 22
SPIN_BUTTON_WIDTH_PX = 18
CHEVRON_WIDTH_PX = 10
CHEVRON_HEIGHT_PX = 6
SPIN_BOXES = ("QSpinBox", "QDoubleSpinBox")
DROP_BOXES = ("QComboBox", "QDateEdit")  # a date box has a calendar drop-down (M14-T20)
SPIN_BUTTON_PARTS = ("up-button", "down-button")


def box_rules(t: Tokens) -> str:
    """Drop-downs, number boxes and tab panes, in that order."""
    return "\n".join((_combo_rules(t), _spin_rules(t), _pane_rules(t)))


def chevron_url(t: Tokens, direction: str) -> str:
    """``url("...")`` of the chevron picture pointing ``direction`` (``down`` or ``up``).

    The picture is named after its colour, the ``text_secondary`` token of the theme, so a theme
    with another arrow colour needs its own picture (``tests/gui/test_look_faults.py`` checks it).
    """
    colour = t.text_secondary.lstrip("#").lower()
    path = icon_folder() / f"chevron-{direction}-{colour}.png"
    return f'url("{path.as_posix()}")'


def _arrow(t: Tokens, selector: str, direction: str) -> str:
    return f"""
{selector} {{
    image: {chevron_url(t, direction)};
    width: {CHEVRON_WIDTH_PX}px;
    height: {CHEVRON_HEIGHT_PX}px;
}}
"""


def _combo_rules(t: Tokens) -> str:
    """The drop-down part has no frame or bevel of its own; its arrow is the chevron picture.

    Combo boxes and date boxes (calendar drop-down) share these rules.
    """
    drop = ", ".join(f"{box}::drop-down" for box in DROP_BOXES)
    arrow = ", ".join(f"{box}::down-arrow" for box in DROP_BOXES)
    return f"""
{drop} {{
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: {DROP_DOWN_WIDTH_PX}px;
    border: none;
    background: transparent;
}}
{_arrow(t, arrow, "down")}"""


def _spin_rules(t: Tokens) -> str:
    """A number box is a text box (border, radius, colours) with the two arrows at the right edge.

    Its padding is one pixel less than a text box's: the arrows add the difference in height, so
    both boxes are the same height within a pixel. The focus ring keeps the same content place.
    """
    boxes = ", ".join(SPIN_BOXES)
    buttons = ", ".join(f"{box}::{part}" for box in SPIN_BOXES for part in SPIN_BUTTON_PARTS)
    up = ", ".join(f"{box}::up-button" for box in SPIN_BOXES)
    down = ", ".join(f"{box}::down-button" for box in SPIN_BOXES)
    hover = ", ".join(
        f"{box}::{part}:hover" for box in SPIN_BOXES for part in ("up-button", "down-button")
    )
    return f"""
{boxes} {{
    background: {t.card};
    border: 1px solid {t.border};
    border-radius: {t.control_radius}px;
    padding: 5px 8px;
}}
{buttons} {{
    subcontrol-origin: border;
    width: {SPIN_BUTTON_WIDTH_PX}px;
    border: none;
    background: transparent;
}}
{up} {{ subcontrol-position: top right; }}
{down} {{ subcontrol-position: bottom right; }}
{hover} {{
    background: {t.surface_hover};
}}
{_arrow(t, ", ".join(f"{box}::up-arrow" for box in SPIN_BOXES), "up")}
{_arrow(t, ", ".join(f"{box}::down-arrow" for box in SPIN_BOXES), "down")}"""


def _pane_rules(t: Tokens) -> str:
    """A tab pane (the Settings tab, the saved searches) has the theme's border, no grey frame.

    Square corners: a rounded frame broke off at its corners (M14-T20).
    """
    return f"""
QTabWidget::pane {{
    background: {t.card};
    border: 1px solid {t.border};
    border-radius: 0px;
    top: -1px;
}}
"""
