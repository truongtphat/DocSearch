"""File type sniffing: decide a file's real kind from its first bytes, not its extension.

``sniff`` reads at most ``_SNIFF_BYTES`` for magic numbers and, for ZIP containers, the
central directory through the same read-only handle. It never writes and never reads the
whole file. ``PermissionError`` and other ``OSError`` values propagate unchanged; the
service boundary maps them to failure codes. The one exception: a ``PermissionError`` raised
by a read is a byte-range lock held by another program (Windows reports it as a plain
EACCES on read), so it becomes ``FileLockedError``.
"""

from __future__ import annotations

import codecs
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, Final

from docsearch.common.errors import FileLockedError
from docsearch.common.fs import open_readonly
from docsearch.domain.enums import FailureReason, FileKind

_SNIFF_BYTES = 1024
# XML is recognised from a longer head: the e-invoice root can sit behind a long header (M13-T06).
_XML_SNIFF_BYTES: Final = 8192
_PDF_MAGIC = b"%PDF-"
_ZIP_MAGIC = b"PK\x03\x04"
_OLE2_MAGIC = bytes.fromhex("D0CF11E0A1B11AE1")
_DOCX_MEMBER = "word/document.xml"
_XLSX_MEMBER = "xl/workbook.xml"
_BOMS: Final = (codecs.BOM_UTF8, codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)
_UTF16_BOMS: Final = (codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)
_XML_START: Final = (b"<?xml", b"<")
# A root-ish <HDon> or <TDiep> start tag, with an optional namespace prefix (M13-T06).
_INVOICE_ROOT_RE: Final = re.compile(rb"<(?:[\w.-]+:)?(?:HDon|TDiep)[\s>/]")
_INVOICE_MARK: Final = b"DLHDon"
_XML_KINDS: Final = frozenset({FileKind.OTHER_XML, FileKind.EINVOICE})
_EXTENSION_KINDS: dict[str, FileKind] = {
    ".pdf": FileKind.PDF,
    ".docx": FileKind.DOCX,
    ".doc": FileKind.DOC,
    ".xlsx": FileKind.XLSX,
    ".xml": FileKind.OTHER_XML,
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
        head = handle.read(_XML_SNIFF_BYTES)
        return _detect(handle, head, ext_kind)
    except PermissionError as exc:
        raise FileLockedError("file is locked by another program", path=path) from exc


def _detect(handle: BinaryIO, head: bytes, ext_kind: FileKind) -> _Detected:
    """Classify the content from its first bytes; ``handle`` is used for ZIP containers."""
    if not head:
        return FileKind.UNKNOWN, FailureReason.EMPTY_FILE
    magic = head[:_SNIFF_BYTES]
    if _PDF_MAGIC in magic:
        return FileKind.PDF, None
    if magic.startswith(_ZIP_MAGIC):
        return _classify_zip(handle, ext_kind)
    if magic.startswith(_OLE2_MAGIC):
        if ext_kind is FileKind.DOC:
            return FileKind.DOC, None
        return FileKind.UNKNOWN, None
    return _classify_xml(head, ext_kind), None


def _xml_body(head: bytes) -> bytes:
    """The bytes after an optional BOM and whitespace. UTF-16 is flattened to its ASCII bytes."""
    for bom in _BOMS:
        if head.startswith(bom):
            body = head[len(bom) :]
            if bom in _UTF16_BOMS:
                body = body.replace(b"\x00", b"")
            return body.lstrip()
    return head.lstrip()


def _classify_xml(head: bytes, ext_kind: FileKind) -> FileKind:
    """``EINVOICE`` for an e-invoice (root ``HDon``/``TDiep`` and ``DLHDon``), else ``OTHER_XML``.

    Other XML counts only for a ``.xml`` name: an HTML page saved as ``.pdf`` stays unknown
    (``FAKE_EXTENSION``). Nothing is parsed here.
    """
    if not _xml_body(head).startswith(_XML_START):
        return FileKind.UNKNOWN
    flat = head.replace(b"\x00", b"")
    if _INVOICE_ROOT_RE.search(flat) is not None and _INVOICE_MARK in flat:
        return FileKind.EINVOICE
    if ext_kind is FileKind.OTHER_XML:
        return FileKind.OTHER_XML
    return FileKind.UNKNOWN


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
    return SniffResult(content_kind, reclassified=_is_reclassified(ext_kind, content_kind))


def _is_reclassified(ext_kind: FileKind, content_kind: FileKind) -> bool:
    """A ``.xml`` file holding an e-invoice or other XML is the expected kind, not a change."""
    if ext_kind is content_kind:
        return False
    return not (ext_kind is FileKind.OTHER_XML and content_kind in _XML_KINDS)
