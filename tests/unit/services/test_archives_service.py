"""ArchiveService on temporary folders: plan, dry run, extract, progress, cancel, errors (M9-T08).

Archives are real ZIP files from the test kit; the 7-Zip registry entries are left out because
no test here needs them.
"""

from __future__ import annotations

import errno
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from docsearch.archives import builtin_archive_readers
from docsearch.common.errors import (
    ArchiveCorruptError,
    ArchiveEncryptedError,
    ArchiveError,
    ArchiveTargetExistsError,
    ArchiveTimeoutError,
    ArchiveTooLargeError,
    ArchiveToolMissingError,
    ArchiveUnsafePathError,
    DiskFullError,
    FileLockedError,
)
from docsearch.config.settings import Settings
from docsearch.domain.archives import ArchiveProgress, ArchiveRecord, ArchiveState, PlanAction
from docsearch.domain.enums import FailureReason
from docsearch.index.archive_repository import ArchiveExtractionRepository
from docsearch.index.migrate import open_migrated_index
from docsearch.services.archive_errors import failure_reason
from docsearch.services.archives import ArchiveService
from docsearch_testkit.archives import write_encrypted_like_zip, write_zip

T0 = datetime(2026, 1, 10, 9, 0, tzinfo=UTC)
LEFTOVER = ".~docsearch-Contracts.partial"


def _service(
    db: Path, roots: tuple[Path, ...], disk_usage: Callable[[str], Any] | None = None
) -> ArchiveService:
    settings = Settings(roots=roots)
    kwargs: dict[str, Any] = {}
    if disk_usage is not None:
        kwargs["disk_usage"] = disk_usage
    return ArchiveService(
        settings,
        registry=builtin_archive_readers(lambda: None),
        connect=lambda: open_migrated_index(db),
        clock=lambda: T0,
        **kwargs,
    )


def _roomy(_path: str) -> SimpleNamespace:
    return SimpleNamespace(total=10**12, used=0, free=10**12)


def _full(_path: str) -> SimpleNamespace:
    return SimpleNamespace(total=100, used=99, free=1)


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    """A root with a ZIP to extract, a ZIP whose folder exists, a .docx, and leftovers."""
    root = tmp_path / "roots"
    root.mkdir()
    write_zip(root / "Contracts.zip", {"contract.txt": b"Hop dong mau\n"})
    write_zip(root / "Invoices.zip", {"invoice.txt": b"Hoa don mau\n"})
    (root / "Invoices").mkdir()
    write_zip(root / "letter.docx", {"word/document.xml": b"<w:document/>"})
    leftover = root / LEFTOVER
    leftover.mkdir()
    (leftover / "stale.txt").write_bytes(b"left over from a crash")
    write_zip(leftover / "inside.zip", {"x.txt": b"x"})
    return root


@pytest.fixture
def db(tmp_path: Path) -> Path:
    return tmp_path / "index.db"


def _record(db: Path, archive: Path) -> ArchiveRecord | None:
    conn = open_migrated_index(db)
    try:
        return ArchiveExtractionRepository(conn).get(archive)
    finally:
        conn.close()


def _snapshot(folder: Path) -> dict[str, tuple[bool, int]]:
    return {
        path.relative_to(folder).as_posix(): (path.is_dir(), path.stat().st_mtime_ns)
        for path in folder.rglob("*")
    }


def test_plan_lists_only_archives_with_their_actions(tree: Path, db: Path) -> None:
    plan = _service(db, (tree,)).plan()

    by_name = {item.path.name: item for item in plan.items}
    assert set(by_name) == {"Contracts.zip", "Invoices.zip"}
    assert by_name["Contracts.zip"].action is PlanAction.EXTRACT
    assert by_name["Contracts.zip"].target == tree / "Contracts"
    assert by_name["Invoices.zip"].action is PlanAction.SKIP_TARGET_EXISTS
    assert plan.to_extract == 1
    assert plan.total_bytes == by_name["Contracts.zip"].size
    assert plan.counts_by_action()[PlanAction.SKIP_TARGET_EXISTS] == 1
    assert plan.unreadable == 0


def test_plan_writes_nothing(tree: Path, db: Path) -> None:
    before = _snapshot(tree)

    _service(db, (tree,)).plan()

    assert _snapshot(tree) == before
    conn = open_migrated_index(db)
    try:
        counts = ArchiveExtractionRepository(conn).counts_by_state()
    finally:
        conn.close()
    assert counts == {ArchiveState.DONE: 0, ArchiveState.FAILED: 0}


