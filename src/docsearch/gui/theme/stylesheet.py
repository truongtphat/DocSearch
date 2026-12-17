"""Qt stylesheet (QSS) built from the design tokens (M8-T01, D-065). No Qt import here.

QSS has no variables, so every rule is an f-string over one :class:`Tokens` value. Only colours
come from tokens by name; the small sizes of controls (6 px corners, 8 px scroll bars) are fixed
here.

Cards are ``QFrame`` widgets with the dynamic property ``card`` set to ``True``; buttons with
``primary`` set to ``True`` are the accent buttons. A dynamic property selector is only checked
again after the widget is polished, so later tasks set the property before the widget is shown
(or call ``style().unpolish`` and ``style().polish`` after changing it).
"""

from __future__ import annotations

from docsearch.gui.theme.tokens import Tokens

CONTROL_RADIUS_PX = 6
SCROLL_WIDTH_PX = 8
CHECK_RADIUS_PX = 3
RADIO_RADIUS_PX = 8
CHECK_SIZE_PX = 16


def build_stylesheet(tokens: Tokens) -> str:
    """The application stylesheet for ``tokens``; every colour in it is a token value."""
    rules = (
        _base_rules(tokens),
        _card_rules(tokens),
        _label_rules(tokens),
        _button_rules(tokens),
        _field_rules(tokens),
        _view_rules(tokens),
        _tab_and_status_rules(tokens),
        _top_bar_rules(tokens),
        _scroll_rules(tokens),
        _search_rules(tokens),
        _dialog_rules(tokens),
        _page_rules(tokens),
        _check_rules(tokens),
        _agents_rules(tokens),
    )
    return "\n".join(rules)


def _base_rules(t: Tokens) -> str:
    return f"""
QMainWindow, QDialog {{ background: {t.page}; }}
QWidget {{ color: {t.text}; font-family: "{t.font_family}"; font-size: {t.font_size_pt}pt; }}
"""


def _card_rules(t: Tokens) -> str:
    return f"""
QFrame[card="true"] {{
    background: {t.card};
    border: 1px solid {t.border};
    border-radius: {t.radius}px;
}}
"""


def _label_rules(t: Tokens) -> str:
    return f"""
QLabel[role="title"] {{ font-weight: 600; font-size: {t.title_size_pt}pt; }}
QLabel[role="muted"] {{ color: {t.muted}; }}
QLabel[role="error"] {{ color: {t.danger}; }}
"""


def _button_rules(t: Tokens) -> str:
    return f"""
QPushButton {{
    background: {t.card};
    border: 1px solid {t.border};
    border-radius: {CONTROL_RADIUS_PX}px;
    padding: 6px 12px;
}}
QPushButton:hover {{ border: 1px solid {t.primary}; }}
QPushButton[primary="true"] {{
    background: {t.primary};
    color: {t.primary_text};
    border: 1px solid {t.primary};
}}
QPushButton[primary="true"]:hover {{ background: {t.primary_hover}; }}
QPushButton:disabled, QPushButton[primary="true"]:disabled {{
    background: {t.page};
    color: {t.disabled_text};
    border: 1px solid {t.border};
}}
"""


def _field_rules(t: Tokens) -> str:
    return f"""
QLineEdit, QComboBox, QDateEdit {{
    background: {t.card};
    border: 1px solid {t.border};
    border-radius: {CONTROL_RADIUS_PX}px;
    padding: 6px 8px;
}}
QLineEdit:focus, QComboBox:focus, QDateEdit:focus {{ border: 1px solid {t.primary}; }}
"""


def _view_rules(t: Tokens) -> str:
    return f"""
QListView, QTableWidget, QPlainTextEdit {{
    background: {t.card};
    border: 1px solid {t.border};
    border-radius: {t.radius}px;
    selection-background-color: {t.selection};
    selection-color: {t.text};
}}
"""


def _tab_and_status_rules(t: Tokens) -> str:
    return f"""
QTabBar::tab {{
    background: transparent;
    border: none;
    padding: 8px 14px;
    color: {t.muted};
}}
QTabBar::tab:selected {{
    color: {t.primary};
    border-bottom: 2px solid {t.primary};
}}
QStatusBar {{ background: {t.card}; border-top: 1px solid {t.border}; }}
"""


