"""Tooltip text with a shortcut, and a check for icon-only buttons without a tooltip (M14-T04).

The screen tests call :func:`icon_buttons_without_tooltip` on every rebuilt screen; the list must
stay empty. The widgets here take ready text from the caller, so the helper adds no words of its
own.
"""

from __future__ import annotations

from PySide6.QtWidgets import QAbstractButton, QWidget


def tooltip_text(tooltip: str, shortcut: str = "") -> str:
    """``tooltip`` with the shortcut in brackets, e.g. ``"Save (Ctrl+S)"``.

    Without a shortcut the tooltip is returned unchanged.
    """
    if not shortcut:
        return tooltip
    if not tooltip:
        return shortcut
    return f"{tooltip} ({shortcut})"


def icon_buttons_without_tooltip(root: QWidget) -> list[str]:
    """Names of every button under ``root`` (or ``root`` itself) that has no text and no tooltip.

    A button with text is labelled by its text, so it is not listed. The name is the object name,
    or the class name when the object has none.
    """
    buttons: list[QAbstractButton] = root.findChildren(QAbstractButton)
    if isinstance(root, QAbstractButton):
        buttons.insert(0, root)
    return [_name(button) for button in buttons if _is_unlabelled(button)]


def _is_unlabelled(button: QAbstractButton) -> bool:
    return not button.text().strip() and not button.toolTip().strip()


def _name(button: QAbstractButton) -> str:
    return button.objectName() or button.metaObject().className()
