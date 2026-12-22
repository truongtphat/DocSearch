"""Focus rings (M14-T12): one rule set for every control, emitted last by ``build_stylesheet``.

A focused control draws a 2 px ring in ``focus_ring``. Each ring selector is at least as specific
as the base rule of its control and comes later, so it wins. The padding shrinks by the ring's
width, and a control with no border at rest reserves a transparent one, so the content does not
move when the focus arrives. The rule block of ``QPushButton:focus``, ``QLineEdit:focus`` and
``QComboBox:focus`` keeps its selector text (the theme tests read it).
"""

from __future__ import annotations

from docsearch.gui.theme.tokens import Tokens

FOCUS_BORDER_PX = 2
INSTANT_POPUP = 2  # QToolButton.ToolButtonPopupMode.InstantPopup, as a style sheet reads it
MENU_ARROW_ROOM_PX = 14


def focus_rules(t: Tokens) -> str:
    """The ring of every focusable control, then the reserved borders they need at rest."""
    return "\n".join(
        (
            _button_focus(t),
            _field_focus(t),
            _view_focus(t),
            _chip_focus(t),
            _tab_focus(t),
            _check_focus(t),
            _tool_focus(t),
        )
    )


def _ring(t: Tokens, padding: str) -> str:
    return f"border: {FOCUS_BORDER_PX}px solid {t.focus_ring}; padding: {padding};"


def _contrast_ring(t: Tokens, padding: str) -> str:
    """The ring of a filled primary button: the text colour, since the fill is the ring colour."""
    return f"border: {FOCUS_BORDER_PX}px solid {t.text}; padding: {padding};"


def _button_focus(t: Tokens) -> str:
    return f"""
QPushButton:focus {{ {_ring(t, "0 11px")} }}
QPushButton[primary="true"]:focus {{ {_contrast_ring(t, "0 11px")} }}
QPushButton[variant="ghost"]:focus {{ {_ring(t, "0 7px")} }}
QPushButton[variant="danger"]:focus {{ {_ring(t, "0 11px")} }}
"""


def _field_focus(t: Tokens) -> str:
    return f"""
QLineEdit:focus, QComboBox:focus, QDateEdit:focus {{ {_ring(t, "5px 7px")} }}
QSpinBox:focus, QDoubleSpinBox:focus {{ {_ring(t, "4px 7px")} }}
QLineEdit[role="search"]:focus {{ {_ring(t, "5px 11px")} }}
"""


def _view_focus(t: Tokens) -> str:
    """Lists, tables and text views: the card's list has no border at rest, so it reserves one."""
    return f"""
QListView:focus, QTableWidget:focus, QPlainTextEdit:focus {{ {_ring(t, "0")} }}
QFrame[card="true"] QAbstractItemView:focus {{ {_ring(t, "0")} }}
QGraphicsView {{ border: {FOCUS_BORDER_PX}px solid transparent; }}
QGraphicsView:focus {{ {_ring(t, "0")} }}
"""


def _chip_focus(t: Tokens) -> str:
    return f"""
QPushButton[role="chip"]:focus {{ {_ring(t, "0 9px")} }}
QPushButton[role="page-chip"]:focus {{ {_ring(t, "0 5px")} }}
"""


def _tab_focus(t: Tokens) -> str:
    """A tab has a 2 px bottom border at rest; the ring keeps its height (8+2 top, 10+2 bottom)."""
    return f"""
QPushButton[tab="true"]:focus, QPushButton[tab="true"][current="true"]:focus {{
    {_ring(t, "8px 12px 10px")}
}}
"""


def _check_focus(t: Tokens) -> str:
    """The box of a check box or radio button is a fixed size, so the ring sits inside it."""
    return f"""
QCheckBox::indicator:focus, QRadioButton::indicator:focus {{
    border: {FOCUS_BORDER_PX}px solid {t.focus_ring};
}}
"""


def _tool_focus(t: Tokens) -> str:
    """Tool buttons keep a 1 px frame at rest (none when flat). A menu button keeps Qt's arrow and
    its room on the right. A button with the ``ownMark`` property draws its own glyph instead: no
    Qt arrow, and equal room on both sides, so the glyph is centred (M14-T20)."""
    return f"""
QToolButton {{
    background: {t.card};
    border: 1px solid {t.border};
    border-radius: {t.chip_radius}px;
    padding: 3px;
}}
QToolButton:hover {{ background: {t.surface_hover}; }}
QToolButton[autoRaise="true"] {{ background: transparent; border: 1px solid transparent; }}
QToolButton[popupMode="{INSTANT_POPUP}"] {{ padding-right: {MENU_ARROW_ROOM_PX}px; }}
QToolButton::menu-indicator {{ subcontrol-position: right center; right: 2px; }}
QToolButton[ownMark="true"]::menu-indicator, QPushButton[ownMark="true"]::menu-indicator {{
    image: none;
    width: 0px;
}}
QToolButton[ownMark="true"] {{
    padding-left: {MENU_ARROW_ROOM_PX}px;
    padding-right: {MENU_ARROW_ROOM_PX}px;
}}
QToolButton:focus, QToolButton[autoRaise="true"]:focus {{ {_ring(t, "2px")} }}
QToolButton[popupMode="{INSTANT_POPUP}"]:focus {{ padding-right: {MENU_ARROW_ROOM_PX - 1}px; }}
QToolButton[ownMark="true"]:focus {{
    padding-left: {MENU_ARROW_ROOM_PX - 1}px;
    padding-right: {MENU_ARROW_ROOM_PX - 1}px;
}}
QToolButton#AgentsBadge:focus {{ {_ring(t, "0 6px")} }}
"""
