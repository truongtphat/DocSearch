"""``docsearch invoices`` and ``fields`` on both sources (M15-T14): refs, sources, records, answers.

One shared index (read-only tests) holds the synthetic XML set, a PDF record hidden behind an XML
invoice, a PDF record of its own, a PDF linked to an XML invoice with no record, a copy of it in
another folder, and a contract. Every test that answers a field gets a fresh index with its own
record (``check_ref``), so the tests do not depend on their order. The expectations come from the
stored values and the fixtures, never from the command under test. Every invoice is invented; the
tax codes fail the official checksum.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from docsearch.cli.app import app
from docsearch.cli.output import ExitCode
from docsearch.common.paths import ENV_DATA_DIR
from docsearch.domain.document_fields import DocumentRecord, FieldLevel
from docsearch.domain.enums import FileKind, FileState
from docsearch.domain.models import FileRecord
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.services.indexing import open_default_index
from tests.support.cli_env import ENV_CONFIG
from tests.support.contract_index import index_contracts
from tests.support.invoice_index import index_dataset
from tests.unit.cli.test_cli_json_schema import assert_shape
from tests.unit.index.field_support import store
from tests.unit.index.invoice_list_support import (
    TAX_A,
    TAX_C,
    invoice_record,
    pdf_invoice,
    xml_invoice,
)

HIDDEN_SERIAL = "H24XYZ"
HIDDEN_NUMBER = "77"
HIDDEN_TOTAL = Decimal("4321")
TODAY = date(2026, 6, 1)
CONTENT_LINKED = "hash-linked"


@pytest.fixture(scope="module", autouse=True)
def isolated_data_dir(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    """The app-data folder of this module: it holds the indexed sets and the records."""
    data_dir = tmp_path_factory.mktemp("cli_records") / "app-data"
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv(ENV_DATA_DIR, str(data_dir))
        patch.delenv(ENV_CONFIG, raising=False)
        yield data_dir


def _pdf_file(conn: sqlite3.Connection, path: Path, digest: str) -> int:
    """A PDF file row at an absolute ``path`` with ``digest``; returns its id."""
    with UnitOfWork(conn) as uow:
        root_id = uow.files.ensure_root(path.parent)
        file = uow.files.add(
            root_id,
            FileRecord(
                path=path,
                size=1,
                mtime_ns=1,
                kind=FileKind.PDF,
                state=FileState.COMPLETE,
                hash=digest,
            ),
        )
    if file.id is None:
        raise AssertionError("the file row has no id")
    return file.id


def _pdf_at(conn: sqlite3.Connection, path: Path, record: DocumentRecord) -> None:
    """A PDF file at an absolute ``path`` with its invoice record, as the indexer stores them."""
    digest = f"hash-{path.name}"
    store(conn, _pdf_file(conn, path, digest), digest, record)


def _add_own_record(folder: Path, serial: str, number: str) -> None:
    """A PDF of its own in the open index, with an amount to check (``own.pdf`` in ``folder``)."""
    conn = open_default_index()
    try:
        _pdf_at(
            conn,
            folder / "own.pdf",
            invoice_record(
                serial=serial,
                number=number,
                seller_tax=TAX_C,
                total=Decimal("250"),
                levels={"total": FieldLevel.CHECK},
            ),
        )
    finally:
        conn.close()


def _add_pdf_records(ids: dict[str, int], folder: Path) -> None:
    """A hidden XML invoice with its PDF, a linked PDF with no record, and a copy of it."""
    conn = open_default_index()
    try:
        ids["xml_hidden"] = xml_invoice(
            conn,
            "hidden.xml",
            serial=HIDDEN_SERIAL,
            number=HIDDEN_NUMBER,
            seller_tax=TAX_A,
            total=str(HIDDEN_TOTAL),
            day=TODAY,
        )
        pdf_invoice(
            conn,
            "hidden.pdf",
            invoice_record(
                serial=HIDDEN_SERIAL,
                number=HIDDEN_NUMBER,
                seller_tax=TAX_A,
                total=HIDDEN_TOTAL,
                day=TODAY,
            ),
        )
        linked = _pdf_file(conn, folder / "linked.pdf", CONTENT_LINKED)
        ids["xml_linked"] = xml_invoice(
            conn,
            "linked.xml",
            serial="L24ONE",
            number="8",
            seller_tax=TAX_A,
            total="200",
            day=TODAY,
            pdf_file_id=linked,
        )
        _pdf_file(conn, folder / "other" / "linked-copy.pdf", CONTENT_LINKED)
    finally:
        conn.close()
    _add_own_record(folder, "O24ABC", "5")


def _record_ids() -> dict[str, int]:
    """Record ids of the invoice records by file name, and the id of the first contract."""
    conn = open_default_index()
    try:
        rows = conn.execute(
            "SELECT f.path, r.id, r.doc_type FROM document_records r "
            "JOIN files f ON f.id = r.file_id"
        ).fetchall()
    finally:
        conn.close()
    found: dict[str, int] = {}
    for path, record_id, doc_type in rows:
        if doc_type == "invoice":
            found[f"pdf:{Path(str(path)).name}"] = int(record_id)
        elif doc_type == "contract":
            found.setdefault("contract", int(record_id))
    return found


@pytest.fixture(scope="module")
def pdf_folder(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The folder of the PDFs of the shared index (absolute paths, as the indexer stores them)."""
    return tmp_path_factory.mktemp("cli_records_pdf")


