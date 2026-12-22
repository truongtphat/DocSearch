"""The "Cần xử lý" card of the Overview (M14-T15): the failure reasons, then the problem list.

The reason lines and the "more reasons" line come from the same :class:`Overview` numbers as the
card they replace. Under them is the problem list (paging, Retry, Retry all, Open folder). With no
problem the card shows only the "no problems" line. The list reads its page only while the card
is shown, so a hidden Overview reads nothing.
"""

from __future__ import annotations

from PySide6.QtGui import QShowEvent
from PySide6.QtWidgets import QLabel, QWidget

from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import ATTENTION_CARD
from docsearch.gui.viewmodels.overview_vm import Overview
from docsearch.gui.viewmodels.problems_vm import ProblemsViewModel
from docsearch.gui.widgets.card import Card, format_count
from docsearch.gui.widgets.problem_list import ProblemListWidget


class AttentionCard(Card):
    """Failure reasons with their counts, and the problem list; or the "no problems" line."""

    def __init__(
        self,
        catalog: Catalog,
        problems: ProblemsViewModel | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent=parent)
        self.setObjectName(ATTENTION_CARD)
        self._catalog = catalog
        self._caption = QLabel(self)
        self._caption.setProperty("role", "muted")
        self._lines = QLabel(self)
        self._lines.setWordWrap(True)
        self._more = QLabel(self)
        self._more.setProperty("role", "muted")
        self._none = QLabel(self)
        self._none.setWordWrap(True)
        self._list = (
            None if problems is None else ProblemListWidget(problems, catalog, self, framed=False)
        )
        self.body().addWidget(self._none)
        self.body().addWidget(self._caption)
        self.body().addWidget(self._lines)
        self.body().addWidget(self._more)
        if self._list is not None:
            self.body().addWidget(self._list)
        self._unsubscribe = catalog.subscribe(self._apply_texts)
        self._overview: Overview | None = None
        self._apply_texts()

    def show_overview(self, overview: Overview) -> None:
        """Draw the reasons of ``overview``; the list shows only when there are problems.

        The list is read again when the number of problems changed while the card is shown.
        """
        changed = self._overview is None or overview.problems != self._overview.problems
        self._overview = overview
        self._render()
        if changed and self.isVisible():
            self.refresh()

    def refresh(self) -> None:
        """Read the problem page again (only while the card is shown)."""
        if self._list is not None:
            self._list.refresh()

    def showEvent(self, event: QShowEvent) -> None:  # noqa: N802 - Qt name
        """Read the problem page when the card is shown."""
        super().showEvent(event)
        self.refresh()

    def dispose(self) -> None:
        """Stop listening to the catalog and the problem list; the window is closing."""
        self._unsubscribe()
        if self._list is not None:
            self._list.dispose()

    def _render(self) -> None:
        overview = self._overview
        if overview is None:
            return
        has_problems = overview.problems > 0
        t = self._catalog.t
        lines = [
            f"{t(f'failure.{reason.value}')}: {format_count(count)}"
            for reason, count in overview.by_reason
        ]
        self._none.setText(t("overview.no_problems"))
        self._none.setVisible(not has_problems)
        self._caption.setVisible(has_problems)
        self._lines.setText("\n".join(lines))
        self._lines.setVisible(has_problems)
        self._more.setText(
            t("overview.more_reasons", count=format_count(overview.more_reasons))
            if overview.more_reasons > 0
            else ""
        )
        self._more.setVisible(has_problems and overview.more_reasons > 0)
        if self._list is not None:
            self._list.setVisible(has_problems)

    def _apply_texts(self) -> None:
        self.set_title(self._catalog.t("overview.attention_card"))
        self._caption.setText(self._catalog.t("overview.by_reason"))
        self._render()
