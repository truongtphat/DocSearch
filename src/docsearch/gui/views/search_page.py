"""The search page of the main window (M5-T03, a page of the stack since M8-T04).

It holds the search box, the filter row (:class:`FilterBar`), the summary banner, the result list
with the preview beside it, and the saved-searches panel on the left. Export and Save are tool
buttons at the right end of the filter row.

Typing never starts a search (a code or phrase is often typed in pieces); Enter searches and Down
moves into the result list (D-062). Every visible text comes from the catalog. The page only
draws the view models' state and forwards user actions.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QModelIndex, QObject, Qt
from PySide6.QtGui import QAction, QKeyEvent
from PySide6.QtWidgets import (
    QLabel,
    QLineEdit,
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
from docsearch.gui.views.filter_bar import FilterBar
from docsearch.gui.views.preview_split import split_results_and_preview
from docsearch.gui.views.result_actions_view import ResultActionsView
from docsearch.gui.views.saved_searches_view import SavedSearchesView
from docsearch.gui.views.summary_banner import SummaryBanner
from docsearch.gui.widgets.preview import PreviewWidget
from docsearch.gui.widgets.result_list import HitDelegate, ResultListModel

SAVED_STRETCH = 1
RESULTS_STRETCH = 4


class SearchPage(QWidget):
    """Search box, filter row, banner, result list with preview, saved searches."""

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
    ) -> None:
        super().__init__(host)
        # Keep strong references to the view models and the widgets this page holds.
        self._search = search
        self._catalog = catalog
        self._preview_vm = preview
        self._summary_banner: SummaryBanner | None = None
        self._result_actions: ResultActionsView | None = None
        self._saved_view: SavedSearchesView | None = None
        if summary is not None:
            self._summary_banner = SummaryBanner(summary, catalog, self)
        self._build_widgets()
        self._list_model = ResultListModel(search.results, self)
        self._list.setModel(self._list_model)
        self._list.setItemDelegate(HitDelegate(self._list_model, catalog, self))
        self._list.selectionModel().currentChanged.connect(self._on_current_changed)
        if actions is not None:
            self._result_actions = ResultActionsView(
                host, self._list, self._list_model, actions, catalog
            )
        if saved is not None:
            self._saved_view = SavedSearchesView(host, saved, search, catalog)
        self.filters = FilterBar(search, catalog, host, self, trailing=self._trailing_actions())
        self._build_layout()
        self._unsubscribers = [search.subscribe(self._redraw)]
        catalog.subscribe(self._apply_texts)
        self._apply_texts()
        self._redraw()

    # --- building --------------------------------------------------------------------------
    def _build_widgets(self) -> None:
        self._edit = QLineEdit(self)
        self._edit.textChanged.connect(self._on_text_changed)
        self._edit.returnPressed.connect(self._run_now)
        self._edit.installEventFilter(self)
        self._banner = QLabel(self)
        self._banner.setWordWrap(True)
        self._message = QLabel(self)
        self._list = QListView(self)
        self._list.setUniformItemSizes(True)
        self._list.setSelectionMode(QListView.SelectionMode.SingleSelection)
        self._preview: PreviewWidget | None = None
        if self._preview_vm is not None:
            self._preview = PreviewWidget(self._preview_vm, self._catalog, self)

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
        column.addWidget(self._edit)
        column.addWidget(self.filters)
        if self._summary_banner is not None:
            column.addWidget(self._summary_banner)
        column.addWidget(self._banner)
        column.addWidget(self._message)
        column.addWidget(self._body(), 1)

    def _body(self) -> QWidget:
        """The results (with the preview beside them); the saved panel on their left if any."""
        results = self._results_area()
        if self._saved_view is None:
            return results
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(self._saved_view.panel)
        splitter.addWidget(results)
        splitter.setStretchFactor(0, SAVED_STRETCH)
        splitter.setStretchFactor(1, RESULTS_STRETCH)
        return splitter

    def _results_area(self) -> QWidget:
        """The result list, with the preview beside it when the app has one (M5-T04)."""
        if self._preview is None:
            return self._list
        return split_results_and_preview(self._list, self._preview)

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

    def _message_text(self) -> str:
        error = self._search.error
        if error is not None:
            return self._catalog.t(error)
        if self._search.busy:
            return self._catalog.t("results.busy")
        if not self._search.query.strip():
            return ""
        if self._search.total == 0:
            return self._catalog.t("results.none")
        return self._catalog.t(
            "results.summary",
            total=f"{self._search.total:,}",
            seconds=f"{self._search.elapsed:.2f}",
        )
