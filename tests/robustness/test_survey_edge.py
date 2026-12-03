# PyMuPDF (pymupdf) ships without type hints, so mypy strict reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""Survey robustness on hostile files (M1-T09).

Every case lives in its own folder under ``tmp_path`` so the counts are exact. A file the
survey cannot process must show up under one failure reason; the run must go on.

Counting rule used by the invariant test (see its docstring): ``files_by_kind`` counts every
seen file under the kind it claims (sniffed kind for good files, extension kind for failed
files), so its sum equals ``files_seen``.
"""

from __future__ import annotations

import io
import logging
import os
import random
import subprocess
import sys
import time
import tracemalloc
import zipfile
from collections.abc import Callable, Iterator
from contextlib import ExitStack, contextmanager
from pathlib import Path

import pymupdf
import pytest

from docsearch.config.settings import Settings
from docsearch.scanning.walker import Walker
from docsearch.services.survey import SurveyReport, SurveyService
from docsearch_testkit.pdf_gen import generate_set_a
from docsearch_testkit.truth import read_truth

WINDOWS_ONLY = pytest.mark.skipif(sys.platform != "win32", reason="Windows-only file rules")
EVERYONE_SID = "*S-1-1-0"  # locale-independent name of the Everyone group
HUGE_PAGES = 2000
HUGE_TIME_LIMIT_SECONDS = 60.0
HUGE_PEAK_LIMIT_BYTES = 100 * 1024 * 1024
MARKER = "ZQXMARKER"
PAGE_TEXT = "Synthetic sample sentence for the survey robustness test."
OLE2_HEADER = bytes.fromhex("D0CF11E0A1B11AE1")
ALLOWED_CORRUPT_REASONS = frozenset({"corrupt"})


# ----- helpers: building files ------------------------------------------------------------


@pytest.fixture(scope="module")
def valid_pdfs(tmp_path_factory: pytest.TempPathFactory) -> list[Path]:
    """Four valid text PDFs with truth sidecars; only their bytes are copied into cases."""
    return generate_set_a(tmp_path_factory.mktemp("valid") / "set_a", count=4)


def _truth_pages(path: Path) -> int:
    return len(read_truth(path).units)


def _put(folder: Path, name: str, data: bytes) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_bytes(data)
    return path


def _docx_bytes() -> bytes:
    """A minimal DOCX container: a ZIP archive with the main document part."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("word/document.xml", "<w:document/>")
    return buffer.getvalue()


def _doc_bytes() -> bytes:
    """A minimal legacy DOC: the OLE2 header followed by zeros."""
    return OLE2_HEADER + b"\0" * 64


def _encrypted_pdf_bytes(path: Path) -> bytes:
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), PAGE_TEXT)
    doc.save(
        str(path),
        encryption=pymupdf.PDF_ENCRYPT_AES_256,
        owner_pw="synthetic-owner",
        user_pw="synthetic-user",
    )
    doc.close()
    return path.read_bytes()


def _blank_pdf_bytes(path: Path, pages: int) -> bytes:
    doc = pymupdf.open()
    for _ in range(pages):
        doc.new_page()
    doc.save(str(path))
    doc.close()
    return path.read_bytes()


def _marker_pdf_bytes(path: Path) -> bytes:
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), f"{MARKER} {PAGE_TEXT}")
    doc.save(str(path))
    doc.close()
    return path.read_bytes()


def _truncated(data: bytes) -> bytes:
    return data[: len(data) // 2]


def _random_after_header(_data: bytes) -> bytes:
    return b"%PDF-1.7\n" + random.Random(7).randbytes(4096)


def _zeroed_xref(data: bytes) -> bytes:
    """Overwrite the classic xref table, trailer and startxref (up to %%EOF) with zeros."""
    buffer = bytearray(data)
    start = buffer.find(b"\nxref")  # the table keyword, not the "startxref" keyword
    end = buffer.rfind(b"%%EOF")
    assert 0 < start < end, "test PDF has no classic xref table to damage"
    buffer[start:end] = bytes(end - start)
    return bytes(buffer)


CORRUPT_VARIANTS: dict[str, Callable[[bytes], bytes]] = {
    "first_half": _truncated,
    "header_then_random": _random_after_header,
    "zeroed_xref_trailer": _zeroed_xref,
}


# ----- helpers: platform rules (locks and denied folders) ---------------------------------


@contextmanager
def _locked(path: Path) -> Iterator[None]:
    """Hold a Windows byte-range lock over the whole file until the block ends."""
    import msvcrt  # noqa: PLC0415 - Windows only, so not importable at module level on other OS

    size = path.stat().st_size
    handle = open(path, "rb")  # noqa: SIM115, PTH123 - the test owns this handle
    try:
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, size)
        try:
            yield
        finally:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, size)
    finally:
        handle.close()


