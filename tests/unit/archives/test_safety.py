"""Safety rules for archive member names, listings and free space (D-073)."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

import pytest

from docsearch.archives.safety import check_free_space, check_members, safe_relative_path
from docsearch.common.errors import (
    ArchiveEncryptedError,
    ArchiveTooLargeError,
    ArchiveUnsafePathError,
    DiskFullError,
)
from docsearch.domain.archives import ArchiveLimits, ArchiveMember


def _file(
    name: str, size: int = 10, *, link: bool = False, encrypted: bool = False
) -> ArchiveMember:
    return ArchiveMember(
        name=name, size=size, packed_size=size, is_dir=False, is_link=link, encrypted=encrypted
    )


def _folder(name: str) -> ArchiveMember:
    return ArchiveMember(
        name=name, size=0, packed_size=0, is_dir=True, is_link=False, encrypted=False
    )


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("a/b.txt", "a/b.txt"),
        ("thư mục/hợp đồng.pdf", "thư mục/hợp đồng.pdf"),
        ("./a.txt", "a.txt"),
        ("folder\\sub\\file.txt", "folder/sub/file.txt"),
        ("folder/", "folder"),
    ],
)
def test_safe_names_are_accepted(name: str, expected: str) -> None:
    assert safe_relative_path(name) == PurePosixPath(expected)


@pytest.mark.parametrize(
    "name",
    [
        "../a",
        "a/../../b",
        "/abs",
        "C:/x",
        "C:x",
        "a\\..\\b",
        "con.txt",
        "LPT1",
        "a:b",
        "name.",
        "name ",
        "a\x01b",
        "",
        ".",
    ],
)
def test_unsafe_names_are_refused(name: str) -> None:
    with pytest.raises(ArchiveUnsafePathError):
        safe_relative_path(name)


def test_duplicate_names_differing_in_case_are_refused() -> None:
    members = [_file("Report.txt"), _file("sub/a.txt"), _file("report.TXT")]
    with pytest.raises(ArchiveUnsafePathError):
        check_members(members, 100, ArchiveLimits())


def test_link_is_refused() -> None:
    with pytest.raises(ArchiveUnsafePathError):
        check_members([_file("shortcut", link=True)], 100, ArchiveLimits())


def test_encrypted_member_is_refused() -> None:
    with pytest.raises(ArchiveEncryptedError):
        check_members([_file("secret.txt", encrypted=True)], 100, ArchiveLimits())


def test_member_count_limit() -> None:
    members = [_file(f"f{i}.txt", size=0) for i in range(3)]
    with pytest.raises(ArchiveTooLargeError):
        check_members(members, 100, ArchiveLimits(max_members=2))


def test_total_bytes_limit() -> None:
    members = [_file("a.bin", size=60), _file("b.bin", size=60)]
    with pytest.raises(ArchiveTooLargeError):
        check_members(members, 1000, ArchiveLimits(max_total_bytes=100))


def test_ratio_limit() -> None:
    with pytest.raises(ArchiveTooLargeError):
        check_members([_file("a.bin", size=100)], 10, ArchiveLimits(max_ratio=5.0))


def test_normal_listing_returns_totals() -> None:
    members = [_folder("docs"), _file("docs/a.txt", size=30), _file("b.txt", size=12)]
    totals = check_members(members, 20, ArchiveLimits())
    assert (totals.files, totals.folders, totals.total_bytes) == (2, 1, 42)


@dataclass
class _Recorder:
    yielded: int = 0


def _endless_members(limit: int, recorder: _Recorder) -> Iterator[ArchiveMember]:
    for index in range(limit + 2):
        recorder.yielded += 1
        yield _file(f"n{index}.txt", size=0)


def test_listing_stops_early_when_count_limit_is_hit() -> None:
    recorder = _Recorder()
    limits = ArchiveLimits(max_members=5)
    with pytest.raises(ArchiveTooLargeError):
        check_members(_endless_members(limits.max_members, recorder), 100, limits)
    assert recorder.yielded == limits.max_members + 1


def test_free_space_below_need_plus_margin_is_refused(tmp_path: Path) -> None:
    def small_disk(_: str) -> object:
        return _Usage(free=124)

    with pytest.raises(DiskFullError):
        check_free_space(tmp_path, needed=100, margin=0.25, disk_usage=small_disk)


def test_free_space_exactly_enough_is_accepted(tmp_path: Path) -> None:
    def exact_disk(_: str) -> object:
        return _Usage(free=125)

    check_free_space(tmp_path, needed=100, margin=0.25, disk_usage=exact_disk)


@dataclass(frozen=True)
class _Usage:
    free: int
