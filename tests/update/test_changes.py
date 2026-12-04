"""Behaviour tests for change detection (M2-T07).

Every row of the requirements "File changes" table has at least one test here. All data is
synthetic and written under ``tmp_path``; the index is a real SQLite file.
"""

from __future__ import annotations

import os
import shutil
import sqlite3
import unicodedata
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from docsearch.common.errors import RootOfflineError
from docsearch.common.hashing import hash_bytes, hash_file
from docsearch.domain.enums import FailureReason, FileKind, FileState, TextSource
from docsearch.domain.models import FileRecord, PageRecord, RemovedFileRecord
from docsearch.index.migrate import open_migrated_index
from docsearch.index.repositories import FileRepository, RemovedFileRepository
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.scanning.changes import (
    Changed,
    ChangeDetector,
    ChangeItem,
    Deleted,
    Moved,
    New,
    RootOffline,
    Touched,
)
from docsearch.scanning.walker import Walker, WalkError

NOW = datetime(2026, 12, 4, 8, 0, 0, tzinfo=UTC)
DEFAULT_INCLUDE = ("*.pdf", "*.docx", "*.doc")
CONTRACT_NFC = unicodedata.normalize("NFC", "Hợp đồng 2024.pdf")
CONTRACT_NFD = unicodedata.normalize("NFD", "Hợp đồng 2024.pdf")
MTIME_SHIFT_NS = 5_000_000_000


class _SharingViolationError(OSError):
    """Stands in for Windows error 32 (file locked by another process)."""

    winerror = 32


class _CountingHasher:
    """Wraps ``hash_file`` and counts calls, to prove when hashing happens."""

    def __init__(self) -> None:
        self.calls: list[Path] = []

    def __call__(self, path: Path) -> str:
        self.calls.append(path)
        return hash_file(path)


class _FlakyWalker(Walker):
    """A walker whose root check starts failing from the ``fail_from``-th call on."""

    def __init__(self, fail_from: int) -> None:
        super().__init__(DEFAULT_INCLUDE)
        self._fail_from = fail_from
        self._checks = 0

    def check_root(self, root: Path) -> None:
        self._checks += 1
        if self._checks >= self._fail_from:
            raise RootOfflineError("source folder is missing or not a folder", path=root)
        super().check_root(root)


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    db = open_migrated_index(tmp_path / "index.db")
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def root(tmp_path: Path) -> Path:
    folder = tmp_path / "Tài chính" / "Hồ sơ 2024"
    folder.mkdir(parents=True)
    return folder


def _write(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)


def _root_id(conn: sqlite3.Connection, root: Path) -> int:
    with UnitOfWork(conn) as uow:
        return uow.files.ensure_root(root)


def _index(
    conn: sqlite3.Connection,
    root_id: int,
    path: Path,
    content: bytes,
    *,
    state: FileState = FileState.COMPLETE,
    stored_hash: str | None = "auto",
) -> FileRecord:
    """Store a row for ``path`` as the index would after a successful run."""
    stat = path.stat()
    digest = hash_bytes(content) if stored_hash == "auto" else stored_hash
    with UnitOfWork(conn) as uow:
        return uow.files.add(
            root_id,
            FileRecord(
                path=path,
                size=stat.st_size,
                mtime_ns=stat.st_mtime_ns,
                kind=FileKind.PDF,
                state=state,
                hash=digest,
            ),
        )


def _remember_removed(conn: sqlite3.Connection, content: bytes, removed_at: datetime) -> None:
    page = PageRecord(
        number=1,
        text_original="Hợp đồng",
        text_search="hop dong",
        source=TextSource.TEXT,
    )
    with UnitOfWork(conn) as uow:
        uow.removed_files.add(
            RemovedFileRecord(hash=hash_bytes(content), pages=(page,), removed_at=removed_at)
        )


def _detect(
    conn: sqlite3.Connection,
    root: Path,
    root_id: int,
    *,
    walker: Walker | None = None,
    hasher: Callable[[Path], str] = hash_file,
) -> list[ChangeItem]:
    detector = ChangeDetector(
        walker or Walker(DEFAULT_INCLUDE),
        FileRepository(conn),
        RemovedFileRepository(conn),
        now=lambda: NOW,
        hasher=hasher,
    )
    return list(detector.detect(root, root_id))


def _shift_mtime(path: Path) -> None:
    stat = path.stat()
    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + MTIME_SHIFT_NS))


