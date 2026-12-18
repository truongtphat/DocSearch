"""Set the dynamic properties the theme selects on (M14-T04) and restyle the widget.

The stylesheet picks controls by dynamic properties (``primary``, ``variant``, ``role``, ``tone``,
``active``). A property changed after the widget is polished only takes effect once the widget is
unpolished and polished again, so every shared widget changes its properties through here.
"""

from __future__ import annotations

from collections.abc import Mapping

from PySide6.QtWidgets import QWidget


def set_properties(widget: QWidget, values: Mapping[str, str | None]) -> None:
    """Set each dynamic property; a ``None`` value removes it. Then restyle the widget once."""
    for name, value in values.items():
        widget.setProperty(name, value)
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()
