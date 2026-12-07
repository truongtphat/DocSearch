"""ZIP reader: detection, names, listing, extraction and failures (D-073)."""

from __future__ import annotations

import unicodedata
import zipfile
from pathlib import Path

import pytest

from docsearch.archives import ZipReader, check_members
from docsearch.archives.zip_reader import member_name
from docsearch.common.errors import (
    ArchiveCorruptError,
    ArchiveEncryptedError,
    ArchiveTooLargeError,
    ArchiveUnsafePathError,
)
from docsearch.common.hashing import hash_file
from docsearch.domain.archives import ArchiveLimits
from docsearch.domain.enums import ArchiveKind
from docsearch_testkit.archives import (
    SAMPLE_TEXT,
    write_bomb_zip,
    write_encrypted_like_zip,
    write_legacy_vietnamese_zip,
    write_nested_zip,
    write_truncated_zip,
    write_unsafe_zip,
    write_zip,
)

READER = ZipReader()
UTF8_NAMES = {"Hợp đồng mẫu số 01.txt", "thư mục/ghi chú.txt"}


def _head(path: Path) -> bytes:
    return path.read_bytes()[:16]


def test_reader_identity() -> None:
    assert READER.kind is ArchiveKind.ZIP
    assert READER.extensions == frozenset({".zip"})


def test_plain_zip_is_detected(tmp_path: Path) -> None:
    path = write_zip(tmp_path / "a.zip", {"a.txt": SAMPLE_TEXT})
    assert READER.detect(path, _head(path)) is True


def test_office_container_is_not_an_archive(tmp_path: Path) -> None:
    path = write_zip(
        tmp_path / "fake.zip",
        {"[Content_Types].xml": b"<Types/>", "word/document.xml": SAMPLE_TEXT},
    )
    assert READER.detect(path, _head(path)) is False


def test_opendocument_container_is_not_an_archive(tmp_path: Path) -> None:
    path = write_zip(tmp_path / "doc.zip", {"mimetype": b"application/vnd.oasis", "a.xml": b"<x/>"})
    assert READER.detect(path, _head(path)) is False


def test_wrong_magic_is_not_an_archive(tmp_path: Path) -> None:
    path = tmp_path / "text.zip"
    path.write_bytes(b"plain text, not a zip at all")
    assert READER.detect(path, _head(path)) is False


def test_damaged_zip_with_zip_magic_is_still_reported(tmp_path: Path) -> None:
    path = write_truncated_zip(tmp_path / "cut.zip")
    assert READER.detect(path, _head(path)) is True


def test_member_names_follow_the_flag_and_are_nfc() -> None:
    decomposed = unicodedata.normalize("NFD", "Hợp đồng")
    info = zipfile.ZipInfo(decomposed)
    info.flag_bits |= 0x800
    assert member_name(info) == unicodedata.normalize("NFC", "Hợp đồng")


def test_legacy_names_are_decoded_as_cp1258(tmp_path: Path) -> None:
    path = write_legacy_vietnamese_zip(tmp_path / "legacy.zip")
    names = {member.name for member in READER.list_members(path)}
    assert names == {"Hóa đơn tháng 01.txt", "Hóa đơn tháng 02.txt"}


def test_utf8_names_are_listed(tmp_path: Path) -> None:
    path = write_zip(
        tmp_path / "utf.zip",
        {"Hợp đồng mẫu số 01.txt": SAMPLE_TEXT, "thư mục/ghi chú.txt": SAMPLE_TEXT},
    )
    members = list(READER.list_members(path))
    assert {member.name for member in members} == UTF8_NAMES
    assert all(not member.is_dir and not member.is_link for member in members)


def test_normal_archive_extracts_nested_folders(tmp_path: Path) -> None:
    source = write_zip(
        tmp_path / "Contracts.zip",
        {"top.txt": SAMPLE_TEXT, "thư mục/sâu/ghi chú.txt": b"nested text"},
    )
    dest = tmp_path / "partial"
    dest.mkdir()
    written = READER.extract(source, dest, ArchiveLimits())
    assert written == 2
    assert (dest / "top.txt").read_bytes() == SAMPLE_TEXT
    assert (dest / "thư mục" / "sâu" / "ghi chú.txt").read_bytes() == b"nested text"


def test_nested_archives_are_listed_level_by_level(tmp_path: Path) -> None:
    current = write_nested_zip(tmp_path / "level0.zip", depth=2)
    for level in range(2):
        dest = tmp_path / f"out{level}"
        dest.mkdir()
        READER.extract(current, dest, ArchiveLimits())
        current = dest / "inner.zip"
        assert READER.detect(current, _head(current)) is True
    dest = tmp_path / "out2"
    dest.mkdir()
    READER.extract(current, dest, ArchiveLimits())
    assert (dest / "note.txt").read_bytes() == SAMPLE_TEXT


def test_encrypted_member_fails_with_encrypted_error(tmp_path: Path) -> None:
    path = write_encrypted_like_zip(tmp_path / "locked.zip")
    assert [member.encrypted for member in READER.list_members(path)] == [True]
    dest = tmp_path / "partial"
    dest.mkdir()
    with pytest.raises(ArchiveEncryptedError):
        READER.extract(path, dest, ArchiveLimits())
    assert list(dest.iterdir()) == []


def test_truncated_archive_fails_with_corrupt_error(tmp_path: Path) -> None:
    path = write_truncated_zip(tmp_path / "cut.zip")
    dest = tmp_path / "partial"
    dest.mkdir()
    with pytest.raises(ArchiveCorruptError):
        list(READER.list_members(path))
    with pytest.raises(ArchiveCorruptError):
        READER.extract(path, dest, ArchiveLimits())
    assert list(dest.iterdir()) == []


@pytest.mark.parametrize("member", ["../evil.txt", "C:/x.txt", "/abs.txt"])
def test_unsafe_member_is_refused_before_any_write(tmp_path: Path, member: str) -> None:
    path = write_unsafe_zip(tmp_path / "unsafe.zip", member)
    dest = tmp_path / "partial"
    dest.mkdir()
    with pytest.raises(ArchiveUnsafePathError):
        READER.extract(path, dest, ArchiveLimits())
    assert list(dest.iterdir()) == []
    assert not (tmp_path / "evil.txt").exists()


def test_bomb_listing_is_refused_by_the_ratio_limit(tmp_path: Path) -> None:
    path = write_bomb_zip(tmp_path / "bomb.zip")
    with pytest.raises(ArchiveTooLargeError):
        check_members(READER.list_members(path), path.stat().st_size, ArchiveLimits())


def test_archive_bytes_are_unchanged_after_list_and_extract(tmp_path: Path) -> None:
    path = write_zip(tmp_path / "keep.zip", {"a.txt": SAMPLE_TEXT, "b/c.txt": SAMPLE_TEXT})
    before = hash_file(path)
    list(READER.list_members(path))
    dest = tmp_path / "partial"
    dest.mkdir()
    READER.extract(path, dest, ArchiveLimits())
    assert hash_file(path) == before
