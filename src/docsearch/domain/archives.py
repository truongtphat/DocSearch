"""Archive domain objects: members, limits, and the plan and records of extraction (M9-T08)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from pathlib import Path

from docsearch.domain.enums import ArchiveKind, FailureReason

BYTES_PER_MB = 1024 * 1024


@dataclass(frozen=True, slots=True)
class ArchiveMember:
    """One entry of an archive listing, as stored in the archive."""

    name: str  # decoded, NFC, "/"-separated as stored in the archive
    size: int  # uncompressed bytes (0 for folders)
    packed_size: int  # compressed bytes (0 when unknown)
    is_dir: bool
    is_link: bool
    encrypted: bool


@dataclass(frozen=True, slots=True)
class ArchiveLimits:
    """Limits checked before anything is written (D-073)."""

    max_members: int = 20_000
    max_total_bytes: int = 4 * 1024**3
    max_ratio: float = 200.0  # total uncompressed / archive file size
    max_depth: int = 3  # nested archives, used by the service (M9-T08)
    free_space_margin: float = 0.10


class ArchiveState(StrEnum):
    """What the ``archive_extractions`` table remembers about an archive."""

    DONE = "done"
    FAILED = "failed"


class PlanAction(StrEnum):
    """What a run will do with one archive."""

    EXTRACT = "extract"
    SKIP_DONE = "skip_done"
    SKIP_TARGET_EXISTS = "skip_target_exists"
    CHANGED = "changed"


@dataclass(frozen=True, slots=True)
class ArchiveRecord:
    """One row of ``archive_extractions``."""

    archive_path: Path
    size: int
    mtime_ns: int
    hash: str | None  # BLAKE2 of the archive when extracted; None for failures
    target_path: Path
    state: ArchiveState
    reason: FailureReason | None
    files: int
    bytes: int
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class PlannedArchive:
    """One archive found by the plan. Holds no member list."""

    path: Path
    kind: ArchiveKind
    size: int
    mtime_ns: int
    target: Path
    action: PlanAction
    depth: int = 0


@dataclass(frozen=True, slots=True)
class ArchivePlan:
    """What ``ArchiveService.plan`` found. Writing nothing, it is safe to show."""

    items: tuple[PlannedArchive, ...]
    unreadable: int  # walker errors and roots that could not be read

    @property
    def to_extract(self) -> int:
        """Number of archives that will be extracted."""
        return sum(1 for item in self.items if item.action is PlanAction.EXTRACT)

    @property
    def total_bytes(self) -> int:
        """Sum of the archive sizes that will be extracted."""
        return sum(item.size for item in self.items if item.action is PlanAction.EXTRACT)

    def counts_by_action(self) -> dict[PlanAction, int]:
        """How many archives fall under each action."""
        counts = dict.fromkeys(PlanAction, 0)
        for item in self.items:
            counts[item.action] += 1
        return counts


@dataclass(frozen=True, slots=True)
class ArchiveProgress:
    """Progress report sent before each archive is extracted."""

    done: int
    total: int
    path: Path


@dataclass(frozen=True, slots=True)
class ArchiveRunSummary:
    """What an extraction run did. Counts and reason codes only."""

    extracted: int
    skipped_done: int
    skipped_target_exists: int
    changed: int
    failed: Mapping[FailureReason, int]
    files_written: int
    bytes_written: int
    nested: int
    too_deep: int
    cancelled: bool

    @property
    def skipped_total(self) -> int:
        """Archives not extracted because of an earlier state: done, target exists, changed."""
        return self.skipped_done + self.skipped_target_exists + self.changed

    @property
    def failed_total(self) -> int:
        """Archives that failed, over all reasons."""
        return sum(count for _, count in self.failed_rows())

    def failed_rows(self) -> tuple[tuple[FailureReason, int], ...]:
        """One row per reason with a count above zero, in the enum's definition order."""
        return tuple(
            (reason, self.failed[reason])
            for reason in FailureReason
            if self.failed.get(reason, 0) > 0
        )


def megabytes(size_bytes: int) -> float:
    """A byte count in megabytes, rounded to one decimal place."""
    return round(size_bytes / BYTES_PER_MB, 1)
