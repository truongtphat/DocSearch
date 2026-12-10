"""The search page of the main window (M5-T03; cards since M8-T05).

Top to bottom: a search card (the search box, the Search button and the filter row), the summary
banner and the index banner, then three cards side by side in a splitter: saved searches
(collapsible), results (the count on the right of the title) and preview. Export and Save are
tool buttons at the right end of the filter row.

Typing never starts a search (a code or phrase is often typed in pieces); Enter and the Search
button search, and Down moves into the result list (D-062). Every visible text comes from the
catalog. The page only draws the view models' state and forwards user actions.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QEvent, QModelIndex, QObject, Qt
from PySide6.QtGui import QAction, QKeyEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListView,
    QMainWindow,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from docsearch.domain.search_spec import SortOrder
from docsearch.gui.actions import ActionsViewModel
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.preview_vm import PreviewViewModel
from docsearch.gui.viewmodels.saved_searches_vm import SavedSearchesViewModel
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.viewmodels.summary_vm import SummaryViewModel
from docsearch.gui.views.filter_bar import FilterBar
from docsearch.gui.views.preview_split import split_cards
from docsearch.gui.views.result_actions_view import ResultActionsView
from docsearch.gui.views.saved_searches_view import SavedSearchesView
from docsearch.gui.views.summary_banner import SummaryBanner
from docsearch.gui.widgets.card import Card
from docsearch.gui.widgets.preview import PreviewWidget
from docsearch.gui.widgets.result_delegate import HitDelegate
from docsearch.gui.widgets.result_list import ResultListModel
from docsearch.gui.widgets.result_list_view import ResultListView

SEARCH_BOX_MIN_HEIGHT_PX = 36


class SearchPage(QWidget):
    """Search card, banner, then the saved searches, results and preview cards."""

    def __init__(
        self,
        search: SearchViewModel,
        catalog: Catalog,
        host: QMainWindow,
        *,
        preview: PreviewViewModel | None = None,
        actions: ActionsViewModel | None = None,
        saved: SavedSearchesViewModel | None = None,
        summary: SummaryViewModel | None = None,
        advanced_open: bool = False,
        remember_advanced_open: Callable[[bool], None] | None = None,
    ) -> None:
        super().__init__(host)
        # Keep strong references to the view models and the widgets this page holds.
        self._search = search
        self._catalog = catalog
        self._preview_vm = preview
        self._summary_banner: SummaryBanner | None = None
        self._result_actions: ResultActionsView | None = None
        self._saved_view: SavedSearchesView | None = None
        self._saved_card: Card | None = None
        self._preview_card: Card | None = None
        if summary is not None:
            self._summary_banner = SummaryBanner(summary, catalog, self)
        self._build_widgets()
        self._list_model = ResultListModel(
            search.results, self, files=search.files, shows_groups=lambda: search.showing_groups
        )
        self._list.setModel(self._list_model)
        self._list.setItemDelegate(HitDelegate(self._list_model, catalog, self))
        self._list.selectionModel().currentChanged.connect(self._on_current_changed)
        self._list_model.modelReset.connect(self._sync_row_sizes)
        self._sync_row_sizes()
        if actions is not None:
            self._result_actions = ResultActionsView(
                host, self._list, self._list_model, actions, catalog
            )
        if saved is not None:
            self._saved_view = SavedSearchesView(host, saved, search, catalog)
        self.filters = FilterBar(
            search,
            catalog,
            host,
            self,
            trailing=self._trailing_actions(),
            advanced_open=advanced_open,
            remember_open=remember_advanced_open,
        )
        self._build_layout()
        self._unsubscribers = [search.subscribe(self._redraw)]
        catalog.subscribe(self._apply_texts)
        self._apply_texts()
        self._redraw()

    # --- building --------------------------------------------------------------------------
    def _build_widgets(self) -> None:
        self._edit = QLineEdit(self)
        self._edit.setProperty("role", "search")
        self._edit.setMinimumHeight(SEARCH_BOX_MIN_HEIGHT_PX)
        self._edit.textChanged.connect(self._on_text_changed)
        self._edit.returnPressed.connect(self._run_now)
        self._edit.installEventFilter(self)
        self._run_button = QPushButton(self)
        self._run_button.setProperty("primary", True)
        self._run_button.clicked.connect(lambda _checked=False: self._run_now())
        self._banner = QLabel(self)
        self._banner.setWordWrap(True)
        self._banner.setProperty("role", "muted")
        self._message = QLabel(self)
        self._message.setProperty("role", "muted")
        self._results_title = QLabel(self)
        self._results_title.setProperty("role", "title")
        # "Filtered: ..." names the options in use (M11-T14); hidden when every option is default.
        self._filtered = QLabel(self)
        self._filtered.setProperty("role", "muted")
        self._list = ResultListView(self, self._toggle_row)
        self._list.setFrameShape(QFrame.Shape.NoFrame)
        self._list.setSelectionMode(QListView.SelectionMode.SingleSelection)
        self._preview: PreviewWidget | None = None
        if self._preview_vm is not None:
            self._preview = PreviewWidget(self._preview_vm, self._catalog, self)

    def _sync_row_sizes(self) -> None:
        """Rows of one size give the fast layout; grouped rows differ in height (sub-rows)."""
        self._list.setUniformItemSizes(not self._list_model.grouped)

    def _toggle_row(self, row: int, expanded: bool | None) -> bool:
        """Expand, collapse or toggle the file row ``row`` (arrow, Right, Left, Enter)."""
        return self._list_model.set_expanded(row, expanded)

    def _trailing_actions(self) -> list[QAction]:
        """Export and Save, when the app offers them, for the right end of the filter row."""
        actions: list[QAction] = []
        if self._result_actions is not None:
            actions.append(self._result_actions.export_action)
        if self._saved_view is not None:
            actions.append(self._saved_view.save_action)
        return actions

    def _build_layout(self) -> None:
        column = QVBoxLayout(self)
        column.addWidget(self._search_card())
        if self._summary_banner is not None:
            column.addWidget(self._summary_banner)
        column.addWidget(self._banner)
        column.addWidget(self._cards_row(), 1)

    def _search_card(self) -> Card:
        """Row 1: the search box and the primary button. Row 2: the filter row."""
        card = Card("", self)
        row = QHBoxLayout()
        row.addWidget(self._edit, 1)
        row.addWidget(self._run_button)
        card.body().addLayout(row)
        card.body().addWidget(self.filters)
        return card

    def _cards_row(self) -> QSplitter:
        """Saved searches (if the app has them), results, and the preview (if it has one)."""
        saved = self._saved_card_widget()
        preview = self._preview_card_widget()
        return split_cards(saved, self._results_card(), preview)

    def _saved_card_widget(self) -> Card | None:
        if self._saved_view is None:
            return None
        self._saved_card = Card("", self)
        self._saved_card.body().addWidget(self._saved_view.panel, 1)
        return self._saved_card

    def _results_card(self) -> Card:
        """The results title, the count on its right, then the list (no frame of its own)."""
        card = Card("", self)
        card.body().addWidget(self._filtered)
        head = QHBoxLayout()
        head.addWidget(self._results_title)
        head.addStretch(1)
        head.addWidget(self._message)
        card.body().addLayout(head)
        card.body().addWidget(self._list, 1)
        return card

    def _preview_card_widget(self) -> Card | None:
        if self._preview is None:
            return None
        self._preview_card = Card("", self)
        self._preview_card.body().addWidget(self._preview, 1)
        return self._preview_card

    def dispose(self) -> None:
        """Stop listening to the view models and release the parts (the window is closing)."""
        for unsubscribe in self._unsubscribers:
            unsubscribe()
        if self._preview is not None:
            self._preview.dispose()
        if self._result_actions is not None:
            self._result_actions.dispose()
        if self._saved_view is not None:
            self._saved_view.dispose()
        if self._summary_banner is not None:
            self._summary_banner.dispose()
        self._list_model.close()

    def focus_search(self) -> None:
        """Put the cursor in the search box, with its text selected."""
        self._edit.setFocus()
        self._edit.selectAll()

    # --- texts -----------------------------------------------------------------------------
    def _apply_texts(self) -> None:
        self._edit.setPlaceholderText(self._catalog.t("search.placeholder"))
        self._run_button.setText(self._catalog.t("search.button"))
        self._results_title.setText(self._catalog.t("results.title"))
        if self._saved_card is not None:
            self._saved_card.set_title(self._catalog.t("saved.title"))
        if self._preview_card is not None:
            self._preview_card.set_title(self._catalog.t("preview.title"))
        self._list.viewport().update()
        self._redraw()

    # --- user input ------------------------------------------------------------------------
    def eventFilter(  # noqa: N802 - Qt name
        self, watched: QObject, event: QEvent
    ) -> bool:
        """Down in the search box moves the focus into the result list."""
        if (
            watched is self._edit
            and isinstance(event, QKeyEvent)
            and event.key() == Qt.Key.Key_Down.value
        ):
            self._list.setFocus()
            return True
        return super().eventFilter(watched, event)

    def _on_text_changed(self, text: str) -> None:
        self._search.set_query(text)

    def _run_now(self) -> None:
        self._search.run()

    def _on_current_changed(self, current: QModelIndex, previous: QModelIndex) -> None:
        """A result got the focus or was clicked: preview its unit (M5-T04)."""
        del previous  # only the new row matters
        if self._preview_vm is None:
            return
        hit = self._list_model.hit_at(current.row())
        if hit is not None:
            self._preview_vm.show(hit, self._search.query)

    # --- drawing ---------------------------------------------------------------------------
    def _redraw(self) -> None:
        """Redraw everything that depends on the search view model."""
        self._redraw_edit()
        self.filters.redraw()
        self._redraw_banner()
        self._redraw_message()
        self._redraw_filtered()

    def _redraw_filtered(self) -> None:
        """The "Filtered: ..." line of the options in use; hidden when there are none."""
        text = self._search.filtered_text
        self._filtered.setText("" if text is None else text)
        self._filtered.setVisible(text is not None)

    def _redraw_edit(self) -> None:
        """Show the query; the text change it causes is not a new search (M5-T06)."""
        if self._edit.text() == self._search.query:
            return
        was_blocked = self._edit.blockSignals(True)
        self._edit.setText(self._search.query)
        self._edit.blockSignals(was_blocked)

    def _redraw_banner(self) -> None:
        text = self._search.incomplete_banner
        self._banner.setText("" if text is None else text)
        self._banner.setVisible(text is not None)

    def _redraw_message(self) -> None:
        self._message.setText(self._message_text())

    def _browse_message(self) -> str:
        """The count and the order of a browse, or that no file matches (M11-T13)."""
        if self._search.total == 0:
            return self._catalog.t("results.browse_none")
        request = self._search.active_request
        newest = request is None or request.options.sort is not SortOrder.OLDEST
        order = self._catalog.t("results.order_newest" if newest else "results.order_oldest")
        return self._catalog.t(
            "results.browse_summary", total=f"{self._search.total:,}", order=order
        )

    def _message_text(self) -> str:
        error = self._search.error
        if error is not None:
            return self._catalog.t(error)
        if self._search.busy:
            return self._catalog.t("results.busy")
        if self._search.showing_browse:
            return self._browse_message()
        return self._results_message()

    def _results_message(self) -> str:
        """The count of a typed search, or nothing for a blank query."""
        if not self._search.query.strip():
            return ""
        if self._search.total == 0:
            return self._catalog.t("results.none")
        if self._search.showing_groups:
            return self._catalog.t(
                "search.found_files",
                files=f"{self._search.total:,}",
                pages=f"{self._search.total_hits:,}",
            )
        return self._catalog.t(
            "results.summary",
            total=f"{self._search.total:,}",
            seconds=f"{self._search.elapsed:.2f}",
        )
