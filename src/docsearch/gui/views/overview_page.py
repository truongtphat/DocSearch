"""The Overview page (M8-T06; restyled M14-T14; M14-T15): the night summary, four number tiles, the
watched folders, the scanned-page queue, the "Cần xử lý" card (reasons and problems), the "Lịch sử"
card (now, queue, runs, and the log button), or the empty state.

The page draws the numbers of :class:`OverviewViewModel` and adds no computation of its own. It
tells the view model when it is shown or hidden, so the index is read only while the tab is up. The
folder rows and the problems are read by their view models when the page is shown. Every text comes
from the catalog; the colours come from the theme tokens. The page is one centred column, at most
960 px wide. The history card stays visible when the index is empty, so the log is always reachable.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QHideEvent, QShowEvent
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import NIGHT_SUMMARY, OVERVIEW_OPEN_SETTINGS, named
from docsearch.gui.theme import TOKENS
from docsearch.gui.viewmodels.activity_vm import ActivityViewModel
from docsearch.gui.viewmodels.folders_vm import FoldersViewModel
from docsearch.gui.viewmodels.log_vm import LogViewModel
from docsearch.gui.viewmodels.overview_vm import Overview, OverviewViewModel
from docsearch.gui.viewmodels.problems_vm import ProblemsViewModel
from docsearch.gui.viewmodels.summary_vm import SummaryViewModel
from docsearch.gui.views.attention_card import AttentionCard
from docsearch.gui.views.folder_card import FolderCard
from docsearch.gui.views.history_card import HistoryCard
from docsearch.gui.views.ocr_card import OcrCard, OcrSource
from docsearch.gui.views.overview_lines import files_caption, state_line
from docsearch.gui.views.summary_banner import SummaryBanner
from docsearch.gui.widgets.card import Card
from docsearch.gui.widgets.stat_tile import StatTile

EMPTY_CARD_WIDTH_PX = 480
PAGE_MAX_WIDTH_PX = 960


class OverviewPage(QWidget):
    """Night summary, tiles and cards of the index, in a scroll area; or the empty state."""

    def __init__(
        self,
        vm: OverviewViewModel,
        catalog: Catalog,
        *,
        on_problems: Callable[[], None],
        on_settings: Callable[[], None],
        on_extract_archives: Callable[[], None] | None = None,
        shell: OcrSource | None = None,
        folders: FoldersViewModel | None = None,
        summary: SummaryViewModel | None = None,
        choose_folder: Callable[[], str] | None = None,
        activity: ActivityViewModel | None = None,
        problems: ProblemsViewModel | None = None,
        log: LogViewModel | None = None,
        on_save_logs: Callable[[], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._vm = vm
        self._catalog = catalog
        self._folders = folders
        self._ocr: OcrCard | None = None
        self._folder_card: FolderCard | None = None
        self._banner = (
            None if summary is None else named(SummaryBanner(summary, catalog, self), NIGHT_SUMMARY)
        )
        self._files_tile = StatTile(TOKENS.purple, self)
        self._pages_tile = StatTile(TOKENS.blue, self)
        self._ocr_tile = StatTile(TOKENS.green, self)
        self._problems_tile = StatTile(TOKENS.orange, self)
        self._problems_tile.clicked.connect(on_problems)
        self._states = QLabel(self)
        self._states.setProperty("role", "muted")
        self._attention = AttentionCard(catalog, problems, self)
        self._history: HistoryCard | None = None
        if activity is not None and shell is not None:
            self._history = HistoryCard(
                shell, activity, catalog, self, log=log, on_save_logs=on_save_logs
            )
        self._empty = Card(parent=self)
        self._empty_body = QLabel(self)
        self._empty_body.setWordWrap(True)
        self._open_settings = named(QPushButton(self), OVERVIEW_OPEN_SETTINGS)
        self._open_settings.setProperty("primary", True)
        self._open_settings.clicked.connect(lambda _checked=False: on_settings())
        self._rows = QWidget(self)
        self._scroll = QScrollArea(self)
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        content = self._build_content(shell, folders, on_extract_archives, choose_folder)
        self._scroll.setWidget(content)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._scroll)
        self._unsubscribers = [vm.subscribe(self._render), catalog.subscribe(self._render)]
        self._render()

    # --- building --------------------------------------------------------------------------
    def _build_content(
        self,
        shell: OcrSource | None,
        folders: FoldersViewModel | None,
        on_extract_archives: Callable[[], None] | None,
        choose_folder: Callable[[], str] | None,
    ) -> QWidget:
        column = QWidget(self)
        column.setMaximumWidth(PAGE_MAX_WIDTH_PX)
        layout = QVBoxLayout(column)
        layout.setSpacing(TOKENS.gap)
        if self._banner is not None:
            layout.addWidget(self._banner)
        layout.addWidget(self._build_rows(shell, folders, on_extract_archives, choose_folder))
        layout.addWidget(self._empty, 0, Qt.AlignmentFlag.AlignHCenter)
        if self._history is not None:
            layout.addWidget(self._history)
        layout.addStretch(1)
        self._build_empty()
        content = QWidget(self)
        centred = QHBoxLayout(content)
        centred.addStretch(1)
        centred.addWidget(column, 100)
        centred.addStretch(1)
        return content

    def _build_rows(
        self,
        shell: OcrSource | None,
        folders: FoldersViewModel | None,
        on_extract_archives: Callable[[], None] | None,
        choose_folder: Callable[[], str] | None,
    ) -> QWidget:
        layout = QVBoxLayout(self._rows)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(TOKENS.gap)
        tiles = QHBoxLayout()
        tiles.setSpacing(TOKENS.gap)
        for tile in (self._files_tile, self._pages_tile, self._ocr_tile, self._problems_tile):
            tiles.addWidget(tile, 1)
        layout.addLayout(tiles)
        layout.addWidget(self._states)
        cards = QHBoxLayout()
        cards.setSpacing(TOKENS.gap)
        if folders is not None:
            self._folder_card = FolderCard(
                folders,
                self._catalog,
                on_archives=on_extract_archives,
                choose=choose_folder,
                parent=self,
            )
            cards.addWidget(self._folder_card, 1)
        if shell is not None:
            self._ocr = OcrCard(shell, self._catalog, self)
            cards.addWidget(self._ocr, 1)
        layout.addLayout(cards)
        layout.addWidget(self._attention)
        return self._rows

    def _build_empty(self) -> None:
        self._empty.setMaximumWidth(EMPTY_CARD_WIDTH_PX)
        self._empty.body().addWidget(self._empty_body)
        self._empty.body().addWidget(self._open_settings, 0, Qt.AlignmentFlag.AlignLeft)

    # --- events ----------------------------------------------------------------------------
    def showEvent(self, event: QShowEvent) -> None:  # noqa: N802 - Qt name
        """The numbers and the folder rows are read while the tab is shown."""
        super().showEvent(event)
        self._vm.set_visible(True)
        if self._folders is not None:
            self._folders.refresh()
        if self._ocr is not None:
            self._ocr.refresh()

    def hideEvent(self, event: QHideEvent) -> None:  # noqa: N802 - Qt name
        """No reading while the tab is hidden."""
        self._vm.set_visible(False)
        super().hideEvent(event)

    def scroll_to_end(self) -> None:
        """Scroll the page to its last card (the screenshot tool shows the lower part)."""
        bar = self._scroll.verticalScrollBar()
        bar.setValue(bar.maximum())

    def show_problems(self) -> None:
        """Scroll the page so that the "Cần xử lý" card is in view (the problems tile, Details)."""
        self._scroll_to_problems()
        # The page may have been laid out for another size, or not at all, when its tab opens.
        QTimer.singleShot(0, self, self._scroll_to_problems)

    def _scroll_to_problems(self) -> None:
        content = self._scroll.widget()
        if content is None:
            return
        top = self._attention.mapTo(content, QPoint(0, 0)).y()
        self._scroll.verticalScrollBar().setValue(max(0, top - TOKENS.gap))

    def dispose(self) -> None:
        """Stop listening to the view models and the catalog; the main window is closing."""
        for unsubscribe in self._unsubscribers:
            unsubscribe()
        if self._banner is not None:
            self._banner.dispose()
        if self._folder_card is not None:
            self._folder_card.dispose()
        if self._ocr is not None:
            self._ocr.dispose()
        self._attention.dispose()
        if self._history is not None:
            self._history.dispose()

    # --- drawing ---------------------------------------------------------------------------
    def _render(self) -> None:
        overview = self._vm.overview
        self._render_tiles(overview)
        self._states.setText(state_line(overview, self._catalog))
        self._attention.show_overview(overview)
        self._render_empty(overview.indexed)

    def _render_tiles(self, overview: Overview) -> None:
        t = self._catalog.t
        self._files_tile.set_values(
            t("overview.files"), overview.files, files_caption(overview, self._catalog)
        )
        self._pages_tile.set_values(t("overview.pages"), overview.pages)
        paused = t("overview.ocr_paused") if overview.ocr_paused else ""
        self._ocr_tile.set_values(t("overview.ocr_waiting"), overview.ocr_waiting, paused)
        self._problems_tile.set_values(
            t("overview.problems"), overview.problems, t("overview.problems_caption")
        )

    def _render_empty(self, indexed: bool) -> None:
        t = self._catalog.t
        self._rows.setVisible(indexed)
        self._empty.setVisible(not indexed)
        self._empty.set_title(t("overview.empty_title"))
        self._empty_body.setText(t("overview.empty_body"))
        self._open_settings.setText(t("overview.open_settings"))
