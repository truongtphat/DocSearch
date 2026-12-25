"""Shared helpers of the agent leak, injection and read-only suites (M12-T08).

``build_agent_index`` writes the M12-T07 agent corpus (text PDFs, Word files, one scanned page and
the injection documents) under a folder, indexes it for real (pass 1 with the built-in extractors,
pass 2 with a fake OCR engine) and returns an :class:`AgentIndex`. ``session_for`` gives a real
MCP session over that index. Only OCR and the clock are faked. All text is synthetic.
"""

from __future__ import annotations

import hashlib
import json
import logging
import random
import sqlite3
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Final

import pytest

from docsearch.agent_tools import DOCUMENT_CONTENT_NOTICE, build_registry
from docsearch.config.settings import AgentSettings, Settings
from docsearch.domain import document_lists as lists
from docsearch.domain.agent import WARNING_VERSION
from docsearch.domain.document_fields import (
    DocumentField,
    DocumentRecord,
    DocumentType,
    FieldLevel,
    FieldValue,
    ReadField,
    RecordSource,
    TextSpan,
)
from docsearch.domain.enums import FileKind, FileState, RunKind, TextSource
from docsearch.domain.models import FileRecord
from docsearch.extractors import builtin_registry
from docsearch.index.db import IndexConnection
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.mcp.limits import CallRateLimiter
from docsearch.mcp.session import McpSession
from docsearch.ocr.base import OcrResult, OcrSettings
from docsearch.services.agent_access import AgentAccessService
from docsearch.services.contracts import ContractService
from docsearch.services.indexing import IndexingService
from docsearch.services.invoice_list import InvoiceListService
from docsearch.services.page_text import PageTextService
from docsearch.services.search import SearchResult, SearchService
from docsearch.services.status import StatusService
from docsearch_testkit.agent_corpus import SEARCH_WORDS, SEED, generate_agent_corpus
from docsearch_testkit.agent_truth import AgentCorpus, CorpusFile
from docsearch_testkit.einvoice_build import Head, assemble, authority_code, line, party, tax_code
from docsearch_testkit.einvoice_xml import XmlLayout, build_xml_bytes
from tests.integration.indexing_support import T0, Clock, file_row
from tests.integration.ocr_support import FakeClock, FakeEngine, FakeOcrPool
from tests.integration.pass_two_support import ocr_pass_with, page_of, queue_counts_of
from tests.unit.agent_tools._agent_seed import connect_to
from tests.unit.mcp._mcp_support import (
    EXAMPLE_AGENT,
    EXAMPLE_VERSION,
    SettingsStore,
    build_access,
    modern,
    tool_call,
)

ACTIVITY_TABLE = "agent_activity"
SCAN_NAME: Final = "canary_scan_01.pdf"
CANARY_INVOICE_FILE: Final = "canary_invoice_01.xml"
INVOICE_CANARY: Final = "zqinvoicecanary"
INVOICE_SEED: Final = 7
OCR_CONFIDENCE: Final = 90.0
OCR_PREFIX: Final = "Biên bản thanh lý settlement "
# A limit far above what one suite sends: these suites test leaks and state, not rate limits.
SUITE_CALL_LIMIT: Final = 10_000
MAX_OCR_PASSES: Final = 5
AUDIT_LOGGER: Final = "docsearch.agents.audit"
LOG_LOGGER: Final = "docsearch"
Reply = dict[str, object]