def test_plan_counts_an_offline_root_and_keeps_the_others(tree: Path, db: Path) -> None:
    missing = tree.parent / "not-there"

    plan = _service(db, (missing, tree)).plan()

    assert plan.unreadable == 1
    assert {item.path.name for item in plan.items} == {"Contracts.zip", "Invoices.zip"}


def test_extract_writes_the_folder_and_removes_the_leftover(tree: Path, db: Path) -> None:
    service = _service(db, (tree,), _roomy)

    summary = service.extract(service.plan())

    assert summary.extracted == 1
    assert summary.skipped_target_exists == 1
    assert summary.files_written == 1
    assert summary.failed == {}
    assert (tree / "Contracts" / "contract.txt").read_bytes() == b"Hop dong mau\n"
    assert not (tree / LEFTOVER).exists()
    assert (tree / "Invoices").is_dir()


def test_progress_is_reported_before_each_archive(tree: Path, db: Path) -> None:
    write_zip(tree / "Alpha.zip", {"a.txt": b"a"})
    write_zip(tree / "Beta.zip", {"b.txt": b"b"})
    reports: list[ArchiveProgress] = []
    service = _service(db, (tree,), _roomy)

    service.extract(service.plan(), progress=reports.append)

    names = [report.path.name for report in reports]
    assert names == ["Alpha.zip", "Beta.zip", "Contracts.zip"]
    assert [report.done for report in reports] == [0, 1, 2]
    assert {report.total for report in reports} == {3}


def test_cancel_stops_after_the_first_archive(tree: Path, db: Path) -> None:
    write_zip(tree / "Alpha.zip", {"a.txt": b"a"})
    write_zip(tree / "Beta.zip", {"b.txt": b"b"})
    seen: list[ArchiveProgress] = []
    service = _service(db, (tree,), _roomy)

    summary = service.extract(service.plan(), progress=seen.append, cancel=lambda: len(seen) >= 1)

    assert summary.cancelled is True
    assert summary.extracted == 1
    assert not (tree / "Beta").exists()


def test_disk_full_records_a_failure_and_creates_no_folder(tree: Path, db: Path) -> None:
    service = _service(db, (tree,), _full)

    summary = service.extract(service.plan())

    assert summary.extracted == 0
    assert summary.failed == {FailureReason.DISK_FULL: 1}
    assert not (tree / "Contracts").exists()
    assert not (tree / LEFTOVER).exists()
    stored = _record(db, tree / "Contracts.zip")
    assert stored is not None
    assert stored.state is ArchiveState.FAILED
    assert stored.reason is FailureReason.DISK_FULL


def test_a_damaged_archive_is_recorded_and_the_next_one_still_runs(tree: Path, db: Path) -> None:
    write_encrypted_like_zip(tree / "Locked.zip")
    service = _service(db, (tree,), _roomy)

    summary = service.extract(service.plan())

    assert summary.extracted == 1
    assert summary.failed == {FailureReason.ARCHIVE_ENCRYPTED: 1}
    assert not (tree / "Locked").exists()
    stored = _record(db, tree / "Locked.zip")
    assert stored is not None
    assert stored.state is ArchiveState.FAILED
    assert stored.reason is FailureReason.ARCHIVE_ENCRYPTED


@pytest.mark.parametrize(
    ("error", "reason"),
    [
        (ArchiveEncryptedError("encrypted"), FailureReason.ARCHIVE_ENCRYPTED),
        (ArchiveCorruptError("damaged"), FailureReason.ARCHIVE_CORRUPT),
        (ArchiveUnsafePathError("unsafe"), FailureReason.ARCHIVE_UNSAFE_PATH),
        (ArchiveTooLargeError("too large"), FailureReason.ARCHIVE_TOO_LARGE),
        (ArchiveToolMissingError("no tool"), FailureReason.ARCHIVE_TOOL_MISSING),
        (ArchiveTargetExistsError("exists"), FailureReason.TARGET_EXISTS),
        (DiskFullError("full"), FailureReason.DISK_FULL),
        (ArchiveTimeoutError("slow"), FailureReason.TIMEOUT),
        (FileLockedError("locked"), FailureReason.LOCKED),
        (ArchiveError("other archive problem"), FailureReason.ARCHIVE_CORRUPT),
        (OSError(errno.ENOSPC, "no space"), FailureReason.DISK_FULL),
        (PermissionError(errno.EACCES, "denied"), FailureReason.PERMISSION_DENIED),
        (OSError(errno.EIO, "io"), FailureReason.INTERNAL_ERROR),
        (RuntimeError("surprise"), FailureReason.INTERNAL_ERROR),
    ],
)
def test_each_error_maps_to_one_reason_code(error: BaseException, reason: FailureReason) -> None:
    assert failure_reason(error) is reason
