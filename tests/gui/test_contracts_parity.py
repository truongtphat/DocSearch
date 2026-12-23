"""The contracts screen and the ``contracts`` / ``fields`` commands give the same answers (M15-T11).

The synthetic contract set is indexed once per module (``tests/support/contract_index.py``). For
several filter sets and every sort, the view model's rows, their order, the totals and the Excel
export must equal ``contracts list --json`` and ``contracts export``. An answer made through the
view model must read the same as ``contracts show``, and an answer made by ``fields`` must read the
same on the screen. Values are compared as the screen shows them (money text), so the comparisons
use the same formatting for both sides.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from openpyxl import load_workbook
from typer.testing import CliRunner

from docsearch.cli.app import app
from docsearch.cli.commands.contracts_filters import SORT_BY_CHOICE, ContractSortChoice
from docsearch.common.paths import ENV_DATA_DIR
from docsearch.gui.viewmodels.contract_filters import ContractFilterState
from docsearch.gui.viewmodels.contract_views import ContractDetailView, FieldView
from docsearch.gui.viewmodels.contracts_vm import ContractsViewModel
from docsearch.services.contracts import ContractService
from docsearch.services.field_answers import FieldAnswerService
from docsearch.services.indexing import open_default_index
from docsearch.text.amounts import format_amount, parse_plain_decimal
from tests.gui.search_fakes import english_catalog
from tests.gui.test_contracts_vm import FakeOpener
from tests.support.cli_env import ENV_CONFIG
from tests.support.contract_index import ANSWER_TIME, KnownContract, index_contracts

pytestmark = pytest.mark.gui

PAGE = 50
VALUE_KEY = ("contract_value", 0)
NONE_WORD = "none"
Sheet = list[list[object]]


@pytest.fixture(scope="module", autouse=True)
def isolated_data_dir(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    """The app-data folder of this module, pointed at by the environment for every command."""
    data_dir = tmp_path_factory.mktemp("gui_contracts") / "app-data"
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv(ENV_DATA_DIR, str(data_dir))
        patch.delenv(ENV_CONFIG, raising=False)
        yield data_dir


@pytest.fixture(scope="module")
def known(
    isolated_data_dir: Path, tmp_path_factory: pytest.TempPathFactory
) -> tuple[KnownContract, ...]:
    contracts = index_contracts(tmp_path_factory.mktemp("gui_docs") / "docs", open_default_index)
    assert len(contracts) >= 10
    return contracts


def _vm() -> ContractsViewModel:
    """A view model on the indexed set, with the services the app builds."""
    service = ContractService(open_default_index, index_exists=lambda: True)
    answers = FieldAnswerService(
        open_default_index, index_exists=lambda: True, now=lambda: ANSWER_TIME
    )
    return ContractsViewModel(service, answers, FakeOpener(), english_catalog(), page_size=PAGE)


def _cli_json(runner: CliRunner, *args: str) -> dict[str, Any]:
    result = runner.invoke(app, ["--json", *args])
    assert result.exit_code in (0, 5), result.output
    return json.loads(result.stdout)


def _filter_sets(
    known: tuple[KnownContract, ...],
) -> dict[str, tuple[list[str], ContractFilterState]]:
    """Each filter set: the command-line options and the same filters as the screen."""
    amounts = sorted(item.amount for item in known if item.amount is not None)
    days = sorted(item.signing_date for item in known if item.signing_date is not None)
    ends = sorted(item.end_date for item in known if item.end_date is not None)
    party = known[0].parties[0]
    tax = next(tax for item in known for tax in item.tax_codes if " " in tax)
    low = format(amounts[len(amounts) // 3], "f")
    high = format(amounts[(2 * len(amounts)) // 3], "f")
    day = days[len(days) // 2].isoformat()
    end = ends[len(ends) // 2].isoformat()
    return {
        "all": ([], ContractFilterState()),
        "party": (["--party", party], ContractFilterState(party=party)),
        "tax-code": (["--tax-code", tax], ContractFilterState(tax_code=tax)),
        "values": (
            ["--min", low, "--max", high],
            ContractFilterState(value_min=low, value_max=high),
        ),
        "signed": (["--from", day], ContractFilterState(date_from=day)),
        "ends": (["--ends-to", end], ContractFilterState(end_to=end)),
        "currency": (["--currency", "VND"], ContractFilterState(currency="VND")),
        "to-check": (["--needs-checking"], ContractFilterState(needs_checking=True)),
    }


def _same_value(cli_value: str | None, currency: str | None, shown: str) -> bool:
    """The screen's text for a value the command printed: money text, the plain text, or none."""
    if cli_value is None:
        return shown == NONE_WORD
    if shown == cli_value:
        return True
    if currency is None or parse_plain_decimal(cli_value) is None:
        return False
    return shown == format_amount(Decimal(cli_value), currency)


def _same_row(cli_row: dict[str, Any], row: Any) -> bool:
    return (
        row.id == cli_row["id"]
        and row.number_text == (cli_row["number"] or NONE_WORD)
        and row.date_text == (cli_row["signing_date"] or NONE_WORD)
        and row.end_date_text == (cli_row["end_date"] or NONE_WORD)
        and list(row.parties) == cli_row["parties"]
        and _same_value(cli_row["value"], cli_row["currency"], row.value_text)
        and row.currency == cli_row["currency"]
        and row.value_settled == cli_row["value_settled"]
        and row.to_check == cli_row["to_check"]
        and row.copies == cli_row["copies"]
        and row.appendix_of == cli_row["appendix_of"]
    )


