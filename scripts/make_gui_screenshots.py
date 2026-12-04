"""Take the screenshots of the background-work views with synthetic data (M5-T07).

Run from the repository root with the project venv:
    .venv/Scripts/python scripts/make_gui_screenshots.py

Writes docs/img/gui/status-bar.png, activity-window.png and problem-list.png. Only fake services
are used: no index is opened and no document is read. Every file name is invented (HD_mau_001.pdf).
Widgets are drawn with the normal Windows platform (system fonts) and are never left on screen.
"""

from __future__ import annotations

import sys
from datetime import UTC, datetime
from pathlib import Path

from PySide6.QtWidgets import QApplication, QWidget

from docsearch.domain.enums import DaemonActivity, FailureReason, FileState, RunKind
from docsearch.domain.models import RunSummary
from docsearch.domain.status import CurrentActivity, OcrProgress, Problem, StatusReport
from docsearch.gui.i18n import load_catalog
from docsearch.gui.indexer_process import IndexerProcess
from docsearch.gui.viewmodels.activity_vm import ActivityViewModel
from docsearch.gui.viewmodels.background import run_now
from docsearch.gui.viewmodels.problems_vm import PAGE_SIZE, ProblemsViewModel
from docsearch.gui.viewmodels.shell_vm import ShellViewModel
from docsearch.gui.widgets.activity_window import ActivityWindow
from docsearch.gui.widgets.problem_list import ProblemListWidget
from docsearch.gui.widgets.status_bar import StatusBar
from docsearch.jobs.control import OcrRunState
from docsearch.services.daemon import DaemonState

REPO = Path(__file__).resolve().parents[1]
OUT_DIR = REPO / "docs" / "img" / "gui"
SAMPLE_PROBLEMS = 120
STARTED = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)
REASONS = (
    FailureReason.ENCRYPTED,
    FailureReason.CORRUPT,
    FailureReason.LOCKED,
    FailureReason.OCR_FAILED,
)


class DemoStatus:
    """A status service stand-in with fixed synthetic figures."""

    def __init__(self) -> None:
        self.report = StatusReport(
            indexed=True,
            files_by_state={FileState.COMPLETE: 4210, FileState.OCR_PENDING: 3},
            ocr=OcrProgress(
                done=12_480,
                total=48_300,
                running=1,
                pages_per_minute=180.0,
                eta_seconds=14 * 3600,
            ),
            step=DaemonActivity.READING,
            current=CurrentActivity(
                path=Path("Synthetic") / "HD_mau_001.pdf", page=3, page_count=6
            ),
        )
        self._rows = [
            Problem(
                file_id=number,
                path=Path("Synthetic") / f"HD_mau_{number:03}.pdf",
                reason=REASONS[number % len(REASONS)],
            )
            for number in range(1, SAMPLE_PROBLEMS + 1)
        ]

    def snapshot(self) -> StatusReport:
        return self.report

    def pause_ocr(self) -> OcrRunState:
        return OcrRunState.PAUSED

    def resume_ocr(self) -> OcrRunState:
        return OcrRunState.RUN

    def recent_runs(self, limit: int = 20) -> tuple[RunSummary, ...]:
        runs = (
            RunSummary(
                kind=RunKind.WATCH,
                started=STARTED,
                finished=STARTED,
                new=25,
                changed=3,
                deleted=2,
                failed=1,
            ),
            RunSummary(kind=RunKind.NIGHTLY, started=STARTED, finished=STARTED, new=4),
            RunSummary(kind=RunKind.MANUAL, started=STARTED, finished=STARTED, changed=1),
        )
        return runs[:limit]

    def problems(self, limit: int, offset: int) -> tuple[Problem, ...]:
        return tuple(self._rows[offset : offset + limit])

    def problem_count(self) -> int:
        return len(self._rows)

    def retry(self, file_id: int) -> None:
        del file_id

    def retry_all(self) -> int:
        return len(self._rows)


class DemoProcess:
    """A process that keeps running; the screenshots never start a real indexer."""

    def poll(self) -> int | None:
        return None

    def terminate(self) -> None:
        """Nothing to end."""


def _save(widget: QWidget, app: QApplication, name: str) -> None:
    widget.show()
    app.processEvents()
    if not widget.grab().save(str(OUT_DIR / name)):
        raise SystemExit(f"could not save {name}")
    widget.hide()


def main() -> int:
    """Draw the three views with the demo services and save the PNG files."""
    app = QApplication.instance()
    if not isinstance(app, QApplication):
        app = QApplication(sys.argv)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    catalog = load_catalog()
    catalog.set_language("en")
    status = DemoStatus()
    indexer = IndexerProcess(
        launcher=lambda _args: DemoProcess(),
        state=lambda: DaemonState.RUNNING,
        stop=lambda: None,
    )
    shell = ShellViewModel(status=status, indexer=indexer, runner=run_now)  # type: ignore[arg-type]
    shell.refresh()
    bar = StatusBar(shell, catalog)
    bar.resize(1000, 48)
    _save(bar, app, "status-bar.png")

    activity = ActivityViewModel(status)  # type: ignore[arg-type]
    problems = ProblemsViewModel(status, page_size=PAGE_SIZE)  # type: ignore[arg-type]
    problems.refresh()
    window = ActivityWindow(shell, activity, problems, catalog)
    window.resize(860, 520)
    activity.refresh()
    _save(window, app, "activity-window.png")
    window.close()

    listing = ProblemListWidget(problems, catalog)
    listing.resize(860, 480)
    _save(listing, app, "problem-list.png")
    print(f"saved {len(list(OUT_DIR.glob('*.png')))} PNG files in {OUT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
