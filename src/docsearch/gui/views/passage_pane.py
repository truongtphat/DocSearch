"""The passage pane of the Contracts screen (M15-T26): the page of the chosen field, marked.

A card titled "Page": one line with the page and its state, a note when the passage cannot be
marked or the text is shown instead of the page, and the page canvas below. The pane draws the
state of :class:`PassageViewModel` and nothing else; every visible text comes from the catalog.
The pane never takes the focus: a page that loads leaves the answers and the field list as they
are. Its canvas is a Tab stop after the answers (:meth:`focus_chain`).
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Final

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from docsearch.domain.document_fields import ReadField
from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import PASSAGE_PANE, named
from docsearch.gui.viewmodels.contract_ports import FieldKey
from docsearch.gui.viewmodels.passage_vm import PassageViewModel
from docsearch.gui.widgets.card import Card
from docsearch.gui.widgets.page_canvas import PageCanvas
from docsearch.gui.widgets.polish import set_properties

# A passage is one mark on the page: it is the current one (drawn stronger).
PASSAGE_MARK_INDEX = 0
PASSAGE_DELAY_MS: Final = 150  # the page loads this long after the last change of field
# The file and the read field of the chosen field of the selected contract, or None.
PassageRequest = Callable[[FieldKey], tuple[Path, ReadField] | None]


def _muted_line(parent: QWidget) -> QLabel:
    label = QLabel(parent)
    label.setWordWrap(True)
    set_properties(label, {"role": "muted"})
    return label


def _show_line(label: QLabel, text: str) -> None:
    """Set a line; an empty line is hidden, so it takes no height (as the preview does)."""
    label.setText(text)
    label.setVisible(bool(text))


class PassagePane(QWidget):
    """The page card of the Contracts screen, drawn from :class:`PassageViewModel`."""

    def __init__(
        self,
        vm: PassageViewModel,
        catalog: Catalog,
        request: PassageRequest,
        parent: QWidget | None = None,
        *,
        object_name: str = PASSAGE_PANE,
    ) -> None:
        super().__init__(parent)
        self._vm = vm
        self._catalog = catalog
        self._request = request
        self._chosen: FieldKey | None = None
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(PASSAGE_DELAY_MS)
        self._timer.timeout.connect(self._load)
        named(self, object_name)
        self._card = Card("", self)
        self._line = QLabel(self)
        self._line.setWordWrap(True)
        self._note = _muted_line(self)
        self._unmarked = _muted_line(self)
        self._canvas = PageCanvas(self)
        self._vm.use_view_width(self._canvas.device_width)
        self._card.body().addWidget(self._line)
        self._card.body().addWidget(self._note)
        self._card.body().addWidget(self._unmarked)
        self._card.body().addWidget(self._canvas, 1)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.addWidget(self._card)
        self._unsubscribe = vm.subscribe(self.redraw)
        self._unsubscribe_texts = catalog.subscribe(self.apply_texts)
        self.apply_texts()

    def focus_chain(self) -> tuple[QWidget, ...]:
        """The Tab stops of the pane: the page view and the text view (only one is shown)."""
        return self._canvas.views()

    def apply_texts(self) -> None:
        """Set the title and the accessible name, then draw the state in the catalog's language."""
        self._card.set_title(self._catalog.t("passage.title"))
        self.setAccessibleName(self._catalog.t("passage.a11y_pane"))
        self.redraw()

    def redraw(self) -> None:
        """Draw the page or the nothing-chosen state; the lines hide when they are empty."""
        line = self._line_text()
        self._line.setText(line)
        self._line.setVisible(bool(line))
        _show_line(self._note, self._layout_note_text())
        _show_line(self._unmarked, self._unmarked_text())
        current = self._vm.current
        if current is None:
            self._canvas.clear()
        else:
            self._canvas.show_preview(current, PASSAGE_MARK_INDEX)

    def _line_text(self) -> str:
        vm = self._vm
        if vm.preparing:
            return self._t("preview.preparing_layout")
        if vm.busy:
            return self._t("preview.busy")
        if vm.error is not None:
            return self._t(vm.error)
        page = vm.shown_page
        if page is None:
            return self._t("passage.nothing")
        if vm.shown_pages is not None:
            return self._t("preview.layout_page", page=page, pages=vm.shown_pages)
        return self._t("passage.page", page=page)

    def _layout_note_text(self) -> str:
        """The text of the page is shown instead: Word could not lay the file out."""
        current = self._vm.current
        if current is not None and current.layout_note:
            return self._t("preview.layout_unavailable")
        return ""

    def _unmarked_text(self) -> str:
        return self._t("passage.unmarked") if self._vm.unmarked else ""

    def _t(self, key: str, **params: object) -> str:
        return self._catalog.t(key, **params)

    def choose(self, key: FieldKey | None) -> None:
        """The chosen field changed. Its page loads after a short wait; no field clears it now."""
        self._chosen = key
        if key is None:
            self._timer.stop()
            self._load()
        else:
            self._timer.start()

    def _load(self) -> None:
        """Ask the view model for the page of the chosen field, or clear the page."""
        request = None if self._chosen is None else self._request(self._chosen)
        if request is None:
            self._vm.clear()
        else:
            self._vm.show(*request)

    def dispose(self) -> None:
        """Stop listening to the view model and the catalog; the page is closing."""
        self._unsubscribe()
        self._unsubscribe_texts()
        self._timer.stop()
