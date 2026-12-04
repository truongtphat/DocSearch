"""SearchService: index counts for the summary line, and folder filters as typed (M2-T11)."""

from __future__ import annotations

from pathlib import Path

import pytest

from docsearch.config.settings import Settings
from docsearch.domain.enums import FileKind, FileState
from docsearch.domain.models import CorpusCounts, FileRecord
from docsearch.index.migrate import open_migrated_index
from docsearch.index.repositories import FileRepository
from docsearch.search.query import FilterSpec, QueryError
from docsearch.services.search import SearchService
from tests.unit.search._index_seed import ROOT, add_file, local_ns, make_page, open_index

F_HD = Path("D:\\Tai lieu\\2024\\Hop dong\\HD.pdf")
F_OTHER = Path("D:\\Tai lieu\\2023\\hop dong cu.pdf")


@pytest.fixture
def db_folder(tmp_path: Path) -> Path:
    folder = tmp_path / "data"
    folder.mkdir()
    conn = open_index(folder)
    add_file(
        conn,
        F_HD,
        kind=FileKind.PDF,
        mtime_ns=local_ns(2024, 2, 1),
        pages=[make_page(1, "hop dong dau"), make_page(2, "hop dong thu hai")],
    )
    add_file(
        conn,
        F_OTHER,
        kind=FileKind.PDF,
        mtime_ns=local_ns(2023, 2, 1),
        pages=[make_page(1, "hop dong cu")],
    )
    files = FileRepository(conn)
    files.add(
        files.ensure_root(ROOT),
        FileRecord(
            path=Path(r"D:\Tai lieu\hong.pdf"),
            size=1,
            mtime_ns=local_ns(2022, 1, 1),
            kind=FileKind.PDF,
            state=FileState.FAILED,
        ),
    )
    conn.close()
    return folder


def _service(folder: Path) -> SearchService:
    return SearchService(Settings(), connect=lambda: open_migrated_index(folder / "index.db"))


def test_counts_leave_out_failed_files_and_count_all_pages(db_folder: Path) -> None:
    counts = _service(db_folder).corpus_counts()

    assert counts == CorpusCounts(files=2, pages=3)


def test_empty_index_has_zero_counts(tmp_path: Path) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()

    assert _service(empty).corpus_counts() == CorpusCounts(files=0, pages=0)


@pytest.mark.parametrize(
    "folder", ["D:/Tai lieu/2024/", "D:\\Tai lieu\\2024\\", "D:\\Tai lieu\\2024"]
)
def test_folder_filter_accepts_slashes_and_trailing_separators(
    db_folder: Path, folder: str
) -> None:
    result = _service(db_folder).search("hop dong", filters=FilterSpec(folder=folder))

    assert {hit.file_path for hit in result.hits} == {F_HD}


def test_empty_folder_filter_is_a_query_error(db_folder: Path) -> None:
    with pytest.raises(QueryError, match="folder filter needs a folder"):
        _service(db_folder).search("hop dong", filters=FilterSpec(folder="  \\"))
