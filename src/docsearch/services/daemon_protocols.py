"""What the indexer daemon needs from its parts (M5-T01); tests pass fakes.

Split out of ``daemon.py``, which re-exports the names.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

from docsearch.domain.enums import RunKind
from docsearch.domain.models import RunSummary


class ScanStep(Protocol):
    """Pass 1: bring the index in line with the source folders (``IndexingService``)."""

    def run(
        self, kind: RunKind = RunKind.MANUAL, roots: Sequence[Path] | None = None
    ) -> RunSummary:
        """Index ``roots`` once."""
        ...


class OcrStep(Protocol):
    """Pass 2: OCR the pending pages (``OcrPass``)."""

    def run(self) -> object:
        """OCR every pending file once."""
        ...


class FieldStep(Protocol):
    """Pass 3: read the fields of finished files (``FieldPass``, M15-T07)."""

    @property
    def enabled(self) -> bool:
        """False when no reader is registered: the step is then skipped without a note."""
        ...

    def run(self) -> object:
        """Read every file that needs a read once."""
        ...


class WatchSource(Protocol):
    """Folder watcher (M6-T02): reports the roots that had a quiet burst of changes."""

    def start(self) -> None:
        """Attach the watchers."""
        ...

    def stop(self) -> None:
        """Detach the watchers."""
        ...

    def take_due(self) -> frozenset[Path]:
        """Roots due for a targeted check. Each root is returned once per burst."""
        ...


class MetricsWatch(Protocol):
    """What the daemon needs from a metrics sampler (M10-T07)."""

    def start(self) -> None:
        """Start sampling."""
        ...

    def sample(self, event: str) -> None:
        """Log one reading now."""
        ...

    def stop(self) -> None:
        """Stop sampling."""
        ...


class SingleInstance(Protocol):
    """Lets one daemon at a time work on an index (D-111)."""

    def acquire(self) -> bool:
        """Take the place; False when another daemon has it."""
        ...

    def release(self) -> None:
        """Give the place back."""
        ...


class PauseWatch(Protocol):
    """Auto-pause (M6-T04): pauses the OCR workers on battery or a busy CPU while running."""

    def start(self) -> None:
        """Start checking the power state."""
        ...

    def stop(self) -> None:
        """Stop checking and resume a pause it made."""
        ...