def _only(items: list[ChangeItem]) -> ChangeItem:
    assert len(items) == 1, items
    return items[0]


# --- File changes table, row by row -------------------------------------------------------


def test_new_file_is_new_and_hashed(conn: sqlite3.Connection, root: Path) -> None:
    content = b"%PDF-1.4 synthetic contract"
    path = root / CONTRACT_NFC
    _write(path, content)
    event = _only(_detect(conn, root, _root_id(conn, root)))
    assert isinstance(event, New)
    assert event.observed.path == path
    assert event.observed.hash == hash_bytes(content)
    assert event.observed.size == len(content)


def test_new_file_with_removed_hash_within_30_days_is_moved_without_old_row(
    conn: sqlite3.Connection, root: Path
) -> None:
    content = b"%PDF-1.4 kept text"
    path = root / "moved back.pdf"
    _write(path, content)
    _remember_removed(conn, content, NOW - timedelta(days=5))
    event = _only(_detect(conn, root, _root_id(conn, root)))
    assert isinstance(event, Moved)
    assert event.from_record is None
    assert event.observed.hash == hash_bytes(content)


def test_removed_hash_exactly_30_days_old_still_counts(
    conn: sqlite3.Connection, root: Path
) -> None:
    content = b"%PDF-1.4 boundary"
    _write(root / "boundary.pdf", content)
    _remember_removed(conn, content, NOW - timedelta(days=30))
    assert isinstance(_only(_detect(conn, root, _root_id(conn, root))), Moved)


def test_removed_hash_older_than_30_days_is_new(conn: sqlite3.Connection, root: Path) -> None:
    content = b"%PDF-1.4 too old"
    _write(root / "old.pdf", content)
    _remember_removed(conn, content, NOW - timedelta(days=31))
    assert isinstance(_only(_detect(conn, root, _root_id(conn, root))), New)


def test_updated_file_with_new_size_and_new_hash_is_changed(
    conn: sqlite3.Connection, root: Path
) -> None:
    path = root / "report.pdf"
    _write(path, b"%PDF-1.4 version one")
    record = _index(conn, _root_id(conn, root), path, path.read_bytes())
    _write(path, b"%PDF-1.4 version two, longer")
    event = _only(_detect(conn, root, _root_id(conn, root)))
    assert isinstance(event, Changed)
    assert event.record.id == record.id
    assert event.observed.hash == hash_bytes(b"%PDF-1.4 version two, longer")


def test_same_size_new_mtime_and_new_content_is_changed(
    conn: sqlite3.Connection, root: Path
) -> None:
    path = root / "same size.pdf"
    _write(path, b"AAAAAAAA")
    _index(conn, _root_id(conn, root), path, path.read_bytes())
    _write(path, b"BBBBBBBB")
    _shift_mtime(path)
    assert isinstance(_only(_detect(conn, root, _root_id(conn, root))), Changed)


def test_touched_file_with_same_content_is_touched_and_not_extracted(
    conn: sqlite3.Connection, root: Path
) -> None:
    path = root / "touched.pdf"
    content = b"%PDF-1.4 unchanged text"
    _write(path, content)
    record = _index(conn, _root_id(conn, root), path, content)
    _shift_mtime(path)
    event = _only(_detect(conn, root, _root_id(conn, root)))
    assert isinstance(event, Touched)
    assert event.record.id == record.id
    assert event.observed.hash == hash_bytes(content)
    assert event.observed.mtime_ns == path.stat().st_mtime_ns


def test_unchanged_file_emits_nothing_and_is_not_hashed(
    conn: sqlite3.Connection, root: Path
) -> None:
    path = root / "same.pdf"
    _write(path, b"%PDF-1.4 same")
    _index(conn, _root_id(conn, root), path, path.read_bytes())
    hasher = _CountingHasher()
    assert _detect(conn, root, _root_id(conn, root), hasher=hasher) == []
    assert hasher.calls == []


def test_hash_is_computed_only_when_size_or_mtime_differ(
    conn: sqlite3.Connection, root: Path
) -> None:
    same = root / "same.pdf"
    touched = root / "touched.pdf"
    _write(same, b"%PDF-1.4 same")
    _write(touched, b"%PDF-1.4 touched")
    root_id = _root_id(conn, root)
    _index(conn, root_id, same, same.read_bytes())
    _index(conn, root_id, touched, touched.read_bytes())
    _shift_mtime(touched)
    hasher = _CountingHasher()
    items = _detect(conn, root, root_id, hasher=hasher)
    assert hasher.calls == [touched]
    assert len(items) == 1 and isinstance(items[0], Touched)


