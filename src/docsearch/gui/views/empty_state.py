"""The empty state of the results list (M14-T08): recent searches as links and three example tips.

Shown while the search box is empty and no filter narrows the files; hidden as soon as a query
or a filter is set. A recent link reruns that search through :class:`SavedSearchesViewModel`.
Every visible text comes from the catalog.
"""

from __future__ import annotations

from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.saved_searches_vm import SavedSearchesViewModel, recent_label
from docsearch.gui.viewmodels.search_vm import SearchViewModel

EMPTY_RECENT_MAX = 5
TIP_KEYS: tuple[str, ...] = ("empty.tip1", "empty.tip2", "empty.tip3")


class EmptyState(QWidget):
    """Title, recent searches (up to five) and three tips; drawn from the view models."""

    def __init__(
        self,
        search: SearchViewModel,
        saved: SavedSearchesViewModel | None,
        catalog: Catalog,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._search = search
        self._saved = saved
        self._catalog = catalog
        self._title = QLabel(self)  # no role: a card's title role is the results card's alone
        self._recent_title = QLabel(self)
        self._recent_title.setProperty("role", "muted")
        self._recent_links = QVBoxLayout()
        self._tips = [QLabel(self) for _ in TIP_KEYS]
        layout = QVBoxLayout(self)
        layout.addWidget(self._title)
        layout.addWidget(self._recent_title)
        layout.addLayout(self._recent_links)
        for tip in self._tips:
            tip.setProperty("role", "muted")
            tip.setWordWrap(True)
            layout.addWidget(tip)
        layout.addStretch(1)
        self._unsubscribers = [search.subscribe(self.redraw)]
        if saved is not None:
            self._unsubscribers.append(saved.subscribe(self._fill_recent))
        catalog.subscribe(self._apply_texts)
        self._apply_texts()
        self.redraw()

    def dispose(self) -> None:
        """Stop listening to the view models (the window is closing)."""
        for unsubscribe in self._unsubscribers:
            unsubscribe()

    def is_empty_state(self) -> bool:
        """True when the box is empty and no filter is set: the state the page shows."""
        return not self._search.query.strip() and not self._search.filtered

    def redraw(self) -> None:
        """Show the state when it applies; the list is shown instead otherwise."""
        self.setVisible(self.is_empty_state())

    # --- texts -----------------------------------------------------------------------------
    def _apply_texts(self) -> None:
        translate = self._catalog.t
        self._title.setText(translate("empty.title"))
        self._recent_title.setText(translate("empty.recent"))
        for label, key in zip(self._tips, TIP_KEYS, strict=True):
            label.setText(translate(key))
        self._fill_recent()

    # --- recent links ----------------------------------------------------------------------
    def _fill_recent(self) -> None:
        """One link per recent search (up to five); none when the app has no saved searches."""
        while (item := self._recent_links.takeAt(0)) is not None:
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        if self._saved is None:
            self._recent_title.setVisible(False)
            return
        self._recent_title.setVisible(bool(self._saved.recent))
        for entry in self._saved.recent[:EMPTY_RECENT_MAX]:
            link = QPushButton(recent_label(entry, self._catalog.t), self)
            link.setFlat(True)
            link.setToolTip(link.text())
            link.clicked.connect(lambda _checked=False, i=entry.id: self._rerun(i))
            self._recent_links.addWidget(link)

    def _rerun(self, search_id: int) -> None:
        if self._saved is not None:
            self._saved.rerun(search_id)
