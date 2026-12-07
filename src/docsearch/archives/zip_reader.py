"""ZIP reader on the standard library ``zipfile`` (M9-T06, D-073).

Original archives are only read: the file is opened through ``open_readonly``. Member names
that are not flagged UTF-8 are decoded as cp437 first, then as UTF-8 or cp1258 (the legacy
Vietnamese code page). ``detect`` returns False for Office and OpenDocument files, which are
ZIP containers but must be read by their extractors instead.
"""

from __future__ import annotations

import unicodedata
import zipfile
import zlib
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path, PurePosixPath

from docsearch.archives.safety import check_members, safe_relative_path
from docsearch.archives.writer import write_member
from docsearch.common.errors import (
    ArchiveCorruptError,
    ArchiveEncryptedError,
    ArchiveError,
    ArchiveTooLargeError,
)
from docsearch.common.fs import open_readonly, to_os_path
from docsearch.domain.archives import ArchiveLimits, ArchiveMember
from docsearch.domain.enums import ArchiveKind

ZIP_MAGIC = (b"PK\x03\x04", b"PK\x05\x06")
OFFICE_MARKER = "[Content_Types].xml"
ODF_MIMETYPE = "mimetype"
UTF8_FLAG = 0x800
ENCRYPTED_FLAG = 0x1
_READ_ERRORS = (RuntimeError, NotImplementedError, zipfile.BadZipFile, zlib.error, EOFError)
FILE_TYPE_MASK = 0o170000
SYMLINK_TYPE = 0o120000


def member_name(info: zipfile.ZipInfo) -> str:
    """The member's name as text: UTF-8 when flagged, else cp437 → UTF-8 → cp1258. NFC."""
    if info.flag_bits & UTF8_FLAG:
        name = info.filename
    else:
        raw = info.filename.encode("cp437")
        try:
            name = raw.decode("utf-8")
        except UnicodeDecodeError:
            name = raw.decode("cp1258", errors="replace")
    return unicodedata.normalize("NFC", name)


def _member(info: zipfile.ZipInfo) -> ArchiveMember:
    mode = (info.external_attr >> 16) & FILE_TYPE_MASK
    return ArchiveMember(
        name=member_name(info),
        size=info.file_size,
        packed_size=info.compress_size,
        is_dir=info.is_dir(),
        is_link=mode == SYMLINK_TYPE,
        encrypted=bool(info.flag_bits & ENCRYPTED_FLAG),
    )


def _looks_like_office_or_odf(zf: zipfile.ZipFile) -> bool:
    names = zf.namelist()
    return OFFICE_MARKER in names or names[:1] == [ODF_MIMETYPE]


@contextmanager
def _open_zip(path: Path) -> Iterator[zipfile.ZipFile]:
    with open_readonly(path) as handle:
        try:
            zf = zipfile.ZipFile(handle)
        except zipfile.BadZipFile as exc:
            raise ArchiveCorruptError("archive is damaged", path=path) from exc
        with zf:
            yield zf


def _map_read_error(exc: BaseException, path: Path) -> ArchiveError | None:
    """Translate a zipfile read failure into an archive error; None when it is not one."""
    if isinstance(exc, RuntimeError) and "password" in str(exc):
        return ArchiveEncryptedError("archive is password protected", path=path)
    if isinstance(exc, NotImplementedError):
        return ArchiveCorruptError("compression method not supported", path=path)
    if isinstance(exc, (zipfile.BadZipFile, zlib.error, EOFError)):
        return ArchiveCorruptError("archive is damaged", path=path)
    return None


def _make_folder(dest: Path, rel: PurePosixPath) -> None:
    Path(to_os_path(dest.joinpath(*rel.parts))).mkdir(parents=True, exist_ok=True)


def _extract_members(zf: zipfile.ZipFile, dest: Path, limits: ArchiveLimits) -> int:
    written = 0
    total = 0
    for info in zf.infolist():
        rel = safe_relative_path(member_name(info))
        if info.is_dir():
            _make_folder(dest, rel)
            continue
        with zf.open(info) as source:
            total += write_member(dest, rel, source, info.file_size)
        if total > limits.max_total_bytes:
            raise ArchiveTooLargeError("archive holds more uncompressed data than allowed")
        written += 1
    return written


class ZipReader:
    """Reads ``.zip`` archives (and ZIP files with the ZIP magic bytes)."""

    @property
    def kind(self) -> ArchiveKind:
        """ZIP."""
        return ArchiveKind.ZIP

    @property
    def extensions(self) -> frozenset[str]:
        """``{".zip"}``."""
        return frozenset({".zip"})

    def detect(self, path: Path, head: bytes) -> bool:
        """True for ZIP magic bytes that are not an Office or OpenDocument file.

        A file whose magic matches but whose central directory is unreadable is still
        reported as a ZIP, so the service can record ``archive_corrupt`` for it.
        """
        if not head.startswith(ZIP_MAGIC):
            return False
        try:
            with _open_zip(path) as zf:
                return not _looks_like_office_or_odf(zf)
        except ArchiveCorruptError:
            return True

    def list_members(self, path: Path) -> Iterator[ArchiveMember]:
        """Yield every entry of the archive as an ``ArchiveMember``."""
        with _open_zip(path) as zf:
            for info in zf.infolist():
                yield _member(info)

    def extract(self, path: Path, dest: Path, limits: ArchiveLimits) -> int:
        """Check every member, then write the files into ``dest``. Returns files written.

        All checks run before the first write, so an unsafe, encrypted or oversized archive
        leaves ``dest`` empty.
        """
        with _open_zip(path) as zf:
            archive_size = Path(to_os_path(path)).stat().st_size
            check_members((_member(info) for info in zf.infolist()), archive_size, limits)
            try:
                return _extract_members(zf, dest, limits)
            except _READ_ERRORS as exc:
                mapped = _map_read_error(exc, path)
                if mapped is None:
                    raise
                raise mapped from exc
