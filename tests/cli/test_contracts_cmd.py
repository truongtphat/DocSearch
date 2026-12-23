"""``docsearch contracts``: options, bad values, exit codes, show, export (M15-T09).

The synthetic contract set is indexed once per module into a module-local app-data folder. The
expectations are the service's own answer to the same query (the service tests check that answer
against the truth sidecars), or the truth itself; the command is checked against them, never
against itself. Each option must reach the service unchanged.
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
from docsearch.cli.commands.contracts_print import UNSETTLED_LINE, print_list_text
from docsearch.cli.output import ExitCode
from docsearch.common.paths import ENV_DATA_DIR
from docsearch.domain.contract_query import ContractPage, ContractQuery, ContractRow
from docsearch.domain.document_fields import DocumentType
from docsearch.domain.document_lists import DocumentSummary, ListSort
from docsearch.services.contracts import ContractService
from docsearch.services.indexing import open_default_index
from docsearch.text.amounts import format_amount
from tests.support.cli_env import ENV_CONFIG
from tests.support.contract_index import KnownContract, index_contracts

LIST_LIMIT = 50
PARTY_NOT_IN_SET = "no such party in the set"


@pytest.fixture(scope="module", autouse=True)
def isolated_data_dir(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    """The app-data folder of this module: it holds the indexed set, not a per-test folder."""
    data_dir = tmp_path_factory.mktemp("cli_contracts") / "app-data"
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv(ENV_DATA_DIR, str(data_dir))
        patch.delenv(ENV_CONFIG, raising=False)
        yield data_dir


@pytest.fixture(scope="module")
def known(
    isolated_data_dir: Path, tmp_path_factory: pytest.TempPathFactory
) -> tuple[KnownContract, ...]:
    contracts = index_contracts(tmp_path_factory.mktemp("cli_docs") / "docs", open_default_index)
    assert len(contracts) >= 10
    return contracts


@pytest.fixture(scope="module")
def service() -> ContractService:
    return ContractService(open_default_index, index_exists=lambda: True)


def _json_list(runner: CliRunner, *args: str) -> tuple[dict[str, Any], int]:
    """Run ``contracts list --json`` and return the parsed output and the exit code."""
    result = runner.invoke(app, ["--json", "contracts", "list", *args])
    return json.loads(result.stdout), result.exit_code


def _cases(known: tuple[KnownContract, ...]) -> dict[str, tuple[list[str], ContractQuery]]:
    """Each option: its command-line arguments and the service query they must equal."""
    days = sorted(item.signing_date for item in known if item.signing_date is not None)
    ends = sorted(item.end_date for item in known if item.end_date is not None)
    amounts = sorted(item.amount for item in known if item.amount is not None)
    party = known[0].parties[0]
    tax = next(tax for item in known for tax in item.tax_codes if " " in tax)
    low, high = amounts[len(amounts) // 3], amounts[(2 * len(amounts)) // 3]
    day = days[len(days) // 2]
    end = ends[len(ends) // 2]
    return {
        "party": (["--party", party], ContractQuery(party=party, limit=LIST_LIMIT)),
        "tax-code": (["--tax-code", tax], ContractQuery(tax_code=tax, limit=LIST_LIMIT)),
        "min": (["--min", f"{low:f}"], ContractQuery(value_min=low, limit=LIST_LIMIT)),
        "max": (["--max", f"{high:f}"], ContractQuery(value_max=high, limit=LIST_LIMIT)),
        "from": (["--from", day.isoformat()], ContractQuery(date_from=day, limit=LIST_LIMIT)),
        "to": (["--to", day.isoformat()], ContractQuery(date_to=day, limit=LIST_LIMIT)),
        "ends-from": (
            ["--ends-from", end.isoformat()],
            ContractQuery(end_from=end, limit=LIST_LIMIT),
        ),
        "ends-to": (["--ends-to", end.isoformat()], ContractQuery(end_to=end, limit=LIST_LIMIT)),
        "currency": (["--currency", "usd"], ContractQuery(currency="USD", limit=LIST_LIMIT)),
        "needs-checking": (
            ["--needs-checking"],
            ContractQuery(needs_checking=True, limit=LIST_LIMIT),
        ),
        "limit": (["--limit", "3"], ContractQuery(limit=3)),
        "offset": (["--offset", "2", "--limit", "3"], ContractQuery(offset=2, limit=3)),
    }


SORT_ARGS = {
    "date-desc": ListSort.DATE_DESC,
    "date-asc": ListSort.DATE_ASC,
    "value-desc": ListSort.VALUE_DESC,
    "value-asc": ListSort.VALUE_ASC,
    "end-asc": ListSort.END_ASC,
}


@pytest.mark.parametrize("option", ["party", "tax-code", "min", "max", "from", "to"])
def test_filter_option_gives_the_service_result(
    runner: CliRunner, known: tuple[KnownContract, ...], service: ContractService, option: str
) -> None:
    args, query = _cases(known)[option]

    payload, code = _json_list(runner, *args)

    _assert_same_page(payload, service.list(query), code)


@pytest.mark.parametrize(
    "option", ["ends-from", "ends-to", "currency", "needs-checking", "limit", "offset"]
)
def test_other_options_give_the_service_result(
    runner: CliRunner, known: tuple[KnownContract, ...], service: ContractService, option: str
) -> None:
    args, query = _cases(known)[option]

    payload, code = _json_list(runner, *args)

    _assert_same_page(payload, service.list(query), code)


@pytest.mark.parametrize("name", list(SORT_ARGS))
def test_each_sort_gives_the_service_result(
    runner: CliRunner, service: ContractService, name: str
) -> None:
    payload, code = _json_list(runner, "--sort", name, "--limit", "1000")

    expected = service.list(ContractQuery(sort=SORT_ARGS[name], limit=1000))
    _assert_same_page(payload, expected, code)
    assert payload["query"]["sort"] == name


def _assert_same_page(payload: dict[str, Any], expected: Any, code: int) -> None:
    assert [row["id"] for row in payload["contracts"]] == [
        item.summary.id for item in expected.items
    ]
    assert payload["total"] == expected.total
    assert code == (ExitCode.NO_RESULTS if expected.total == 0 else ExitCode.OK)


def test_help_lists_the_three_commands(runner: CliRunner) -> None:
    result = runner.invoke(app, ["contracts", "--help"])

    assert result.exit_code == ExitCode.OK
    for name in ("list", "show", "export"):
        assert name in result.stdout


@pytest.mark.parametrize(
    "args",
    [
        ["--from", "2024-13-01"],
        ["--to", "2024-02-30"],
        ["--ends-from", "2026-02-30"],
        ["--from", "2025-02-01", "--to", "2025-01-01"],
        ["--ends-from", "2026-02-01", "--ends-to", "2026-01-01"],
        ["--min", "1e3"],
        ["--min", "abc"],
        ["--min", "1,000"],
        ["--max", "1e3"],
        ["--min", "1000000000000000"],
        ["--max", "1000000000000000"],
        ["--min", "1.005"],
        ["--min", "5", "--max", "4"],
        ["--limit", "0"],
        ["--limit", "1001"],
        ["--sort", "size"],
    ],
)
def test_bad_values_are_usage_errors_without_a_traceback(
    runner: CliRunner, args: list[str]
) -> None:
    result = runner.invoke(app, ["contracts", "list", *args])

    assert result.exit_code == ExitCode.USAGE
    assert result.stdout == ""
    assert "Traceback" not in result.stderr
    assert result.stderr.strip() != ""


def test_bad_date_message_names_the_option(runner: CliRunner) -> None:
    result = runner.invoke(app, ["contracts", "list", "--ends-from", "2026-02-30"])

    assert result.exit_code == ExitCode.USAGE
    assert "--ends-from must be a real date as YYYY-MM-DD" in result.stderr


def test_nothing_found_exits_5_with_complete_json(runner: CliRunner) -> None:
    payload, code = _json_list(runner, "--party", PARTY_NOT_IN_SET)

    assert code == ExitCode.NO_RESULTS
    assert payload["schema_version"] == 1
    assert payload["total"] == 0
    assert payload["contracts"] == []
    assert payload["totals"] == []
    assert payload["query"]["party"] == PARTY_NOT_IN_SET


def test_nothing_found_text_says_so_and_exits_5(runner: CliRunner) -> None:
    result = runner.invoke(app, ["contracts", "list", "--party", PARTY_NOT_IN_SET])

    assert result.exit_code == ExitCode.NO_RESULTS
    assert "No contracts match the filters." in result.stdout


def test_text_list_shows_the_range_and_the_header(
    runner: CliRunner, service: ContractService
) -> None:
    result = runner.invoke(app, ["contracts", "list", "--limit", "1000"])

    expected = service.list(ContractQuery(limit=1000))
    assert result.exit_code == ExitCode.OK
    assert f"Showing 1\u2013{expected.total} of {expected.total} contracts." in result.stdout
    assert result.stdout.splitlines()[0].split()[:2] == ["ID", "Signed"]


def _row(value: Decimal | None, currency: str | None, settled: bool) -> ContractRow:
    summary = DocumentSummary(
        id=7,
        file_id=3,
        doc_type=DocumentType.CONTRACT,
        title="Synthetic title",
        number="SYN-1",
        main_date=date(2025, 1, 2),
        end_date=None,
        currency=currency,
        value=value,
        value_settled=settled,
        check_count=0 if settled else 1,
    )
    return ContractRow(summary, Path("synthetic.pdf"), ("Synthetic Party",), None)


def test_text_marks_a_value_that_is_not_settled(capsys: pytest.CaptureFixture[str]) -> None:
    page = ContractPage((_row(Decimal("1200000"), None, False),), 1, 0)

    print_list_text(page, ())

    out = capsys.readouterr().out
    assert "1200000 ?" in out
    assert UNSETTLED_LINE in out


def test_text_has_no_mark_when_every_value_is_settled(
    capsys: pytest.CaptureFixture[str],
) -> None:
    page = ContractPage((_row(Decimal("1200000"), "VND", True),), 1, 0)

    print_list_text(page, ())

    out = capsys.readouterr().out
    assert "1.200.000" in out and " ?" not in out
    assert UNSETTLED_LINE not in out


def test_show_by_id_and_by_path_give_the_same_contract(
    runner: CliRunner, known: tuple[KnownContract, ...]
) -> None:
    item = known[0]

    by_id = runner.invoke(app, ["--json", "contracts", "show", str(item.record_id)])
    by_path = runner.invoke(app, ["--json", "contracts", "show", str(item.path)])

    assert by_id.exit_code == ExitCode.OK
    assert by_path.exit_code == ExitCode.OK
    assert json.loads(by_id.stdout) == json.loads(by_path.stdout)
    detail = json.loads(by_id.stdout)
    assert detail["id"] == item.record_id
    assert detail["file"] == str(item.path)
    assert detail["parties"] == list(item.parties)


def test_show_text_has_number_title_file_and_fields(
    runner: CliRunner, known: tuple[KnownContract, ...]
) -> None:
    item = next(c for c in known if c.amount is not None)

    result = runner.invoke(app, ["contracts", "show", str(item.record_id)])

    assert result.exit_code == ExitCode.OK
    lines = result.stdout.splitlines()
    assert lines[1].startswith("Number: ") and lines[2].startswith("Title: ")
    assert lines[3] == f"File: {item.path}"
    assert "Fields:" in lines
    assert any(line.startswith("  contract_value: ") and " page " in line for line in lines)


def test_show_unknown_contract_is_usage_error(runner: CliRunner, tmp_path: Path) -> None:
    by_id = runner.invoke(app, ["contracts", "show", "999999999"])
    by_path = runner.invoke(app, ["contracts", "show", str(tmp_path / "missing.pdf")])

    for result in (by_id, by_path):
        assert result.exit_code == ExitCode.USAGE
        assert result.stdout == ""
        assert "No contract with that ID or file" in result.stderr


def test_export_writes_refuses_and_overwrites(
    runner: CliRunner, service: ContractService, tmp_path: Path
) -> None:
    target = tmp_path / "all.xlsx"
    total = service.list(ContractQuery(limit=1)).total

    first = runner.invoke(app, ["contracts", "export", str(target)])
    assert first.exit_code == ExitCode.OK
    assert target.is_file()
    assert f"Exported {total} contracts to" in first.stdout
    written = target.read_bytes()

    refused = runner.invoke(app, ["contracts", "export", str(target)])
    assert refused.exit_code == ExitCode.USAGE
    assert target.read_bytes() == written

    replaced = runner.invoke(app, ["--json", "contracts", "export", str(target), "--overwrite"])
    assert replaced.exit_code == ExitCode.OK
    assert json.loads(replaced.stdout) == {"exported": total, "file": str(target)}


def test_export_applies_the_filters(
    runner: CliRunner, service: ContractService, tmp_path: Path
) -> None:
    target = tmp_path / "checking.xlsx"

    result = runner.invoke(app, ["--json", "contracts", "export", str(target), "--needs-checking"])

    expected = service.list(ContractQuery(needs_checking=True, limit=1)).total
    assert result.exit_code == ExitCode.OK
    assert json.loads(result.stdout)["exported"] == expected


def test_export_rejects_other_suffixes_and_missing_folders(
    runner: CliRunner, tmp_path: Path
) -> None:
    wrong_suffix = runner.invoke(app, ["contracts", "export", str(tmp_path / "all.csv")])
    no_folder = runner.invoke(
        app, ["contracts", "export", str(tmp_path / "missing-folder" / "all.xlsx")]
    )

    assert wrong_suffix.exit_code == ExitCode.USAGE
    assert no_folder.exit_code == ExitCode.FAILURE


def test_totals_line_gives_count_settled_total_and_to_check(
    runner: CliRunner, service: ContractService
) -> None:
    result = runner.invoke(app, ["contracts", "list", "--limit", "1000"])

    for line in service.totals(ContractQuery(limit=1000)):
        word = "contract" if line.count == 1 else "contracts"
        expected = (
            f"{line.currency}: {line.count} {word} \u00b7 total "
            f"{format_amount(line.total, line.currency)} \u00b7 {line.to_check} to check"
        )
        assert expected in result.stdout.splitlines()
