"""CLI and app parity for the invoices list (M13-T12).

``docsearch invoices list --json`` and ``InvoicesViewModel`` read the same synthetic e-invoice set
through the same ``InvoiceListService`` (the XML source, M15-T34; the untouched filters list every
source, M15-T36). Every case is given once as
command-line arguments and once as the view model's filter state. For each case the ordered refs,
the total count, the totals
per currency and the empty result (exit 5 in the CLI, no rows in the view) must agree.

The expected values are never computed here: both sides are read from their own output. The
values of the cases (a seller name, a limit) come from the truth sidecars of the set. The only
shared helper used on the CLI side is ``format_amount``, to show the CLI's exact decimal as the
view shows it, so that the two totals can be compared as text.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Self

import pytest
from typer.testing import CliRunner

from docsearch.cli.app import app
from docsearch.cli.commands.invoices_filters import SortChoice
from docsearch.cli.output import ExitCode
from docsearch.common.paths import ENV_DATA_DIR
from docsearch.domain.invoice import InvoiceSort
from docsearch.domain.invoice_list import InvoiceSource
from docsearch.domain.search_spec import Period
from docsearch.gui.viewmodels.invoice_filters import InvoiceFilterState
from docsearch.gui.viewmodels.invoices_vm import PAGE_SIZE, InvoicesViewModel
from docsearch.services.field_answers import FieldAnswerService
from docsearch.services.indexing import open_default_index
from docsearch.services.invoice_list import InvoiceListService
from docsearch.text.amounts import format_amount
from docsearch_testkit.einvoice_gen import EInvoiceSet
from tests.gui.search_fakes import english_catalog, sync_runner
from tests.support.cli_env import ENV_CONFIG
from tests.support.invoice_index import Truth, index_dataset, load_truth

TOTAL_INVOICES = 22
NOW = datetime(2026, 6, 1, 9, 0, tzinfo=UTC)
NO_SUCH_SELLER = "no such seller in the set"


def _xml_only(**fields: Any) -> InvoiceFilterState:
    """The state of a case that lists the XML source alone (``sources={XML}``)."""
    return InvoiceFilterState(sources=frozenset({InvoiceSource.XML}), **fields)


@dataclass(frozen=True, slots=True)
class Case:
    """One comparison: the CLI arguments, the view model state, and the page to read.

    ``size`` is the page size (CLI ``--limit``, view model page size); ``page`` is how many times
    the view moves to the next page. ``period`` and ``sort`` record what the case covers.
    """

    name: str
    cli: tuple[str, ...]
    state: InvoiceFilterState = field(default_factory=InvoiceFilterState)
    size: int = PAGE_SIZE
    page: int = 0
    period: Period | None = None
    sort: SortChoice | None = None
    # The source options of the command: XML only, as the first parity check had it (M15-T36).
    source_cli: tuple[str, ...] = ("--source", "xml")


@dataclass(frozen=True, slots=True)
class Outcome:
    """What one side shows: ordered refs, total, totals per currency as text, and the empty flag."""

    refs: tuple[str, ...]
    total: int
    page: int
    totals: tuple[tuple[str, int, str, str, str], ...]
    empty: bool


class _NoOpener:
    """The view model opens files only on an action; this comparison never runs one."""

    def open_file(self, path: Path, page: int, *, in_folder: bool = False) -> None:
        raise AssertionError(f"the parity test opens no file: {path}")


@pytest.fixture(scope="module", autouse=True)
def isolated_data_dir(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    """The app-data folder of this module: it holds the indexed set, for CLI and app alike."""
    data_dir = tmp_path_factory.mktemp("parity_invoices") / "app-data"
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv(ENV_DATA_DIR, str(data_dir))
        patch.delenv(ENV_CONFIG, raising=False)
        yield data_dir


@pytest.fixture(scope="module")
def dataset(isolated_data_dir: Path, tmp_path_factory: pytest.TempPathFactory) -> EInvoiceSet:
    return index_dataset(tmp_path_factory.mktemp("parity_docs") / "docs", open_default_index)


@pytest.fixture(scope="module")
def truth(dataset: EInvoiceSet) -> tuple[Truth, ...]:
    items = load_truth(dataset, open_default_index)
    assert len(items) == TOTAL_INVOICES
    return items


class _FrozenDate(date):
    """``date`` whose ``today()`` is the newest issue date of the set (set by ``frozen_today``)."""

    frozen: date = date(2025, 1, 1)

    @classmethod
    def today(cls) -> Self:
        return cls(cls.frozen.year, cls.frozen.month, cls.frozen.day)


@pytest.fixture(scope="module")
def frozen_today(truth: tuple[Truth, ...]) -> Iterator[type[_FrozenDate]]:
    """Both sides count the quick periods from the newest issue date, so every period has rows."""
    _FrozenDate.frozen = max(item.invoice.issue_date for item in truth)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("docsearch.services.container.date", _FrozenDate)
        yield _FrozenDate


@pytest.fixture(scope="module")
def service(frozen_today: type[_FrozenDate]) -> InvoiceListService:
    return InvoiceListService(
        open_default_index, today=frozen_today.today, index_exists=lambda: True
    )


def _period_case(period: Period) -> Case:
    return Case(
        name=f"period-{period.value}",
        cli=("--period", period.value),
        state=_xml_only(period=period),
        period=period,
    )


def _sort_case(choice: SortChoice, sort: InvoiceSort) -> Case:
    return Case(
        name=f"sort-{choice.value}",
        cli=("--sort", choice.value),
        state=_xml_only(sort=sort),
        sort=choice,
    )


# Each period and each sort is written out by hand: a new member of either enum must be added
# here, or ``test_the_cases_cover_every_period_and_sort`` fails.
PERIOD_CASES: tuple[Case, ...] = tuple(
    _period_case(period)
    for period in (
        Period.TODAY,
        Period.LAST_7_DAYS,
        Period.THIS_MONTH,
        Period.LAST_MONTH,
        Period.THIS_QUARTER,
        Period.LAST_QUARTER,
        Period.THIS_YEAR,
        Period.LAST_YEAR,
    )
)
SORT_CASES: tuple[Case, ...] = (
    _sort_case(SortChoice.DATE_DESC, InvoiceSort.DATE_DESC),
    _sort_case(SortChoice.DATE_ASC, InvoiceSort.DATE_ASC),
    _sort_case(SortChoice.TOTAL_DESC, InvoiceSort.TOTAL_DESC),
    _sort_case(SortChoice.TOTAL_ASC, InvoiceSort.TOTAL_ASC),
    _sort_case(SortChoice.SELLER, InvoiceSort.SELLER_ASC),
)


def build_cases(truth: tuple[Truth, ...]) -> tuple[Case, ...]:
    """Every filter, sort, period and paging case, with values taken from the truth sidecars."""
    totals = sorted(item.invoice.total for item in truth)
    dates = sorted(item.invoice.issue_date for item in truth)
    seller = truth[0].invoice.seller.name
    buyer = truth[1].invoice.buyer.name
    taxed = next(item.invoice.seller.tax_code for item in truth if item.invoice.seller.tax_code)
    currency = truth[0].invoice.currency
    low, high = f"{totals[2]:f}", f"{totals[-3]:f}"
    day_from, day_to = dates[2].isoformat(), dates[-3].isoformat()
    return (
        Case("no-filter", (), _xml_only()),
        Case("untouched", (), InvoiceFilterState(), source_cli=()),
        Case("seller", ("--seller", seller), _xml_only(seller=seller)),
        Case("buyer", ("--buyer", buyer), _xml_only(buyer=buyer)),
        Case("tax-code", ("--tax-code", taxed), _xml_only(tax_code=taxed)),
        Case("minimum", ("--min", low), _xml_only(total_min=low)),
        Case("maximum", ("--max", high), _xml_only(total_max=high)),
        Case(
            "both-amounts",
            ("--min", low, "--max", high),
            _xml_only(total_min=low, total_max=high),
        ),
        *PERIOD_CASES,
        Case("date-from", ("--from", day_from), _xml_only(date_from=day_from)),
        Case("date-to", ("--to", day_to), _xml_only(date_to=day_to)),
        Case(
            "dates-both",
            ("--from", day_from, "--to", day_to),
            _xml_only(date_from=day_from, date_to=day_to),
        ),
        Case("flagged", ("--flagged",), _xml_only(flagged_only=True)),
        Case("currency", ("--currency", currency), _xml_only(currency=currency)),
        *SORT_CASES,
        Case(
            "matches-nothing",
            ("--seller", NO_SUCH_SELLER),
            _xml_only(seller=NO_SUCH_SELLER),
        ),
        Case(
            "page-two-of-two",
            ("--limit", "2", "--offset", "2"),
            _xml_only(),
            size=2,
            page=1,
        ),
    )


@pytest.fixture(scope="module")
def cases(truth: tuple[Truth, ...]) -> tuple[Case, ...]:
    return build_cases(truth)


def _cli_outcome(runner: CliRunner, case: Case) -> tuple[Outcome, int]:
    """The ``--json`` list of the case, and its exit code."""
    # The XML cases ask the command for the XML source alone and name ``sources={XML}`` in their
    # state; the case ``untouched`` gives no source option at all (every source, M15-T36).
    result = runner.invoke(app, ["--json", "invoices", "list", *case.source_cli, *case.cli])
    payload: dict[str, Any] = json.loads(result.stdout)
    refs = tuple(str(row["ref"]) for row in payload["invoices"])
    totals = tuple(_cli_totals_text(line) for line in payload["totals"])
    outcome = Outcome(
        refs=refs,
        total=int(payload["total"]),
        page=int(payload["offset"]) // case.size,
        totals=totals,
        empty=int(payload["total"]) == 0,
    )
    return outcome, result.exit_code


def _cli_totals_text(line: dict[str, Any]) -> tuple[str, int, str, str, str]:
    """One currency's totals from the JSON, shown as the view shows them (the same text)."""
    currency = str(line["currency"])
    return (
        currency,
        int(line["count"]),
        format_amount(Decimal(line["subtotal"]), currency),
        format_amount(Decimal(line["vat"]), currency),
        format_amount(Decimal(line["total"]), currency),
    )


