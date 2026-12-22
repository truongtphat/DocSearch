"""Stylesheet rules of the check mark of a check box (M14-T20).

A checked box shows a tick picture (``gui/resources/icons``) on the accent fill. A disabled box
that is checked keeps its tick in the disabled text colour on the border colour, so it still looks
different from an unchecked disabled box. Each picture is named after its colour
(``tick-<hex>.png``).
"""

from __future__ import annotations

from docsearch.gui.icon_files import icon_folder
from docsearch.gui.theme.tokens import Tokens


def tick_url(colour: str) -> str:
    """``url("...")`` of the tick picture drawn in ``colour`` (a hex token value)."""
    path = icon_folder() / f"tick-{colour.lstrip('#').lower()}.png"
    return f'url("{path.as_posix()}")'


def tick_rules(t: Tokens) -> str:
    """The tick of a checked check box; a checked disabled box uses the disabled text colour."""
    return f"""
QCheckBox::indicator:checked {{
    image: {tick_url(t.primary_text)};
}}
QCheckBox::indicator:checked:disabled {{
    image: {tick_url(t.disabled_text)};
    background: {t.border};
    border-color: {t.border};
}}
"""
