"""The "Lỗi theo nguyên nhân" card of the Overview (M14-T14): one line per failure reason.

It is compact on purpose: M14-T15 replaces it with the problems card. The lines and the "more
reasons" line come from the same :class:`Overview` numbers as before.
"""

from __future__ import annotations

from PySide6.QtWidgets import QLabel, QWidget

from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.overview_vm import Overview
from docsearch.gui.widgets.card import Card, format_count


class ReasonsCard(Card):
    """The most common failure reasons, one text line each, and how many more were left out."""

    def __init__(self, catalog: Catalog, parent: QWidget | None = None) -> None:
        super().__init__(parent=parent)
        self._catalog = catalog
        self._lines = QLabel(self)
        self._lines.setWordWrap(True)
        self._more = QLabel(self)
        self._more.setProperty("role", "muted")
        self.body().addWidget(self._lines)
        self.body().addWidget(self._more)

    def show_overview(self, overview: Overview) -> None:
        """Draw the reasons of ``overview``."""
        t = self._catalog.t
        self.set_title(t("overview.by_reason"))
        lines = [
            f"{t(f'failure.{reason.value}')}: {format_count(count)}"
            for reason, count in overview.by_reason
        ]
        self._lines.setText("\n".join(lines) if lines else t("overview.no_problems"))
        self._more.setText(
            t("overview.more_reasons", count=format_count(overview.more_reasons))
            if overview.more_reasons > 0
            else ""
        )
        self._more.setVisible(overview.more_reasons > 0)
