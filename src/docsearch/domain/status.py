"""Read-only status of the index: what ``docsearch status`` shows (M3-T11).

Plain frozen dataclasses. They hold counts, labels and the last run summary only; no paths
and no document text.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from docsearch.domain.enums import FailureReason, FileState
from docsearch.domain.models import RunSummary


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
    """

    done: int = 0
    total: int = 0
    running: int = 0
    failed: int = 0
    paused: bool = False
    pages_per_minute: float | None = None
    eta_seconds: int | None = None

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
    """

    indexed: bool
    files_by_state: Mapping[FileState, int] = field(default_factory=dict)
    ocr: OcrProgress = OcrProgress()
    last_run: RunSummary | None = None
    failures_by_reason: Mapping[FailureReason, int] = field(default_factory=dict)
