"""search_documents on a seeded index: words, browse, filters, caps and messages (M12-T02)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import cast

import pytest

from docsearch.agent_tools.base import DOCUMENT_CONTENT_NOTICE, ToolRegistry, ToolResult
from docsearch.agent_tools.search_tool import SearchDocumentsTool
from docsearch.config.settings import Settings
from docsearch.domain.agent import AgentAccess
from docsearch.domain.search_spec import MatchType
from docsearch.services.search import SearchService
from tests.unit.agent_tools._agent_seed import F_HD, PACKS, ROOTS, connect_to, seed_index

FOLDER_MESSAGE = "folder must be a folder below an indexed folder, as shown in results"


@pytest.fixture
def index(tmp_path: Path) -> tuple[Path, dict[str, int]]:
    """The synthetic index and the file ids by short key."""
    ids = seed_index(tmp_path)
    return tmp_path / "index.db", ids


def _registry(db: Path, roots: tuple[Path, ...] = ROOTS) -> ToolRegistry:
    search = SearchService(Settings(), connect=connect_to(db), packs=PACKS)
    return ToolRegistry([SearchDocumentsTool(search, roots)])


def _call(
    db: Path,
    arguments: dict[str, object] | None,
    access: AgentAccess = AgentAccess.DETAILS,
    roots: tuple[Path, ...] = ROOTS,
) -> ToolResult:
    return _registry(db, roots).call("search_documents", arguments, access)


def _hits(result: ToolResult) -> list[dict[str, object]]:
    return cast("list[dict[str, object]]", result.data["hits"])


def _files(result: ToolResult) -> list[dict[str, object]]:
    return cast("list[dict[str, object]]", result.data["files"])


def _names(result: ToolResult) -> set[str]:
    return {str(hit["file_name"]) for hit in _hits(result)}


def test_words_search_for_details_has_no_snippet(index: tuple[Path, dict[str, int]]) -> None:
    db, ids = index
    result = _call(db, {"query": "scan"})
    assert not result.is_error
    assert result.data["browse"] is False
    hits = _hits(result)
    assert len(hits) == 1
    assert "snippet" not in hits[0]
    assert hits[0]["document_id"] == ids["scan"]
    assert (result.count, result.text_returned) == (1, False)


def test_document_id_and_folder_and_source_of_an_ocr_hit(
    index: tuple[Path, dict[str, int]],
) -> None:
    db, ids = index
    hit = _hits(_call(db, {"query": "scan"}))[0]
    assert hit == {
        "document_id": ids["scan"],
        "file_name": "scan_hop_dong.pdf",
        "indexed_folder": 1,
        "folder": "2022",
        "kind": "pdf",
        "unit_label": "page",
        "page": 1,
        "modified": "2022-03-03",
        "source": "ocr",
        "ocr_confidence": 0.91,
        "not_fully_read": False,
    }


def test_words_search_for_text_has_the_wrapped_snippet(
    index: tuple[Path, dict[str, int]],
) -> None:
    db, _ids = index
    result = _call(db, {"query": "scan"}, AgentAccess.TEXT)
    snippet = cast("dict[str, object]", _hits(result)[0]["snippet"])
    assert snippet["notice"] == DOCUMENT_CONTENT_NOTICE
    assert "scan" in str(snippet["text"]).lower()
    assert snippet["highlights"]
    assert result.text_returned is True


def test_browse_with_a_type_lists_files_only(index: tuple[Path, dict[str, int]]) -> None:
    db, ids = index
    result = _call(db, {"type": "docx"})
    assert not result.is_error
    assert result.data["browse"] is True
    assert result.data["total_files"] == 1
    files = _files(result)
    assert [item["document_id"] for item in files] == [ids["docx"]]
    assert files[0]["file_name"] == "Mau_hop_dong.docx"
    assert (result.count, result.text_returned) == (1, False)


def test_browse_gives_no_text_even_with_text_access(index: tuple[Path, dict[str, int]]) -> None:
    db, _ids = index
    result = _call(db, {"type": "pdf"}, AgentAccess.TEXT)
    assert result.data["browse"] is True
    assert result.text_returned is False
    assert all("snippet" not in item for item in _files(result))


@pytest.mark.parametrize("match", [value.value for value in MatchType])
def test_each_match_type_runs(index: tuple[Path, dict[str, int]], match: str) -> None:
    db, _ids = index
    result = _call(db, {"query": "thue nha", "match": match})
    assert not result.is_error
    assert result.data["browse"] is False


def test_period_is_accepted_for_a_search(index: tuple[Path, dict[str, int]]) -> None:
    db, _ids = index
    result = _call(db, {"query": "hop dong", "period": "this-year"})
    assert not result.is_error


def test_from_and_to_limit_the_modified_days(index: tuple[Path, dict[str, int]]) -> None:
    db, ids = index
    result = _call(db, {"query": "hop dong", "from": "2024-01-01", "to": "2024-12-31"})
    assert _names(result) == {"HD_mau.pdf"}
    assert _hits(result)[0]["document_id"] == ids["hd"]


def test_folder_is_relative_to_an_indexed_folder(index: tuple[Path, dict[str, int]]) -> None:
    db, _ids = index
    result = _call(db, {"query": "hop dong", "folder": "2024"})
    assert _names(result) == {"HD_mau.pdf"}
    assert _hits(result)[0]["folder"] == "2024\\Hop dong"


def test_indexed_folder_alone_filters_that_whole_root(index: tuple[Path, dict[str, int]]) -> None:
    db, _ids = index
    result = _call(db, {"query": "hop dong", "indexed_folder": 2})
    assert _names(result) == {"hop_dong_khac.pdf"}
    hit = _hits(result)[0]
    assert hit["indexed_folder"] == 2
    assert hit["folder"] == ""


def test_limit_and_page_are_passed_to_the_search(index: tuple[Path, dict[str, int]]) -> None:
    db, _ids = index
    result = _call(db, {"query": "hop dong", "limit": 1})
    assert len(_hits(result)) == 1
    assert result.data["page_size"] == 1
    assert result.count == 1


def test_empty_query_without_filter_is_refused(index: tuple[Path, dict[str, int]]) -> None:
    db, _ids = index
    result = _call(db, {})
    assert result.is_error
    assert result.data == {"error": "nothing to search for"}


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        ({"query": "a", "from": "2024/03/31"}, "from must be a date like 2024-03-31"),
        ({"query": "a", "to": "2024-02-30"}, "to must be a date like 2024-03-31"),
        (
            {"query": "a", "period": "today", "from": "2024-01-01"},
            "use period or from/to, not both",
        ),
        ({"query": "a", "period": "today", "to": "2024-01-01"}, "use period or from/to, not both"),
        ({"query": "a", "folder": "D:\\Hoso"}, FOLDER_MESSAGE),
        ({"query": "a", "folder": "\\Hoso"}, FOLDER_MESSAGE),
        ({"query": "a", "folder": "/Hoso"}, FOLDER_MESSAGE),
        ({"query": "a", "folder": "..\\x"}, FOLDER_MESSAGE),
        ({"query": "a", "folder": "2024\\..\\..\\x"}, FOLDER_MESSAGE),
        ({"query": "a", "folder": "C:2024"}, FOLDER_MESSAGE),
        ({"query": "a", "indexed_folder": 3}, "indexed_folder must be between 1 and 2"),
        ({"query": "a", "limit": 51}, "limit must be between 1 and 50"),
        ({"query": "a", "limit": 0}, "limit must be between 1 and 50"),
        ({"query": "a", "page": 10001}, "page must be between 1 and 10000"),
        ({"query": "a", "zz": 1}, "unknown argument: zz"),
        ({"query": "a", "type": "xlsx"}, "type must be one of: pdf, docx, doc"),
        (
            {"query": "a", "match": "fuzzy"},
            "match must be one of: all, any, phrase, prefix, contains",
        ),
    ],
)
def test_input_errors_have_plain_messages(
    index: tuple[Path, dict[str, int]], arguments: dict[str, object], message: str
) -> None:
    db, _ids = index
    result = _call(db, arguments)
    assert result.is_error
    assert result.data == {"error": message}


def test_folder_needs_no_roots_to_be_refused(index: tuple[Path, dict[str, int]]) -> None:
    db, _ids = index
    result = _call(db, {"query": "a", "folder": "2024"}, roots=())
    assert result.data == {"error": "no indexed folders are set up"}


def test_indexed_folder_needs_roots_too(index: tuple[Path, dict[str, int]]) -> None:
    db, _ids = index
    result = _call(db, {"query": "a", "indexed_folder": 1}, roots=())
    assert result.data == {"error": "no indexed folders are set up"}


def test_results_never_hold_a_drive_or_an_indexed_folder_path(
    index: tuple[Path, dict[str, int]],
) -> None:
    db, _ids = index
    results = [
        _call(db, {"query": "hop dong"}),
        _call(db, {"query": "hop dong"}, AgentAccess.TEXT),
        _call(db, {"type": "pdf"}),
        _call(db, {"type": "pdf"}, AgentAccess.TEXT),
    ]
    for result in results:
        rendered = json.dumps(result.data)
        assert "D:" not in rendered
        assert "Hoso" not in rendered
        assert "Khac" not in rendered


@pytest.mark.parametrize("query", ["Thuê Nhà", "THUE NHA", "thue nha", "Thue Nha", "thuê nha"])
def test_default_match_finds_the_words_together(
    index: tuple[Path, dict[str, int]], query: str
) -> None:
    db, _ids = index
    result = _call(db, {"query": query})
    assert not result.is_error
    assert F_HD.name in _names(result)


def test_default_match_does_not_find_words_apart(index: tuple[Path, dict[str, int]]) -> None:
    db, _ids = index  # "Hop dong thue nha": "hop" and "thue" are not next to each other
    apart = _call(db, {"query": "hop thue"})
    all_words = _call(db, {"query": "hop thue", "match": "all"})
    assert not apart.is_error
    assert apart.count == 0
    assert F_HD.name in _names(all_words)


def test_match_description_names_the_phrase_as_default() -> None:
    search = SearchService(Settings(), connect=connect_to(Path("unused.db")), packs=PACKS)
    tool = SearchDocumentsTool(search, ROOTS)
    properties = cast("dict[str, dict[str, object]]", tool.input_schema()["properties"])
    assert "phrase (default: together, in order)" in str(properties["match"]["description"])
