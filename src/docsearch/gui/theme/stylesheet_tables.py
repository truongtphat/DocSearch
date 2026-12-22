"""Stylesheet rules of the plain tables (M14-T13) and the slim progress bar (M14-T14).

Plain tables have no grid, a thin line under each row and the selected row in the selection token.
Every rule is scoped to a property (``plain``, ``slim``), so the other tables and progress bars keep
their own look. Colours come from the tokens only.
"""

from __future__ import annotations

from docsearch.gui.theme.tokens import Tokens


def plain_table_rules(t: Tokens) -> str:
    """The plain table: card background, a 1 px row line in the border token, selection tokens."""
    return f"""
QTableView[plain="true"] {{
    background: {t.card};
    border: none;
    selection-background-color: {t.selection};
    selection-color: {t.text};
}}
QTableView[plain="true"]::item {{
    padding: 6px 8px;
    border: none;
    border-bottom: 1px solid {t.border};
}}
QTableView[plain="true"]::item:selected {{
    background: {t.selection};
    color: {t.text};
}}
"""


def slim_progress_rules(t: Tokens) -> str:
    """The thin rounded progress bar: the border token as its track, primary as its fill."""
    return f"""
QProgressBar[slim="true"] {{
    background: {t.border};
    border: none;
    border-radius: 4px;
    min-height: 8px;
    max-height: 8px;
}}
QProgressBar[slim="true"]::chunk {{
    background: {t.primary};
    border-radius: 4px;
}}
"""
