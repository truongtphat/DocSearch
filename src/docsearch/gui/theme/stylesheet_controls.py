"""Stylesheet rules of the controls (M14-T02): buttons, fields, chips, page chips, keycaps, pills.

Every colour comes from a :class:`Tokens` value; sizes come from the token heights and radii. QSS
has no ``line-height``, so the diacritic rule is met with ``min-height`` and padding; the tests
measure the widgets, not the CSS. ``stylesheet.build_stylesheet`` joins these rules.
"""

from __future__ import annotations

from docsearch.gui.theme.families import Families
from docsearch.gui.theme.tokens import TOKENS, Tokens

CONTROL_RADIUS_PX = TOKENS.control_radius
FOCUS_BORDER_PX = 2


def button_rules(t: Tokens) -> str:
    """Secondary (default), primary, ghost and danger buttons, then the disabled state last."""
    return f"""
QPushButton {{
    background: {t.card};
    border: 1px solid {t.border};
    border-radius: {t.control_radius}px;
    color: {t.text};
    min-height: {t.button_height}px;
    padding: 0 12px;
}}
QPushButton:hover {{ background: {t.surface_hover}; border: 1px solid {t.border_strong}; }}
QPushButton[primary="true"] {{
    background: {t.primary};
    color: {t.primary_text};
    border: 1px solid {t.primary};
}}
QPushButton[primary="true"]:hover {{
    background: {t.primary_hover};
    border-color: {t.primary_hover};
}}
QPushButton[primary="true"]:pressed {{
    background: {t.primary_pressed};
    border-color: {t.primary_pressed};
}}
QPushButton[variant="ghost"] {{
    background: transparent;
    border: 1px solid transparent;
    color: {t.text_secondary};
    min-height: {t.button_small_height}px;
    padding: 0 8px;
}}
QPushButton[variant="ghost"]:hover {{ background: {t.surface_hover}; color: {t.text}; }}
QPushButton[variant="danger"] {{
    background: {t.danger_bg};
    color: {t.danger};
    border: 1px solid {t.danger_border};
    min-height: {t.button_small_height}px;
}}
QPushButton[variant="danger"]:hover {{
    background: {t.danger};
    color: {t.primary_text};
    border: 1px solid {t.danger};
}}
QPushButton:focus, QPushButton[primary="true"]:focus {{
    border: {FOCUS_BORDER_PX}px solid {t.primary};
    padding: 0 11px;
}}
QPushButton[variant="ghost"]:focus {{ padding: 0 7px; }}
QPushButton:disabled, QPushButton[primary="true"]:disabled {{
    background: {t.page};
    color: {t.disabled_text};
    border: 1px solid {t.border};
}}
"""


def field_rules(t: Tokens) -> str:
    """Text fields and combo boxes; the focus ring is 2 px, so the padding gives up 1 px."""
    return f"""
QLineEdit, QComboBox, QDateEdit {{
    background: {t.card};
    border: 1px solid {t.border};
    border-radius: {t.control_radius}px;
    padding: 6px 8px;
}}
QLineEdit:focus, QComboBox:focus, QDateEdit:focus {{
    border: {FOCUS_BORDER_PX}px solid {t.primary};
    padding: 5px 7px;
}}
"""


def control_rules(t: Tokens, families: Families) -> str:
    """Filter chips, page-jump chips, keycaps and status pills (plan section 4.1 and 4.2)."""
    return "\n".join(
        (
            _chip_rules(t),
            _page_chip_rules(t),
            _keycap_rules(t, families),
            _pill_rules(t),
        )
    )


def _chip_rules(t: Tokens) -> str:
    return f"""
QPushButton[role="chip"] {{
    background: {t.card};
    border: 1px solid {t.border};
    border-radius: {t.pill_radius}px;
    color: {t.text_secondary};
    min-height: {t.chip_height}px;
    padding: 0 10px;
}}
QPushButton[role="chip"]:hover {{ background: {t.surface_hover}; }}
QPushButton[role="chip"]:checked {{
    background: {t.selection};
    color: {t.primary};
    border: 1px solid {t.primary};
}}
"""


def _page_chip_rules(t: Tokens) -> str:
    return f"""
QPushButton[role="page-chip"] {{
    background: {t.surface_hover};
    border: 1px solid transparent;
    border-radius: {t.chip_radius}px;
    color: {t.text_secondary};
    min-height: {t.page_chip_height}px;
    padding: 0 6px;
}}
QPushButton[role="page-chip"]:checked, QPushButton[role="page-chip"][active="true"] {{
    background: {t.primary};
    border: 1px solid {t.primary};
    color: {t.primary_text};
}}
"""


def _keycap_rules(t: Tokens, families: Families) -> str:
    return f"""
QLabel[role="keycap"] {{
    background: {t.surface_hover};
    border: 1px solid {t.border};
    border-radius: {t.chip_radius}px;
    color: {t.muted};
    font-family: {families.mono};
    font-size: {t.type_badge_px}px;
    padding: 0 6px;
}}
"""


def _pill_rules(t: Tokens) -> str:
    """A status pill; ``tone`` picks success, warning or danger colours, neutral by default."""
    return f"""
QLabel[role="pill"] {{
    background: {t.surface_hover};
    border: 1px solid {t.border};
    border-radius: {t.pill_radius}px;
    color: {t.text_secondary};
    font-size: {t.type_badge_px}px;
    font-weight: {t.type_badge_weight};
    min-height: {t.pill_min_height}px;
    padding: 2px 10px;
}}
QLabel[role="pill"][tone="success"] {{
    background: {t.success_bg};
    border: 1px solid {t.success};
    color: {t.success};
}}
QLabel[role="pill"][tone="warning"] {{
    background: {t.warning_bg};
    border: 1px solid {t.warning_border};
    color: {t.warning};
}}
QLabel[role="pill"][tone="danger"] {{
    background: {t.danger_bg};
    border: 1px solid {t.danger_border};
    color: {t.danger};
}}
"""
