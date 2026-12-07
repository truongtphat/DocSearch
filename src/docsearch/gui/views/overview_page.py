"""The Overview page (M8-T06): four number tiles, three charts, or the empty state.

The page draws the numbers of :class:`OverviewViewModel` and adds no computation of its own. It
tells the view model when it is shown or hidden, so the index is read only while the tab is up.
Every text comes from the catalog; the colours come from the theme tokens.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QHideEvent, QShowEvent
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from docsearch.domain.enums import FileKind
from docsearch.gui.i18n import Catalog
from docsearch.gui.theme import TOKENS
from docsearch.gui.viewmodels.overview_vm import Overview, OverviewViewModel, kind_count
from docsearch.gui.widgets.bar_chart import BarChart
from docsearch.gui.widgets.card import Card, format_count
from docsearch.gui.widgets.donut_chart import DonutChart, Slice
from docsearch.gui.widgets.stat_tile import StatTile

EMPTY_CARD_WIDTH_PX = 480


class OverviewPage(QWidget):
    """Tiles and charts of the index, in a scroll area; the empty state when nothing is indexed."""

    def __init__(
        self,
        vm: OverviewViewModel,
        catalog: Catalog,
        *,
        on_problems: Callable[[], None],
        on_settings: Callable[[], None],
        on_extract_archives: Callable[[], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._vm = vm
        self._catalog = catalog
        self._on_extract_archives = on_extract_archives
        self._extract_archives = QPushButton(self)
        self._extract_archives.clicked.connect(lambda _checked=False: self._extract())
        self._files_tile = StatTile(TOKENS.purple, self)
        self._pages_tile = StatTile(TOKENS.blue, self)
        self._ocr_tile = StatTile(TOKENS.green, self)
        self._problems_tile = StatTile(TOKENS.orange, self)
        self._problems_tile.clicked.connect(on_problems)
        self._kind_card = Card(parent=self)
        self._state_card = Card(parent=self)
        self._reason_card = Card(parent=self)
        self._kind_chart = DonutChart(self)
        self._state_chart = DonutChart(self)
        self._reason_chart = BarChart(self)
        self._more_reasons = QLabel(self)
        self._more_reasons.setProperty("role", "muted")
        self._rows = QWidget(self)
        self._empty = Card(parent=self)
        self._empty_body = QLabel(self)
        self._empty_body.setWordWrap(True)
        self._open_settings = QPushButton(self)
        self._open_settings.setProperty("primary", True)
        self._open_settings.clicked.connect(lambda _checked=False: on_settings())
        self._scroll = QScrollArea(self)
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self._scroll.setWidget(self._build_content())
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._scroll)
        self._unsubscribers = [vm.subscribe(self._render), catalog.subscribe(self._render)]
        self._render()

    # --- building --------------------------------------------------------------------------
    def _build_content(self) -> QWidget:
        content = QWidget(self)
        layout = QVBoxLayout(content)
        layout.setSpacing(TOKENS.gap)
        layout.addWidget(self._build_rows())
        layout.addWidget(self._empty, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch(1)
        self._build_empty()
        return content

    def _build_rows(self) -> QWidget:
        layout = QVBoxLayout(self._rows)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(TOKENS.gap)
        actions = QHBoxLayout()
        actions.addStretch(1)
        actions.addWidget(self._extract_archives, 0, Qt.AlignmentFlag.AlignRight)
        layout.addLayout(actions)
        tiles = QHBoxLayout()
        tiles.setSpacing(TOKENS.gap)
        for tile in (self._files_tile, self._pages_tile, self._ocr_tile, self._problems_tile):
            tiles.addWidget(tile, 1)
        charts = QHBoxLayout()
        charts.setSpacing(TOKENS.gap)
        self._kind_card.body().addWidget(self._kind_chart)
        self._state_card.body().addWidget(self._state_chart)
        charts.addWidget(self._kind_card, 1)
        charts.addWidget(self._state_card, 1)
        self._reason_card.body().addWidget(self._reason_chart)
        self._reason_card.body().addWidget(self._more_reasons)
        layout.addLayout(tiles)
        layout.addLayout(charts)
        layout.addWidget(self._reason_card)
        return self._rows

    def _build_empty(self) -> None:
        self._empty.setMaximumWidth(EMPTY_CARD_WIDTH_PX)
        self._empty.body().addWidget(self._empty_body)
        self._empty.body().addWidget(self._open_settings, 0, Qt.AlignmentFlag.AlignLeft)

    # --- events ----------------------------------------------------------------------------
    def showEvent(self, event: QShowEvent) -> None:  # noqa: N802 - Qt name
        """The numbers are read while the tab is shown."""
        super().showEvent(event)
        self._vm.set_visible(True)

    def hideEvent(self, event: QHideEvent) -> None:  # noqa: N802 - Qt name
        """No reading while the tab is hidden."""
        self._vm.set_visible(False)
        super().hideEvent(event)

    def _extract(self) -> None:
        """The archive button: the main window opens the dialog."""
        if self._on_extract_archives is not None:
            self._on_extract_archives()

    def dispose(self) -> None:
        """Stop listening to the view model and the catalog; the main window is closing."""
        for unsubscribe in self._unsubscribers:
            unsubscribe()

    # --- drawing ---------------------------------------------------------------------------
    def _render(self) -> None:
        overview = self._vm.overview
        self._render_tiles(overview)
        self._render_charts(overview)
        self._render_empty(overview.indexed)

    def _render_tiles(self, overview: Overview) -> None:
        t = self._catalog.t
        pdf = format_count(kind_count(overview, FileKind.PDF))
        word = format_count(kind_count(overview, FileKind.DOCX))
        excel = format_count(kind_count(overview, FileKind.XLSX))
        self._files_tile.set_values(
            t("overview.files"),
            overview.files,
            t("overview.files_caption", pdf=pdf, word=word, excel=excel),
        )
        self._pages_tile.set_values(t("overview.pages"), overview.pages)
        paused = t("overview.ocr_paused") if overview.ocr_paused else ""
        self._ocr_tile.set_values(t("overview.ocr_waiting"), overview.ocr_waiting, paused)
        self._problems_tile.set_values(
            t("overview.problems"), overview.problems, t("overview.problems_caption")
        )

    def _render_charts(self, overview: Overview) -> None:
        t = self._catalog.t
        self._kind_card.set_title(t("overview.by_kind"))
        self._state_card.set_title(t("overview.by_state"))
        self._reason_card.set_title(t("overview.by_reason"))
        kinds = [Slice(t(f"kind.{kind.value}"), count) for kind, count in overview.by_kind]
        states = [Slice(t(f"bucket.{state.value}"), count) for state, count in overview.by_state]
        reasons = [
            Slice(t(f"failure.{reason.value}"), count) for reason, count in overview.by_reason
        ]
        self._kind_chart.set_data(kinds, t("overview.files_word"))
        self._state_chart.set_data(states, t("overview.files_word"))
        self._reason_chart.set_data(reasons, empty_text=t("overview.no_problems"))
        self._more_reasons.setText(
            t("overview.more_reasons", count=format_count(overview.more_reasons))
            if overview.more_reasons > 0
            else ""
        )
        self._more_reasons.setVisible(overview.more_reasons > 0)

    def _render_empty(self, indexed: bool) -> None:
        t = self._catalog.t
        self._rows.setVisible(indexed)
        self._empty.setVisible(not indexed)
        self._empty.set_title(t("overview.empty_title"))
        self._empty_body.setText(t("overview.empty_body"))
        self._open_settings.setText(t("overview.open_settings"))
        self._extract_archives.setText(t("overview.extract_archives"))
