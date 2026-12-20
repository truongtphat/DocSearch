"""The search page of the main window (M5-T03; cards since M8-T05; header since M14-T08).

Top to bottom: a search card (the header: the search box, the "Searching for" strip and the type
chips with the Advanced toggle; then the Advanced panel), the summary banner and the index banner,
then three cards side by side in a splitter: saved searches (collapsible), results (the count and
the ⋯ menu with Save search and Export to Excel on the title's line) and preview.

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
    QListView,
    QMainWindow,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from docsearch.gui.actions import ActionsViewModel
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.preview_vm import PreviewViewModel
from docsearch.gui.viewmodels.saved_searches_vm import SavedSearchesViewModel
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.viewmodels.summary_vm import SummaryViewModel
from docsearch.gui.views.empty_state import EmptyState
from docsearch.gui.views.filter_bar import FilterBar
from docsearch.gui.views.incomplete_banner import IncompleteBanner
from docsearch.gui.views.preview_split import split_cards
from docsearch.gui.views.result_actions_view import ResultActionsView
from docsearch.gui.views.saved_searches_view import SavedSearchesView
from docsearch.gui.views.search_header import SearchHeader
from docsearch.gui.views.search_messages import message_text
from docsearch.gui.views.summary_banner import SummaryBanner
from docsearch.gui.widgets.card import Card
from docsearch.gui.widgets.preview import PreviewWidget
from docsearch.gui.widgets.result_delegate import HitDelegate
from docsearch.gui.widgets.result_list import ResultListModel
from docsearch.gui.widgets.result_list_view import ResultListView
from docsearch.gui.widgets.results_menu import ResultsMenuButton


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
            trailing=(),
            advanced_open=advanced_open,
            remember_open=remember_advanced_open,
        )
        self._header = SearchHeader(
            search,
            catalog,
            self.filters.toggle_button,
            saved=saved,
            saved_view=self._saved_view,
            parent=self,
        )
        self._edit = self._header.edit
        self._run_button = self._header.run_button
        self._connect_header()
        self._empty = EmptyState(search, saved, catalog, self)
        self._build_layout()
        self._unsubscribers = [search.subscribe(self._redraw)]
        catalog.subscribe(self._apply_texts)
        self._apply_texts()
        self._redraw()

    # --- building --------------------------------------------------------------------------
    def _connect_header(self) -> None:
        """The box and the Search button run or set the query; Down in the box goes to the list."""
        self._edit.textChanged.connect(self._on_text_changed)
        self._edit.returnPressed.connect(self._run_now)
        self._edit.installEventFilter(self)
        self._run_button.clicked.connect(lambda _checked=False: self._run_now())

    def _build_widgets(self) -> None:
        self._banner = IncompleteBanner(self._catalog, self._search.dismiss_banner, self)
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

    def _more_actions(self) -> list[QAction]:
        """Export and Save, when the app offers them: the results header's ⋯ menu (M14-T08)."""
        actions: list[QAction] = []
        if self._result_actions is not None:
            actions.append(self._result_actions.export_action)
        if self._saved_view is not None:
            actions.append(self._saved_view.save_action)
        return actions

    def _build_layout(self) -> None:
        """The search card (the header, then the Advanced panel), the banners, the three cards."""
        card = Card("", self)
        card.body().addWidget(self._header)
        card.body().addWidget(self.filters)
        column = QVBoxLayout(self)
        column.addWidget(card)
        if self._summary_banner is not None:
            column.addWidget(self._summary_banner)
        column.addWidget(self._banner)
        column.addWidget(self._cards_row(), 1)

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
        """The results title, the count and the ⋯ menu on its line, the empty state, the list."""
        card = Card("", self)
        card.body().addWidget(self._filtered)
        head = QHBoxLayout()
        head.addWidget(self._results_title)
        head.addStretch(1)
        head.addWidget(self._message)
        more = self._more_actions()
        if more:
            head.addWidget(ResultsMenuButton(more, self._catalog, self))
        card.body().addLayout(head)
        card.body().addWidget(self._empty)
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
        self._empty.dispose()
        self._list_model.close()

    def focus_search(self) -> None:
        """Put the cursor in the search box, with its text selected."""
        self._edit.setFocus()
        self._edit.selectAll()

    # --- texts -----------------------------------------------------------------------------
    def _apply_texts(self) -> None:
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
        self.filters.redraw()
        self._header.redraw()
        self._redraw_banner()
        self._redraw_message()
        self._redraw_filtered()
        self._redraw_empty()

    def _redraw_empty(self) -> None:
        """The empty state while the box and the filters are empty; the list otherwise."""
        self._empty.redraw()
        self._list.setVisible(not self._empty.is_empty_state())

    def _redraw_filtered(self) -> None:
        """The "Filtered: ..." line of the options in use; hidden when there are none."""
        text = self._search.filtered_text
        self._filtered.setText("" if text is None else text)
        self._filtered.setVisible(text is not None)

    def _redraw_banner(self) -> None:
        text = self._search.incomplete_banner
        self._banner.set_text("" if text is None else text)
        self._banner.setVisible(text is not None and not self._search.banner_dismissed)

    def _redraw_message(self) -> None:
        self._message.setText(message_text(self._search, self._catalog))
