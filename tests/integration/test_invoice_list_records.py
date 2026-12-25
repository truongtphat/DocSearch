"""The invoice list over XML invoices and PDF and scan records, on a generated set (M15-T14).

The set (``tests.support.invoice_record_set``) is generated once per module from the tuning split:
three text PDFs, a scan, a PDF hidden behind an XML invoice, and a copy of a PDF. The scan needs
Tesseract (marker ``ocr``; the module skips without it). Expected values come from the sidecar truth
files. Tests that answer a field work on a copy of the index, so no test depends on another one's
answers.
"""

from __future__ import annotations

import json
import shutil
from collections.abc import Callable, Iterator
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from openpyxl import load_workbook
from typer.testing import CliRunner

from docsearch.cli.app import app
from docsearch.cli.output import ExitCode
from docsearch.common.paths import DB_FILE_NAME, ENV_DATA_DIR
from docsearch.domain.document_lists import TOTAL
from docsearch.domain.invoice_list import InvoiceSource
from docsearch.index.db import IndexConnection
from docsearch.index.migrate import open_migrated_index
from tests.integration.ocr_support import skip_without_tesseract
from tests.support.cli_env import ENV_CONFIG
from tests.support.invoice_record_set import (
    XML_NAME,
    RecordSet,
    amount_of,
    build_record_set,
)

TODAY = date(2026, 6, 1)
XML_ONLY = frozenset({InvoiceSource.XML})


@pytest.fixture(scope="module")
def record_set(tmp_path_factory: pytest.TempPathFactory) -> RecordSet:
    skip_without_tesseract()
    return build_record_set(tmp_path_factory.mktemp("invoice_record_set"))


@pytest.fixture(scope="module", autouse=True)
def module_env(record_set: RecordSet) -> Iterator[None]:
    """The CLI reads the index of the module set (read-only tests)."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv(ENV_DATA_DIR, str(record_set.db.parent))
        patch.delenv(ENV_CONFIG, raising=False)
        yield


@pytest.fixture
def copy_env(record_set: RecordSet, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A copy of the module index in a folder of this test: answers change only the copy."""
    data = tmp_path / "app-data"
    data.mkdir()
    shutil.copy(record_set.db, data / DB_FILE_NAME)
    monkeypatch.setenv(ENV_DATA_DIR, str(data))
    return data / DB_FILE_NAME


@pytest.fixture(scope="module")
def runner() -> CliRunner:
    return CliRunner()


def _json(runner: CliRunner, *args: str) -> dict[str, Any]:
    result = runner.invoke(app, ["--json", *args])
    assert result.exit_code == ExitCode.OK, result.stderr
    payload: dict[str, Any] = json.loads(result.stdout)
    return payload


def _listed(runner: CliRunner, *args: str) -> dict[str, Any]:
    return _json(runner, "invoices", "list", "--limit", "1000", *args)


def _of_source(payload: dict[str, Any], source: str) -> list[dict[str, Any]]:
    return [row for row in payload["invoices"] if row["source"] == source]


def _ref_named(payload: dict[str, Any], name: str) -> str:
    """The ref of the listed row whose file has this name (a copy shares its original's name)."""
    found = [row for row in payload["invoices"] if Path(row["file"]).name == name]
    assert len(found) == 1, f"{name} is listed {len(found)} times"
    return str(found[0]["ref"])


def _connector(db: Path) -> Callable[[], IndexConnection]:
    """A connection factory for the index file ``db``."""

    def connect() -> IndexConnection:
        return open_migrated_index(db)

    return connect


def _sum_totals(payload: dict[str, Any]) -> tuple[Decimal, int]:
    lines = payload["totals"]
    return sum((Decimal(line["total"]) for line in lines), Decimal(0)), sum(
        line["count"] for line in lines
    )


def test_each_source_and_the_mix_is_listed(runner: CliRunner, record_set: RecordSet) -> None:
    pdf = _listed(runner, "--source", "pdf")
    scan = _listed(runner, "--source", "scan")
    xml = _listed(runner, "--source", "xml")
    mixed = _listed(runner)

    # The copy of the second PDF is listed beside it: each of the two has one copy.
    assert sorted(Path(row["file"]).name for row in _of_source(pdf, "pdf")) == sorted(
        [record_set.texts[1].name, record_set.texts[1].name, record_set.texts[2].name]
    )
    assert sorted(row["copies"] for row in _of_source(pdf, "pdf")) == [0, 1, 1]
    assert [Path(row["file"]).name for row in scan["invoices"]] == [record_set.scan.name]
    assert [Path(row["file"]).name for row in xml["invoices"]] == [XML_NAME]
    # Two PDFs (the copy adds a row), the scan and the XML invoice; the hidden PDF is not listed.
    assert mixed["total"] == 5
    names = [Path(row["file"]).name for row in mixed["invoices"]]
    assert record_set.texts[0].name not in names, "a PDF hidden by its XML is listed once"


