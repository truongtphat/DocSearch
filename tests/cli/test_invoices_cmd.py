"""``docsearch invoices``: options, bad values, exit codes, show, export (M13-T09).

The synthetic e-invoice set is indexed once per module into a module-local app-data folder. Each
expectation is the service's own answer to the same query, or the truth sidecars; the command is
checked against them, never against itself. The filter, sort and paging rules are tested in the
service tests; here the command must pass each option through unchanged.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from docsearch.cli.app import app
from docsearch.cli.commands.invoices_print import format_amount
from docsearch.cli.output import ExitCode
from docsearch.common.paths import ENV_DATA_DIR
from docsearch.domain.invoice import InvoiceSort
from docsearch.domain.invoice_query import InvoiceQuery
from docsearch.domain.search_spec import Period
from docsearch.services.indexing import open_default_index
from docsearch.services.invoices import InvoiceService
from docsearch_testkit.einvoice_gen import EInvoiceSet
from tests.support.cli_env import ENV_CONFIG
from tests.support.invoice_index import Truth, index_dataset, load_truth

TOTAL_INVOICES = 22


@pytest.fixture(scope="module", autouse=True)
def isolated_data_dir(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    """The app-data folder of this module: it holds the indexed set, not a per-test folder."""
    base = tmp_path_factory.mktemp("cli_invoices")
    data_dir = base / "app-data"
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv(ENV_DATA_DIR, str(data_dir))
        patch.delenv(ENV_CONFIG, raising=False)
        yield data_dir


@pytest.fixture(scope="module")
def dataset(isolated_data_dir: Path, tmp_path_factory: pytest.TempPathFactory) -> EInvoiceSet:
    return index_dataset(tmp_path_factory.mktemp("cli_docs") / "docs", open_default_index)


@pytest.fixture(scope="module")
def truth(dataset: EInvoiceSet) -> tuple[Truth, ...]:
    items = load_truth(dataset, open_default_index)
    assert len(items) == TOTAL_INVOICES
    return items


@pytest.fixture(scope="module")
def service() -> InvoiceService:
    return InvoiceService(open_default_index, today=date.today, index_exists=lambda: True)


def _run(runner: CliRunner, *args: str) -> Any:
    """Run the command with ``--json`` and return the parsed output and the exit code."""
    result = runner.invoke(app, ["--json", "invoices", "list", *args])
    return json.loads(result.stdout), result.exit_code


def _case(option: str, truth: tuple[Truth, ...]) -> tuple[list[str], InvoiceQuery]:
    """The command-line arguments of one option and the service query they must equal."""
    totals = sorted(item.invoice.total for item in truth)
    dates = sorted(item.invoice.issue_date for item in truth)
    seller = truth[0].invoice.seller.name
    taxed = next(item.invoice.seller.tax_code for item in truth if item.invoice.seller.tax_code)
    low, high = totals[2], totals[-3]
    cases: dict[str, tuple[list[str], InvoiceQuery]] = {
        "seller": (["--seller", seller], InvoiceQuery(seller=seller)),
        "buyer": (
            ["--buyer", truth[1].invoice.buyer.name],
            InvoiceQuery(buyer=truth[1].invoice.buyer.name),
        ),
        "tax_code": (["--tax-code", taxed], InvoiceQuery(tax_code=taxed)),
        "min": (["--min", f"{low:f}"], InvoiceQuery(total_min=low)),
        "max": (["--max", f"{high:f}"], InvoiceQuery(total_max=high)),
        "period": (["--period", "this-year"], InvoiceQuery(period=Period.THIS_YEAR)),
        "from": (
            ["--from", dates[2].isoformat()],
            InvoiceQuery(date_from=dates[2]),
        ),
        "to": (["--to", dates[-3].isoformat()], InvoiceQuery(date_to=dates[-3])),
        "flagged": (["--flagged"], InvoiceQuery(flagged_only=True)),
        "currency": (
            ["--currency", truth[0].invoice.currency.lower()],
            InvoiceQuery(currency=truth[0].invoice.currency.lower()),
        ),
        "sort": (
            ["--sort", "total-desc"],
            InvoiceQuery(sort=InvoiceSort.TOTAL_DESC),
        ),
        "limit": (["--limit", "3"], InvoiceQuery(limit=3)),
        "offset": (["--offset", "5", "--limit", "3"], InvoiceQuery(offset=5, limit=3)),
    }
    return cases[option]


OPTIONS = (
    "seller",
    "buyer",
    "tax_code",
    "min",
    "max",
    "period",
    "from",
    "to",
    "flagged",
    "currency",
    "sort",
    "limit",
    "offset",
)


@pytest.mark.parametrize("option", OPTIONS)
def test_each_option_alone_gives_the_service_result(
    runner: CliRunner, truth: tuple[Truth, ...], service: InvoiceService, option: str
) -> None:
    args, query = _case(option, truth)

    payload, code = _run(runner, *args)

    expected = service.list(query)
    assert [row["id"] for row in payload["invoices"]] == [item.id for item in expected.items]
    assert payload["total"] == expected.total
    assert code == (ExitCode.NO_RESULTS if expected.total == 0 else ExitCode.OK)


def test_help_lists_the_three_commands(runner: CliRunner) -> None:
    result = runner.invoke(app, ["invoices", "--help"])

    assert result.exit_code == ExitCode.OK
    for name in ("list", "show", "export"):
        assert name in result.stdout


@pytest.mark.parametrize(
    "args",
    [
        ["--min", "1e3"],
        ["--min", "abc"],
        ["--min", "1,000"],
        ["--max", "1e3"],
        ["--period", "someday"],
        ["--from", "2024-13-01"],
        ["--from", "2024-02-30"],
        ["--from", "2025-02-01", "--to", "2025-01-01"],
        ["--period", "this-month", "--from", "2025-01-01"],
        ["--min", "5", "--max", "4"],
        ["--limit", "0"],
        ["--limit", "1001"],
        ["--sort", "size"],
    ],
)
def test_bad_values_are_usage_errors(runner: CliRunner, args: list[str]) -> None:
    result = runner.invoke(app, ["invoices", "list", *args])

    assert result.exit_code == ExitCode.USAGE
    assert result.stdout == ""


def test_nothing_found_exits_5_with_complete_json(runner: CliRunner) -> None:
    payload, code = _run(runner, "--seller", "no such seller in the set")

    assert code == ExitCode.NO_RESULTS
    assert payload["schema_version"] == 2  # invoices JSON is version 2 since M15-T14
    assert payload["total"] == 0
    assert payload["invoices"] == []
    assert payload["totals"] == []
    assert payload["query"]["seller"] == "no such seller in the set"


def test_nothing_found_text_says_so_and_exits_5(runner: CliRunner) -> None:
    result = runner.invoke(app, ["invoices", "list", "--seller", "no such seller in the set"])

    assert result.exit_code == ExitCode.NO_RESULTS
    assert "No invoices match" in result.stdout


def test_text_list_shows_range_and_totals_per_currency(runner: CliRunner) -> None:
    result = runner.invoke(app, ["invoices", "list", "--limit", "1000"])

    assert result.exit_code == ExitCode.OK
    assert f"Showing 1\u2013{TOTAL_INVOICES} of {TOTAL_INVOICES} invoices." in result.stdout
    assert "count" in result.stdout
    assert "ID" in result.stdout.splitlines()[0]


def test_json_query_echoes_the_filters_as_given(runner: CliRunner) -> None:
    payload, _ = _run(
        runner, "--min", "1000.50", "--from", "2024-01-01", "--sort", "seller", "--flagged"
    )

    query = payload["query"]
    assert query["total_min"] == "1000.50"
    assert query["date_from"] == "2024-01-01"
    assert query["sort"] == "seller"
    assert query["flagged_only"] is True
    assert query["limit"] == 50
    assert query["offset"] == 0


def test_show_by_id_and_by_path_give_the_same_invoice(
    runner: CliRunner, truth: tuple[Truth, ...]
) -> None:
    item = truth[0]

    by_id = runner.invoke(app, ["--json", "invoices", "show", str(item.invoice_id)])
    by_path = runner.invoke(app, ["--json", "invoices", "show", str(item.path)])

    assert by_id.exit_code == ExitCode.OK
    assert by_path.exit_code == ExitCode.OK
    assert json.loads(by_id.stdout) == json.loads(by_path.stdout)
    detail = json.loads(by_id.stdout)
    assert detail["id"] == item.invoice_id
    assert detail["file"] == str(item.path)
    assert detail["total"] == f"{item.invoice.total:f}"


def test_show_text_has_parties_items_flags_and_pdf(
    runner: CliRunner, truth: tuple[Truth, ...]
) -> None:
    broken = next(item for item in truth if item.flags)

    result = runner.invoke(app, ["invoices", "show", str(broken.invoice_id)])

    assert result.exit_code == ExitCode.OK
    assert "Seller:" in result.stdout and "Buyer:" in result.stdout
    assert "Items:" in result.stdout
    assert "Flags:" in result.stdout
    assert f"  {broken.flags[0]}:" in result.stdout
    assert "PDF:" in result.stdout


def test_show_unknown_invoice_is_usage_error(runner: CliRunner, tmp_path: Path) -> None:
    by_id = runner.invoke(app, ["invoices", "show", "999999999"])
    by_path = runner.invoke(app, ["invoices", "show", str(tmp_path / "missing.xml")])

    for result in (by_id, by_path):
        assert result.exit_code == ExitCode.USAGE
        assert result.stdout == ""
        assert "No invoice with that ID or file" in result.stderr


def test_export_writes_refuses_and_overwrites(runner: CliRunner, tmp_path: Path) -> None:
    target = tmp_path / "all.xlsx"

    first = runner.invoke(app, ["invoices", "export", str(target)])
    assert first.exit_code == ExitCode.OK
    assert target.is_file()
    assert f"Exported {TOTAL_INVOICES} invoices to" in first.stdout
    written = target.read_bytes()

    refused = runner.invoke(app, ["invoices", "export", str(target)])
    assert refused.exit_code == ExitCode.USAGE
    assert target.read_bytes() == written

    replaced = runner.invoke(app, ["--json", "invoices", "export", str(target), "--overwrite"])
    assert replaced.exit_code == ExitCode.OK
    assert json.loads(replaced.stdout) == {"exported": TOTAL_INVOICES, "file": str(target)}


def _service_flagged_total() -> int:
    return (
        InvoiceService(open_default_index, today=date.today, index_exists=lambda: True)
        .list(InvoiceQuery(flagged_only=True))
        .total
    )


def test_export_filters_apply(runner: CliRunner, tmp_path: Path) -> None:
    target = tmp_path / "flagged.xlsx"

    result = runner.invoke(app, ["--json", "invoices", "export", str(target), "--flagged"])

    assert result.exit_code == ExitCode.OK
    flagged = _service_flagged_total()
    assert 0 < flagged < TOTAL_INVOICES
    assert json.loads(result.stdout)["exported"] == flagged


def test_export_rejects_other_suffixes_and_write_errors(runner: CliRunner, tmp_path: Path) -> None:
    wrong_suffix = runner.invoke(app, ["invoices", "export", str(tmp_path / "all.csv")])
    no_folder = runner.invoke(
        app, ["invoices", "export", str(tmp_path / "missing-folder" / "all.xlsx")]
    )

    assert wrong_suffix.exit_code == ExitCode.USAGE
    assert no_folder.exit_code == ExitCode.FAILURE


def test_format_amount_uses_vietnamese_separators() -> None:
    assert format_amount(Decimal("1234567"), "VND") == "1.234.567"
    assert format_amount(Decimal("1234.5"), "VND") == "1.235"
    assert format_amount(Decimal("1234.5"), "USD") == "1.234,50"
    assert format_amount(Decimal("-1000.05"), "USD") == "-1.000,05"
    assert format_amount(Decimal("0"), "VND") == "0"
