"""The desktop tests never touch the real Windows clipboard (M14-T16)."""

from __future__ import annotations

from PySide6.QtGui import QClipboard, QGuiApplication


def test_the_clipboard_of_a_test_is_not_the_real_one_and_starts_empty() -> None:
    clipboard = QGuiApplication.clipboard()

    assert not isinstance(clipboard, QClipboard)
    assert clipboard.text() == ""
    clipboard.setText("example")
    assert QGuiApplication.clipboard().text() == "example"
