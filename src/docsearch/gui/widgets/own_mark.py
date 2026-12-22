"""The ``ownMark`` property: a menu button that draws its own mark (M14-T20).

The history ``▾``, the ``⋯`` buttons and the footer menu draw their own glyph. Qt would add its
arrow as well; the style sheet hides that arrow only on buttons with this property, and centres
the glyph with equal padding on both sides (``theme/stylesheet_focus.py``).
"""

from __future__ import annotations

from PySide6.QtWidgets import QAbstractButton

from docsearch.gui.widgets.polish import set_properties

OWN_MARK_PROPERTY = "ownMark"


def mark_own_glyph(button: QAbstractButton) -> None:
    """Give ``button`` the ``ownMark`` property: its glyph is its only mark."""
    set_properties(button, {OWN_MARK_PROPERTY: "true"})
