"""The slim status footer, one calm line on every tab (M5-T07, slimmed in M14-T06).

It draws the state from ``footer_state``: a status dot, one plain sentence (a click opens the
Overview tab), the progress bar while OCR reads, one Pause, Resume or Start button, and the ``⋯``
menu that holds Start, Update now and Details. Nothing here touches the index: the buttons call
the view model or the callbacks. The sentence may shrink (its full text is in the tooltip), so
the footer always fits the window.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Final

from PySide6.QtCore import Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QHBoxLayout, QLabel, QProgressBar, QPushButton, QSizePolicy, QWidget

from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.activity_vm import (
    PROGRESS_SCALE,
    StatusLine,
    progress_value,
    status_line,
)
from docsearch.gui.viewmodels.footer_state import (
    FooterDot,
    FooterState,
    PauseButton,
    footer_state,
)
from docsearch.gui.viewmodels.shell_vm import ShellState, ShellViewModel
from docsearch.gui.widgets.buttons import ActionButton, Variant
from docsearch.gui.widgets.footer_menu import FooterMenu
from docsearch.gui.widgets.pill import StatusPill, Tone

DOT_WIDTH_PX: Final = 12
_DOT_TONE: Final[dict[FooterDot, Tone]] = {
    FooterDot.READY: Tone.SUCCESS,
    FooterDot.BUSY: Tone.NEUTRAL,
    FooterDot.PAUSED: Tone.WARNING,
    FooterDot.STOPPED: Tone.DANGER,
}
# The Start button of a stopped indexer is labelled Resume (milestone M14-T06, step 1).
_BUTTON_KEYS: Final[dict[PauseButton, str]] = {
    PauseButton.PAUSE: "control.pause",
    PauseButton.RESUME: "control.resume",
    PauseButton.START: "control.resume",
}
_PRIMARY_BUTTONS: Final = frozenset({PauseButton.RESUME, PauseButton.START})


class _Sentence(QLabel):
    """The status sentence; a click calls ``on_click`` (it opens the Overview tab)."""

    def __init__(self, on_click: Callable[[], None], parent: QWidget) -> None:
        super().__init__(parent)
        self._on_click = on_click
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt name
        if event.button() == Qt.MouseButton.LeftButton:
            self._on_click()
        super().mousePressEvent(event)


class StatusBar(QWidget):
    """Dot, sentence, progress, one control button and the ``⋯`` menu for the background work."""

    def __init__(
        self,
        shell: ShellViewModel,
        catalog: Catalog,
        on_details: Callable[[], None] | None = None,
        parent: QWidget | None = None,
        *,
        on_overview: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(parent)
        self._shell = shell
        self._catalog = catalog
        self._on_overview = on_overview
        self._line: StatusLine | None = None
        self._button = PauseButton.NONE
        self._dot = StatusPill(tone=Tone.NEUTRAL, parent=self)
        self._dot.setFixedWidth(DOT_WIDTH_PX)
        self.label = _Sentence(self._open_overview, self)
        self.label.setProperty("role", "muted")
        # Let the sentence give way when the window is narrow, so the footer is never cut off.
        self.label.setMinimumWidth(0)
        self.label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self._progress = QProgressBar(self)
        self._progress.setRange(0, PROGRESS_SCALE)
        self._progress.setTextVisible(False)
        self._pause = ActionButton(variant=Variant.GHOST, parent=self)
        self._pause.clicked.connect(self._on_button)
        self.menu = FooterMenu(
            catalog,
            start=shell.start_indexer,
            update=shell.update_now,
            details=on_details,
            parent=self,
        )
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._dot)
        layout.addWidget(self.label, 1)
        layout.addWidget(self._progress)
        layout.addWidget(self._pause)
        layout.addWidget(self.menu)
        self._unsubscribers = [shell.subscribe(self.show_state)]
        catalog.subscribe(self._on_language_changed)
        self._apply_texts()
        self.show_state(shell.state)

    @property
    def line(self) -> StatusLine | None:
        """The line drawn last."""
        return self._line

    def status_text(self) -> str:
        """The sentence shown in the label."""
        return self.label.text()

    def pause_button_text(self) -> str:
        """The text of the Pause/Resume/Start button."""
        return self._pause.text()

    def show_state(self, state: ShellState) -> None:
        """Draw the footer for ``state``: sentence, dot, progress, the button and the menu."""
        line = status_line(state.status, state.daemon, self._catalog)
        foot = footer_state(line, state.daemon)
        self._line = line
        self._button = foot.button
        text = self._catalog.t(foot.text_key, **foot.params)
        self.label.setText(text)
        self.label.setToolTip(text)  # the whole sentence, also when the label is cut short
        self._dot.set_tone(_DOT_TONE[foot.dot])
        self._progress.setVisible(line.progress is not None)
        self._progress.setValue(progress_value(line.progress))
        self._draw_button(foot)
        self.menu.set_start_enabled(line.can_start)

    def dispose(self) -> None:
        """Stop listening to the view model and the catalog."""
        for unsubscribe in self._unsubscribers:
            unsubscribe()

    def _draw_button(self, foot: FooterState) -> None:
        key = _BUTTON_KEYS.get(foot.button)
        self._pause.setVisible(key is not None)
        if key is not None:
            self._pause.setText(self._catalog.t(key))
        self._pause.setEnabled(foot.button_enabled)
        _set_primary(self._pause, foot.button in _PRIMARY_BUTTONS)

    def _on_button(self) -> None:
        if self._button is PauseButton.START:
            self._shell.start_indexer()
        elif self._button is PauseButton.RESUME:
            self._shell.resume_ocr()
        elif self._button is PauseButton.PAUSE:
            self._shell.pause_ocr()

    def _open_overview(self) -> None:
        if self._on_overview is not None:
            self._on_overview()

    def _on_language_changed(self) -> None:
        self._apply_texts()
        self.show_state(self._shell.state)

    def _apply_texts(self) -> None:
        self.menu.retranslate()
        self.label.setAccessibleName(self._catalog.t("status.open_overview"))


def _set_primary(button: QPushButton, primary: bool) -> None:
    """Draw ``button`` in the primary colour (or not); re-polish so the stylesheet follows."""
    if button.property("primary") == primary:
        return
    button.setProperty("primary", primary)
    style = button.style()
    style.unpolish(button)
    style.polish(button)