def _vm_outcome(service: InvoiceListService, case: Case) -> tuple[Outcome, int]:
    """The list the view model shows for the case, and the exit code the CLI must give."""
    answers = FieldAnswerService(open_default_index, index_exists=lambda: True, now=lambda: NOW)
    vm = InvoicesViewModel(
        service, answers, _NoOpener(), english_catalog(), runner=sync_runner, page_size=case.size
    )
    vm.set_filters(case.state)
    for _ in range(case.page):
        vm.next_page()
    assert vm.filter_error is None, case.name
    assert vm.error is None, case.name
    view = vm.current
    outcome = Outcome(
        refs=tuple(row.row_ref for row in view.rows),
        total=view.total,
        page=view.page,
        totals=tuple(
            (line.currency, line.count, line.subtotal_text, line.vat_text, line.total_text)
            for line in view.totals
        ),
        empty=view.total == 0,
    )
    code = ExitCode.NO_RESULTS if outcome.empty else ExitCode.OK
    return outcome, code


def test_every_case_gives_the_same_invoices_totals_and_empty_result(
    service: InvoiceListService, cases: tuple[Case, ...]
) -> None:
    runner = CliRunner()
    mismatches: list[str] = []
    for case in cases:
        cli, cli_code = _cli_outcome(runner, case)
        app_side, app_code = _vm_outcome(service, case)
        if cli != app_side or cli_code != app_code:
            mismatches.append(f"{case.name}: cli={cli} app={app_side}")
    assert mismatches == [], f"{len(mismatches)} of {len(cases)} cases differ: {mismatches}"


def test_the_cases_are_meaningful(service: InvoiceListService, cases: tuple[Case, ...]) -> None:
    """Most cases must find invoices; otherwise the comparison proves little."""
    with_rows = [case.name for case in cases if _vm_outcome(service, case)[0].refs]
    assert len(with_rows) >= 10, with_rows
    assert any(_vm_outcome(service, case)[0].empty for case in cases)


def test_the_cases_cover_every_period_and_sort(cases: tuple[Case, ...]) -> None:
    assert {case.period for case in cases if case.period is not None} == set(Period)
    assert {case.sort for case in cases if case.sort is not None} == set(SortChoice)
    assert {case.state.sort for case in cases if case.sort is not None} == set(InvoiceSort)


def test_the_sort_cases_really_order_the_rows_differently(
    service: InvoiceListService, cases: tuple[Case, ...]
) -> None:
    """Without this the sort cases could all return one order and prove nothing about sorting."""
    orders = {_vm_outcome(service, case)[0].refs for case in cases if case.sort is not None}
    assert len(orders) >= 3


def test_case_names_are_unique(cases: tuple[Case, ...]) -> None:
    names = [case.name for case in cases]
    assert len(names) == len(set(names))
