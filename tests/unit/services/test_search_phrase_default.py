"""The default search is the exact phrase (D-093) on a seeded index. All pages are invented.

File A has the words together, file B has them apart, file C is a finance amount. The default must
find A for every spelling of the typed words and never B; the other match types keep working.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from docsearch.config.settings import Settings
from docsearch.domain.enums import FileKind
from docsearch.index.db import IndexConnection
from docsearch.index.migrate import open_migrated_index
from docsearch.search.query import MatchType, SearchMode
from docsearch.services.search import SearchService
from docsearch.text import languages
from tests.unit.search._index_seed import add_file, local_ns, make_page, open_index

PACKS = languages.builtin_registry().enabled(("vi", "en"))
F_A = Path("D:\\Tai lieu\\phrase\\tuyen_sinh.pdf")
F_B = Path("D:\\Tai lieu\\phrase\\phong_ban.pdf")
F_C = Path("D:\\Tai lieu\\phrase\\thanh_toan.pdf")

_PAGES: tuple[tuple[Path, str], ...] = (
    (F_A, "Trường Đại Học Y Dược Hòa An tuyển sinh"),
    (F_B, "Đại học Kinh tế; phòng y tế; dược phẩm"),
    (F_C, "Thanh toán 1.500.000 đồng"),
)
SPELLINGS = (
    "đại học y dược",
    "ĐẠI HỌC Y DƯỢC",
    "Đại Học Y Dược",
    "Đại học y Dược",
    "dai hoc y duoc",
)


@pytest.fixture
def db(tmp_path: Path) -> Path:
    db_path = tmp_path / "index.db"
    conn = open_index(tmp_path)
    for index, (path, text) in enumerate(_PAGES):
        add_file(
            conn,
            path,
            kind=FileKind.PDF,
            mtime_ns=local_ns(2024, 2, 1 + index),
            pages=[make_page(1, text)],
        )
    conn.close()
    return db_path


def _service(db: Path) -> SearchService:
    def connect() -> IndexConnection:
        return open_migrated_index(db)

    return SearchService(Settings(), connect=connect, packs=PACKS)


def _files(
    db: Path, text: str, *, mode: SearchMode = SearchMode.NORMAL, match: MatchType | None = None
) -> set[Path]:
    """The files found; with no ``match`` the service's own default is used (D-093)."""
    service = _service(db)
    if match is None:
        result = service.search(text, mode=mode, page_size=50)
    else:
        result = service.search(text, mode=mode, page_size=50, match=match)
    return {hit.file_path for hit in result.hits}


@pytest.mark.parametrize("spelling", SPELLINGS)
def test_default_is_phrase_case_insensitive(db: Path, spelling: str) -> None:
    assert _files(db, spelling) == {F_A}


def test_default_does_not_find_words_apart(db: Path) -> None:
    assert F_B not in _files(db, "đại học y dược")


def test_all_words_still_available(db: Path) -> None:
    assert _files(db, "đại học y dược", match=MatchType.ALL) == {F_A, F_B}


def test_exact_accents_with_phrase(db: Path) -> None:
    assert _files(db, "đại học y dược", mode=SearchMode.EXACT) == {F_A}
    assert _files(db, "dai hoc y duoc", mode=SearchMode.EXACT) == set()


def test_one_word_keeps_finance_tokens(db: Path) -> None:
    default = _files(db, "1500000")
    assert default == {F_C}
    assert default == _files(db, "1500000", match=MatchType.ALL)
