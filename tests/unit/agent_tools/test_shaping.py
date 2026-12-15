"""Shaping: folders relative to indexed folders, detail keys, truncation (M12-T02)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from docsearch.agent_tools.base import DOCUMENT_CONTENT_NOTICE
from docsearch.agent_tools.shaping import (
    DETAIL_KEYS,
    browsed_details,
    document_content,
    hit_details,
    hit_with_text,
    relative_folder,
    truncate,
)
from docsearch.domain.enums import FileKind, FileState, TextSource
from docsearch.domain.models import SearchHit
from docsearch.domain.search_spec import BrowsedFile
from tests.unit.search._index_seed import local_ns

HOSO = Path("D:\\Hoso")
ROOTS = (Path("D:\\Hoso"), Path("D:\\Hoso\\2024"), Path("D:\\Khac"))
HIT_KEYS = {
    "document_id",
    "file_name",
    "indexed_folder",
    "folder",
    "kind",
    "unit_label",
    "page",
    "modified",
    "source",
    "ocr_confidence",
    "not_fully_read",
}


def _hit(path: Path, *, snippet: str = "abc") -> SearchHit:
    return SearchHit(
        file_path=path,
        kind=FileKind.PDF,
        unit_label="page",
        unit_number=3,
        snippet=snippet,
        highlights=((0, 1),),
        source=TextSource.OCR,
        ocr_confidence=0.123456,
        score=1.0,
        needs_ocr=True,
        file_mtime_ns=local_ns(2024, 2, 1),
        file_id=7,
    )


def test_file_directly_in_a_root_has_an_empty_folder() -> None:
    assert relative_folder(Path("D:\\Hoso\\a.pdf"), (HOSO,)) == (1, "")


def test_file_in_a_subfolder_gives_the_folder_below_the_root() -> None:
    path = Path("D:\\Hoso\\2023\\Phap ly\\x.pdf")
    assert relative_folder(path, (HOSO,)) == (1, "2023\\Phap ly")


def test_the_longest_containing_root_wins() -> None:
    path = Path("D:\\Hoso\\2024\\Hop dong\\HD_mau.pdf")
    assert relative_folder(path, ROOTS) == (2, "Hop dong")


def test_root_comparison_ignores_case() -> None:
    path = Path("d:\\hoso\\2024\\x.pdf")
    assert relative_folder(path, (HOSO,)) == (1, "2024")


def test_path_outside_every_root_gives_no_folder() -> None:
    assert relative_folder(Path("E:\\Other\\x.pdf"), ROOTS) == (None, "")


@pytest.mark.parametrize(
    "path",
    [
        Path("D:\\Hoso\\2024\\Hop dong\\HD_mau.pdf"),
        Path("d:\\hoso\\x.pdf"),
        Path("D:\\Khac\\sub\\y.pdf"),
    ],
)
def test_folder_never_holds_a_drive_a_separator_or_the_root(path: Path) -> None:
    _index, folder = relative_folder(path, ROOTS)
    assert ":" not in folder
    assert not folder.startswith("\\")
    assert "Hoso" not in folder
    assert "Khac" not in folder


def test_truncate_keeps_text_at_the_limit_and_cuts_beyond_it() -> None:
    assert truncate("abcdef", 6) == ("abcdef", False)
    assert truncate("abcdef", 5) == ("abcde", True)
    assert truncate("", 0) == ("", False)


def test_document_content_wraps_text_with_the_notice() -> None:
    assert document_content("abc") == {"notice": DOCUMENT_CONTENT_NOTICE, "text": "abc"}


def test_hit_details_has_exactly_the_listed_keys() -> None:
    details = hit_details(_hit(Path("D:\\Hoso\\2024\\x.pdf")), (HOSO,))
    assert set(details) == HIT_KEYS
    assert details == {
        "document_id": 7,
        "file_name": "x.pdf",
        "indexed_folder": 1,
        "folder": "2024",
        "kind": "pdf",
        "unit_label": "page",
        "page": 3,
        "modified": "2024-02-01",
        "source": "ocr",
        "ocr_confidence": 0.1235,
        "not_fully_read": True,
    }


def test_hit_details_carry_no_snippet_and_no_full_path() -> None:
    details = hit_details(_hit(Path("D:\\Hoso\\2024\\x.pdf")), (HOSO,))
    rendered = json.dumps(details)
    assert "snippet" not in details
    assert "D:" not in rendered
    assert "Hoso" not in rendered


def test_hit_with_text_adds_the_wrapped_snippet_and_its_highlights() -> None:
    details = hit_with_text(_hit(Path("D:\\Hoso\\x.pdf"), snippet="abc"), (HOSO,))
    assert set(details) == HIT_KEYS | {"snippet"}
    assert details["snippet"] == {
        "notice": DOCUMENT_CONTENT_NOTICE,
        "text": "abc",
        "highlights": [[0, 1]],
    }


def test_browsed_details_has_exactly_the_listed_keys() -> None:
    file = BrowsedFile(
        file_id=4,
        path=Path("D:\\Hoso\\2023\\Phap ly\\m.docx"),
        kind=FileKind.DOCX,
        mtime_ns=local_ns(2023, 7, 1),
        state=FileState.OCR_PENDING,
        page_count=2,
    )
    details = browsed_details(file, (HOSO,))
    assert set(details) == {
        "document_id",
        "file_name",
        "indexed_folder",
        "folder",
        "kind",
        "modified",
        "page_count",
        "not_fully_read",
    }
    assert details["folder"] == "2023\\Phap ly"
    assert details["not_fully_read"] is True


def test_detail_keys_cover_the_hit_keys_and_no_text_key() -> None:
    assert HIT_KEYS <= DETAIL_KEYS
    assert not {"snippet", "text", "notice", "content", "highlights"} & DETAIL_KEYS
