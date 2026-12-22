"""StatusService.folders: the Overview's rows per watched folder, on a real small index (M14-T14).

Two folders are indexed; one file of the first is set to failed, a third folder is never indexed,
and the second folder is removed later so that it is offline. The last-checked time is written only
after a full check.
"""

from __future__ import annotations

import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from docsearch.domain.enums import RunKind
from docsearch.domain.status import FolderStatus
from docsearch.index.migrate import open_migrated_index
from docsearch.services.status import StatusService
from tests.integration.indexing_support import (
    Clock,
    ScriptedExtractor,
    SimulatedCrashError,
    make_service,
    opened,
    write_pdf,
)

T0 = datetime(2026, 1, 10, 9, 0, tzinfo=UTC)
T1 = T0 + timedelta(days=1)


@pytest.fixture
def folders(tmp_path: Path) -> tuple[Path, Path, Path]:
    first = tmp_path / "Folder one"
    second = tmp_path / "Folder two"
    unknown = tmp_path / "Folder never indexed"
    write_pdf(first / "a.pdf", ["Noi dung mot"])
    write_pdf(first / "b.pdf", ["Noi dung hai"])
    write_pdf(second / "c.pdf", ["Noi dung ba"])
    unknown.mkdir()
    return first, second, unknown


@pytest.fixture
def db(tmp_path: Path) -> Path:
    return tmp_path / "index.db"


class _StatusClock:
    """The status service reads the time through ``now()``; the test clock is a plain callable."""

    def __init__(self, clock: Clock) -> None:
        self._clock = clock

    def now(self) -> datetime:
        return self._clock()


def _status(db: Path, clock: Clock) -> StatusService:
    return StatusService(
        connect=lambda: open_migrated_index(db),
        exists=db.is_file,
        clock=_StatusClock(clock),
    )


def _rows(db: Path, roots: tuple[Path, ...], clock: Clock) -> dict[Path, FolderStatus]:
    rows = _status(db, clock).folders(roots)
    return {row.path: row for row in rows}


def _fail_file(db: Path, path: Path) -> None:
    with opened(db) as conn:
        conn.execute("UPDATE files SET state = 'failed' WHERE path = ?", (str(path),))
        conn.commit()


def test_counts_leave_out_failed_files_and_add_up_to_the_files_total(
    folders: tuple[Path, Path, Path], db: Path
) -> None:
    first, second, unknown = folders
    clock = Clock(T0)
    make_service(first, db, clock=clock).run(RunKind.MANUAL, roots=[first, second])
    _fail_file(db, first / "b.pdf")

    rows = _rows(db, (first, second, unknown), clock)
    report = _status(db, clock).snapshot()

    assert rows[first].files == 1
    assert rows[second].files == 1
    assert sum(row.files for row in rows.values()) == sum(report.files_by_kind.values())


def test_folder_the_index_does_not_know_has_zero_and_no_time(
    folders: tuple[Path, Path, Path], db: Path
) -> None:
    first, _second, unknown = folders
    clock = Clock(T0)
    make_service(first, db, clock=clock).run(RunKind.MANUAL, roots=[first])

    row = _rows(db, (unknown,), clock)[unknown]

    assert row == FolderStatus(path=unknown, files=0, last_checked=None, online=True)


def test_last_checked_is_the_time_of_the_last_full_check(
    folders: tuple[Path, Path, Path], db: Path
) -> None:
    first, second, _unknown = folders
    clock = Clock(T0)
    make_service(first, db, clock=clock).run(RunKind.MANUAL, roots=[first, second])
    assert _rows(db, (first, second), clock)[first].last_checked == T0

    clock.now = T1
    make_service(first, db, clock=clock).run(RunKind.MANUAL, roots=[first, second])

    rows = _rows(db, (first, second), clock)
    assert rows[first].last_checked == T1
    assert rows[second].last_checked == T1


def test_offline_folder_keeps_the_time_of_its_last_full_check(
    folders: tuple[Path, Path, Path], db: Path
) -> None:
    first, second, _unknown = folders
    clock = Clock(T0)
    make_service(first, db, clock=clock).run(RunKind.MANUAL, roots=[first, second])
    shutil.rmtree(second)

    clock.now = T1
    make_service(first, db, clock=clock).run(RunKind.MANUAL, roots=[first, second])

    rows = _rows(db, (first, second), clock)
    assert rows[second].online is False
    assert rows[second].last_checked == T0
    assert rows[first].last_checked == T1
    assert rows[first].online is True


def test_a_pass_that_stops_in_a_folder_keeps_the_old_time(
    folders: tuple[Path, Path, Path], db: Path
) -> None:
    first, second, _unknown = folders
    clock = Clock(T0)
    make_service(first, db, clock=clock).run(RunKind.MANUAL, roots=[first, second])
    write_pdf(first / "new.pdf", ["Noi dung moi"])

    def stop(_path: Path) -> None:
        raise SimulatedCrashError()

    clock.now = T1
    service = make_service(first, db, extractor=ScriptedExtractor(after_first=stop), clock=clock)
    with pytest.raises(SimulatedCrashError):
        service.run(RunKind.MANUAL, roots=[first, second])

    assert _rows(db, (first, second), clock)[first].last_checked == T0


def test_no_index_gives_zero_rows_with_the_online_flag(
    folders: tuple[Path, Path, Path], db: Path
) -> None:
    first, _second, _unknown = folders
    service = StatusService(
        connect=lambda: open_migrated_index(db),
        exists=lambda: False,
        clock=_StatusClock(Clock(T0)),
        online=lambda path: path == first,
    )

    rows = service.folders((first, Path("Missing folder")))

    assert rows[0] == FolderStatus(path=first, files=0, last_checked=None, online=True)
    assert rows[1].online is False
    assert rows[1].files == 0


def test_folder_match_ignores_case(folders: tuple[Path, Path, Path], db: Path) -> None:
    first, _second, _unknown = folders
    clock = Clock(T0)
    make_service(first, db, clock=clock).run(RunKind.MANUAL, roots=[first])

    upper = Path(str(first).upper())
    row = _rows(db, (upper,), clock)[upper]

    assert row.files == 2
    assert row.last_checked == T0