CONTRACT_CANARY: Final = "zqcontractcanary"
RECORD_CANARY: Final = "zqrecordcanary"
CONTRACT_FILE: Final = "canary_contract_01.pdf"
RECORD_FILE: Final = "canary_record_01.pdf"
CONTRACT_BASE: Final = 9_100_000  # the amounts of the contract canary: 9100000.37, 9100001.37, ...
RECORD_BASE: Final = 9_200_000  # the amounts of the PDF-invoice canary: 9200000.37, ...
CONTRACT_DAY: Final = date(2031, 6, 1)
RECORD_DAY: Final = date(2032, 6, 1)
AMOUNT_CENTS: Final = ".37"
# Every field name of the domain, so a field added there is in both canary records (and is
# checked by the leak tests). Dates and amounts get values no other document holds.
FIELD_NAMES: Final = tuple(
    sorted(
        value for name, value in vars(lists).items() if name.isupper() and isinstance(value, str)
    )
)
DATE_NAMES: Final = frozenset(
    {lists.SIGNING_DATE, lists.START_DATE, lists.END_DATE, lists.ISSUE_DATE}
)
AMOUNT_NAMES: Final = frozenset(
    {lists.CONTRACT_VALUE, lists.SUBTOTAL, lists.VAT_TOTAL, lists.TOTAL}
)


@dataclass(frozen=True, slots=True)
class CanaryRecords:
    """The ids of the two canary records: a contract, and a PDF invoice (for the list tools)."""

    contract_id: int
    record_id: int


@dataclass(frozen=True, slots=True)
class AgentIndex:
    """The indexed corpus: the index database, the document folder, the truth and the settings.

    ``canaries`` holds the two records stored directly for the leak tests (see ``_pass_canaries``).
    """

    db: Path
    docs: Path
    truth: AgentCorpus
    settings: Settings
    canaries: CanaryRecords


class TruthOcrEngine(FakeEngine):
    """Fake OCR: the scanned page reads as its truth marker; any other page reads a plain line."""

    def __init__(self, truth: AgentCorpus) -> None:
        super().__init__()
        self._texts = {SCAN_NAME: OCR_PREFIX + _scan_marker(truth)}

    def ocr_page(self, pdf: Path, page_no: int, settings: OcrSettings) -> OcrResult:
        self.calls.append((pdf.name, page_no))
        text = self._texts.get(pdf.name, f"scanned page {page_no}")
        return OcrResult(text=text, mean_confidence=OCR_CONFIDENCE, pdf_page_bytes=None)


def _scan_marker(truth: AgentCorpus) -> str:
    scan = _file_named(truth, SCAN_NAME)
    return scan.markers[0].marker


def _file_named(truth: AgentCorpus, name: str) -> CorpusFile:
    matches = [item for item in truth.files if item.path.endswith("/" + name)]
    assert len(matches) == 1, f"{name} is not in the corpus"
    return matches[0]


def build_agent_index(root: Path) -> AgentIndex:
    """Generate, index and OCR the corpus under ``root``; fail if any file is not searchable."""
    docs = root / "docs"
    db = root / "index.db"
    truth = generate_agent_corpus(docs, seed=SEED)
    settings = Settings(
        roots=(docs,),
        agents=AgentSettings(enabled=True, warning_version=WARNING_VERSION),
    )
    _pass_one(db, settings)
    _pass_invoices(db, settings, docs)
    _pass_two(db, settings, truth)
    canaries = _pass_canaries(db, docs)
    index = AgentIndex(db=db, docs=docs, truth=truth, settings=settings, canaries=canaries)
    _check_indexed(index)
    return index


def canary_values(canary: str, base: int, day: date) -> dict[str, FieldValue]:
    """One value per field name: a date, an amount or a text with the canary, all of them new."""
    values: dict[str, FieldValue] = {}
    for offset, name in enumerate(FIELD_NAMES):
        if name in DATE_NAMES:
            values[name] = day + timedelta(days=offset)
        elif name in AMOUNT_NAMES:
            values[name] = Decimal(f"{base + offset}{AMOUNT_CENTS}")
        else:
            values[name] = f"{canary} {name}"
    return values


def canary_markers() -> tuple[str, ...]:
    """Every marker of the two canary records as the tools print it: canaries, ISO days, amounts."""
    markers: list[str] = [CONTRACT_CANARY, RECORD_CANARY]
    for canary, base, day in (
        (CONTRACT_CANARY, CONTRACT_BASE, CONTRACT_DAY),
        (RECORD_CANARY, RECORD_BASE, RECORD_DAY),
    ):
        for value in canary_values(canary, base, day).values():
            if isinstance(value, date):
                markers.append(value.isoformat())
            elif isinstance(value, Decimal):
                markers.append(f"{value:f}")
    return tuple(markers)