def test_deleted_file_is_deleted_and_others_are_kept(conn: sqlite3.Connection, root: Path) -> None:
    gone = root / "gone.pdf"
    kept = root / "kept.pdf"
    _write(gone, b"%PDF-1.4 gone")
    _write(kept, b"%PDF-1.4 kept")
    root_id = _root_id(conn, root)
    record = _index(conn, root_id, gone, gone.read_bytes())
    _index(conn, root_id, kept, kept.read_bytes())
    gone.unlink()
    event = _only(_detect(conn, root, root_id))
    assert isinstance(event, Deleted)
    assert event.record.id == record.id


def test_deleted_row_without_hash_is_deleted(conn: sqlite3.Connection, root: Path) -> None:
    path = root / "no hash.pdf"
    _write(path, b"%PDF-1.4 pending")
    root_id = _root_id(conn, root)
    _index(conn, root_id, path, b"", stored_hash=None)
    path.unlink()
    assert isinstance(_only(_detect(conn, root, root_id)), Deleted)


def test_renamed_file_in_same_run_is_moved_from_old_row(
    conn: sqlite3.Connection, root: Path
) -> None:
    old = root / "old name.pdf"
    content = b"%PDF-1.4 renamed content"
    _write(old, content)
    root_id = _root_id(conn, root)
    record = _index(conn, root_id, old, content)
    new = root / "new name.pdf"
    old.rename(new)
    event = _only(_detect(conn, root, root_id))
    assert isinstance(event, Moved)
    assert event.from_record is not None
    assert event.from_record.id == record.id
    assert event.from_record.path == old
    assert event.observed.path == new


def test_two_deleted_copies_and_one_new_path_move_only_one_row(
    conn: sqlite3.Connection, root: Path
) -> None:
    content = b"%PDF-1.4 duplicated"
    first = root / "copy 1.pdf"
    second = root / "copy 2.pdf"
    _write(first, content)
    _write(second, content)
    root_id = _root_id(conn, root)
    _index(conn, root_id, first, content)
    _index(conn, root_id, second, content)
    first.unlink()
    second.unlink()
    _write(root / "renamed.pdf", content)
    items = _detect(conn, root, root_id)
    assert sum(isinstance(item, Moved) for item in items) == 1
    assert sum(isinstance(item, Deleted) for item in items) == 1
    assert not any(isinstance(item, New) for item in items)


def test_file_moved_out_and_back_is_moved_across_runs(conn: sqlite3.Connection, root: Path) -> None:
    content = b"%PDF-1.4 came back"
    _remember_removed(conn, content, NOW - timedelta(days=2))
    _write(root / "came back.pdf", content)
    event = _only(_detect(conn, root, _root_id(conn, root)))
    assert isinstance(event, Moved) and event.from_record is None


def test_offline_root_emits_root_offline_and_deletes_nothing(
    conn: sqlite3.Connection, root: Path
) -> None:
    path = root / "on the drive.pdf"
    _write(path, b"%PDF-1.4 drive")
    root_id = _root_id(conn, root)
    _index(conn, root_id, path, path.read_bytes())
    shutil.rmtree(root)
    assert _only(_detect(conn, root, root_id)) == RootOffline(root)
    assert FileRepository(conn).get_by_path(path) is not None


def test_root_that_is_not_a_folder_is_offline(conn: sqlite3.Connection, tmp_path: Path) -> None:
    not_a_folder = tmp_path / "plain file"
    not_a_folder.write_bytes(b"not a folder")
    assert _only(_detect(conn, not_a_folder, _root_id(conn, not_a_folder))) == RootOffline(
        not_a_folder
    )


@pytest.mark.parametrize("fail_from", [2, 3])
def test_root_unplugged_during_run_deletes_nothing(
    conn: sqlite3.Connection, root: Path, fail_from: int
) -> None:
    """The root answers the first check, then vanishes while the run is in progress."""
    path = root / "unplugged.pdf"
    _write(path, b"%PDF-1.4 unplugged")
    root_id = _root_id(conn, root)
    _index(conn, root_id, path, path.read_bytes())
    path.unlink()
    items = _detect(conn, root, root_id, walker=_FlakyWalker(fail_from))
    assert items == [RootOffline(root)]


