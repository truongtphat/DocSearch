"""Read-only status of the index: what ``docsearch status`` shows (M3-T11).

Plain frozen dataclasses. They hold counts, labels and the last run summary only; no paths
and no document text.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from docsearch.domain.enums import DaemonActivity, FailureReason, FileKind, FileState
from docsearch.domain.models import RunSummary


@dataclass(frozen=True, slots=True)
class CurrentActivity:
    """The OCR page a worker holds now (M5-T07). Only the path and the page numbers, no text.

    Attributes:
        path: Absolute path of the file being read.
        page: Page number being read (1-based).
        page_count: Pages of the file, or ``None`` when not known yet.
    """

    path: Path
    page: int
    page_count: int | None = None


@dataclass(frozen=True, slots=True)
class Problem:
    """A path that could not be read, as the problem list shows it (M5-T07).

    Attributes:
        file_id: Id of the file row, or ``None`` when the path has no row (nothing to retry).
        path: Absolute path of the failed file.
        reason: Stable failure code, translated by the GUI.
    """

    file_id: int | None
    path: Path
    reason: FailureReason

    @property
    def retryable(self) -> bool:
        """True when Retry can re-queue the file (it has a row in the index)."""
        return self.file_id is not None


@dataclass(frozen=True, slots=True)
class OcrProgress:
    """State of the OCR queue and its run control.

    Attributes:
        done: Pages whose OCR job is done.
        total: Pages queued in any state (pending, running, done, failed).
        running: Pages a worker holds now.
        failed: Pages that failed for good.
        paused: True when the OCR control state is ``paused``.
        pages_per_minute: Pages completed in the last 5 minutes divided by 5, or ``None`` when
            none was completed in that window.
        eta_seconds: Seconds until the queue is empty (``0`` when nothing remains), or ``None``
            when the rate is unknown.
        unavailable: The reason code (e.g. ``tesseract_missing``) while OCR cannot run, else
            ``None``. Pages wait, untouched, while it is set.
    """

    done: int = 0
    total: int = 0
    running: int = 0
    failed: int = 0
    paused: bool = False
    pages_per_minute: float | None = None
    eta_seconds: int | None = None
    unavailable: str | None = None

    @property
    def remaining(self) -> int:
        """Pages still to OCR: pending or running."""
        return self.total - self.done - self.failed


@dataclass(frozen=True, slots=True)
class StatusReport:
    """Everything ``docsearch status`` prints.

    Attributes:
        indexed: False when no index exists yet (all counts are then zero).
        files_by_state: Number of files in each indexing state (every state is present).
        ocr: OCR queue progress.
        last_run: Summary of the newest indexing run, or ``None`` when none ran.
        failures_by_reason: Number of failed paths per reason (reasons with no failure are absent).
        current: The OCR page being read now, or ``None`` when no worker holds a page.
        step: What the indexer daemon is doing (scanning, reading, idle), or ``None`` when no
            daemon has written it.
        files_by_kind: Files whose state is not ``failed``, per file kind (every kind is
            present when the index exists; zero when absent).
        pages: Rows in ``pages`` (pages, sections and sheets of all files), the same number as
            ``corpus_counts().pages`` in the search queries.
        fields_waiting: Finished files still waiting for the field pass; 0 with no reader.
        fields_failed: Files whose last field read failed (not an indexing failure); 0 with no
            reader.
    """

    indexed: bool
    files_by_state: Mapping[FileState, int] = field(default_factory=dict)
    ocr: OcrProgress = OcrProgress()
    last_run: RunSummary | None = None
    failures_by_reason: Mapping[FailureReason, int] = field(default_factory=dict)
    current: CurrentActivity | None = None
    step: DaemonActivity | None = None
    files_by_kind: Mapping[FileKind, int] = field(default_factory=dict)
    pages: int = 0
    fields_waiting: int = 0
    fields_failed: int = 0


@dataclass(frozen=True, slots=True)
class FolderStatus:
    """One watched folder as the Overview lists it (M14-T14). Counts and times, no file names.

    Attributes:
        path: The folder as configured.
        files: Files of the folder whose state is not ``failed`` (0 when the index does not know
            the folder).
        last_checked: Local time of the last full check, timezone-aware; ``None`` when no full
            check was recorded (a folder that was offline, or an index made before this).
        online: True when the folder exists now.
    """

    path: Path
    files: int
    last_checked: datetime | None
    online: bool
