"""The ``get_invoices`` tool over both sources (M15-T15): parity with the CLI and the row keys.

The record set (``tests.support.invoice_record_set``) holds XML invoices, text PDFs, a scan and a
copy, and is indexed once into an app-data folder that the CLI reads too. The scan needs Tesseract,
so the module skips without it, as the other users of the set do. Expected values come from the
CLI's JSON, the ``invoices show`` JSON and the sidecar truth, never from the code under test.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any, Final, cast

import pytest
from typer.testing import CliRunner

from docsearch.agent_tools.base import DOCUMENT_CONTENT_NOTICE, ToolRegistry, ToolResult
from docsearch.agent_tools.invoices_tool import InvoicesTool
from docsearch.agent_tools.read_page_tool import ReadPageTool
from docsearch.cli.app import app
from docsearch.common.paths import DB_FILE_NAME, ENV_DATA_DIR
from docsearch.domain.agent import AgentAccess
from docsearch.domain.invoice_record import InvoiceRecordDetail
from docsearch.services.indexing import open_default_index
from docsearch.services.invoice_list import InvoiceListService
from docsearch.services.page_text import PageTextService
from tests.integration.ocr_support import skip_without_tesseract
from tests.support.cli_env import ENV_CONFIG
from tests.support.invoice_record_set import XML_NAME, RecordSet, build_record_set

PAGE: Final = 50
COMMON_KEYS: Final = frozenset(
    {
        "document_type",
        "ref",
        "source",
        "document_id",
        "file_name",
        "has_pdf",
        "to_check",
        "copies",
    }
)
XML_KEYS: Final = frozenset({"form", "serial", "number", "issue_date", "currency", "flags"})
COMMON_CONTENT: Final = (
    "settled",
    "seller",
    "seller_tax_code",
    "buyer",
    "buyer_tax_code",
    "subtotal",
    "vat",
    "total",
)
RECORD_CONTENT: Final = ("form", "serial", "number", "issue_date", "currency", "flags")
CASES: Final[dict[str, tuple[list[str], dict[str, object]]]] = {
    "all": ([], {"limit": PAGE}),
    "xml": (["--source", "xml"], {"source": "xml", "limit": PAGE}),
    "pdf": (["--source", "pdf"], {"source": "pdf", "limit": PAGE}),
    "scan": (["--source", "scan"], {"source": "scan", "limit": PAGE}),
    "needs-checking": (["--needs-checking"], {"needs_checking": True, "limit": PAGE}),
    "page-over-both": (["--limit", "3", "--offset", "3"], {"limit": 3, "page": 2}),
}


@pytest.fixture(scope="module")
def record_set(tmp_path_factory: pytest.TempPathFactory) -> RecordSet:
    skip_without_tesseract()
    return build_record_set(tmp_path_factory.mktemp("invoice_records_tool"))


@pytest.fixture(scope="module", autouse=True)
def module_env(record_set: RecordSet) -> Iterator[None]:
    """The CLI and the default index read the app-data folder of the module set."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv(ENV_DATA_DIR, str(record_set.db.parent))
        patch.delenv(ENV_CONFIG, raising=False)
        yield


@pytest.fixture(scope="module")
def registry(record_set: RecordSet) -> ToolRegistry:
    invoices = InvoiceListService(open_default_index, today=date.today, index_exists=lambda: True)
    pages = PageTextService()
    return ToolRegistry([InvoicesTool(invoices), ReadPageTool(pages, (record_set.root,))])


def _call(
    registry: ToolRegistry, arguments: dict[str, object], access: AgentAccess = AgentAccess.TEXT
) -> ToolResult:
    return registry.call("get_invoices", arguments, access)


def _rows(result: ToolResult) -> list[dict[str, Any]]:
    return cast("list[dict[str, Any]]", result.data["invoices"])


def _cli_json(*args: str) -> dict[str, Any]:
    result = CliRunner().invoke(app, ["--json", *args])
    return cast("dict[str, Any]", json.loads(result.stdout))


def _cli_list(*args: str) -> dict[str, Any]:
    """The JSON of ``docsearch invoices list`` for ``args``; no match still prints the JSON."""
    return _cli_json("invoices", "list", *args)


def _name_of(path: str | None) -> str | None:
    return None if path is None else Path(path).name


