"""Folder removal is safe to stop, repeat and undo (M14-T24).

Crash in the middle, a folder added again, an offline folder, no index file, nothing pending:
the rules are checked on a real temporary index. The originals are never changed.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from docsearch.index.control import pending_removals
from docsearch.index.db import IndexConnection
from tests.unit.services.removal_support import (
    CrashError,
    SpyPreview,
    add_file,
    add_root,
    file_ids_in,
    fts_hits,
    make_service,
    open_index,
    snapshot,
)


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[IndexConnection]:
    connection = open_index(tmp_path)
    yield connection
    connection.close()


@pytest.fixture
def docs(tmp_path: Path) -> Path:
    return tmp_path / "docs"


def _write_originals(folder: Path) -> dict[Path, tuple[bytes, int]]:
    """Real files on disk: their bytes and modified time, to compare after the removal."""
    folder.mkdir(parents=True)
    made: dict[Path, tuple[bytes, int]] = {}
    for name in ("one.pdf", "two.pdf", "three.pdf"):
        path = folder / name
        path.write_bytes(f"%PDF synthetic {name}".encode())
        made[path] = (path.read_bytes(), path.stat().st_mtime_ns)
    return made


def test_crash_in_the_middle_is_completed_by_the_next_finish(
    conn: IndexConnection, tmp_path: Path, docs: Path
) -> None:
    root = add_root(conn, docs / "A")
    for name in ("one", "two", "three"):
        add_file(conn, root, docs / "A" / f"{name}.pdf", text="zebra")
    crashing, _spy = make_service(
        tmp_path, lambda: open_index(tmp_path), preview=SpyPreview(fail_after=1)
    )
    crashing.request([docs / "A"])

    with pytest.raises(CrashError):
        crashing.finish(kept=[])

    assert pending_removals(conn) == [str(docs / "A")]
    assert len(file_ids_in(conn, docs / "A")) == 1

    service, _spy = make_service(tmp_path, lambda: open_index(tmp_path))
    report = service.finish(kept=[])

    assert report.files == 1
    assert file_ids_in(conn, docs / "A") == []
    assert pending_removals(conn) == []
    assert fts_hits(conn, "zebra") == 0


def test_a_removal_that_was_pending_and_then_added_again_deletes_nothing(
    conn: IndexConnection, tmp_path: Path, docs: Path
) -> None:
    root = add_root(conn, docs / "A")
    add_file(conn, root, docs / "A" / "one.pdf", text="zebra")
    before = snapshot(conn)
    service, _spy = make_service(tmp_path, lambda: open_index(tmp_path))
    service.request([docs / "A"])

    report = service.finish(kept=[docs / "A"])

    assert report.files == 0
    assert report.folders == ()
    assert pending_removals(conn) == []
    assert snapshot(conn) == before


def test_offline_folder_with_no_disk_copy_is_removed_by_its_path(
    conn: IndexConnection, tmp_path: Path, docs: Path
) -> None:
    root = add_root(conn, docs / "A")
    add_file(conn, root, docs / "A" / "one.pdf", text="zebra")
    service, _spy = make_service(tmp_path, lambda: open_index(tmp_path))

    report = service.remove([docs / "A"], kept=[])

    assert report.files == 1
    assert fts_hits(conn, "zebra") == 0


def test_no_index_file_means_nothing_is_done_and_none_is_created(
    tmp_path: Path, docs: Path
) -> None:
    index_file = tmp_path / "index.db"
    service, _spy = make_service(tmp_path, lambda: open_index(tmp_path), index_exists=False)

    report = service.remove([docs / "A"], kept=[])

    assert report.files == 0
    assert report.folders == ()
    assert not index_file.exists()


def test_nothing_pending_is_one_read_and_changes_nothing(
    conn: IndexConnection, tmp_path: Path, docs: Path
) -> None:
    root = add_root(conn, docs / "A")
    add_file(conn, root, docs / "A" / "one.pdf", text="zebra")
    before = snapshot(conn)
    service, _spy = make_service(tmp_path, lambda: open_index(tmp_path))

    report = service.finish(kept=[])

    assert report.files == 0
    assert snapshot(conn) == before


def test_original_files_keep_their_bytes_and_modified_time(
    conn: IndexConnection, tmp_path: Path, docs: Path
) -> None:
    originals = _write_originals(docs / "A")
    root = add_root(conn, docs / "A")
    for path in originals:
        add_file(conn, root, path, text="zebra")
    service, _spy = make_service(tmp_path, lambda: open_index(tmp_path))

    report = service.remove([docs / "A"], kept=[])

    assert report.files == len(originals)
    for path, (content, mtime_ns) in originals.items():
        assert path.read_bytes() == content
        assert path.stat().st_mtime_ns == mtime_ns
