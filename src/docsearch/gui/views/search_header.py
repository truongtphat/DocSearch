"""The header of the Search tab (M14-T08): the search box row, the "Searching for" strip, and the
chip row with the Advanced toggle at its end.

A chip sets the file types and runs the search, as the Advanced panel's boxes do; the two stay in
step because both draw the view model. The history menu (▾, :class:`HistoryMenu`) reruns a recent or
saved search, deletes a recent one and renames or deletes a saved one. Every visible text comes
from the catalog.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import (
    HISTORY_BUTTON,
    SEARCH_BOX,
    SEARCH_BUTTON,
    TYPE_CHIP_ALL,
    TYPE_CHIP_EXCEL,
    TYPE_CHIP_PDF,
    TYPE_CHIP_WORD,
)
from docsearch.gui.viewmodels.saved_searches_vm import SavedSearchesViewModel
from docsearch.gui.viewmodels.search_strip import strip_text
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.viewmodels.type_counts import TypeBucket, buckets_of, kinds_of
from docsearch.gui.views.history_menu import HistoryMenu
from docsearch.gui.views.saved_searches_view import SavedSearchesView
from docsearch.gui.widgets.chips import ChipGroup
from docsearch.gui.widgets.keycap import Keycap
from docsearch.gui.widgets.own_mark import mark_own_glyph

SEARCH_BOX_MIN_HEIGHT_PX = 36
# The object name of each type chip, by its key (the feature-map test finds them by name).
TYPE_CHIP_NAMES: dict[str, str] = {
    TypeBucket.ALL.value: TYPE_CHIP_ALL,
    TypeBucket.PDF.value: TYPE_CHIP_PDF,
    TypeBucket.WORD.value: TYPE_CHIP_WORD,
    TypeBucket.EXCEL.value: TYPE_CHIP_EXCEL,
}
CHIP_LABEL_KEYS: dict[TypeBucket, str] = {
    TypeBucket.ALL: "chips.all",
    TypeBucket.PDF: "chips.pdf",
    TypeBucket.WORD: "chips.word",
    TypeBucket.EXCEL: "chips.excel",
}


def _chosen_buckets(
    shown: frozenset[TypeBucket], clicked: frozenset[TypeBucket]
) -> frozenset[TypeBucket]:
    """The chips after a click, given the chips shown before it and the ones checked now.

    All is checked exactly when no kind is: clicking All clears the kinds; clicking a kind while
    All is checked leaves All; clearing the last kind checks All again.
    """
    if TypeBucket.ALL in clicked and TypeBucket.ALL not in shown:
        return frozenset({TypeBucket.ALL})
    kinds = clicked - {TypeBucket.ALL}
    return frozenset(kinds) if kinds else frozenset({TypeBucket.ALL})


class SearchHeader(QWidget):
    """The box row, the strip and the chip row (with the options toggle) of the Search tab."""

    def __init__(
        self,
        search: SearchViewModel,
        catalog: Catalog,
        toggle: QWidget,
        *,
        saved: SavedSearchesViewModel | None = None,
        saved_view: SavedSearchesView | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        # Keep strong references to the view models; the page and the menus hold the widgets.
        self._search = search
        self._catalog = catalog
        self._saved_view = saved_view
        self._shown: frozenset[TypeBucket] = frozenset({TypeBucket.ALL})
        self.edit = QLineEdit(self)
        self.edit.setObjectName(SEARCH_BOX)
        self.edit.setProperty("role", "search")
        self.edit.setMinimumHeight(SEARCH_BOX_MIN_HEIGHT_PX)
        self.edit.setClearButtonEnabled(True)
        self.edit.textChanged.connect(self._on_text_changed)
        self.run_button = QPushButton(self)
        self.run_button.setObjectName(SEARCH_BUTTON)
        self.run_button.setProperty("primary", True)
        self._icon = QLabel(self)
        self._enter = Keycap(catalog.t("search.enter"), self)
        self._history = None if saved is None else self._history_button(saved)
        self._strip = QLabel(self)
        self._strip.setProperty("role", "muted")
        self._chips = ChipGroup(
            [(bucket.value, "") for bucket in TypeBucket], exclusive=False, parent=self
        )
        self._chips.set_object_names(TYPE_CHIP_NAMES)
        self._chips.selection_changed.connect(self._on_chip_clicked)
        self._build_layout(toggle)
        catalog.subscribe(self._apply_texts)
        self._apply_texts()
        self.redraw()

    # --- building --------------------------------------------------------------------------
    def _history_button(self, saved: SavedSearchesViewModel) -> QToolButton:
        button = QToolButton(self)
        button.setObjectName(HISTORY_BUTTON)
        button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        button.setMenu(HistoryMenu(saved, self._catalog, self._saved_view, button))
        mark_own_glyph(button)
        return button

    def _build_layout(self, toggle: QWidget) -> None:
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        box = QHBoxLayout()
        box.addWidget(self._icon)
        box.addWidget(self.edit, 1)
        box.addWidget(self._enter)
        if self._history is not None:
            box.addWidget(self._history)
        box.addWidget(self.run_button)
        column.addLayout(box)
        column.addWidget(self._strip)
        chips = QHBoxLayout()
        chips.addWidget(self._chips)
        chips.addStretch(1)
        chips.addWidget(toggle)
        column.addLayout(chips)

    # --- texts -----------------------------------------------------------------------------
    def _apply_texts(self) -> None:
        translate = self._catalog.t
        self.edit.setPlaceholderText(translate("search.placeholder"))
        self.run_button.setText(translate("search.button"))
        self._icon.setText(translate("search.icon"))
        if self._history is not None:
            self._history.setText(translate("search.history_mark"))
            self._history.setToolTip(translate("search.history"))
        self._chips.set_labels(
            {bucket.value: translate(key) for bucket, key in CHIP_LABEL_KEYS.items()}
        )
        self.redraw()

    # --- drawing ---------------------------------------------------------------------------
    def redraw(self) -> None:
        """Draw the view model: query, types, counts, strip and Enter hint. Starts no search."""
        self._redraw_edit()
        self._shown = buckets_of(self._search.types)
        self._chips.select(bucket.value for bucket in self._shown)
        counts = self._search.type_counts
        self._chips.set_counts(
            {bucket.value: None if counts is None else counts.of(bucket) for bucket in TypeBucket}
        )
        text = strip_text(self._search.explanation, self._catalog.t)
        self._strip.setText("" if text is None else text)
        self._strip.setVisible(text is not None)
        self._enter.setVisible(bool(self.edit.text()))

    def _redraw_edit(self) -> None:
        """Show the query; the text change it causes is not a new search (M5-T06)."""
        if self.edit.text() == self._search.query:
            return
        was_blocked = self.edit.blockSignals(True)
        self.edit.setText(self._search.query)
        self.edit.blockSignals(was_blocked)

    # --- user input ------------------------------------------------------------------------
    def _on_text_changed(self, text: str) -> None:
        self._enter.setVisible(bool(text))

    def _on_chip_clicked(self, keys: tuple[str, ...]) -> None:
        """A chip sets the types and runs the search, once; the other options are kept."""
        chosen = _chosen_buckets(self._shown, frozenset(TypeBucket(key) for key in keys))
        self._chips.select(bucket.value for bucket in chosen)
        self._shown = chosen
        kinds = kinds_of(chosen)
        if kinds == self._search.types:
            return
        self._search.set_types(kinds)
        self._search.run()
