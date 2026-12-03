"""Tests for file type sniffing (M1-T04)."""

from __future__ import annotations

import io
import zipfile
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import BinaryIO, cast

import pytest

from docsearch.common.errors import FileLockedError
from docsearch.domain.enums import FailureReason, FileKind
from docsearch.scanning import sniff as sniff_module
from docsearch.scanning.sniff import SniffResult, kind_from_extension, sniff

OLE2_HEADER = bytes.fromhex("D0CF11E0A1B11AE1")
ALLOWED_FAILURES = {
    FailureReason.EMPTY_FILE,
    FailureReason.CORRUPT,
    FailureReason.FAKE_EXTENSION,
}
PDF_BODY = b"%PDF-1.7\n1 0 obj\n<< >>\nendobj\n%%EOF\n"


def _write_zip(path: Path, members: Iterable[str]) -> Path:
    with zipfile.ZipFile(path, "w") as archive:
        for member in members:
            archive.writestr(member, b"<xml/>")
    return path


def _write_docx(path: Path) -> Path:
    return _write_zip(path, ["[Content_Types].xml", "word/document.xml"])


def _write_bytes(path: Path, content: bytes) -> Path:
    path.write_bytes(content)
    return path


def test_real_pdf(tmp_path: Path) -> None:
    path = _write_bytes(tmp_path / "real.pdf", PDF_BODY)

    assert sniff(path) == SniffResult(FileKind.PDF)


def test_pdf_with_junk_before_header(tmp_path: Path) -> None:
    path = _write_bytes(tmp_path / "junk.pdf", b"junk bytes " * 8 + PDF_BODY)

    assert sniff(path) == SniffResult(FileKind.PDF)


def test_real_docx_minimal_zip(tmp_path: Path) -> None:
    path = _write_docx(tmp_path / "minimal.docx")

    assert sniff(path) == SniffResult(FileKind.DOCX)


def test_xlsx_detected(tmp_path: Path) -> None:
    path = _write_zip(tmp_path / "book.xlsx", ["[Content_Types].xml", "xl/workbook.xml"])

    assert sniff(path) == SniffResult(FileKind.XLSX)


def test_other_zip_is_unknown(tmp_path: Path) -> None:
    path = _write_zip(tmp_path / "archive.zip", ["readme.txt"])

    assert sniff(path) == SniffResult(FileKind.UNKNOWN)


def test_doc_ole2_by_extension(tmp_path: Path) -> None:
    path = _write_bytes(tmp_path / "old.doc", OLE2_HEADER + b"\x00" * 504)

    assert sniff(path) == SniffResult(FileKind.DOC)


def test_ole2_with_xls_extension_unknown(tmp_path: Path) -> None:
    path = _write_bytes(tmp_path / "sheet.xls", OLE2_HEADER + b"\x00" * 504)

    assert sniff(path) == SniffResult(FileKind.UNKNOWN)


def test_fake_pdf_html_content(tmp_path: Path) -> None:
    path = _write_bytes(tmp_path / "fake.pdf", b"<html><body>Saved page</body></html>")

    result = sniff(path)

    assert result == SniffResult(FileKind.UNKNOWN, FailureReason.FAKE_EXTENSION)


def test_text_renamed_docx(tmp_path: Path) -> None:
    path = _write_bytes(tmp_path / "notes.docx", b"plain text, not a zip file\n")

    result = sniff(path)

    assert result == SniffResult(FileKind.UNKNOWN, FailureReason.FAKE_EXTENSION)


def test_docx_renamed_to_pdf_is_reclassified(tmp_path: Path) -> None:
    path = _write_docx(tmp_path / "renamed.pdf")

    result = sniff(path)

    assert result == SniffResult(FileKind.DOCX, None, reclassified=True)


def test_truncated_docx_is_corrupt(tmp_path: Path) -> None:
    whole = _write_docx(tmp_path / "whole.docx").read_bytes()
    path = _write_bytes(tmp_path / "cut.docx", whole[: len(whole) // 2])

    result = sniff(path)

    assert result == SniffResult(FileKind.UNKNOWN, FailureReason.CORRUPT)


def test_zero_byte_file(tmp_path: Path) -> None:
    path = _write_bytes(tmp_path / "empty.pdf", b"")

    result = sniff(path)

    assert result == SniffResult(FileKind.UNKNOWN, FailureReason.EMPTY_FILE)


def test_uppercase_extension(tmp_path: Path) -> None:
    path = _write_bytes(tmp_path / "REPORT.PDF", PDF_BODY)

    assert kind_from_extension(path.name) is FileKind.PDF
    assert sniff(path) == SniffResult(FileKind.PDF)


def test_permission_error_propagates(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = _write_bytes(tmp_path / "locked.pdf", PDF_BODY)

    def _deny(_path: Path) -> None:
        raise PermissionError("access denied")

    monkeypatch.setattr(sniff_module, "open_readonly", _deny)

    with pytest.raises(PermissionError):
        sniff(path)


class _ReadRefusedHandle(io.BytesIO):
    """Opens fine, but every read is refused the way a byte-range lock refuses it."""

    def read(self, size: int | None = -1) -> bytes:
        raise PermissionError(13, "Permission denied")


def test_read_refused_by_lock_is_file_locked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = _write_bytes(tmp_path / "in_use.pdf", PDF_BODY)

    @contextmanager
    def _open_refusing_reads(_path: Path) -> Iterator[BinaryIO]:
        yield cast(BinaryIO, _ReadRefusedHandle(PDF_BODY))

    monkeypatch.setattr(sniff_module, "open_readonly", _open_refusing_reads)

    with pytest.raises(FileLockedError):
        sniff(path)


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("a.pdf", FileKind.PDF),
        ("a.PDF", FileKind.PDF),
        ("a.docx", FileKind.DOCX),
        ("a.DoCx", FileKind.DOCX),
        ("a.doc", FileKind.DOC),
        ("a.xlsx", FileKind.XLSX),
        ("a.xls", FileKind.UNKNOWN),
        ("a.txt", FileKind.UNKNOWN),
        ("noextension", FileKind.UNKNOWN),
    ],
)
def test_kind_from_extension(name: str, expected: FileKind) -> None:
    assert kind_from_extension(name) is expected


def test_failure_codes_are_limited_to_expected_set(tmp_path: Path) -> None:
    samples = [
        _write_bytes(tmp_path / "empty.docx", b""),
        _write_bytes(tmp_path / "fake.pdf", b"<html></html>"),
        _write_bytes(tmp_path / "text.doc", b"just words"),
        _write_bytes(tmp_path / "bad.xlsx", b"PK\x03\x04 not a real archive"),
    ]

    failures = {sniff(path).failure for path in samples}

    assert failures == {
        FailureReason.EMPTY_FILE,
        FailureReason.FAKE_EXTENSION,
        FailureReason.CORRUPT,
    }
    assert failures <= ALLOWED_FAILURES | {None}


def test_unsupported_extension_with_supported_content(tmp_path: Path) -> None:
    path = _write_bytes(tmp_path / "data.bin", PDF_BODY)

    assert sniff(path) == SniffResult(FileKind.PDF)
