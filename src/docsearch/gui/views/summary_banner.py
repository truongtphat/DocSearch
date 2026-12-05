"""The morning summary banner above the results (M5-T09). Hidden when there is no summary."""

from __future__ import annotations

from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QWidget

from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.summary_vm import SummaryViewModel, summary_text


class SummaryBanner(QFrame):
    """One line of text and a Dismiss button. Shown only while the view model has a summary."""

    def __init__(
        self, vm: SummaryViewModel, catalog: Catalog, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self._vm = vm
        self._catalog = catalog
        self.setProperty("role", "notice")
        self._label = QLabel(self)
        self._label.setWordWrap(True)
        self._dismiss = QPushButton(self)
        self._dismiss.clicked.connect(self._vm.dismiss)
        layout = QHBoxLayout(self)
        layout.addWidget(self._label, 1)
        layout.addWidget(self._dismiss)
        self._unsubscribers = [vm.subscribe(self._redraw), catalog.subscribe(self._apply_texts)]
        self._apply_texts()
        self._redraw()

    def label_text(self) -> str:
        """The sentence the banner shows; empty when hidden."""
        return self._label.text()

    def dispose(self) -> None:
        """Stop listening to the view model and the catalog."""
        for unsubscribe in self._unsubscribers:
            unsubscribe()

    def _apply_texts(self) -> None:
        self._dismiss.setText(self._catalog.t("summary.dismiss"))
        self._redraw()

    def _redraw(self) -> None:
        summary = self._vm.summary
        self._label.setText("" if summary is None else summary_text(summary, self._catalog))
        self.setVisible(summary is not None)