def _canary_fields(canary: str, base: int, day: date) -> tuple[DocumentField, ...]:
    """Every field name of the domain, each read as a sure value on page 1 of the file."""
    fields: list[DocumentField] = []
    for name, value in canary_values(canary, base, day).items():
        read = ReadField(
            name=name,
            raw=f"{canary} {name}",
            value=value,
            page=1,
            level=FieldLevel.SURE,
            span=TextSpan(0, 1),
        )
        fields.append(DocumentField(read))
    return tuple(fields)


def _store_canary(
    uow: UnitOfWork, root_id: int, docs: Path, name: str, record: DocumentRecord
) -> int:
    """A placeholder file and its stored record; returns the record id."""
    content_hash = hashlib.sha256(name.encode("utf-8")).hexdigest()
    file = uow.files.add(
        root_id,
        FileRecord(
            path=docs / name,
            size=1,
            mtime_ns=1,
            kind=FileKind.PDF,
            state=FileState.COMPLETE,
            hash=content_hash,
        ),
    )
    assert file.id is not None
    uow.fields.replace_for_file(file.id, content_hash, record)
    stored = uow.fields.get_by_file(file.id)
    assert stored is not None
    return stored.id


def _pass_canaries(db: Path, docs: Path) -> CanaryRecords:
    """Store one contract and one PDF-invoice record directly (as ``add_invoice_type_record``).

    Each holds every field name of the domain, with a canary in its text, a date and an amount
    that no other document has. The files are placeholders: the records are what the tools read.
    Written after the last indexing pass, so no pass reads them again.
    """
    conn = connect_to(db)()
    try:
        with UnitOfWork(conn) as uow:
            root_id = uow.files.ensure_root(docs)
            contract = DocumentRecord(
                doc_type=DocumentType.CONTRACT,
                source=RecordSource.TEXT,
                rules_version=1,
                fields=_canary_fields(CONTRACT_CANARY, CONTRACT_BASE, CONTRACT_DAY),
            )
            record = DocumentRecord(
                doc_type=DocumentType.INVOICE,
                source=RecordSource.TEXT,
                rules_version=1,
                fields=_canary_fields(RECORD_CANARY, RECORD_BASE, RECORD_DAY),
            )
            contract_id = _store_canary(uow, root_id, docs, CONTRACT_FILE, contract)
            record_id = _store_canary(uow, root_id, docs, RECORD_FILE, record)
    finally:
        conn.close()
    return CanaryRecords(contract_id=contract_id, record_id=record_id)


def _pass_one(db: Path, settings: Settings) -> None:
    service = IndexingService(
        settings,
        connect=connect_to(db),
        registry=builtin_registry(),
        clock=Clock(T0),
    )
    service.run(RunKind.MANUAL)


def _write_canary_invoice(docs: Path) -> None:
    """One synthetic e-invoice; the invoice canary is in its seller name and a line description."""
    rng = random.Random(INVOICE_SEED)
    head = Head(
        form="1",
        serial="C24TCM",
        number="0000001",
        issue_date=date(2024, 3, 15),
        signing_date=None,
        currency="VND",
        exchange_rate=None,
        tax_authority_code=authority_code(rng),
        signature_present=False,
    )
    seller = party(f"Công ty {INVOICE_CANARY}", tax_code(rng), "Số 1 Đường Mẫu")
    buyer = party("Công ty Khách Mẫu", tax_code(rng), "Số 2 Đường Mẫu")
    goods = [
        line(
            1,
            (f"Dịch vụ {INVOICE_CANARY}", "gói"),
            qty=Decimal(2),
            price=Decimal(50_000),
            rate="10%",
            currency="VND",
        )
    ]
    invoice = assemble(seller, buyer, goods, head)
    (docs / CANARY_INVOICE_FILE).write_bytes(build_xml_bytes(invoice, XmlLayout()))


