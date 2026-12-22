"""The filter bar of the search page (M5-T03; M11-T14): the Advanced panel, folded out under the
search header when its toggle is checked. The toggle is a chip that the header places at the end
of its chip row (M14-T08); trailing actions, if any, get a line of their own. Whether the panel
is open is remembered through ``remember_open`` when the user changes it. Every visible text comes
from the catalog.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence

from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QHBoxLayout,
    QMainWindow,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from docsearch.common.errors import DocSearchError
from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import OPTIONS_CHIP, named
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.views.advanced_panel import AdvancedPanel
from docsearch.gui.widgets.polish import set_properties

_LOG = logging.getLogger(__name__)


def _tool_button(parent: QWidget, action: QAction) -> QToolButton:
    button = QToolButton(parent)
    button.setDefaultAction(action)
    return button


class FilterBar(QWidget):
    """The Advanced panel, its toggle chip (placed by the header) and the optional trailing row."""

    def __init__(
        self,
        search: SearchViewModel,
        catalog: Catalog,
        host: QMainWindow,
        parent: QWidget | None = None,
        *,
        trailing: Sequence[QAction] = (),
        advanced_open: bool = False,
        remember_open: Callable[[bool], None] | None = None,
    ) -> None:
        super().__init__(parent)
        # Keep a strong reference to the view model; the panel and the toggle hold the widgets.
        self._search = search
        self._catalog = catalog
        self._remember_open = remember_open
        self.panel = AdvancedPanel(search, catalog, host, self)
        self._toggle = named(QPushButton(self), OPTIONS_CHIP)
        self._toggle.setCheckable(True)
        set_properties(self._toggle, {"role": "chip"})
        self._toggle.setChecked(advanced_open)
        self.panel.setVisible(advanced_open)
        self._toggle.toggled.connect(self._on_toggled)
        self._expose_panel_widgets()
        self._build_row(trailing)
        catalog.subscribe(self.apply_texts)
        self.apply_texts()

    @property
    def toggle_button(self) -> QPushButton:
        """The Advanced toggle chip; the search header puts it at the end of its chip row."""
        return self._toggle

    def _expose_panel_widgets(self) -> None:
        """The panel's controls under the names the filter row has always had (tests use them)."""
        panel = self.panel
        self._pdf = panel.pdf
        self._word = panel.word
        self._from = panel.from_box
        self._to = panel.to_box
        self._fuzzy = panel.fuzzy
        self._accents = panel.accents
        self._match = panel.match_box
        self._sort = panel.sort_box
        self._period = panel.period_box
        self._reset = panel.reset

    # --- building --------------------------------------------------------------------------
    def _build_row(self, trailing: Sequence[QAction]) -> None:
        """The trailing actions at the right end of a line, if there are any; the panel below."""
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        if trailing:
            row = QHBoxLayout()
            row.addStretch(1)
            for action in trailing:
                row.addWidget(_tool_button(self, action))
            column.addLayout(row)
        column.addWidget(self.panel)

    # --- texts -----------------------------------------------------------------------------
    def apply_texts(self) -> None:
        """Set the toggle's text in the catalog's language; the panel subscribes to the catalog
        itself."""
        self.redraw()

    # --- user input ------------------------------------------------------------------------
    def set_advanced_open(self, is_open: bool) -> None:
        """Open or fold the panel, as a click on the toggle does (and is remembered the same)."""
        self._toggle.setChecked(is_open)

    def _on_toggled(self, checked: bool) -> None:
        """Show or fold the panel, then remember the state when a saver is given (M11-T14)."""
        self.panel.setVisible(checked)
        self.redraw()
        if self._remember_open is None:
            return
        try:
            self._remember_open(checked)
        except DocSearchError as exc:
            _LOG.warning("advanced panel state not saved: %s", type(exc).__name__)

    # --- drawing ---------------------------------------------------------------------------
    def redraw(self) -> None:
        """Show the toggle's text (with the count of options in use) and the panel's state.
        Showing them starts no search."""
        self._toggle.setText(self._toggle_text())
        self.panel.redraw()

    def _toggle_text(self) -> str:
        key = "advanced.toggle_open" if self._toggle.isChecked() else "advanced.toggle_closed"
        text = self._catalog.t(key)
        count = self._search.options_count
        if count == 0:
            return text
        return text + self._catalog.t("advanced.badge", count=count)