def test_locked_changed_file_is_reported_and_not_deleted_or_changed(
    conn: sqlite3.Connection, root: Path
) -> None:
    path = root / "being saved.pdf"
    _write(path, b"%PDF-1.4 before")
    root_id = _root_id(conn, root)
    _index(conn, root_id, path, path.read_bytes())
    _write(path, b"%PDF-1.4 after the save")

    def _locked(_path: Path) -> str:
        raise _SharingViolationError(32, "file is in use")

    event = _only(_detect(conn, root, root_id, hasher=_locked))
    assert isinstance(event, WalkError)
    assert event.path == path
    assert event.reason is FailureReason.LOCKED


def test_new_file_refused_while_hashing_is_reported_as_locked(
    conn: sqlite3.Connection, root: Path
) -> None:
    path = root / "private.pdf"
    _write(path, b"%PDF-1.4 private")

    def _denied(_path: Path) -> str:
        raise PermissionError(13, "access denied")

    # D-045: the open already succeeded in hash_file, so a refusal while reading is a lock.
    event = _only(_detect(conn, root, _root_id(conn, root), hasher=_denied))
    assert isinstance(event, WalkError)
    assert event.reason is FailureReason.LOCKED


def test_word_temp_file_is_not_detected(conn: sqlite3.Connection, root: Path) -> None:
    _write(root / "~$Hop dong.docx", b"owner lock file")
    assert _detect(conn, root, _root_id(conn, root)) == []


# --- Edge cases and error paths ----------------------------------------------------------


@pytest.mark.parametrize("name", [CONTRACT_NFC, CONTRACT_NFD])
def test_vietnamese_name_matches_its_stored_row_in_either_normalisation(
    conn: sqlite3.Connection, root: Path, name: str
) -> None:
    path = root / name
    _write(path, "%PDF-1.4 tiếng Việt".encode())
    root_id = _root_id(conn, root)
    _index(conn, root_id, path, path.read_bytes())
    assert _detect(conn, root, root_id) == []


def test_offline_row_with_same_stat_is_touched_without_hashing(
    conn: sqlite3.Connection, root: Path
) -> None:
    path = root / "back online.pdf"
    content = b"%PDF-1.4 back"
    _write(path, content)
    root_id = _root_id(conn, root)
    _index(conn, root_id, path, content, state=FileState.OFFLINE)
    hasher = _CountingHasher()
    event = _only(_detect(conn, root, root_id, hasher=hasher))
    assert isinstance(event, Touched)
    assert event.observed.hash == hash_bytes(content)
    assert hasher.calls == []


def test_mixed_run_yields_each_kind_once(conn: sqlite3.Connection, root: Path) -> None:
    root_id = _root_id(conn, root)
    changed = root / "changed.pdf"
    touched = root / "touched.pdf"
    deleted = root / "deleted.pdf"
    old = root / "old.pdf"
    for path, body in (
        (changed, b"%PDF-1.4 a"),
        (touched, b"%PDF-1.4 b"),
        (deleted, b"%PDF-1.4 c"),
        (old, b"%PDF-1.4 d"),
    ):
        _write(path, body)
        _index(conn, root_id, path, body)
    _write(changed, b"%PDF-1.4 a, edited")
    _shift_mtime(touched)
    deleted.unlink()
    old.rename(root / "renamed.pdf")
    _write(root / "brand new.pdf", b"%PDF-1.4 e")
    kinds = sorted(type(item).__name__ for item in _detect(conn, root, root_id))
    assert kinds == ["Changed", "Deleted", "Moved", "New", "Touched"]


def test_missing_candidates_must_come_from_the_database(tmp_path: Path, root: Path) -> None:
    """A row without a database id cannot be tracked; the detector refuses it loudly."""

    class _NoIdFiles:
        def get_by_path(self, path: Path) -> FileRecord | None:
            return None

        def iter_by_root(self, root_id: int) -> Iterator[FileRecord]:
            yield FileRecord(path=root / "gone.pdf", size=1, mtime_ns=1, kind=FileKind.PDF)

    class _NoRemoved:
        def find_latest_by_hash(self, content_hash: str) -> RemovedFileRecord | None:
            return None

    detector = ChangeDetector(Walker(DEFAULT_INCLUDE), _NoIdFiles(), _NoRemoved(), now=lambda: NOW)
    with pytest.raises(ValueError, match="database"):
        list(detector.detect(root, 1))
