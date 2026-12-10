"""Browse as hits: each browsed file becomes a unit-1 hit with no snippet (M11-T13).

All file names are invented. The seeded index is the one of ``test_search_browse``.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from docsearch.config.settings import Settings
from docsearch.domain.enums import FileKind, FileState, TextSource
from docsearch.domain.search_spec import BrowsedFile, SortOrder
from docsearch.index.db import IndexConnection
from docsearch.index.migrate import open_migrated_index
from docsearch.services.search import SearchService
from docsearch.services.search_support import browsed_hit
from docsearch.text import languages
from tests.unit.search._index_seed import local_ns
from tests.unit.services.test_search_browse import _seed

PACKS = languages.builtin_registry().enabled(("vi", "en"))
TODAY = date(2024, 10, 15)
BROWSE_PATH = Path("D:\\Tai lieu\\br\\br_thang4.pdf")


def _service(db: Path) -> SearchService:
    def connect() -> IndexConnection:
        return open_migrated_index(db)

    return SearchService(Settings(), connect=connect, packs=PACKS, today=lambda: TODAY)


def _browsed(kind: FileKind, state: FileState) -> BrowsedFile:
    return BrowsedFile(
        file_id=7,
        path=BROWSE_PATH,
        kind=kind,
        mtime_ns=local_ns(2024, 4, 5),
        state=state,
        page_count=3,
    )


def test_browsed_hit_is_unit_one_with_no_snippet() -> None:
    hit = browsed_hit(_browsed(FileKind.PDF, FileState.COMPLETE))

    assert hit.file_path == BROWSE_PATH
    assert hit.kind is FileKind.PDF
    assert hit.unit_number == 1
    assert hit.snippet == ""
    assert hit.highlights == ()
    assert hit.source is TextSource.TEXT
    assert hit.ocr_confidence is None
    assert hit.file_mtime_ns == local_ns(2024, 4, 5)


def test_browsed_hit_needs_ocr_only_when_pending_ocr() -> None:
    assert browsed_hit(_browsed(FileKind.PDF, FileState.OCR_PENDING)).needs_ocr is True
    assert browsed_hit(_browsed(FileKind.PDF, FileState.COMPLETE)).needs_ocr is False


@pytest.mark.parametrize(
    ("kind", "label"),
    [
        (FileKind.PDF, "page"),
        (FileKind.DOCX, "section"),
        (FileKind.DOC, "section"),
        (FileKind.XLSX, "sheet"),
    ],
)
def test_browsed_hit_unit_label_per_kind(kind: FileKind, label: str) -> None:
    assert browsed_hit(_browsed(kind, FileState.COMPLETE)).unit_label == label


def test_browse_hits_lists_the_same_files_in_the_same_order(tmp_path: Path) -> None:
    db = _seed(tmp_path)
    service = _service(db)

    files = service.browse("year:2024").files
    hits = service.browse_hits("year:2024").hits

    assert [hit.file_path for hit in hits] == [file.path for file in files]
    assert all(hit.snippet == "" and hit.unit_number == 1 for hit in hits)


def test_browse_hits_is_newest_first_by_default(tmp_path: Path) -> None:
    result = _service(_seed(tmp_path)).browse_hits("year:2024")

    assert [hit.file_path.name for hit in result.hits] == [
        "br_thang12.docx",
        "br_thang4.pdf",
        "br_thang1.pdf",
    ]
    assert result.total == 3


def test_browse_hits_oldest_first_with_sort_oldest(tmp_path: Path) -> None:
    result = _service(_seed(tmp_path)).browse_hits("year:2024", sort=SortOrder.OLDEST)

    assert [hit.file_path.name for hit in result.hits] == [
        "br_thang1.pdf",
        "br_thang4.pdf",
        "br_thang12.docx",
    ]


def test_browse_hits_paging_keeps_the_page_numbers(tmp_path: Path) -> None:
    result = _service(_seed(tmp_path)).browse_hits("year:2024", page=2, page_size=2)

    assert (result.page, result.page_size, result.total) == (2, 2, 3)
    assert [hit.file_path.name for hit in result.hits] == ["br_thang1.pdf"]
