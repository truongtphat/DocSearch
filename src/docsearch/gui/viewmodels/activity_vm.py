"""Plain-words background status (M5-T07). No Qt: the widgets only draw these values.

``status_line`` decides what the status bar says, whether Pause and Start are offered and the
progress. ``format_eta`` turns seconds into words. ``activity_now`` and ``queue_pages`` feed the
activity window. ``ActivityViewModel`` reads the run history, off the UI thread. Every visible
text comes from the catalog, so both languages work.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Protocol

from docsearch.common.observable import Observable
from docsearch.domain.enums import DaemonActivity
from docsearch.domain.models import RunSummary
from docsearch.domain.status import OcrProgress, StatusReport
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.background import Runner, guarded, run_now
from docsearch.services.daemon import DaemonState
from docsearch.services.metrics import ResourceFigures

ETA_MINUTE_FLOOR = 90  # under this many seconds the text is "less than a minute"
ETA_HOUR_FLOOR = 90 * 60
ETA_DAY_FLOOR = 48 * 3600
RUN_LIMIT = 20
PROGRESS_SCALE = 1000
_KB = 1024
_MB = _KB * _KB
_GB = _MB * _KB


@dataclass(frozen=True, slots=True)
class StatusLine:
    """What the status bar shows: a catalog key with its parameters, plus the controls.

    Attributes:
        text_key: Catalog key of the sentence (``status.*``).
        params: Values for the sentence; numbers are already formatted with separators.
        progress: Share of OCR pages read (0..1), or ``None`` when there is nothing to show.
        eta_text: The time left in words, or ``None`` when no estimate exists.
        can_pause: True when the Pause or Resume button is offered.
        paused: True when OCR is paused (the button then says Resume).
        can_start: True when the indexer is stopped and Start is offered.
    """

    text_key: str
    params: Mapping[str, object] = field(default_factory=dict)
    progress: float | None = None
    eta_text: str | None = None
    can_pause: bool = False
    paused: bool = False
    can_start: bool = False


def format_eta(seconds: int, catalog: Catalog) -> str:
    """Seconds as words: "less than a minute", "about 14 hours", "about 3 days"."""
    if seconds < ETA_MINUTE_FLOOR:
        return catalog.t("time.less_than_minute")
    if seconds < ETA_HOUR_FLOOR:
        return catalog.t("time.minutes", count=round(seconds / 60))
    if seconds < ETA_DAY_FLOOR:
        return catalog.t("time.hours", count=round(seconds / 3600))
    return catalog.t("time.days", count=round(seconds / 86400))


# The status line of the steps that run without OCR progress (M15-T07 adds the field step).
_STEP_KEYS: Mapping[DaemonActivity, str] = {
    DaemonActivity.SCANNING: "status.scanning",
    DaemonActivity.FIELDS: "status.fields",
}


def status_line(report: StatusReport, daemon: DaemonState, catalog: Catalog) -> StatusLine:
    """The status bar's line for the current report and daemon state."""
    if not report.indexed:
        return StatusLine(text_key="status.first_index", can_start=daemon is DaemonState.STOPPED)
    ocr = report.ocr
    if daemon is DaemonState.STOPPED:
        return StatusLine(
            text_key="status.indexer_stopped", can_start=True, can_pause=True, paused=ocr.paused
        )
    step_key = _STEP_KEYS.get(report.step) if report.step is not None else None
    if step_key is not None:
        return StatusLine(text_key=step_key, can_pause=True, paused=ocr.paused)
    if ocr.remaining > 0 and ocr.paused:
        return StatusLine(
            text_key="status.paused",
            params=_counts(ocr),
            progress=_progress(ocr),
            can_pause=True,
            paused=True,
        )
    if ocr.remaining > 0:
        return _reading(ocr, catalog)
    return StatusLine(text_key="status.idle", can_pause=True, paused=ocr.paused)


def _reading(ocr: OcrProgress, catalog: Catalog) -> StatusLine:
    params = _counts(ocr)
    progress = _progress(ocr)
    if ocr.pages_per_minute is None or ocr.eta_seconds is None:
        # No estimate yet: say nothing about time, never "0".
        return StatusLine(
            text_key="status.reading_no_eta", params=params, progress=progress, can_pause=True
        )
    eta = format_eta(ocr.eta_seconds, catalog)
    return StatusLine(
        text_key="status.reading",
        params={**params, "eta": eta},
        progress=progress,
        eta_text=eta,
        can_pause=True,
    )


def _counts(ocr: OcrProgress) -> dict[str, object]:
    return {"done": f"{ocr.done:,}", "total": f"{ocr.total:,}"}


def _progress(ocr: OcrProgress) -> float | None:
    if ocr.total == 0:
        return None
    return ocr.done / ocr.total


def progress_value(progress: float | None) -> int:
    """The value for a progress bar that runs from 0 to ``PROGRESS_SCALE``."""
    if progress is None:
        return 0
    return round(max(0.0, min(1.0, progress)) * PROGRESS_SCALE)