def _assert_details_keys(row: dict[str, Any]) -> None:
    expected = COMMON_KEYS | XML_KEYS if row["source"] == "xml" else COMMON_KEYS
    assert set(row) - {"content"} == expected, row["ref"]


def _assert_row_equals_cli(cli_row: dict[str, Any], tool_row: dict[str, Any]) -> None:
    assert tool_row["ref"] == cli_row["ref"]
    assert tool_row["source"] == cli_row["source"]
    _assert_details_keys(tool_row)
    assert tool_row["file_name"] == _name_of(cli_row["file"])
    assert tool_row["has_pdf"] == (cli_row["pdf"] is not None)
    assert (tool_row["document_id"] is None) == (cli_row["pdf"] is None)
    assert tool_row["to_check"] == cli_row["to_check"]
    assert tool_row["copies"] == cli_row["copies"]
    content = cast("dict[str, Any]", tool_row["content"])
    assert content["notice"] == DOCUMENT_CONTENT_NOTICE
    for key in COMMON_CONTENT:
        assert content[key] == cli_row[key], key
    if cli_row["source"] == "xml":
        for key in XML_KEYS - {"flags"}:
            assert tool_row[key] == cli_row[key], key
        assert tool_row["flags"] == cli_row["flags"]
    else:
        for key in RECORD_CONTENT:
            assert content[key] == cli_row[key], key
        assert not XML_KEYS & set(tool_row)


@pytest.mark.parametrize("name", list(CASES))
def test_every_case_finds_invoices(registry: ToolRegistry, name: str) -> None:
    """Without this, the parity check below could pass on two empty lists."""
    _, tool_args = CASES[name]
    assert _call(registry, tool_args).count > 0


@pytest.mark.parametrize("name", list(CASES))
def test_text_result_equals_the_cli_json(registry: ToolRegistry, name: str) -> None:
    cli_args, tool_args = CASES[name]
    cli = _cli_list(*cli_args)
    tool = _call(registry, tool_args)
    assert not tool.is_error
    assert tool.data["total_count"] == cli["total"]
    assert [row["ref"] for row in _rows(tool)] == [row["ref"] for row in cli["invoices"]]
    for cli_row, tool_row in zip(cli["invoices"], _rows(tool), strict=True):
        _assert_row_equals_cli(cli_row, tool_row)
    content = cast("dict[str, Any]", tool.data["content"])
    assert content["totals"] == cli["totals"]
    assert content["without_currency"] == cli["without_currency"]


def test_details_rows_have_the_common_keys_and_xml_rows_six_more(
    registry: ToolRegistry,
) -> None:
    result = _call(registry, {"limit": PAGE}, AgentAccess.DETAILS)
    assert not result.is_error
    assert result.text_returned is False
    sources = {row["source"] for row in _rows(result)}
    assert sources == {"xml", "pdf", "scan"}
    for row in _rows(result):
        _assert_details_keys(row)
        assert "content" not in row


def test_with_fields_equals_invoices_show_of_a_record(registry: ToolRegistry) -> None:
    result = _call(registry, {"limit": PAGE, "with_fields": True, "source": "pdf"})
    row = _rows(result)[0]
    cli_show = _cli_json("invoices", "show", row["ref"])
    content = cast("dict[str, Any]", row["content"])
    assert content["fields"] == cli_show["fields"]
    assert len(content["fields"]) > 0


def test_an_xml_row_never_has_fields(registry: ToolRegistry) -> None:
    result = _call(registry, {"limit": PAGE, "with_fields": True, "source": "xml"})
    assert _rows(result)
    for row in _rows(result):
        assert "fields" not in row["content"]


def test_with_fields_changes_nothing_at_details(registry: ToolRegistry) -> None:
    plain = _call(registry, {"limit": PAGE}, AgentAccess.DETAILS)
    with_fields = _call(registry, {"limit": PAGE, "with_fields": True}, AgentAccess.DETAILS)
    assert with_fields.data == plain.data


def test_a_document_id_opens_the_same_file_in_read_page(registry: ToolRegistry) -> None:
    """Every PDF or scan row opens its own file with read_page (the XML rows: next test)."""
    rows = _rows(_call(registry, {"limit": PAGE}, AgentAccess.DETAILS))
    checked = [row for row in rows if row["source"] != "xml"]
    assert checked, "no row has a document to open"
    for row in checked:
        opened = registry.call(
            "read_page", {"document_id": row["document_id"], "page": 1}, AgentAccess.TEXT
        )
        assert not opened.is_error, row["ref"]
        assert opened.data["file_name"] == row["file_name"], row["ref"]