def _lock_enforced(path: Path) -> bool:
    """True when a second handle cannot read the locked file."""
    try:
        with open(path, "rb") as probe:  # noqa: PTH123 - read-only probe
            probe.read(1)
    except PermissionError:
        return True
    return False


def _icacls(folder: Path, *args: str) -> None:
    subprocess.run(["icacls", str(folder), *args], capture_output=True, check=True)


@contextmanager
def _denied(folder: Path) -> Iterator[None]:
    """Deny listing ``folder`` for Everyone; the deny entry is removed on exit.

    ``(RD)`` is read-data only. The generic ``(R)`` would also deny READ_CONTROL, and then
    icacls could not read the ACL back to remove the entry.
    """
    _icacls(folder, "/deny", f"{EVERYONE_SID}:(RD)")
    try:
        yield
    finally:
        _icacls(folder, "/remove:d", EVERYONE_SID)


# ----- helpers: running the survey ---------------------------------------------------------


def _survey(folder: Path) -> SurveyReport:
    settings = Settings(roots=(folder,))
    return SurveyService(settings, Walker.from_settings(settings)).run([folder])


# ----- single-reason cases -----------------------------------------------------------------


def test_encrypted_pdf_counted(tmp_path: Path) -> None:
    data = _encrypted_pdf_bytes(tmp_path / "source_encrypted.pdf")
    _put(tmp_path / "case", "encrypted.pdf", data)

    report = _survey(tmp_path / "case")

    assert dict(report.failures) == {"encrypted": 1}
    assert report.files_failed == 1
    assert report.files_ok == 0
    assert report.pdf_pages == 0


@pytest.mark.parametrize("variant", sorted(CORRUPT_VARIANTS))
def test_corrupt_pdf_variants_counted(tmp_path: Path, valid_pdfs: list[Path], variant: str) -> None:
    damaged = CORRUPT_VARIANTS[variant](valid_pdfs[0].read_bytes())
    _put(tmp_path / variant, "damaged.pdf", damaged)

    report = _survey(tmp_path / variant)

    assert set(report.failures) <= ALLOWED_CORRUPT_REASONS, dict(report.failures)
    assert sum(report.failures.values()) == 1
    assert report.files_failed == 1
    assert report.files_ok == 0
    assert report.pdf_pages == 0


def test_zero_byte_files_counted(tmp_path: Path) -> None:
    folder = tmp_path / "case"
    for name in ("empty.pdf", "empty.docx", "empty.doc"):
        _put(folder, name, b"")

    report = _survey(folder)

    assert dict(report.failures) == {"empty_file": 3}
    assert report.files_failed == 3
    assert report.files_ok == 0


def test_fake_extension_counted(tmp_path: Path) -> None:
    folder = tmp_path / "case"
    _put(folder, "html_saved_as.pdf", b"<html><body>not a pdf</body></html>")
    _put(folder, "text_saved_as.docx", b"Plain text saved under a Word extension.\n")

    report = _survey(folder)

    assert dict(report.failures) == {"fake_extension": 2}
    assert report.files_failed == 2
    assert report.files_ok == 0


@pytest.mark.windows
@WINDOWS_ONLY
def test_locked_file_counted(tmp_path: Path, valid_pdfs: list[Path]) -> None:
    folder = tmp_path / "case"
    target = _put(folder, "in_use.pdf", valid_pdfs[0].read_bytes())

    with _locked(target):
        if not _lock_enforced(target):
            pytest.skip("the OS let the read through the byte-range lock")
        report = _survey(folder)

    assert dict(report.failures) == {"locked": 1}
    assert report.files_failed == 1
    assert report.files_ok == 0
    assert report.pdf_pages == 0


@pytest.mark.windows
@WINDOWS_ONLY
def test_permission_denied_folder_counted(tmp_path: Path, valid_pdfs: list[Path]) -> None:
    root = tmp_path / "case"
    _put(root, "readable.pdf", valid_pdfs[0].read_bytes())
    private = root / "private"
    _put(private, "hidden.pdf", valid_pdfs[1].read_bytes())

    with _denied(private):
        with pytest.raises(PermissionError):
            list(os.scandir(private))  # the deny must really be in force
        report = _survey(root)

    assert report.walk_errors == 1
    assert dict(report.failures) == {"permission_denied": 1}
    assert report.files_seen == 1
    assert report.files_ok == 1
    assert report.files_failed == 1
    assert report.pdf_pages == _truth_pages(valid_pdfs[0])


# ----- size and scale ----------------------------------------------------------------------


def test_huge_page_count_pdf(tmp_path: Path) -> None:
    folder = tmp_path / "case"
    _put(folder, "huge.pdf", _blank_pdf_bytes(tmp_path / "source_huge.pdf", HUGE_PAGES))

    tracemalloc.start()
    try:
        started = time.perf_counter()
        report = _survey(folder)
        elapsed = time.perf_counter() - started
        _current, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert report.pdf_pages == HUGE_PAGES
    assert report.pages_text == HUGE_PAGES
    assert report.pages_scanned == 0
    assert report.pages_mixed == 0
    assert report.files_ok == 1
    assert elapsed < HUGE_TIME_LIMIT_SECONDS
    assert peak < HUGE_PEAK_LIMIT_BYTES


