"""read_page: text access only, the 8,000-character cap, errors through the registry (M12-T02)."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from docsearch.agent_tools import build_registry
from docsearch.agent_tools.base import DOCUMENT_CONTENT_NOTICE, ToolInputError, ToolRegistry
from docsearch.agent_tools.read_page_tool import MAX_PAGE_CHARS, ReadPageTool
from docsearch.config.settings import Settings
from docsearch.domain.agent import AgentAccess
from docsearch.domain.enums import FileKind
from docsearch.index.migrate import open_migrated_index
from docsearch.services.contracts import ContractService
from docsearch.services.invoice_list import InvoiceListService
from docsearch.services.page_text import PageTextService
from docsearch.services.search import SearchService
from docsearch.services.status import StatusService
from tests.unit.agent_tools._agent_seed import PACKS, ROOTS, connect_to, seed_index
from tests.unit.search._index_seed import add_file, local_ns, make_page

HOSO = Path("D:\\Hoso")
LONG_TEXT = "b" * 9000


@pytest.fixture
def index(tmp_path: Path) -> tuple[Path, dict[str, int]]:
    """The synthetic index, plus one file whose page is longer than the cap."""
    ids = seed_index(tmp_path)
    conn = open_migrated_index(tmp_path / "index.db")
    ids["long"] = add_file(
        conn,
        Path("D:\\Hoso\\2021\\dai.pdf"),
        kind=FileKind.PDF,
        mtime_ns=local_ns(2021, 1, 1),
        pages=[make_page(1, LONG_TEXT)],
        root=HOSO,
    )
    conn.close()
    return tmp_path / "index.db", ids


def _registry(db: Path) -> ToolRegistry:
    pages = PageTextService(connect=connect_to(db))
    return ToolRegistry([ReadPageTool(pages, ROOTS)])


def test_text_access_reads_the_page_with_its_notice(
    index: tuple[Path, dict[str, int]],
) -> None:
    db, ids = index
    result = _registry(db).call(
        "read_page", {"document_id": ids["hd"], "page": 1}, AgentAccess.TEXT
    )
    assert not result.is_error
    assert result.data == {
        "document_id": ids["hd"],
        "file_name": "HD_mau.pdf",
        "indexed_folder": 1,
        "folder": "2024\\Hop dong",
        "kind": "pdf",
        "page": 1,
        "page_count": 2,
        "source": "text",
        "ocr_confidence": None,
        "content": {
            "notice": DOCUMENT_CONTENT_NOTICE,
            "text": "Hop dong thue nha mau",
            "truncated": False,
        },
    }
    assert (result.count, result.text_returned) == (1, True)


def test_a_page_longer_than_the_cap_is_cut_and_flagged(
    index: tuple[Path, dict[str, int]],
) -> None:
    db, ids = index
    result = _registry(db).call(
        "read_page", {"document_id": ids["long"], "page": 1}, AgentAccess.TEXT
    )
    content = result.data["content"]
    assert isinstance(content, dict)
    assert MAX_PAGE_CHARS == 8000
    assert len(str(content["text"])) == 8000
    assert content["truncated"] is True


def test_details_cannot_call_read_page(index: tuple[Path, dict[str, int]]) -> None:
    db, ids = index
    result = _registry(db).call(
        "read_page", {"document_id": ids["hd"], "page": 1}, AgentAccess.DETAILS
    )
    assert result.is_error
    assert result.data == {"error": "unknown tool: read_page"}
    assert result.text_returned is False


def test_the_tool_refuses_details_when_run_directly(index: tuple[Path, dict[str, int]]) -> None:
    db, ids = index
    tool = ReadPageTool(PageTextService(connect=connect_to(db)), ROOTS)
    with pytest.raises(ToolInputError) as raised:
        tool.run({"document_id": ids["hd"], "page": 1}, AgentAccess.DETAILS)
    assert raised.value.message == "unknown tool: read_page"


def test_read_page_is_listed_only_for_text_access(index: tuple[Path, dict[str, int]]) -> None:
    db, _ids = index
    registry = build_registry(
        search=SearchService(Settings(), connect=connect_to(db), packs=PACKS),
        pages=PageTextService(connect=connect_to(db)),
        status=StatusService(connect=connect_to(db), exists=lambda: True),
        roots=ROOTS,
        invoices=InvoiceListService(connect_to(db), today=date.today, index_exists=lambda: True),
        contracts=ContractService(connect_to(db), index_exists=lambda: True),
    )
    details = [tool.name for tool in registry.listed(AgentAccess.DETAILS)]
    text = [tool.name for tool in registry.listed(AgentAccess.TEXT)]
    assert details == ["search_documents", "index_status", "get_invoices", "get_contracts"]
    assert text == [
        "search_documents",
        "read_page",
        "index_status",
        "get_invoices",
        "get_contracts",
    ]


def test_a_missing_page_is_an_error_result(index: tuple[Path, dict[str, int]]) -> None:
    db, ids = index
    result = _registry(db).call(
        "read_page", {"document_id": ids["hd"], "page": 9}, AgentAccess.TEXT
    )
    assert result.is_error
    assert result.data == {"error": f"no document {ids['hd']} page 9 in the index"}
    assert (result.count, result.text_returned) == (0, False)


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        ({"document_id": 1}, "missing argument: page"),
        ({"document_id": 0, "page": 1}, "document_id must be between 1 and 2147483647"),
        ({"document_id": True, "page": 1}, "document_id must be a whole number"),
        ({"document_id": 1, "page": 10001}, "page must be between 1 and 10000"),
    ],
)
def test_bad_arguments_have_plain_messages(
    index: tuple[Path, dict[str, int]], arguments: dict[str, object], message: str
) -> None:
    db, _ids = index
    result = _registry(db).call("read_page", arguments, AgentAccess.TEXT)
    assert result.data == {"error": message}