def test_a_pdf_hidden_behind_its_xml_is_not_listed(
    registry: ToolRegistry, record_set: RecordSet
) -> None:
    rows = _rows(_call(registry, {"limit": PAGE}, AgentAccess.DETAILS))
    hidden = record_set.texts[0].name
    assert not [row for row in rows if row["source"] != "xml" and row["file_name"] == hidden]
    linked = [row for row in rows if row["source"] == "xml" and row["file_name"] == XML_NAME]
    assert len(linked) == 1
    assert linked[0]["document_id"] is None, "this XML hides its PDF without a link"


def _link_xml_to_pdf(db: Path, xml_name: str, pdf: Path) -> None:
    """Link the XML invoice named ``xml_name`` to the PDF ``pdf`` in the index ``db`` (a copy)."""
    conn = sqlite3.connect(str(db))
    try:
        conn.execute(
            "UPDATE invoices SET pdf_file_id = (SELECT id FROM files WHERE path = ?), "
            "pdf_link = 'text' WHERE file_id = (SELECT id FROM files WHERE path LIKE ?)",
            (str(pdf), f"%{xml_name}"),
        )
        conn.commit()
    finally:
        conn.close()


def test_a_linked_xml_row_opens_the_pdf_it_hides(
    record_set: RecordSet, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """On a copy of the index the XML is linked to its PDF: its document_id opens that PDF."""
    data = tmp_path / "app-data"
    data.mkdir()
    shutil.copy(record_set.db, data / DB_FILE_NAME)
    _link_xml_to_pdf(data / DB_FILE_NAME, XML_NAME, record_set.texts[0])
    monkeypatch.setenv(ENV_DATA_DIR, str(data))
    registry = _registry_now(record_set.root)
    rows = _rows(_call(registry, {"limit": PAGE}, AgentAccess.DETAILS))
    xml_row = next(row for row in rows if row["file_name"] == XML_NAME)
    assert xml_row["has_pdf"] is True
    assert xml_row["document_id"] is not None
    opened = registry.call(
        "read_page", {"document_id": xml_row["document_id"], "page": 1}, AgentAccess.TEXT
    )
    assert opened.data["file_name"] == record_set.texts[0].name
    hidden = record_set.texts[0].name
    assert not [row for row in rows if row["source"] != "xml" and row["file_name"] == hidden]


def _registry_now(root: Path) -> ToolRegistry:
    """A registry over the default index as the environment points to it now."""
    invoices = InvoiceListService(open_default_index, today=date.today, index_exists=lambda: True)
    return ToolRegistry([InvoicesTool(invoices), ReadPageTool(PageTextService(), (root,))])


class _CountingInvoices(InvoiceListService):
    """The list service with a count of the per-record reads (``show_record``)."""

    def __init__(self) -> None:
        super().__init__(open_default_index, today=date.today, index_exists=lambda: True)
        self.record_reads = 0

    def show_record(self, record_id: int) -> InvoiceRecordDetail | None:
        self.record_reads += 1
        return super().show_record(record_id)


def test_no_record_is_read_per_row_unless_with_fields_and_text(
    record_set: RecordSet,
) -> None:
    counting = _CountingInvoices()
    registry = ToolRegistry(
        [InvoicesTool(counting), ReadPageTool(PageTextService(), (record_set.root,))]
    )
    _call(registry, {"limit": PAGE}, AgentAccess.DETAILS)
    _call(registry, {"limit": PAGE, "with_fields": True}, AgentAccess.DETAILS)
    _call(registry, {"limit": PAGE}, AgentAccess.TEXT)
    assert counting.record_reads == 0
    text = _rows(_call(registry, {"limit": PAGE, "with_fields": True}, AgentAccess.TEXT))
    pdf_and_scan = [row for row in text if row["source"] != "xml"]
    assert pdf_and_scan
    assert counting.record_reads == len(pdf_and_scan)


def test_a_page_past_the_end_is_empty(registry: ToolRegistry) -> None:
    result = _call(registry, {"limit": PAGE, "page": 999})
    assert _rows(result) == []
    assert result.data["total_count"] > 0
    assert result.text_returned is False
