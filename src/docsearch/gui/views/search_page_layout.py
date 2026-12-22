"""The card layout of the search page (M14-T09: moved out of ``search_page.py`` to keep that module
under 300 lines; behaviour and names unchanged).

:class:`SearchPageLayout` is the base class of the page. It builds the search card, the banners
and the cards row (folder pane, saved searches, results, preview). The attributes it reads are
set by the page's constructor before :meth:`_build_layout` runs.
"""

from __future__ import annotations

import itertools

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QSplitter, QVBoxLayout, QWidget

from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.folder_pane_vm import FolderPaneWiring
from docsearch.gui.views.empty_state import EmptyState
from docsearch.gui.views.filter_bar import FilterBar
from docsearch.gui.views.folder_pane import FolderPane
from docsearch.gui.views.incomplete_banner import IncompleteBanner
from docsearch.gui.views.preview_split import split_cards
from docsearch.gui.views.result_actions_view import ResultActionsView
from docsearch.gui.views.saved_searches_view import SavedSearchesView
from docsearch.gui.views.search_header import SearchHeader
from docsearch.gui.views.summary_banner import SummaryBanner
from docsearch.gui.widgets.card import Card
from docsearch.gui.widgets.preview import PreviewWidget
from docsearch.gui.widgets.result_list_view import ResultListView
from docsearch.gui.widgets.results_menu import ResultsMenuButton


class SearchPageLayout(QWidget):
    """The search page's layout: the header card, the banners, then the cards row."""

    # Set by the page's constructor (the annotations tell the type checker what is there).
    _catalog: Catalog
    _folder_wiring: FolderPaneWiring | None
    _folder_view: FolderPane | None
    _summary_banner: SummaryBanner | None
    _banner: IncompleteBanner
    _header: SearchHeader
    _result_actions: ResultActionsView | None
    _saved_view: SavedSearchesView | None
    _saved_card: Card | None
    _preview: PreviewWidget | None
    _preview_card: Card | None
    _edit: QLineEdit
    _filtered: QLabel
    _results_title: QLabel
    _message: QLabel
    _empty: EmptyState
    _list: ResultListView
    filters: FilterBar

    # --- building --------------------------------------------------------------------------
    def _build_layout(self) -> None:
        """The search card (the header, then the Advanced panel), the banners, the cards."""
        card = Card("", self)
        card.body().addWidget(self._header)
        card.body().addWidget(self.filters)
        column = QVBoxLayout(self)
        column.addWidget(card)
        if self._summary_banner is not None:
            column.addWidget(self._summary_banner)
        column.addWidget(self._banner)
        column.addWidget(self._cards_row(), 1)
        self._set_tab_order()

    def _set_tab_order(self) -> None:
        """Tab goes: the box, the filters, the result list, the preview toolbar, the preview."""
        stops: list[QWidget] = [self._edit, self.filters.toggle_button, self._list]
        if self._preview is not None:
            stops.extend(self._preview.focus_chain())
        for before, after in itertools.pairwise(stops):
            QWidget.setTabOrder(before, after)

    def _more_actions(self) -> list[QAction]:
        """Export and Save, when the app offers them: the results header's ⋯ menu (M14-T08)."""
        actions: list[QAction] = []
        if self._result_actions is not None:
            actions.append(self._result_actions.export_action)
        if self._saved_view is not None:
            actions.append(self._saved_view.save_action)
        return actions

    def _cards_row(self) -> QSplitter:
        """The folder pane (if the app has one), saved searches, results, and the preview."""
        folder = self._folder_card_widget()
        saved = self._saved_card_widget()
        preview = self._preview_card_widget()
        wiring = self._folder_wiring
        splitter = split_cards(
            saved,
            self._results_card(),
            preview,
            folder=folder,
            sizes=() if wiring is None else wiring.sizes,
        )
        if wiring is not None and wiring.remember_sizes is not None:
            remember_sizes = wiring.remember_sizes
            splitter.splitterMoved.connect(
                lambda _position, _index: remember_sizes(tuple(splitter.sizes()))
            )
        return splitter

    def _folder_card_widget(self) -> FolderPane | None:
        """The folder pane: it draws the watched folders and their subfolders (M14-T09)."""
        wiring = self._folder_wiring
        if wiring is None:
            return None
        self._folder_view = FolderPane(
            wiring.view_model,
            self._catalog,
            self.window(),
            self,
            is_open=wiring.is_open,
            remember_open=wiring.remember_open,
        )
        return self._folder_view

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
