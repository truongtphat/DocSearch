"""The "Extract archives" dialog (M9-T10): one page per stage of :class:`ArchivesViewModel`.

The dialog starts the planning when it opens and draws the view model's state; it forwards the
Extract, Stop and Check buttons and writes no file itself. While files are being extracted it
cannot be closed with Escape or the window button: Stop is the way out. Every text comes from the
catalog; colours and sizes come from the theme tokens.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from docsearch.domain.archives import (
    ArchiveProgress,
    ArchiveRunSummary,
    PlanAction,
    megabytes,
)
from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import (
    ARCHIVES_DIALOG,
    ARCHIVES_EXTRACT,
    ARCHIVES_STOP,
    DONE_LINES_NAME,
    named,
)
from docsearch.gui.theme import TOKENS
from docsearch.gui.viewmodels.archives_vm import ArchivesStage, ArchivesViewModel
from docsearch.gui.widgets.card import Card, format_count

PROGRESS_MS = 200  # how often the extraction page reads the latest progress report
_ACTION_KEYS: dict[PlanAction, str] = {
    PlanAction.EXTRACT: "archives.to_extract",
    PlanAction.SKIP_DONE: "archives.already_done",
    PlanAction.SKIP_TARGET_EXISTS: "archives.folder_exists",
    PlanAction.CHANGED: "archives.changed",
}


class ArchivesDialog(QDialog):
    """Plan, confirm, extract with progress and Stop, then the summary."""

    def __init__(
        self, vm: ArchivesViewModel, catalog: Catalog, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.setObjectName(ARCHIVES_DIALOG)
        self._vm = vm
        self._catalog = catalog
        self.setMinimumSize(TOKENS.dialog_min_width, TOKENS.dialog_min_height)
        self._stack = QStackedWidget(self)
        self._pages: dict[ArchivesStage, QWidget] = {}
        self._build_pages()
        self._timer = QTimer(self)
        self._timer.setInterval(PROGRESS_MS)
        self._timer.timeout.connect(self._render_progress)
        layout = QVBoxLayout(self)
        layout.addWidget(self._stack)
        self._unsubscribers = [vm.subscribe(self._render), catalog.subscribe(self._render)]
        self._render()
        vm.start_plan()

    # --- building --------------------------------------------------------------------------
    def _build_pages(self) -> None:
        self._planning_text = QLabel(self)
        self._busy = QProgressBar(self)
        self._busy.setRange(0, 0)
        self._planning_close = self._button(self.reject)
        self._add_page(
            ArchivesStage.PLANNING,
            (self._planning_text, self._busy),
            (self._planning_close,),
        )
        self._ready_counts = QLabel(self)
        self._ready_size = QLabel(self)
        self._ready_explain = QLabel(self)
        self._ready_explain.setWordWrap(True)
        self._extract = named(self._button(self._vm.extract, primary=True), ARCHIVES_EXTRACT)
        self._ready_cancel = self._button(self.reject)
        self._add_page(
            ArchivesStage.READY,
            (self._ready_counts, self._ready_size, self._ready_explain),
            (self._extract, self._ready_cancel),
        )
        self._nothing_text = QLabel(self)
        self._nothing_close = self._button(self.accept)
        self._add_page(ArchivesStage.NOTHING, (self._nothing_text,), (self._nothing_close,))
        self._extracting_text = QLabel(self)
        self._bar = QProgressBar(self)
        self._stop = named(self._button(self._vm.cancel), ARCHIVES_STOP)
        self._add_page(
            ArchivesStage.EXTRACTING,
            (self._extracting_text, self._bar),
            (self._stop,),
        )
        self._done_lines = QLabel(self)
        self._done_lines.setWordWrap(True)
        self._done_lines.setObjectName(DONE_LINES_NAME)
        self._check_now = self._button(self._check_and_close, primary=True)
        self._done_close = self._button(self.accept)
        self._add_page(
            ArchivesStage.DONE,
            (self._done_lines,),
            (self._check_now, self._done_close),
        )
        self._error_text = QLabel(self)
        self._error_text.setWordWrap(True)
        self._error_close = self._button(self.reject)
        self._add_page(ArchivesStage.ERROR, (self._error_text,), (self._error_close,))

    def _button(self, action: Callable[[], None], *, primary: bool = False) -> QPushButton:
        button = QPushButton(self)
        if primary:
            button.setProperty("primary", True)
        button.clicked.connect(lambda _checked=False: action())
        return button

    def _add_page(
        self,
        stage: ArchivesStage,
        texts: tuple[QWidget, ...],
        buttons: tuple[QPushButton, ...],
    ) -> None:
        page = QWidget(self)
        card = Card(parent=page)
        for widget in texts:
            card.body().addWidget(widget)
        row = QHBoxLayout()
        row.addStretch(1)
        for button in buttons:
            row.addWidget(button, 0, Qt.AlignmentFlag.AlignRight)
        card.body().addLayout(row)
        outer = QVBoxLayout(page)
        outer.addWidget(card)
        outer.addStretch(1)
        self._pages[stage] = page
        self._stack.addWidget(page)

    # --- events ----------------------------------------------------------------------------
    def done(self, result: int) -> None:
        """Close the dialog: stop listening and stop the progress timer."""
        self._timer.stop()
        for unsubscribe in self._unsubscribers:
            unsubscribe()
        super().done(result)

    def reject(self) -> None:
        """Escape and the window button do not close the dialog while files are written."""
        if self._vm.stage is ArchivesStage.EXTRACTING:
            return
        super().reject()

    def _check_and_close(self) -> None:
        self._vm.check_now()
        self.accept()

    # --- drawing ---------------------------------------------------------------------------
    def _render(self) -> None:
        stage = self._vm.stage
        self.setWindowTitle(self._catalog.t("archives.title"))
        self._stack.setCurrentWidget(self._pages[stage])
        self._apply_button_texts()
        if stage is ArchivesStage.PLANNING:
            self._planning_text.setText(self._catalog.t("archives.planning"))
        elif stage is ArchivesStage.READY:
            self._render_ready()
        elif stage is ArchivesStage.NOTHING:
            self._nothing_text.setText(self._catalog.t("archives.nothing"))
        elif stage is ArchivesStage.EXTRACTING:
            self._render_progress()
        elif stage is ArchivesStage.DONE:
            self._render_done()
        else:
            self._error_text.setText(self._catalog.t("archives.error"))
        self._set_timer(stage is ArchivesStage.EXTRACTING)

    def _apply_button_texts(self) -> None:
        t = self._catalog.t
        self._planning_close.setText(t("archives.close"))
        self._extract.setText(t("archives.extract"))
        self._ready_cancel.setText(t("archives.cancel"))
        self._nothing_close.setText(t("archives.close"))
        self._stop.setText(t("archives.stop"))
        self._check_now.setText(t("archives.check_now"))
        self._done_close.setText(t("archives.close"))
        self._error_close.setText(t("archives.close"))

    def _set_timer(self, running: bool) -> None:
        if running and not self._timer.isActive():
            self._timer.start()
        elif not running:
            self._timer.stop()

    def _render_ready(self) -> None:
        t = self._catalog.t
        plan = self._vm.plan
        if plan is None:
            return
        counts = plan.counts_by_action()
        self._ready_counts.setText(
            "\n".join(
                f"{t(_ACTION_KEYS[action])}: {format_count(counts[action])}"
                for action in _ACTION_KEYS
            )
        )
        self._ready_size.setText(t("archives.total_size", mb=f"{megabytes(plan.total_bytes):.1f}"))
        self._ready_explain.setText(t("archives.explain"))

    def _render_progress(self) -> None:
        t = self._catalog.t
        progress = self._vm.progress
        if progress is None:
            self._bar.setRange(0, 0)
            self._extracting_text.setText(t("archives.starting"))
            return
        self._bar.setRange(0, max(progress.total, 1))
        self._bar.setValue(progress.done)
        self._extracting_text.setText(_progress_text(t, progress))

    def _render_done(self) -> None:
        t = self._catalog.t
        summary = self._vm.summary
        if summary is None:
            return
        self._done_lines.setText("\n".join(_summary_lines(t, summary)))


def _progress_text(t: Callable[..., str], progress: ArchiveProgress) -> str:
    """ "Extracting 2/5: name.zip" - the file name only, never the folder."""
    return t(
        "archives.extracting",
        current=format_count(min(progress.done + 1, progress.total)),
        total=format_count(progress.total),
        name=progress.path.name,
    )


def _summary_lines(t: Callable[..., str], summary: ArchiveRunSummary) -> list[str]:
    """The DONE page: counts first, then one line per failure reason that happened."""
    failed = summary.failed_rows()
    lines = []
    if summary.cancelled:
        lines.append(t("archives.stopped"))
    lines.extend(
        [
            t("archives.extracted", count=format_count(summary.extracted)),
            t("archives.files_written", count=format_count(summary.files_written)),
            t("archives.skipped", count=format_count(summary.skipped_total)),
            t("archives.failed", count=format_count(sum(count for _, count in failed))),
        ]
    )
    lines.extend(
        f"    {t(f'failure.{reason.value}')}: {format_count(count)}" for reason, count in failed
    )
    return lines