def _top_bar_rules(t: Tokens) -> str:
    """The top bar (M8-T04): a white strip; its tab buttons are flat, the current one is marked."""
    return f"""
QFrame#TopBar {{ background: {t.card}; border-bottom: 1px solid {t.border}; }}
QPushButton[tab="true"] {{
    background: transparent;
    border: none;
    border-bottom: 2px solid transparent;
    border-radius: 0px;
    padding: 10px 14px;
    color: {t.muted};
}}
QPushButton[tab="true"][current="true"] {{
    color: {t.primary};
    border-bottom: 2px solid {t.primary};
}}
"""


def _search_rules(t: Tokens) -> str:
    """The search page (M8-T05): a large search box, thin splitter handles, bare lists in cards."""
    return f"""
QLineEdit[role="search"] {{
    font-size: {t.font_size_pt + 2}pt;
    border-radius: {t.radius}px;
    padding: 6px 12px;
}}
QSplitter::handle {{ background: transparent; width: 8px; height: 8px; }}
QFrame[card="true"] QAbstractItemView {{
    background: {t.card};
    border: none;
    border-radius: 0px;
}}
"""


def _dialog_rules(t: Tokens) -> str:
    """Dialogs and pages (M8-T07): the notice banner with its accent, muted bold table headers."""
    return f"""
QFrame[role="notice"] {{
    background: {t.selection};
    border: none;
    border-left: 3px solid {t.primary};
    border-radius: {t.radius}px;
    padding: 8px 12px;
}}
QHeaderView::section {{
    background: {t.card};
    color: {t.muted};
    font-weight: 600;
    border: none;
    border-bottom: 1px solid {t.border};
    padding: 6px 8px;
}}
"""


def _scroll_rules(t: Tokens) -> str:
    return f"""
QScrollBar:vertical {{ background: transparent; width: {SCROLL_WIDTH_PX}px; margin: 0; }}
QScrollBar:horizontal {{ background: transparent; height: {SCROLL_WIDTH_PX}px; margin: 0; }}
QScrollBar::handle {{
    background: {t.border};
    border-radius: 4px;
    min-height: 24px;
    min-width: 24px;
}}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
"""


def _page_rules(t: Tokens) -> str:
    """Every page, stack and scroll area paints the page colour, so no default dark fill shows."""
    return f"""
QStackedWidget > QWidget, QScrollArea, QScrollArea > QWidget > QWidget {{ background: {t.page}; }}
"""


def _check_rules(t: Tokens) -> str:
    """Check boxes and radio buttons: a visible outlined box, filled with the accent when on."""
    return f"""
QCheckBox::indicator, QRadioButton::indicator {{
    width: {CHECK_SIZE_PX}px;
    height: {CHECK_SIZE_PX}px;
    border: 1px solid {t.muted};
    background: {t.card};
}}
QCheckBox::indicator {{ border-radius: {CHECK_RADIUS_PX}px; }}
QRadioButton::indicator {{ border-radius: {RADIO_RADIUS_PX}px; }}
QCheckBox::indicator:hover, QRadioButton::indicator:hover {{ border-color: {t.primary}; }}
QCheckBox::indicator:checked, QRadioButton::indicator:checked {{
    background: {t.primary};
    border-color: {t.primary};
}}
QCheckBox::indicator:disabled, QRadioButton::indicator:disabled {{
    background: {t.page};
    border-color: {t.border};
}}
"""


def _agents_rules(t: Tokens) -> str:
    """The AI agents section (M12-T06): the pending badge in the top bar and the code boxes."""
    return f"""
QToolButton#AgentsBadge {{
    background: {t.warning};
    color: {t.primary_text};
    border: none;
    border-radius: {t.radius}px;
    padding: 2px 8px;
    font-weight: 600;
}}
QPlainTextEdit[role="code"] {{ font-family: Consolas, monospace; }}
"""