def queue_pages(report: StatusReport) -> int:
    """Pages waiting for OCR, not counting the ones a worker holds now."""
    return max(0, report.ocr.remaining - report.ocr.running)


def activity_now(report: StatusReport, catalog: Catalog) -> str:
    """The "Now" line of the activity window: the page being read, or what else is happening."""
    current = report.current
    if current is not None and current.page_count is None:
        return catalog.t("activity.now_page", name=current.path.name, page=current.page)
    if current is not None:
        return catalog.t(
            "activity.now",
            name=current.path.name,
            page=current.page,
            pages=current.page_count,
        )
    if report.step is DaemonActivity.SCANNING:
        return catalog.t("activity.scanning")
    if report.step is DaemonActivity.FIELDS:
        return catalog.t("status.fields")
    return catalog.t("activity.nothing")


def run_rows(runs: tuple[RunSummary, ...], catalog: Catalog) -> tuple[tuple[str, ...], ...]:
    """Table cells of the run history: kind, start (local time), new, changed, deleted, failed."""
    return tuple(
        (
            catalog.t(f"run_kind.{run.kind}"),
            run.started.astimezone().strftime("%Y-%m-%d %H:%M"),
            f"{run.new:,}",
            f"{run.changed:,}",
            f"{run.deleted:,}",
            f"{run.failed:,}",
        )
        for run in runs
    )


def format_memory(size: int) -> str:
    """Bytes as "210 MB" or, from 1 GB, "1.3 GB"."""
    if size >= _GB:
        return f"{size / _GB:.1f} GB"
    return f"{round(size / _MB):,} MB"


def resource_lines(figures: ResourceFigures | None, catalog: Catalog) -> tuple[str, str]:
    """The two lines of the Resources tile: what DocSearch uses, and how busy the PC is (M10-T07).

    The processor share needs two readings, so the first lines give the memory only.
    """
    if figures is None:
        return catalog.t("activity.resources_none"), ""
    memory = format_memory(figures.memory_bytes)
    if figures.cpu_percent is None:
        app = catalog.t("activity.resources_app_first", memory=memory)
    else:
        app = catalog.t("activity.resources_app", memory=memory, cpu=round(figures.cpu_percent))
    machine_memory = figures.machine_memory_percent
    if figures.machine_cpu_percent is None:
        machine = catalog.t("activity.resources_machine_first", memory=machine_memory)
    else:
        machine = catalog.t(
            "activity.resources_machine",
            memory=machine_memory,
            cpu=round(figures.machine_cpu_percent),
        )
    return app, machine


class RunSource(Protocol):
    """The part of ``StatusService`` the activity window uses."""

    def recent_runs(self, limit: int = RUN_LIMIT) -> tuple[RunSummary, ...]:
        """The newest runs, newest first."""
        ...


class ActivityViewModel:
    """The run history of the activity window. Read through the runner, one read at a time."""

    def __init__(
        self,
        status: RunSource,
        runner: Runner = run_now,
        resources: Callable[[], ResourceFigures | None] | None = None,
    ) -> None:
        self._status = status
        self._runner = runner
        self._busy = False
        self._runs: tuple[RunSummary, ...] = ()
        self._changed: Observable[None] = Observable()
        self._resources = resources
        self._resources_busy = False
        self._figures: ResourceFigures | None = None
        self._figures_changed: Observable[None] = Observable()

    @property
    def shows_resources(self) -> bool:
        """True when memory and processor figures can be read."""
        return self._resources is not None

    @property
    def resources(self) -> ResourceFigures | None:
        """The figures read by the last resource refresh."""
        return self._figures

    def subscribe_resources(self, callback: Callable[[], None]) -> Callable[[], None]:
        """Call ``callback`` after a resource refresh; returns an unsubscribe."""
        return self._figures_changed.subscribe(lambda _none: callback())

    def refresh_resources(self) -> None:
        """Read memory and processor figures through the runner (M10-T07)."""
        read = self._resources
        if read is None or self._resources_busy:
            return
        self._resources_busy = True
        self._runner(read, self._apply_resources)

    def _apply_resources(self, figures: ResourceFigures | None) -> None:
        self._resources_busy = False
        self._figures = figures
        self._figures_changed.notify(None)

    @property
    def runs(self) -> tuple[RunSummary, ...]:
        """The run history read by the last refresh, newest first."""
        return self._runs

    def subscribe(self, callback: Callable[[], None]) -> Callable[[], None]:
        """Call ``callback`` after the run history changed; returns an unsubscribe."""
        return self._changed.subscribe(lambda _none: callback())

    def refresh(self) -> None:
        """Read the run history through the runner; a read already in flight is not doubled."""
        if self._busy:
            return
        self._busy = True
        self._runner(lambda: guarded(lambda: self._status.recent_runs(RUN_LIMIT)), self._apply)

    def _apply(self, runs: tuple[RunSummary, ...] | None) -> None:
        self._busy = False
        if runs is None:
            return
        self._runs = runs
        self._changed.notify(None)
