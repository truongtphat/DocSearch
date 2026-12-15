"""PageTextService on a seeded index: read a stored page, refuse unknown ones (M12-T02)."""

from __future__ import annotations

import sqlite3
import unicodedata
from pathlib import Path

import pytest

from docsearch.domain.enums import FileKind, TextSource
from docsearch.domain.models import PageText
from docsearch.index.db import IndexConnection
from docsearch.index.migrate import open_migrated_index
from docsearch.services.page_text import PageNotFoundError, PageTextService
from tests.unit.search._index_seed import add_file, local_ns, make_page, open_index

ROOT = Path("D:\\Hoso")
F_HD = Path("D:\\Hoso\\2024\\Hop dong\\HD_mau.pdf")
F_SCAN = Path("D:\\Hoso\\2022\\scan_mau.pdf")
F_EMPTY = Path("D:\\Hoso\\2021\\trong.pdf")
BODY = "Bên A đồng ý cho Bên B thuê căn nhà theo hợp đồng mẫu số 15."


@pytest.fixture
def seeded(tmp_path: Path) -> tuple[Path, dict[str, int]]:
    """A synthetic index with two pages in one file, one OCR page and one file without pages."""
    db = tmp_path / "index.db"
    conn = open_index(tmp_path)
    ids = {
        "hd": add_file(
            conn,
            F_HD,
            kind=FileKind.PDF,
            mtime_ns=local_ns(2024, 2, 1),
            pages=[make_page(1, "Trang dau"), make_page(2, BODY)],
            root=ROOT,
        ),
        "scan": add_file(
            conn,
            F_SCAN,
            kind=FileKind.PDF,
            mtime_ns=local_ns(2022, 3, 3),
            pages=[make_page(1, "Ban quet scan", source=TextSource.OCR, confidence=0.91)],
            root=ROOT,
        ),
        "empty": add_file(
            conn, F_EMPTY, kind=FileKind.PDF, mtime_ns=local_ns(2021, 1, 1), pages=[], root=ROOT
        ),
    }
    conn.close()
    return db, ids


def _service(db: Path) -> PageTextService:
    def connect() -> IndexConnection:
        return open_migrated_index(db)

    return PageTextService(connect=connect)


def test_reads_a_stored_page_with_its_text_and_page_count(
    seeded: tuple[Path, dict[str, int]],
) -> None:
    db, ids = seeded
    page = _service(db).read_page(ids["hd"], 2)
    assert page == PageText(
        file_id=ids["hd"],
        file_path=F_HD,
        kind=FileKind.PDF,
        number=2,
        page_count=2,
        text=unicodedata.normalize("NFC", BODY),
        source=TextSource.TEXT,
        ocr_confidence=None,
        file_mtime_ns=local_ns(2024, 2, 1),
    )


def test_reads_the_confidence_of_an_ocr_page(seeded: tuple[Path, dict[str, int]]) -> None:
    db, ids = seeded
    page = _service(db).read_page(ids["scan"], 1)
    assert page.source is TextSource.OCR
    assert page.ocr_confidence == pytest.approx(0.91)
    assert page.text == "Ban quet scan"


def test_unknown_file_id_raises_page_not_found(seeded: tuple[Path, dict[str, int]]) -> None:
    db, _ids = seeded
    with pytest.raises(PageNotFoundError, match="no document 999 page 1 in the index"):
        _service(db).read_page(999, 1)


def test_unknown_page_number_raises_page_not_found(seeded: tuple[Path, dict[str, int]]) -> None:
    db, ids = seeded
    with pytest.raises(PageNotFoundError, match="page 3 in the index"):
        _service(db).read_page(ids["hd"], 3)


def test_file_without_pages_raises_page_not_found(seeded: tuple[Path, dict[str, int]]) -> None:
    db, ids = seeded
    with pytest.raises(PageNotFoundError):
        _service(db).read_page(ids["empty"], 1)


def test_connection_is_closed_after_a_missing_page(seeded: tuple[Path, dict[str, int]]) -> None:
    db, ids = seeded
    opened: list[sqlite3.Connection] = []

    def connect() -> IndexConnection:
        conn = open_migrated_index(db)
        opened.append(conn)
        return conn

    with pytest.raises(PageNotFoundError):
        PageTextService(connect=connect).read_page(ids["hd"], 99)
    assert len(opened) == 1
    with pytest.raises(sqlite3.ProgrammingError):
        opened[0].execute("SELECT 1")
