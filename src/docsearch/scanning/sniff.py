"""File type sniffing: decide a file's real kind from its first bytes, not its extension.

``sniff`` reads at most ``_SNIFF_BYTES`` for magic numbers and, for ZIP containers, the
central directory through the same read-only handle. It never writes and never reads the
whole file. ``PermissionError`` and other ``OSError`` values propagate unchanged; the
service boundary maps them to failure codes. The one exception: a ``PermissionError`` raised
by a read is a byte-range lock held by another program (Windows reports it as a plain
EACCES on read), so it becomes ``FileLockedError``.
"""

from __future__ import annotations

import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

from docsearch.common.errors import FileLockedError
from docsearch.common.fs import open_readonly
from docsearch.domain.enums import FailureReason, FileKind

_SNIFF_BYTES = 1024
_PDF_MAGIC = b"%PDF-"
_ZIP_MAGIC = b"PK\x03\x04"
_OLE2_MAGIC = bytes.fromhex("D0CF11E0A1B11AE1")
_DOCX_MEMBER = "word/document.xml"
_XLSX_MEMBER = "xl/workbook.xml"
_EXTENSION_KINDS: dict[str, FileKind] = {
    ".pdf": FileKind.PDF,
    ".docx": FileKind.DOCX,
    ".doc": FileKind.DOC,
    ".xlsx": FileKind.XLSX,
}

_Detected = tuple[FileKind, FailureReason | None]


@dataclass(frozen=True, slots=True)
class SniffResult:
    """Outcome of sniffing one file.

    ``kind`` is the real kind, or UNKNOWN when the type is not supported or the file is
    broken. ``failure`` is set when the file cannot be processed as it claims.
    ``reclassified`` is True when the extension named one supported kind and the content
    is another supported kind.
    """

    kind: FileKind
    failure: FailureReason | None = None
    reclassified: bool = False


def kind_from_extension(name: str) -> FileKind:
    """Return the kind a file name claims by its extension (case-insensitive)."""
    return _EXTENSION_KINDS.get(Path(name).suffix.lower(), FileKind.UNKNOWN)


def sniff(path: Path) -> SniffResult:
    """Return the real kind of the file at ``path`` and any failure it implies."""
    ext_kind = kind_from_extension(path.name)
    with open_readonly(path) as handle:
        content_kind, failure = _read_and_detect(handle, path, ext_kind)
    return _combine(ext_kind, content_kind, failure)


def _read_and_detect(handle: BinaryIO, path: Path, ext_kind: FileKind) -> _Detected:
    """Read the head and detect the kind; a read refused by the OS means a lock."""
    try:
        head = handle.read(_SNIFF_BYTES)
        return _detect(handle, head, ext_kind)
    except PermissionError as exc:
        raise FileLockedError("file is locked by another program", path=path) from exc


def _detect(handle: BinaryIO, head: bytes, ext_kind: FileKind) -> _Detected:
    """Classify the content from its first bytes; ``handle`` is used for ZIP containers."""
    if not head:
        return FileKind.UNKNOWN, FailureReason.EMPTY_FILE
    if _PDF_MAGIC in head:
        return FileKind.PDF, None
    if head.startswith(_ZIP_MAGIC):
        return _classify_zip(handle, ext_kind)
    if head.startswith(_OLE2_MAGIC):
        if ext_kind is FileKind.DOC:
            return FileKind.DOC, None
        return FileKind.UNKNOWN, None
    return FileKind.UNKNOWN, None


def _classify_zip(handle: BinaryIO, ext_kind: FileKind) -> _Detected:
    """Read the ZIP central directory and tell DOCX, XLSX and other archives apart."""
    try:
        with zipfile.ZipFile(handle) as archive:
            names = set(archive.namelist())
    except zipfile.BadZipFile:
        if ext_kind in (FileKind.DOCX, FileKind.XLSX):
            return FileKind.UNKNOWN, FailureReason.CORRUPT
        return FileKind.UNKNOWN, None
    if _DOCX_MEMBER in names:
        return FileKind.DOCX, None
    if _XLSX_MEMBER in names:
        return FileKind.XLSX, None
    return FileKind.UNKNOWN, None


def _combine(
    ext_kind: FileKind, content_kind: FileKind, failure: FailureReason | None
) -> SniffResult:
    """Compare the extension with the content and build the final result."""
    if failure is not None:
        return SniffResult(FileKind.UNKNOWN, failure)
    if content_kind is FileKind.UNKNOWN:
        if ext_kind is FileKind.UNKNOWN:
            return SniffResult(FileKind.UNKNOWN)
        return SniffResult(FileKind.UNKNOWN, FailureReason.FAKE_EXTENSION)
    if ext_kind is FileKind.UNKNOWN:
        return SniffResult(content_kind)
    return SniffResult(content_kind, reclassified=content_kind is not ext_kind)
