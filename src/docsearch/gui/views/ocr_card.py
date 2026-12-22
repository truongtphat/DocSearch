"""The "Đọc bản quét" card of the Overview (M14-T14): the scanned-page queue, with Pause / Resume.

The card reads the shell's report, which the shell takes once a second; it draws the pages done
of the total, the failed pages, the pages per minute and the time left, using the wording of the
status line (``status.*`` keys and :func:`format_eta`). Pause and Resume call the shell; while the
indexer is stopped the card says so and Resume starts it, as the footer does. The card is hidden
until a page was ever queued.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Protocol

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QProgressBar, QWidget

from docsearch.domain.status import OcrProgress
from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import OCR_CARD, OCR_PAUSE, named
from docsearch.gui.viewmodels.activity_vm import format_eta
from docsearch.gui.viewmodels.shell_vm import ShellState
from docsearch.gui.widgets.buttons import ActionButton, Variant
from docsearch.gui.widgets.card import Card, format_count
from docsearch.services.daemon import DaemonState


class OcrSource(Protocol):
    """The part of ``ShellViewModel`` the card uses."""

    @property
    def state(self) -> ShellState:
        """The state read by the last shell refresh."""
        ...

    def subscribe(self, callback: Callable[[ShellState], None]) -> Callable[[], None]:
        """Call ``callback`` after every shell read; returns an unsubscribe function."""
        ...

    def pause_ocr(self) -> None:
        """Ask the OCR workers to take no new page."""
        ...

    def resume_ocr(self) -> None:
        """Let the OCR workers claim pages again."""
        ...

    def start_indexer(self) -> None:
        """Start the stopped indexer."""
        ...


def ocr_lines(ocr: OcrProgress, catalog: Catalog, *, stopped: bool = False) -> tuple[str, ...]:
    """The card's text lines for ``ocr``; empty when no page was ever queued.

    ``stopped`` is True when the indexer does not run: nothing is being read then.
    """
    if ocr.total == 0:
        return ()
    lines = [_progress_line(ocr, catalog, stopped=stopped)]
    if ocr.failed:
        lines.append(catalog.t("overview.ocr_failed", count=format_count(ocr.failed)))
    if ocr.pages_per_minute is not None and not stopped:
        lines.append(catalog.t("overview.ocr_rate", rate=f"{ocr.pages_per_minute:.1f}"))
    if ocr.unavailable:
        lines.append(catalog.t("overview.ocr_unavailable", reason=ocr.unavailable))
    return tuple(lines)


def _progress_line(ocr: OcrProgress, catalog: Catalog, *, stopped: bool) -> str:
    counts: dict[str, object] = {"done": format_count(ocr.done), "total": format_count(ocr.total)}
    if ocr.remaining == 0:
        return catalog.t("status.idle")
    if stopped:
        return catalog.t("overview.ocr_stopped", **counts)
    if ocr.paused:
        return catalog.t("status.paused", **counts)
    if ocr.eta_seconds is None:
        return catalog.t("status.reading_no_eta", **counts)
    return catalog.t("status.reading", **counts, eta=format_eta(ocr.eta_seconds, catalog))


class OcrCard(Card):
    """The scanned-page queue: a progress bar, the lines and the Pause / Resume button."""

    def __init__(self, shell: OcrSource, catalog: Catalog, parent: QWidget | None = None) -> None:
        super().__init__(parent=parent)
        self._shell = shell
        self._catalog = catalog
        self.setObjectName(OCR_CARD)
        self._bar = QProgressBar(self)
        self._bar.setTextVisible(False)
        self._bar.setProperty("slim", True)
        self._lines = QLabel(self)
        self._lines.setWordWrap(True)
        self._lines.setProperty("role", "muted")
        self._toggle = named(ActionButton("", Variant.SECONDARY, parent=self), OCR_PAUSE)
        self._toggle.clicked.connect(self._on_toggle)
        self.body().addWidget(self._bar)
        self.body().addWidget(self._lines)
        self.body().addWidget(self._toggle, 0, Qt.AlignmentFlag.AlignLeft)
        self.body().addStretch(1)
        self._paused = False
        self._stopped = False
        self._unsubscribers = [
            shell.subscribe(self._on_shell),
            catalog.subscribe(self._apply_texts),
        ]
        self._apply_texts()
        self.refresh()

    def refresh(self) -> None:
        """Draw the queue as the shell read it last."""
        self._render(self._shell.state)

    def dispose(self) -> None:
        """Stop listening to the shell and the catalog; the page is closing."""
        for unsubscribe in self._unsubscribers:
            unsubscribe()

    def _on_shell(self, state: ShellState) -> None:
        self._render(state)

    def _on_toggle(self) -> None:
        if self._stopped:
            self._shell.start_indexer()
        elif self._paused:
            self._shell.resume_ocr()
        else:
            self._shell.pause_ocr()

    def _apply_texts(self) -> None:
        self.set_title(self._catalog.t("overview.ocr_card"))
        self._render(self._shell.state)

    def _render(self, state: ShellState) -> None:
        t = self._catalog.t
        ocr = state.status.ocr
        self._stopped = state.daemon is DaemonState.STOPPED
        self._paused = ocr.paused
        self.setVisible(ocr.total > 0)
        self._bar.setRange(0, max(ocr.total, 1))
        self._bar.setValue(ocr.done)
        self._lines.setText("\n".join(ocr_lines(ocr, self._catalog, stopped=self._stopped)))
        resume = self._stopped or ocr.paused
        self._toggle.setText(t("overview.ocr_resume") if resume else t("overview.ocr_pause"))