def _same_totals(cli_totals: list[dict[str, Any]], shown: tuple[Any, ...]) -> bool:
    if len(cli_totals) != len(shown):
        return False
    return all(
        line.currency == cli["currency"]
        and line.count == cli["count"]
        and line.total_text == format_amount(Decimal(cli["total"]), cli["currency"])
        and line.to_check == cli["to_check"]
        for cli, line in zip(cli_totals, shown, strict=True)
    )


def _sheets(path: Path) -> dict[str, Sheet]:
    book = load_workbook(path, read_only=True)
    try:
        return {
            name: [list(row) for row in book[name].iter_rows(values_only=True)]
            for name in book.sheetnames
        }
    finally:
        book.close()


def test_rows_order_and_totals_equal_the_command_for_every_filter_and_sort(
    known: tuple[KnownContract, ...],
) -> None:
    runner = CliRunner()
    mismatches: list[str] = []
    for name, (options, state) in _filter_sets(known).items():
        for choice in ContractSortChoice:
            cli = _cli_json(runner, "contracts", "list", *options, "--sort", choice.value)
            vm = _vm()
            vm.set_filters(replace(state, sort=SORT_BY_CHOICE[choice]))
            rows = vm.current.rows
            same = (
                [item["id"] for item in cli["contracts"]] == [row.id for row in rows]
                and all(
                    _same_row(item, row) for item, row in zip(cli["contracts"], rows, strict=True)
                )
                and cli["total"] == vm.current.total
                and _same_totals(cli["totals"], vm.current.totals)
            )
            if not same:
                mismatches.append(f"{name}/{choice.value}")
    assert mismatches == []


def test_the_comparisons_are_not_empty_for_most_filter_sets(
    known: tuple[KnownContract, ...],
) -> None:
    """Most filter sets find contracts, so the equality above compares real rows and totals."""
    filled = 0
    everything = _vm()
    everything.refresh()
    for _options, state in _filter_sets(known).values():
        vm = _vm()
        vm.set_filters(state)
        filled += bool(vm.current.rows) and bool(vm.current.totals)
    assert everything.current.total >= 10
    assert filled >= 5


def test_the_export_writes_the_same_sheets_as_the_command(
    known: tuple[KnownContract, ...], tmp_path: Path
) -> None:
    runner = CliRunner()
    for name in ("all", "party", "to-check"):
        options, state = _filter_sets(known)[name]
        cli_file = tmp_path / f"{name}-cli.xlsx"
        view_file = tmp_path / f"{name}-view.xlsx"
        cli = _cli_json(runner, "contracts", "export", str(cli_file), *options)
        vm = _vm()
        vm.set_filters(state)
        vm.export(view_file)
        assert vm.notice_count == cli["exported"], name
        assert _sheets(view_file) == _sheets(cli_file), name


def _show(runner: CliRunner, record_id: int) -> dict[str, Any]:
    return _cli_json(runner, "contracts", "show", str(record_id))


def _cli_field(detail: dict[str, Any], name: str, index: int = 0) -> dict[str, Any]:
    found = next(
        item for item in detail["fields"] if item["name"] == name and item["index"] == index
    )
    return found


def _field_on_screen(view: ContractDetailView, key: tuple[str, int]) -> FieldView:
    return next(item for item in view.fields if item.key == key)


def _same_field(view: FieldView, cli_field: dict[str, Any], currency: str | None) -> bool:
    """The screen's field equals the command's field: state, values, passage and page."""
    state = cli_field["state"]
    level_or_state = cli_field["level"] if state == "read" else state
    return (
        view.state_key == f"contracts.state_{level_or_state}"
        and _same_value(cli_field["value"], currency, view.value)
        and (
            view.read_value is None
            or _same_value(cli_field["read_value"], currency, view.read_value)
        )
        and view.as_written == cli_field["as_written"]
        and view.page == cli_field["page"]
    )


def _currency_of(detail: dict[str, Any]) -> str | None:
    field = next((item for item in detail["fields"] if item["name"] == "currency"), None)
    return None if field is None else field["value"]


def test_a_correction_through_the_screen_reads_the_same_in_the_command(
    known: tuple[KnownContract, ...],
) -> None:
    runner = CliRunner()
    item = next(known_item for known_item in known if known_item.amount is not None)
    corrected = f"{item.amount + 1:f}"
    vm = _vm()
    vm.select(item.record_id)
    assert vm.selected is not None
    vm.correct(VALUE_KEY, corrected)
    assert vm.answer_error is None, vm.answer_error
    detail = _show(runner, item.record_id)
    currency = _currency_of(detail)
    screen = _field_on_screen(vm.selected, VALUE_KEY)
    assert screen.state_key == "contracts.state_corrected"
    assert _same_field(screen, _cli_field(detail, *VALUE_KEY), currency)
    vm.undo(VALUE_KEY)
    assert vm.selected is not None
    command = _cli_field(_show(runner, item.record_id), *VALUE_KEY)
    assert _same_field(_field_on_screen(vm.selected, VALUE_KEY), command, currency)


def test_a_correction_made_by_the_command_reads_the_same_on_the_screen(
    known: tuple[KnownContract, ...],
) -> None:
    runner = CliRunner()
    item = next(known_item for known_item in known if known_item.amount is not None)
    corrected = f"{item.amount + 2:f}"
    result = runner.invoke(
        app,
        ["--json", "fields", "correct", str(item.record_id), "contract_value", corrected],
    )
    assert result.exit_code == 0, result.output
    cli_field = json.loads(result.stdout)["field"]
    vm = _vm()
    vm.select(item.record_id)
    assert vm.selected is not None
    screen = _field_on_screen(vm.selected, VALUE_KEY)
    currency = _currency_of(_show(runner, item.record_id))
    assert _same_field(screen, cli_field, currency)
    undone = runner.invoke(app, ["fields", "undo", str(item.record_id), "contract_value"])
    assert undone.exit_code == 0, undone.output
