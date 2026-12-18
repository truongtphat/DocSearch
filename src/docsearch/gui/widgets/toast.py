"""A non-blocking message that shows in the bottom-right corner of a window (M14-T04).

The toast is a child frame of its window, not a window of its own. It never takes focus, lets
the mouse pass through, and hides on its own after ``duration_ms``. A second message replaces
the first one and restarts the timer, so messages never stack. Its look is the ``notice`` frame of
the theme (``QFrame[role="notice"]``).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Final

from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QWidget

from docsearch.gui.widgets.polish import set_properties

DEFAULT_DURATION_MS: Final = 2500
MARGIN_PX: Final = 16


class Toast(QFrame):
    """A short message over the bottom-right corner of ``parent``; see the module docstring."""

    def __init__(
        self,
        parent: QWidget,
        *,
        duration_ms: int = DEFAULT_DURATION_MS,
        timer_factory: Callable[[], QTimer] = QTimer,
    ) -> None:
        super().__init__(parent)
        set_properties(self, {"role": "notice"})
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._label = QLabel(self)
        QHBoxLayout(self).addWidget(self._label)
        self._timer = timer_factory()
        self._timer.setParent(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(duration_ms)
        self._timer.timeout.connect(self.hide)
        parent.installEventFilter(self)
        self.hide()

    @property
    def message(self) -> str:
        """The text now shown (empty before the first message)."""
        return self._label.text()

    def show_message(self, text: str) -> None:
        """Show ``text`` in place of any earlier message and restart the hide timer."""
        self._label.setText(text)
        self.reposition()
        self.show()
        self.raise_()
        self._timer.start()

    def reposition(self) -> None:
        """Put the toast ``MARGIN_PX`` from the bottom and right edges of the parent."""
        parent = self.parentWidget()
        if parent is None:
            return
        self.adjustSize()
        x = max(0, parent.width() - self.width() - MARGIN_PX)
        y = max(0, parent.height() - self.height() - MARGIN_PX)
        self.move(x, y)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802 - Qt name
        if watched is self.parentWidget() and event.type() == QEvent.Type.Resize:
            self.reposition()
        return super().eventFilter(watched, event)
