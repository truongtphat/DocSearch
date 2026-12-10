"""OpenService: remember the hits of a page, open hit N, report moved files (M2-T11)."""

from __future__ import annotations

from pathlib import Path

import pytest

from docsearch.common.errors import DocSearchError
from docsearch.domain.enums import FileKind, FileState, TextSource
from docsearch.domain.models import SearchHit
from docsearch.domain.search_spec import BrowsedFile
from docsearch.search.results_cache import CACHE_FILE_NAME, ResultsCacheError
from docsearch.services.opening import MOVED_MESSAGE, FileMovedError, OpenService
from tests.unit.cli._support import FakeOpener


def _hit(path: Path, page: int, snippet: str = "noi dung rieng") -> SearchHit:
    return SearchHit(
        file_path=path,
        kind=FileKind.PDF,
        unit_label="page",
        unit_number=page,
        snippet=snippet,
        highlights=(),
        source=TextSource.TEXT,
        ocr_confidence=None,
        score=1.0,
    )


@pytest.fixture
def cache(tmp_path: Path) -> Path:
    return tmp_path / "cache" / CACHE_FILE_NAME


@pytest.fixture
def opener() -> FakeOpener:
    return FakeOpener()


@pytest.fixture
def service(cache: Path, opener: FakeOpener) -> OpenService:
    return OpenService(opener=opener, cache_path=lambda: cache)


def test_open_hands_the_remembered_file_and_page(
    service: OpenService, opener: FakeOpener, tmp_path: Path
) -> None:
    pdf = tmp_path / "Hợp đồng.pdf"
    pdf.write_bytes(b"%PDF")
    service.remember([_hit(pdf, 4)], first_number=1)

    opened = service.open_result(1)

    assert opened.path == pdf
    assert opened.page == 4
    assert opened.viewer == "fake"
    assert opener.opened == [(pdf, 4)]


def test_numbers_follow_the_page_on_screen(
    service: OpenService, opener: FakeOpener, tmp_path: Path
) -> None:
    first = tmp_path / "a.pdf"
    second = tmp_path / "b.pdf"
    first.write_bytes(b"x")
    second.write_bytes(b"x")
    service.remember([_hit(first, 1), _hit(second, 2)], first_number=11)

    opened = service.open_result(12)

    assert opened.path == second
    with pytest.raises(ResultsCacheError, match="no result 1 "):
        service.open_result(1)


def test_cache_keeps_no_snippet_text(service: OpenService, cache: Path, tmp_path: Path) -> None:
    pdf = tmp_path / "a.pdf"
    pdf.write_bytes(b"x")
    service.remember([_hit(pdf, 1, snippet="noi dung bi mat")], first_number=1)

    assert "noi dung bi mat" not in cache.read_text(encoding="utf-8")


def test_missing_file_is_reported_and_not_opened(
    service: OpenService, opener: FakeOpener, tmp_path: Path
) -> None:
    gone = tmp_path / "da chuyen.pdf"
    service.remember([_hit(gone, 1)], first_number=1)

    with pytest.raises(FileMovedError) as info:
        service.open_result(1)

    assert str(info.value).startswith(MOVED_MESSAGE)
    assert info.value.path == gone
    assert opener.opened == []


def test_in_folder_uses_explorer_and_keeps_the_page(
    service: OpenService, opener: FakeOpener, tmp_path: Path
) -> None:
    pdf = tmp_path / "x.pdf"
    pdf.write_bytes(b"x")
    service.remember([_hit(pdf, 3)], first_number=1)

    opened = service.open_result(1, in_folder=True)

    assert opened.viewer == "explorer"
    assert opened.page == 3
    assert opener.shown == [pdf]
    assert opener.opened == []


def test_open_without_a_search_fails_clearly(service: OpenService) -> None:
    with pytest.raises(ResultsCacheError) as info:
        service.open_result(1)

    assert isinstance(info.value, DocSearchError)
    assert "run docsearch search first" in str(info.value)


def test_remember_with_no_hits_clears_the_list(service: OpenService, tmp_path: Path) -> None:
    pdf = tmp_path / "x.pdf"
    pdf.write_bytes(b"x")
    service.remember([_hit(pdf, 1)], first_number=1)

    service.remember([], first_number=1)

    with pytest.raises(ResultsCacheError, match="no result 1"):
        service.open_result(1)


def _browsed(path: Path) -> BrowsedFile:
    return BrowsedFile(
        file_id=1,
        path=path,
        kind=FileKind.PDF,
        mtime_ns=0,
        state=FileState.COMPLETE,
        page_count=7,
    )


def test_remember_files_caches_page_one(
    service: OpenService, opener: FakeOpener, tmp_path: Path
) -> None:
    pdf = tmp_path / "Bao cao.pdf"
    pdf.write_bytes(b"%PDF")
    service.remember_files([_browsed(pdf)], first_number=1)

    opened = service.open_result(1)

    assert opened.path == pdf
    assert opened.page == 1
    assert opener.opened == [(pdf, 1)]


def test_a_new_search_replaces_the_cached_entries(
    service: OpenService, opener: FakeOpener, tmp_path: Path
) -> None:
    search_hits = [_hit(tmp_path / f"ket_qua_{number}.pdf", number) for number in (1, 2, 3)]
    for number in (1, 2, 3):
        (tmp_path / f"ket_qua_{number}.pdf").write_bytes(b"%PDF")
    service.remember(search_hits, first_number=1)
    browsed = tmp_path / "duyet_theo_ngay.pdf"
    browsed.write_bytes(b"%PDF")
    service.remember_files([_browsed(browsed)], first_number=1)

    with pytest.raises(ResultsCacheError):
        service.open_result(2)
    opened = service.open_result(1)

    assert opened.path == browsed
    assert opened.page == 1
