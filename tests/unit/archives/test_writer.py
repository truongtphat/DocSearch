"""Atomic extraction: partial folder, rename, no overwrite, cleanup on error (D-073)."""

from __future__ import annotations

import errno
import io
from pathlib import Path, PurePosixPath

import pytest

from docsearch.archives.writer import (
    extract_atomically,
    partial_dir_for,
    remove_partial,
    write_member,
)
from docsearch.common.errors import ArchiveTargetExistsError, ArchiveTooLargeError, DiskFullError


def _fill_one(partial: Path) -> int:
    (partial / "note.txt").write_bytes(b"hello")
    return 1


def test_success_renames_partial_to_target(tmp_path: Path) -> None:
    target = tmp_path / "Contracts"
    count = extract_atomically(target, _fill_one)
    assert count == 1
    assert (target / "note.txt").read_bytes() == b"hello"
    assert not partial_dir_for(target).exists()


def test_existing_target_is_refused_and_nothing_is_created(tmp_path: Path) -> None:
    target = tmp_path / "Contracts"
    target.mkdir()
    calls: list[Path] = []

    def fill(partial: Path) -> int:
        calls.append(partial)
        return 0

    with pytest.raises(ArchiveTargetExistsError):
        extract_atomically(target, fill)
    assert calls == []
    assert list(target.iterdir()) == []
    assert not partial_dir_for(target).exists()


def test_failing_fill_leaves_no_target_and_no_partial(tmp_path: Path) -> None:
    target = tmp_path / "Contracts"

    def broken(partial: Path) -> int:
        (partial / "half.txt").write_bytes(b"part")
        raise RuntimeError("forced failure")

    with pytest.raises(RuntimeError, match="forced failure"):
        extract_atomically(target, broken)
    assert not target.exists()
    assert not partial_dir_for(target).exists()


def test_leftover_partial_from_a_crash_is_removed_first(tmp_path: Path) -> None:
    target = tmp_path / "Contracts"
    leftover = partial_dir_for(target)
    leftover.mkdir()
    (leftover / "old.txt").write_bytes(b"from a crash")
    extract_atomically(target, _fill_one)
    assert not (target / "old.txt").exists()
    assert (target / "note.txt").exists()


def test_target_appearing_during_fill_is_not_overwritten(tmp_path: Path) -> None:
    target = tmp_path / "Contracts"

    def racing(partial: Path) -> int:
        target.mkdir()
        (target / "theirs.txt").write_bytes(b"someone else's")
        (partial / "ours.txt").write_bytes(b"ours")
        return 1

    with pytest.raises(ArchiveTargetExistsError):
        extract_atomically(target, racing)
    assert (target / "theirs.txt").read_bytes() == b"someone else's"
    assert not (target / "ours.txt").exists()
    assert not partial_dir_for(target).exists()


def test_remove_partial_reports_whether_it_removed_something(tmp_path: Path) -> None:
    target = tmp_path / "Contracts"
    assert remove_partial(target) is False
    partial_dir_for(target).mkdir()
    assert remove_partial(target) is True
    assert not partial_dir_for(target).exists()


def test_write_member_creates_nested_file(tmp_path: Path) -> None:
    written = write_member(tmp_path, PurePosixPath("a/b/c.txt"), io.BytesIO(b"xyz"), 10)
    assert written == 3
    assert (tmp_path / "a" / "b" / "c.txt").read_bytes() == b"xyz"


def test_write_member_never_overwrites(tmp_path: Path) -> None:
    existing = tmp_path / "keep.txt"
    existing.write_bytes(b"original")
    with pytest.raises(FileExistsError):
        write_member(tmp_path, PurePosixPath("keep.txt"), io.BytesIO(b"new"), 10)
    assert existing.read_bytes() == b"original"


def test_write_member_stops_at_declared_size_and_removes_file(tmp_path: Path) -> None:
    with pytest.raises(ArchiveTooLargeError):
        write_member(tmp_path, PurePosixPath("big.bin"), io.BytesIO(b"x" * 50), 10)
    assert not (tmp_path / "big.bin").exists()


class _FullDisk(io.BytesIO):
    """A source whose second read fails the way a full disk does."""

    def __init__(self) -> None:
        super().__init__(b"first chunk")
        self._reads = 0

    def read(self, size: int = -1, /) -> bytes:
        self._reads += 1
        if self._reads > 1:
            raise OSError(errno.ENOSPC, "no space left on device")
        return super().read(size)


def test_disk_full_during_write_removes_the_file_and_is_reported(tmp_path: Path) -> None:
    with pytest.raises(DiskFullError):
        write_member(tmp_path, PurePosixPath("part.bin"), _FullDisk(), 1000)
    assert not (tmp_path / "part.bin").exists()
