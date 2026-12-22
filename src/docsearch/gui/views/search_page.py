"""The search page of the main window (M5-T03; cards since M8-T05; header since M14-T08).

Top to bottom: a search card (the header: the search box, the "Searching for" strip and the type
chips with the Advanced toggle; then the Advanced panel), the summary banner and the index banner,
then the cards side by side in a splitter: the folder pane (M14-T09, when the app has one), saved
searches (collapsible), results (the count and the ⋯ menu with Save search and Export to Excel on
the title's line) and preview. The layout code is in :mod:`search_page_layout`.

Typing never starts a search (a code or phrase is often typed in pieces); Enter and the Search
button search, and Down moves into the result list (D-062). Every visible text comes from the
catalog. The page only draws the view models' state and forwards user actions.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QEvent, QModelIndex, QObject, Qt
from PySide6.QtGui import QKeyEvent, QShowEvent
from PySide6.QtWidgets import QFrame, QLabel, QListView, QMainWindow

from docsearch.domain.folder_label import FolderLabel
from docsearch.domain.models import SearchHit
from docsearch.gui.actions import ActionsViewModel
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.folder_pane_vm import FolderPaneWiring
from docsearch.gui.viewmodels.preview_vm import PreviewViewModel
from docsearch.gui.viewmodels.saved_searches_vm import SavedSearchesViewModel
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.viewmodels.summary_vm import SummaryViewModel
from docsearch.gui.views.empty_state import EmptyState
from docsearch.gui.views.filter_bar import FilterBar
from docsearch.gui.views.incomplete_banner import IncompleteBanner
from docsearch.gui.views.result_actions_view import ResultActionsView
from docsearch.gui.views.saved_searches_view import SavedSearchesView
from docsearch.gui.views.search_header import SearchHeader
from docsearch.gui.views.search_keys import SearchKeys
from docsearch.gui.views.search_messages import message_text
from docsearch.gui.views.search_page_layout import SearchPageLayout
from docsearch.gui.views.summary_banner import SummaryBanner
from docsearch.gui.widgets.chip_layout import hit_for_unit
from docsearch.gui.widgets.preview import PreviewWidget
from docsearch.gui.widgets.result_delegate import HitDelegate
from docsearch.gui.widgets.result_list import ResultListModel
from docsearch.gui.widgets.result_list_view import ResultListView


class SearchPage(SearchPageLayout):
    """Search card, banner, then the folder, saved searches, results and preview cards."""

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
        folder_pane: FolderPaneWiring | None = None,
        hide_window: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(host)
        # Keep strong references to the view models and the widgets this page holds.
        self._search = search
        self._catalog = catalog
        self._host = host
        self._preview_vm = preview
        self._actions_vm = actions
        self._folder_wiring = folder_pane
        self._hide_window = hide_window
        self._folder_view = None
        self._summary_banner: SummaryBanner | None = None
        self._result_actions: ResultActionsView | None = None
        self._saved_view: SavedSearchesView | None = None
        self._saved_card = None
        self._preview_card = None
        if summary is not None:
            self._summary_banner = SummaryBanner(summary, catalog, self)
        self._build_widgets()
        self._list_model = ResultListModel(
            search.results, self, files=search.files, shows_groups=lambda: search.showing_groups
        )
        self._list.setModel(self._list_model)
        self._delegate = HitDelegate(self._list_model, catalog, self, labeler=self._labeler())
        self._list.setItemDelegate(self._delegate)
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
        if preview is not None:
            self._unsubscribers.append(preview.subscribe(self._on_preview_changed))
        catalog.subscribe(self._apply_texts)
        self._apply_texts()
        self._redraw()

    # --- building --------------------------------------------------------------------------
    def _labeler(self) -> Callable[[Path], FolderLabel] | None:
        """How result rows name their folder: relative to its watched folder (M14-T09)."""
        return None if self._folder_wiring is None else self._folder_wiring.view_model.label

    def _connect_header(self) -> None:
        """The box and the Search button run or set the query.

        The keys belong to the keyboard loop (:class:`SearchKeys`, M14-T12).
        """
        self._edit.textChanged.connect(self._on_text_changed)
        self._edit.installEventFilter(self)
        self._run_button.clicked.connect(lambda _checked=False: self._run_now())
        self._keys = SearchKeys(
            self,
            edit=self._edit,
            view=self._list,
            model=self._list_model,
            search=self._search,
            run=self._run_now,
            open_hit=self._open_hit,
            hide_window=self._hide_window or self._host.showMinimized,
        )

    def _build_widgets(self) -> None:
        self._banner = IncompleteBanner(self._catalog, self._search.dismiss_banner, self)
        self._message = QLabel(self)
        self._message.setProperty("role", "muted")
        self._results_title = QLabel(self)
        self._results_title.setProperty("role", "title")
        # "Filtered: ..." names the options in use (M11-T14); hidden when every option is default.
        self._filtered = QLabel(self)
        self._filtered.setProperty("role", "muted")
        self._list = ResultListView(self, self._toggle_row, on_chip=self._on_chip)
        self._list.setFrameShape(QFrame.Shape.NoFrame)
        self._list.setSelectionMode(QListView.SelectionMode.SingleSelection)
        self._preview: PreviewWidget | None = None
        if self._preview_vm is not None:
            self._preview = PreviewWidget(
                self._preview_vm, self._catalog, self, actions=self._actions_vm
            )

    def showEvent(self, event: QShowEvent) -> None:  # noqa: N802 - Qt name
        """Read the watched folders again each time the tab is shown; on the first start, the
        folder pane opens or folds by the window's width (M14-T09)."""
        super().showEvent(event)
        if self._folder_wiring is None:
            return
        self._folder_wiring.view_model.refresh()
        if self._folder_view is not None:
            self._folder_view.decide_on_show(self.window().width())

    def _sync_row_sizes(self) -> None:
        """Rows of one size give the fast layout; grouped rows differ in height (sub-rows)."""
        self._list.setUniformItemSizes(not self._list_model.grouped)

    def _toggle_row(self, row: int, expanded: bool | None) -> bool:
        """Expand, collapse or toggle the file row ``row`` (arrow, Right, Left, Enter)."""
        return self._list_model.set_expanded(row, expanded)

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
        if self._folder_view is not None:
            self._folder_view.dispose()
        if self._summary_banner is not None:
            self._summary_banner.dispose()
        self._empty.dispose()
        self._keys.dispose()
        self._list_model.close()

    def _open_hit(self, hit: SearchHit) -> None:
        """Enter on a result: open the file at the hit's page (the preview's primary button)."""
        if self._actions_vm is not None:
            self._actions_vm.open_at_page(hit)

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

    def _on_chip(self, row: int, unit: int) -> None:
        """A page chip of the file on ``row`` was clicked: preview that page (M14-T10)."""
        entry = self._list_model.entry_at(row)
        if self._preview_vm is not None and entry is not None and entry.group is not None:
            self._preview_vm.show(hit_for_unit(entry.group, unit), self._search.query)

    def _on_preview_changed(self) -> None:
        """The preview moved to another page: its chip is filled in the result cards."""
        if self._preview_vm is None:
            return
        self._delegate.set_active(self._preview_vm.file, self._preview_vm.unit)
        self._list.viewport().update()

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