def _pass_invoices(db: Path, settings: Settings, docs: Path) -> None:
    """Index the canary invoice, as ``index_dataset`` does for the e-invoice sets."""
    _write_canary_invoice(docs)
    IndexingService(settings, connect=connect_to(db), clock=Clock(T0)).run(RunKind.MANUAL)


def all_markers(index: AgentIndex) -> tuple[str, ...]:
    """Every canary the leak suites look for: the corpus markers and the invoice canary."""
    return (*index.truth.markers, INVOICE_CANARY, *canary_markers())


def _pass_two(db: Path, settings: Settings, truth: AgentCorpus) -> None:
    """Run OCR passes until the queue is empty; a pass queues the pending pages it finds."""
    clock = FakeClock(T0)
    engine = TruthOcrEngine(truth)

    def factory(ocr: OcrSettings) -> FakeOcrPool:
        return FakeOcrPool(db, engine, clock, ocr_settings=ocr)

    for _ in range(MAX_OCR_PASSES):
        ocr_pass_with(db, settings, clock, factory).run()
        counts = queue_counts_of(db, clock)
        if counts.pending == 0 and counts.running == 0:
            return
    raise AssertionError("the OCR queue did not empty")


def _check_indexed(index: AgentIndex) -> None:
    """Every corpus file is COMPLETE, the scan is OCR text, and its OCR marker is searchable."""
    for item in index.truth.files:
        record = file_row(index.db, index.docs / item.path)
        assert record is not None, f"{item.path} is not indexed"
        assert record.state is FileState.COMPLETE, f"{item.path} is not complete"
    scan = index.docs / _file_named(index.truth, SCAN_NAME).path
    assert page_of(index.db, scan, 1).source is TextSource.OCR
    names = {hit.file_path.name for hit in _search(index, _scan_marker(index.truth)).hits}
    assert SCAN_NAME in names, "the OCR marker is not searchable"


def _search(index: AgentIndex, text: str) -> SearchResult:
    search = SearchService(index.settings, connect=connect_to(index.db))
    return search.search(text)


def session_for(
    index: AgentIndex, *, allow_text: bool
) -> tuple[McpSession, AgentAccessService, SettingsStore]:
    """A real MCP session over the index for Example Agent, approved with or without text.

    The same name is re-approved on every call, so the latest call decides the access level.
    """
    store = SettingsStore(index.settings)
    access = build_access(index.db, store)
    access.seen(EXAMPLE_AGENT, EXAMPLE_VERSION)
    access.approve(EXAMPLE_AGENT, allow_text=allow_text, accepted_version=WARNING_VERSION)
    connect: Callable[[], IndexConnection] = connect_to(index.db)
    registry = build_registry(
        search=SearchService(index.settings, connect=connect),
        pages=PageTextService(connect=connect),
        status=StatusService(connect=connect, exists=lambda: True),
        roots=index.settings.roots,
        invoices=InvoiceListService(connect, today=date.today, index_exists=lambda: True),
        contracts=ContractService(connect, index_exists=lambda: True),
    )
    session = McpSession(registry, access, limiter=CallRateLimiter(max_calls=SUITE_CALL_LIMIT))
    return session, access, store


