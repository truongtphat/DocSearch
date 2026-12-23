"""Tests for the file writers of the showcase archive."""

from __future__ import annotations

import sys
from pathlib import Path

import pymupdf
import pytest

from docsearch.common.errors import DocSearchError

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import showcase_docs  # noqa: E402 - the harness lives in ../scripts, not in a package
from showcase_text import DOCS, LEDGER_PATH, OFFICE_LEASE, SIGNED_ANNEX  # noqa: E402

pytestmark = pytest.mark.gui


def test_build_archive_writes_every_document(tmp_path: Path) -> None:
    root = tmp_path / "docs"
    count = showcase_docs.build_archive(root)
    files = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    assert files == {doc.path for doc in DOCS} | {LEDGER_PATH}
    assert count == len(files)


def test_build_archive_can_leave_out_the_scan(tmp_path: Path) -> None:
    showcase_docs.build_archive(tmp_path / "docs", with_scans=False)
    assert not (tmp_path / "docs" / SIGNED_ANNEX.path).exists()


def test_build_archive_never_writes_into_an_existing_folder(tmp_path: Path) -> None:
    with pytest.raises(DocSearchError):
        showcase_docs.build_archive(tmp_path)


def test_pdf_has_its_pages_and_vietnamese_text_and_the_scan_has_none() -> None:
    data = showcase_docs.pdf_bytes(OFFICE_LEASE.blocks)
    with pymupdf.open(stream=data, filetype="pdf") as pdf:
        assert pdf.page_count == 2
        assert "HỢP ĐỒNG THUÊ VĂN PHÒNG" in pdf[0].get_text()
    with pymupdf.open(stream=showcase_docs.scan_bytes(data), filetype="pdf") as scan:
        assert scan.page_count == 2
        assert scan[0].get_text().strip() == ""