def test_one_bad_file_does_not_stop_the_run(tmp_path: Path, valid_pdfs: list[Path]) -> None:
    folder = tmp_path / "case"
    # Bad names sort first, so the good files come after the failures.
    _put(folder, "a_encrypted.pdf", _encrypted_pdf_bytes(tmp_path / "source_enc.pdf"))
    _put(folder, "b_empty.pdf", b"")
    for index, pdf in enumerate(valid_pdfs[:3]):
        _put(folder, f"c_good_{index}.pdf", pdf.read_bytes())

    report = _survey(folder)

    assert report.files_ok == 3
    assert report.files_failed == 2
    assert dict(report.failures) == {"encrypted": 1, "empty_file": 1}
    assert report.pdf_pages == sum(_truth_pages(pdf) for pdf in valid_pdfs[:3])


# ----- the invariant over a mixed folder ---------------------------------------------------


def _build_mixed(folder: Path, valid_pdfs: list[Path], stack: ExitStack) -> None:
    """Every hostile case in one folder. Windows-only cases are added when supported."""
    _put(folder, "c_good_0.pdf", valid_pdfs[0].read_bytes())
    _put(folder, "c_good_1.pdf", valid_pdfs[1].read_bytes())
    _put(folder, "c_good_docx.docx", _docx_bytes())
    _put(folder, "c_good_doc.doc", _doc_bytes())
    _put(folder, "d_encrypted.pdf", _encrypted_pdf_bytes(folder.parent / "source_enc.pdf"))
    _put(folder, "d_truncated.pdf", _truncated(valid_pdfs[2].read_bytes()))
    _put(folder, "d_empty.pdf", b"")
    _put(folder, "d_html.pdf", b"<html><body>not a pdf</body></html>")
    _put(folder, "d_text.docx", b"Plain text saved under a Word extension.\n")
    _put(folder, "d_empty.docx", b"")
    _put(folder, "d_empty.doc", b"")
    if sys.platform == "win32":
        locked = _put(folder, "e_locked.pdf", valid_pdfs[3].read_bytes())
        stack.enter_context(_locked(locked))
        private = folder / "e_private"
        _put(private, "hidden.pdf", valid_pdfs[0].read_bytes())
        stack.enter_context(_denied(private))


def test_nothing_dropped_invariant(tmp_path: Path, valid_pdfs: list[Path]) -> None:
    """Invariant over one mixed folder.

    Rules asserted:
    - ``files_seen + walk_errors == files_ok + files_failed`` (every entry ends once).
    - ``sum(failures) == files_failed`` (every failure has a reason).
    - ``sum(files_by_kind) == files_seen``; the counts equal the extensions of the seen
      files, because the sniffed kind and the claimed kind agree for every file here.
    - Windows adds one locked PDF (seen, failed) and one denied folder (walk error, not
      seen). Pages come only from the two good PDFs.
    """
    folder = tmp_path / "mixed"
    with ExitStack() as stack:
        _build_mixed(folder, valid_pdfs, stack)
        report = _survey(folder)

    windows = sys.platform == "win32"
    expected_failures = {"encrypted": 1, "corrupt": 1, "empty_file": 3, "fake_extension": 2}
    expected_kinds = {"pdf": 6, "docx": 3, "doc": 2}
    if windows:
        expected_failures.update({"locked": 1, "permission_denied": 1})
        expected_kinds["pdf"] += 1  # the locked PDF
    assert report.files_seen + report.walk_errors == report.files_ok + report.files_failed
    assert report.files_seen == sum(expected_kinds.values())
    assert report.files_ok == 4
    assert report.files_failed == sum(expected_failures.values())
    assert report.walk_errors == (1 if windows else 0)
    assert sum(report.failures.values()) == report.files_failed
    assert dict(report.failures) == expected_failures
    assert dict(report.files_by_kind) == expected_kinds
    assert sum(report.files_by_kind.values()) == report.files_seen
    assert report.pdf_pages == _truth_pages(valid_pdfs[0]) + _truth_pages(valid_pdfs[1])


# ----- no document text in the report or the logs ------------------------------------------


def test_no_document_text_in_report_or_logs(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    folder = tmp_path / "case"
    _put(folder, "marker.pdf", _marker_pdf_bytes(tmp_path / "source_marker.pdf"))
    _put(folder, "bad.pdf", b"")
    caplog.set_level(logging.DEBUG)

    report = _survey(folder)

    assert report.pdf_pages == 1
    assert MARKER not in repr(report)
    assert MARKER not in caplog.text
    assert all(MARKER not in record.getMessage() for record in caplog.records)