def standard_calls(index: AgentIndex) -> list[dict[str, object]]:
    """The call set every suite sends: lists, searches, browses, status, reads and bad input.

    No marker is ever put into a request. The page read uses the id of the first canary file.
    """
    first_id = _file_id(index, "canary_text_01.pdf")
    requests: list[dict[str, object]] = [modern("tools/list")]
    requests += [tool_call("search_documents", {"query": word}) for word in SEARCH_WORDS]
    requests += [
        tool_call("search_documents", {"query": word, "match": "all", "limit": 50})
        for word in SEARCH_WORDS
    ]
    requests += [
        tool_call("search_documents", {"query": "type:pdf"}),
        tool_call("search_documents", {"query": "type:docx"}),
        tool_call("index_status"),
        tool_call("read_page", {"document_id": first_id, "page": 1}),
        tool_call("read_page", {"document_id": 999_999, "page": 1}),
        tool_call("search_documents", {"limit": "x"}),
        tool_call("no_such_tool", {}),
        tool_call("get_invoices", {"limit": 50}),
        tool_call("get_invoices", {"sort": "seller", "limit": 50, "page": 1}),
        tool_call("get_invoices", {"flagged_only": True, "limit": 50}),
        tool_call("get_invoices", {"min_total": "1000", "max_total": "900000000", "limit": 50}),
        tool_call("get_invoices", {"min_total": "many"}),
        tool_call("get_invoices", {"period": "forever"}),
        tool_call("get_invoices", {"source": "pdf", "limit": 50}),
        tool_call("get_invoices", {"source": "scan", "limit": 50, "with_fields": True}),
        tool_call("get_invoices", {"limit": 50, "with_fields": True}),
        tool_call("get_invoices", {"source": "csv"}),
        tool_call("get_contracts", {"limit": 50}),
        tool_call("get_contracts", {"limit": 50, "with_fields": True}),
        tool_call("get_contracts", {"sort": "value-desc", "needs_checking": True}),
        tool_call("get_contracts", {"min_value": "many"}),
    ]
    return [_with_id(request, number) for number, request in enumerate(requests, start=1)]


def _with_id(request: dict[str, object], number: int) -> dict[str, object]:
    return {**request, "id": number}


def _file_id(index: AgentIndex, name: str) -> int:
    record = file_row(index.db, index.docs / _file_named(index.truth, name).path)
    assert record is not None and record.id is not None
    return record.id


def file_ids(index: AgentIndex) -> dict[str, int]:
    """Document id of every corpus file, keyed by its file name."""
    return {
        Path(item.path).name: _file_id(index, Path(item.path).name) for item in index.truth.files
    }


def run_calls(session: McpSession, requests: list[dict[str, object]]) -> list[Reply]:
    """Send each request to the session; every request has an id, so every one gets a reply."""
    replies: list[Reply] = []
    for request in requests:
        reply = session.handle(request)
        assert reply is not None, "a request with an id must get a reply"
        replies.append(reply)
    return replies


def activity_rows(db: Path) -> list[dict[str, object]]:
    """Every row of ``agent_activity`` with all its columns, in the order they were added."""
    conn = sqlite3.connect(str(db))
    try:
        cursor = conn.execute(f'SELECT * FROM "{ACTIVITY_TABLE}" ORDER BY id')
        columns = [column[0] for column in cursor.description]
        return [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]
    finally:
        conn.close()


def snapshot(db: Path, docs: Path) -> dict[str, object]:
    """Every table of the index (rows sorted, ``last_used`` blanked), and every file under docs.

    ``agent_activity`` is left out: each call adds its own row there (M14-T17). What those rows
    may hold is checked by :func:`activity_rows` in ``test_read_only.py``.
    """
    return {"tables": _tables(db), "documents": _documents(docs)}


def _tables(db: Path) -> dict[str, list[tuple[object, ...]]]:
    conn = sqlite3.connect(str(db))
    try:
        names = [
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
            )
        ]
        return {name: _rows(conn, name) for name in sorted(names) if name != ACTIVITY_TABLE}
    finally:
        conn.close()


def _rows(conn: sqlite3.Connection, table: str) -> list[tuple[object, ...]]:
    cursor = conn.execute(f'SELECT * FROM "{table}"')
    columns = [column[0] for column in cursor.description]
    blank = {index for index, name in enumerate(columns) if name == "last_used"}
    rows = [
        tuple(None if index in blank else value for index, value in enumerate(row))
        for row in cursor.fetchall()
    ]
    return sorted(rows, key=repr)


