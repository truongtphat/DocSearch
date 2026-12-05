"""The background line of the status bar (M5-T07): activity, progress, time left, controls.

It draws the ``StatusLine`` of the shell's state. Pause and Resume, Start, Update now and
Details call the view model or the callback; nothing here touches the index.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtWidgets import QHBoxLayout, QLabel, QProgressBar, QPushButton, QWidget

from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.activity_vm import (
    PROGRESS_SCALE,
    StatusLine,
    progress_value,
    status_line,
)
from docsearch.gui.viewmodels.shell_vm import ShellState, ShellViewModel


class StatusBar(QWidget):
    """Label, progress bar and the control buttons for the background work."""

    def __init__(
        self,
        shell: ShellViewModel,
        catalog: Catalog,
        on_details: Callable[[], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._shell = shell
        self._catalog = catalog
        self._line: StatusLine | None = None
        self.label = QLabel(self)
        self.label.setProperty("role", "muted")
        self._progress = QProgressBar(self)
        self._progress.setRange(0, PROGRESS_SCALE)
        self._progress.setTextVisible(False)
        self._pause = QPushButton(self)
        self._pause.clicked.connect(self._toggle_pause)
        self._start = QPushButton(self)
        self._start.clicked.connect(self._shell.start_indexer)
        self._update = QPushButton(self)
        self._update.clicked.connect(self._shell.update_now)
        self._details: QPushButton | None = None
        if on_details is not None:
            self._details = QPushButton(self)
            self._details.setFlat(True)
            self._details.clicked.connect(on_details)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.label, 1)
        for widget in (self._progress, self._pause, self._start, self._update, self._details):
            if widget is not None:
                layout.addWidget(widget)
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
        """The text of the Pause/Resume button."""
        return self._pause.text()

    def show_state(self, state: ShellState) -> None:
        """Draw the line for ``state``: text, progress, and which buttons are offered."""
        line = status_line(state.status, state.daemon, self._catalog)
        self._line = line
        self.label.setText(self._catalog.t(line.text_key, **line.params))
        if line.eta_text is None:
            self.label.setToolTip("")
        else:
            self.label.setToolTip(line.eta_text)
        self._progress.setVisible(line.progress is not None)
        self._progress.setValue(progress_value(line.progress))
        self._pause.setVisible(line.can_pause)
        self._pause.setText(self._catalog.t("control.resume" if line.paused else "control.pause"))
        self._start.setVisible(line.can_start)

    def dispose(self) -> None:
        """Stop listening to the view model and the catalog."""
        for unsubscribe in self._unsubscribers:
            unsubscribe()

    def _toggle_pause(self) -> None:
        if self._line is not None and self._line.paused:
            self._shell.resume_ocr()
        else:
            self._shell.pause_ocr()

    def _on_language_changed(self) -> None:
        self._apply_texts()
        self.show_state(self._shell.state)

    def _apply_texts(self) -> None:
        self._start.setText(self._catalog.t("control.start"))
        self._update.setText(self._catalog.t("control.update_now"))
        if self._details is not None:
            self._details.setText(self._catalog.t("control.details"))