@pytest.fixture(scope="module")
def records(tmp_path_factory: pytest.TempPathFactory, pdf_folder: Path) -> dict[str, int]:
    """Indexes the XML set and a contract, adds the PDF records; returns the ids by name."""
    index_dataset(tmp_path_factory.mktemp("cli_records_xml") / "docs", open_default_index)
    index_contracts(tmp_path_factory.mktemp("cli_records_contracts"), open_default_index)
    ids: dict[str, int] = {}
    _add_pdf_records(ids, pdf_folder)
    ids.update(_record_ids())
    return ids


@pytest.fixture
def check_ref(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    """A fresh index with one PDF record that has an amount to check; returns its ref (``rN``)."""
    monkeypatch.setenv(ENV_DATA_DIR, str(tmp_path / "app-data"))
    _add_own_record(tmp_path / "docs", "O24ABC", "5")
    return f"r{_record_ids()['pdf:own.pdf']}"


@pytest.fixture(scope="module")
def runner() -> CliRunner:
    return CliRunner()


def _json(runner: CliRunner, *args: str) -> tuple[dict[str, Any], int]:
    result = runner.invoke(app, ["--json", *args])
    payload: dict[str, Any] = json.loads(result.stdout)
    return payload, result.exit_code


def _row(payload: dict[str, Any], ref: str) -> dict[str, Any]:
    """The listed row of ``ref`` in a list payload."""
    return next(item for item in payload["invoices"] if item["ref"] == ref)


def _one_line_refusal(result: Any) -> None:
    """A refused command: exit 2, nothing on stdout, one plain line on stderr, no traceback."""
    assert result.exit_code == ExitCode.USAGE
    assert result.stdout == ""
    assert result.stderr.count("\n") == 1
    assert "Traceback" not in result.stderr


def test_source_xml_lists_the_xml_invoices_only(runner: CliRunner, records: dict[str, int]) -> None:
    payload, code = _json(runner, "invoices", "list", "--source", "xml", "--limit", "1000")

    assert code == ExitCode.OK
    assert {row["source"] for row in payload["invoices"]} == {"xml"}
    assert payload["query"]["sources"] == ["xml"]


def test_each_source_and_the_mix_are_listed_with_their_refs(
    runner: CliRunner, records: dict[str, int]
) -> None:
    mixed, _ = _json(runner, "invoices", "list", "--limit", "1000")
    refs = {row["ref"] for row in mixed["invoices"]}

    own_ref = f"r{records['pdf:own.pdf']}"
    assert own_ref in refs
    assert str(records["xml_hidden"]) in refs
    assert f"r{records['pdf:hidden.pdf']}" not in refs, "a PDF hidden by its XML is listed once"
    pdf_only, _ = _json(runner, "invoices", "list", "--source", "pdf", "--limit", "1000")
    assert {row["source"] for row in pdf_only["invoices"]} == {"pdf"}


def test_needs_checking_lists_only_records_with_an_open_field(
    runner: CliRunner, records: dict[str, int]
) -> None:
    payload, _ = _json(runner, "invoices", "list", "--needs-checking", "--limit", "1000")

    assert [row["ref"] for row in payload["invoices"]] == [f"r{records['pdf:own.pdf']}"]
    row = payload["invoices"][0]
    assert row["settled"] is False
    assert row["to_check"] >= 1


def test_the_text_list_marks_the_open_amount_and_counts_it_beside_the_totals(
    runner: CliRunner, records: dict[str, int]
) -> None:
    result = runner.invoke(app, ["invoices", "list", "--source", "pdf", "--limit", "1000"])

    assert result.exit_code == ExitCode.OK
    assert "? = not settled yet" in result.stdout
    assert "1 to check (not added)" in result.stdout
    assert "Source" in result.stdout.splitlines()[0]


def test_the_json_keys_match_the_doc_for_both_sources(
    runner: CliRunner, records: dict[str, int]
) -> None:
    payload, _ = _json(runner, "invoices", "list", "--limit", "1000")

    assert payload["schema_version"] == 2
    assert_shape(payload, "Invoices: list")
    assert_shape(payload["query"], "Invoice query")
    for row in payload["invoices"]:
        assert_shape(row, "Invoice row")
    for line in payload["totals"]:
        assert_shape(line, "Invoice totals")


def test_show_by_ref_gives_the_record_with_its_fields(
    runner: CliRunner, records: dict[str, int]
) -> None:
    ref = f"r{records['pdf:own.pdf']}"

    result = runner.invoke(app, ["invoices", "show", ref])
    payload, code = _json(runner, "invoices", "show", ref)

    assert result.exit_code == ExitCode.OK
    assert result.stdout.startswith(f"Invoice {ref} (pdf)")
    assert "Fields:" in result.stdout
    assert code == ExitCode.OK
    assert_shape(payload, "Invoice row", {"fields": "array", "copy_files": "array"})


def test_show_by_path_in_another_case_gives_the_same_record(
    runner: CliRunner, records: dict[str, int]
) -> None:
    by_ref, _ = _json(runner, "invoices", "show", f"r{records['pdf:own.pdf']}")

    by_path, code = _json(runner, "invoices", "show", str(by_ref["file"]).upper())

    assert code == ExitCode.OK
    assert by_path == by_ref


def test_a_pdf_hidden_behind_its_xml_shows_the_xml_with_one_line(
    runner: CliRunner, records: dict[str, int]
) -> None:
    result = runner.invoke(app, ["invoices", "show", f"r{records['pdf:hidden.pdf']}"])

    assert result.exit_code == ExitCode.OK
    assert f"XML invoice {records['xml_hidden']}" in result.stderr
    assert result.stdout.startswith(f"Invoice {records['xml_hidden']}:")


@pytest.mark.parametrize("case", ["exact", "other-case"])
def test_a_linked_pdf_without_a_record_shows_its_xml_with_one_line(
    runner: CliRunner, records: dict[str, int], pdf_folder: Path, case: str
) -> None:
    path = str(pdf_folder / "linked.pdf")
    if case == "other-case":
        path = path.upper()

    result = runner.invoke(app, ["invoices", "show", path])

    assert result.exit_code == ExitCode.OK
    assert result.stderr.count("\n") == 1
    assert f"XML invoice {records['xml_linked']}" in result.stderr
    assert result.stdout.startswith(f"Invoice {records['xml_linked']}:")


def test_a_copy_of_a_linked_file_in_another_folder_shows_its_xml(
    runner: CliRunner, records: dict[str, int], pdf_folder: Path
) -> None:
    copy = pdf_folder / "other" / "linked-copy.pdf"

    result = runner.invoke(app, ["invoices", "show", str(copy)])

    assert result.exit_code == ExitCode.OK
    assert result.stdout.startswith(f"Invoice {records['xml_linked']}:")


@pytest.mark.parametrize("ref", ["r", "rx", f"r{'9' * 30}", "99999999999999999999"])
def test_a_ref_that_is_no_ref_or_no_row_is_a_usage_error(runner: CliRunner, ref: str) -> None:
    result = runner.invoke(app, ["invoices", "show", ref])

    assert result.exit_code == ExitCode.USAGE
    assert result.stdout == ""
    assert "Traceback" not in result.stdout + result.stderr


def test_a_contract_is_not_an_invoice_record(runner: CliRunner, records: dict[str, int]) -> None:
    result = runner.invoke(app, ["invoices", "show", f"r{records['contract']}"])

    assert result.exit_code == ExitCode.USAGE
    assert "No invoice" in result.stderr


def test_a_confirmed_amount_moves_into_the_list_total(runner: CliRunner, check_ref: str) -> None:
    answered = runner.invoke(app, ["fields", "confirm", check_ref, "total"])
    listed, _ = _json(runner, "invoices", "list", "--source", "pdf", "--limit", "1000")

    assert answered.exit_code == ExitCode.OK
    assert answered.stdout.startswith("total 1: ")
    row = _row(listed, check_ref)
    assert row["settled"] is True
    assert row["to_check"] == 0


def test_a_corrected_value_shows_in_the_list_and_in_show(runner: CliRunner, check_ref: str) -> None:
    answered = runner.invoke(app, ["fields", "correct", check_ref, "total", "300"])
    listed, _ = _json(runner, "invoices", "list", "--source", "pdf", "--limit", "1000")
    detail, _ = _json(runner, "invoices", "show", check_ref)

    assert answered.exit_code == ExitCode.OK
    assert Decimal(_row(listed, check_ref)["total"]) == Decimal("300")
    total_field = next(item for item in detail["fields"] if item["name"] == "total")
    assert total_field["state"] == "corrected"
    assert Decimal(total_field["value"]) == Decimal("300")


def test_reject_then_undo_gives_the_value_back(runner: CliRunner, check_ref: str) -> None:
    rejected = runner.invoke(app, ["fields", "reject", check_ref, "total"])
    undone = runner.invoke(app, ["fields", "undo", check_ref, "total"])

    assert rejected.exit_code == ExitCode.OK
    assert rejected.stdout.endswith("(rejected)\n")
    assert undone.exit_code == ExitCode.OK
    assert "(rejected)" not in undone.stdout


def test_a_refused_answer_is_one_plain_line_and_exit_2(runner: CliRunner, check_ref: str) -> None:
    result = runner.invoke(app, ["fields", "undo", check_ref, "party_name"])

    assert result.exit_code == ExitCode.USAGE
    assert "Traceback" not in result.stdout + result.stderr
    assert result.stderr.count("\n") == 1
    assert "this invoice has no field party_name" in result.stderr


@pytest.fixture
def xml_only(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> int:
    """A fresh index with one XML invoice and no contract; returns the invoice id."""
    monkeypatch.setenv(ENV_DATA_DIR, str(tmp_path / "app-data"))
    conn = open_default_index()
    try:
        return xml_invoice(conn, "solo.xml")
    finally:
        conn.close()


def test_a_bare_number_of_an_xml_invoice_is_refused(runner: CliRunner, xml_only: int) -> None:
    # A bare number names a contract; with no contract of that number the XML invoice is refused.
    result = runner.invoke(app, ["fields", "confirm", str(xml_only), "total"])

    _one_line_refusal(result)
    assert "Values from an XML cannot be answered" in result.stderr


def test_a_bare_number_of_a_record_is_refused_with_its_ref_and_nothing_is_stored(
    runner: CliRunner, check_ref: str
) -> None:
    number = check_ref[1:]

    result = runner.invoke(app, ["fields", "confirm", number, "total"])
    listed, _ = _json(runner, "invoices", "list", "--source", "pdf", "--limit", "1000")

    _one_line_refusal(result)
    assert f"write r{number}" in result.stderr
    assert _row(listed, check_ref)["settled"] is False


def test_a_bare_number_names_a_contract(runner: CliRunner, records: dict[str, int]) -> None:
    result = runner.invoke(app, ["fields", "confirm", str(records["contract"]), "no_such_field"])

    _one_line_refusal(result)
    assert "this contract has no field no_such_field" in result.stderr


def test_an_r_ref_never_names_a_contract(runner: CliRunner, records: dict[str, int]) -> None:
    result = runner.invoke(app, ["fields", "confirm", f"r{records['contract']}", "total"])

    _one_line_refusal(result)
    assert "No contract or invoice" in result.stderr
    assert "invoices list" in result.stderr


def test_the_path_of_an_xml_invoice_is_refused(runner: CliRunner, records: dict[str, int]) -> None:
    listed, _ = _json(runner, "invoices", "list", "--source", "xml", "--limit", "1")
    shown, _ = _json(runner, "invoices", "show", listed["invoices"][0]["ref"])

    result = runner.invoke(app, ["fields", "confirm", str(shown["file"]), "total"])

    _one_line_refusal(result)
    assert "Values from an XML cannot be answered" in result.stderr


def test_the_path_of_a_linked_pdf_without_a_record_is_refused(
    runner: CliRunner, records: dict[str, int], pdf_folder: Path
) -> None:
    result = runner.invoke(app, ["fields", "confirm", str(pdf_folder / "linked.pdf"), "total"])

    _one_line_refusal(result)
    assert "Values from an XML cannot be answered" in result.stderr


def test_an_answer_names_the_document_it_changed(runner: CliRunner, check_ref: str) -> None:
    result = runner.invoke(app, ["fields", "confirm", check_ref, "total"])

    assert result.exit_code == ExitCode.OK
    assert result.stderr.startswith(f"invoice {check_ref[1:]}: ")
    assert result.stderr.rstrip().endswith(".pdf")