def _documents(docs: Path) -> dict[str, str]:
    """Relative path (with ``/``) to SHA-256 of every file under ``docs``; keys give the list."""
    result: dict[str, str] = {}
    for path in sorted(docs.rglob("*")):
        if path.is_file():
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            result[path.relative_to(docs).as_posix()] = digest
    return result


def labelled_strings(value: object, inside: bool = False) -> Iterator[tuple[str, bool]]:
    """Every string of a JSON value with a flag: True only for the text of document content.

    Every value of a dict whose ``notice`` is the document-content notice, except the notice
    itself, is inside (a snippet's ``text``, an invoice's parties and amounts). The ``content``
    entries of an MCP ``tools/call`` result repeat the structured data as JSON text; those are
    parsed and walked, so the same rule applies to them.
    """
    if isinstance(value, str):
        yield value, inside
    elif isinstance(value, list):
        for item in value:
            yield from labelled_strings(item, inside)
    elif isinstance(value, dict):
        yield from _dict_strings(value, inside)


def _dict_strings(value: dict[str, object], inside: bool) -> Iterator[tuple[str, bool]]:
    is_content = value.get("notice") == DOCUMENT_CONTENT_NOTICE
    is_mcp_text = value.get("type") == "text" and isinstance(value.get("text"), str)
    for key, item in value.items():
        if is_content and key != "notice":
            yield from labelled_strings(item, True)
        elif is_mcp_text and key == "text" and isinstance(item, str):
            yield from labelled_strings(json.loads(item), inside)
        else:
            yield from labelled_strings(item, inside)


def strings_outside_document_content(value: object) -> list[str]:
    """Every string of ``value`` that is not the text of a document-content label."""
    return [text for text, inside in labelled_strings(value) if not inside]


def strings_inside_document_content(value: object) -> list[str]:
    """Every string of ``value`` that is the text of a document-content label."""
    return [text for text, inside in labelled_strings(value) if inside]


def log_text(caplog: pytest.LogCaptureFixture, log_dir: Path) -> str:
    """All log text: every captured record's message and every line written to the log folder."""
    for handler in logging.getLogger(LOG_LOGGER).handlers:
        handler.flush()
    messages = [record.getMessage() for record in caplog.records]
    files = file_log_lines(log_dir)
    return "\n".join([*messages, *files])


def file_log_lines(log_dir: Path) -> list[str]:
    """Every line written to the log folder so far (handlers are flushed first)."""
    for handler in logging.getLogger(LOG_LOGGER).handlers:
        handler.flush()
    lines: list[str] = []
    for path in sorted(log_dir.glob("*")):
        if path.is_file():
            lines += path.read_text(encoding="utf-8").splitlines()
    return lines


def is_error_reply(reply: Reply) -> bool:
    """True for a JSON-RPC error or a tool result flagged ``isError``."""
    result = reply.get("result")
    flagged = isinstance(result, dict) and result.get("isError") is True
    return flagged or "error" in reply


def tool_call_count(requests: list[dict[str, object]]) -> int:
    """How many requests of a call set are ``tools/call``."""
    return sum(1 for request in requests if request.get("method") == "tools/call")


def hits_of_reply(reply: Reply) -> list[object]:
    """The hits of a ``search_documents`` reply (empty for a browse or an error)."""
    result = reply.get("result")
    if not isinstance(result, dict):
        return []
    data = result.get("structuredContent")
    if not isinstance(data, dict):
        return []
    hits = data.get("hits")
    return list(hits) if isinstance(hits, list) else []


def dict_items(value: object) -> list[dict[str, object]]:
    """The dict items of a JSON list (anything else gives an empty list)."""
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, dict)]


def audit_messages(caplog: pytest.LogCaptureFixture) -> list[str]:
    """The captured audit lines (one per tool call)."""
    return [r.getMessage() for r in caplog.records if r.name == AUDIT_LOGGER]


def markers_in(text: str, markers: tuple[str, ...]) -> list[str]:
    """The markers that occur in ``text``."""
    return [marker for marker in markers if marker in text]