def test_the_totals_are_the_settled_sidecar_values_once_per_copy_group(
    runner: CliRunner, record_set: RecordSet
) -> None:
    pdf = _listed(runner, "--source", "pdf")
    settled = [row for row in _of_source(pdf, "pdf") if row["settled"]]
    groups = {Path(row["file"]).name for row in settled}
    assert groups == {record_set.texts[1].name, record_set.texts[2].name}
    for row in settled:
        truth = record_set.truth_of(Path(row["file"]))
        assert Decimal(row["total"]) == amount_of(truth, TOTAL), row["ref"]

    total, count = _sum_totals(pdf)

    assert total == sum((amount_of(record_set.truths[name], TOTAL) for name in groups), Decimal(0))
    assert count == len(groups)


def test_the_mixed_totals_add_the_settled_xml_invoice_once(
    runner: CliRunner, record_set: RecordSet
) -> None:
    pdf_total, pdf_count = _sum_totals(_listed(runner, "--source", "pdf"))
    mixed_total, mixed_count = _sum_totals(_listed(runner))
    xml_truth = record_set.truth_of(record_set.texts[0])

    assert mixed_total == pdf_total + amount_of(xml_truth, TOTAL)
    assert mixed_count == pdf_count + 1


def test_a_hidden_pdf_shows_its_xml_and_a_copy_shows_its_own_record(
    runner: CliRunner, record_set: RecordSet
) -> None:
    xml_ref = _ref_named(_listed(runner, "--source", "xml"), XML_NAME)
    scan_ref = _ref_named(_listed(runner, "--source", "scan"), record_set.scan.name)

    hidden = runner.invoke(app, ["invoices", "show", str(record_set.texts[0])])
    scan = runner.invoke(app, ["invoices", "show", scan_ref])
    copy = _json(runner, "invoices", "show", str(record_set.copy))

    assert hidden.exit_code == ExitCode.OK
    assert hidden.stdout.startswith(f"Invoice {xml_ref}:")
    assert f"XML invoice {xml_ref}" in hidden.stderr
    assert scan.stdout.startswith(f"Invoice {scan_ref} (scan)")
    assert len(copy["copy_files"]) == 1


def test_a_record_shows_fields_read_from_its_document(
    runner: CliRunner, record_set: RecordSet
) -> None:
    ref = _ref_named(_listed(runner, "--source", "pdf"), record_set.texts[2].name)

    detail = _json(runner, "invoices", "show", ref)

    names = {item["name"] for item in detail["fields"]}
    assert {"invoice_number", "total"} <= names


def test_a_correction_shows_in_the_list_the_show_and_the_export(
    runner: CliRunner, record_set: RecordSet, copy_env: Path, tmp_path: Path
) -> None:
    ref = _ref_named(_listed(runner, "--source", "pdf"), record_set.texts[2].name)

    answered = runner.invoke(app, ["fields", "correct", ref, "total", "123"])
    listed = _listed(runner, "--source", "pdf")
    detail = _json(runner, "invoices", "show", ref)
    target = tmp_path / "corrected.xlsx"
    exported = runner.invoke(app, ["invoices", "export", str(target)])

    assert answered.exit_code == ExitCode.OK
    row = next(item for item in listed["invoices"] if item["ref"] == ref)
    assert Decimal(row["total"]) == Decimal("123")
    total = next(item for item in detail["fields"] if item["name"] == "total")
    assert total["state"] == "corrected"
    assert exported.exit_code == ExitCode.OK
    book = load_workbook(target, read_only=True)
    try:
        sheet = [list(item) for item in book["Invoices"].iter_rows(values_only=True)]
    finally:
        book.close()
    headers = sheet[0]
    rows = [dict(zip(headers, item, strict=True)) for item in sheet[1:]]
    listed_all = _listed(runner)
    assert len(rows) == len(listed_all["invoices"])
    corrected = [
        item for item in rows if item["File"] and item["File"].endswith(record_set.texts[2].name)
    ]
    assert [Decimal(str(item["Total"])) for item in corrected] == [Decimal("123")]


def test_the_export_has_one_row_per_listed_row_and_one_field_row_per_field(
    runner: CliRunner, record_set: RecordSet, tmp_path: Path
) -> None:
    listed = _listed(runner)
    expected_fields = 0
    for row in listed["invoices"]:
        if row["source"] != "xml":
            detail = _json(runner, "invoices", "show", row["ref"])
            expected_fields += len(detail["fields"])
    target = tmp_path / "rows.xlsx"

    result = runner.invoke(app, ["invoices", "export", str(target)])

    assert result.exit_code == ExitCode.OK
    book = load_workbook(target, read_only=True)
    try:
        invoice_rows = list(book["Invoices"].iter_rows(values_only=True))
        field_rows = list(book["Fields"].iter_rows(values_only=True))
    finally:
        book.close()
    assert len(invoice_rows) - 1 == len(listed["invoices"]) == 5
    assert len(field_rows) - 1 == expected_fields
    assert invoice_rows[0][-1] == "File"
