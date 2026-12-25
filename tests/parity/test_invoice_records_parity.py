"""CLI and app parity for the invoice list over XML, PDF and scan records (M15-T34).

The generated set of ``tests.support.invoice_record_set`` is built once for this module; it needs
Tesseract for its scan (marker ``ocr``; the module skips without it, as the M15-T14 integration
test does). For each case, ``invoices list --json`` and ``InvoicesViewModel`` over the same index
give the same refs in order, the count, the page, the totals per currency (with ``to_check`` and
``copies``), the amounts without a currency and the empty result. One field is then confirmed
through the view model, on a copy of the index, and the list is compared with the command again.

The expected values are never computed here: both sides are read from their own output.
"""

from __future__ import annotations

import json
import shutil
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Final

import pytest
from typer.testing import CliRunner

from docsearch.cli.app import app
from docsearch.cli.commands.invoices_filters import SortChoice
from docsearch.cli.output import ExitCode
from docsearch.common.paths import DB_FILE_NAME, ENV_DATA_DIR
from docsearch.domain.invoice import InvoiceSort
from docsearch.domain.invoice_list import ALL_SOURCES, InvoiceSource
from docsearch.domain.invoice_record import parse_ref
from docsearch.gui.viewmodels.invoice_filters import InvoiceFilterState
from docsearch.gui.viewmodels.invoices_vm import InvoicesViewModel
from docsearch.index.db import IndexConnection
from docsearch.index.migrate import open_migrated_index
from docsearch.services.field_answers import FieldAnswerService
from docsearch.services.invoice_list import InvoiceListService
from docsearch.text.amounts import format_amount
from tests.gui.search_fakes import english_catalog, sync_runner
from tests.integration.ocr_support import skip_without_tesseract
from tests.support.cli_env import ENV_CONFIG
from tests.support.invoice_record_set import RecordSet, build_record_set, text_of

pytestmark = pytest.mark.ocr

TODAY: Final = date(2026, 6, 1)
NOW: Final = datetime(2026, 6, 1, 9, 0, tzinfo=UTC)
ALL_LISTED: Final = ("xml", "pdf", "scan")
ENTIRE_LIST: Final = 1000
NO_RESULTS_EXIT: Final = ExitCode.NO_RESULTS
NO_SUCH_SELLER: Final = "no such seller in the set"
Totals = tuple[str, int, str, str, str, int, int]


@dataclass(frozen=True, slots=True)
class Case:
    """One comparison: the command-line arguments, the filters on the screen, the page to read."""

    name: str
    cli: tuple[str, ...]
    state: InvoiceFilterState
    size: int = ENTIRE_LIST
    page: int = 0


@dataclass(frozen=True, slots=True)
class Outcome:
    """What one side shows: the refs in order, the count, the page, the totals and the rest."""

    refs: tuple[str, ...]
    total: int
    page: int
    totals: tuple[Totals, ...]
    without_currency: int
    empty: bool


class _NoOpener:
    """The comparison opens no file."""

    def open_file(self, path: Path, page: int, *, in_folder: bool = False) -> None:
        raise AssertionError(f"the parity test opens no file: {path}")


@pytest.fixture(scope="module")
def record_set(tmp_path_factory: pytest.TempPathFactory) -> RecordSet:
    skip_without_tesseract()
    return build_record_set(tmp_path_factory.mktemp("parity_record_set"))


@pytest.fixture(scope="module", autouse=True)
def module_env(record_set: RecordSet) -> Iterator[None]:
    """The CLI reads the index of the module set (the answer test works on a copy)."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv(ENV_DATA_DIR, str(record_set.db.parent))
        patch.delenv(ENV_CONFIG, raising=False)
        yield


@pytest.fixture(scope="module")
def runner() -> CliRunner:
    return CliRunner()


def _connector(db: Path) -> Callable[[], IndexConnection]:
    def connect() -> IndexConnection:
        return open_migrated_index(db)

    return connect


def _services(db: Path) -> tuple[InvoiceListService, FieldAnswerService]:
    connect = _connector(db)
    service = InvoiceListService(connect, today=lambda: TODAY, index_exists=lambda: True)
    answers = FieldAnswerService(connect, index_exists=lambda: True, now=lambda: NOW)
    return service, answers


def _state(sources: frozenset[InvoiceSource], **fields: Any) -> InvoiceFilterState:
    return InvoiceFilterState(sources=sources, **fields)


def _case(
    name: str,
    sources: tuple[str, ...],
    state: InvoiceFilterState,
    *,
    extra: tuple[str, ...] = (),
    size: int = ENTIRE_LIST,
    page: int = 0,
) -> Case:
    source_args = tuple(arg for source in sources for arg in ("--source", source))
    paging = ("--limit", str(size), "--offset", str(size * page))
    return Case(name, (*source_args, *extra, *paging), state, size, page)


def build_cases(record_set: RecordSet) -> tuple[Case, ...]:
    """The cases: every source alone and the mix, a checking filter, a seller, two sorts, a page."""
    seller = text_of(record_set.truth_of(record_set.texts[0]), "seller_name")
    everything = frozenset(ALL_SOURCES)
    return (
        _case("all-sources", ALL_LISTED, _state(everything)),
        _case("xml-only", ("xml",), _state(frozenset({InvoiceSource.XML}))),
        _case("pdf-only", ("pdf",), _state(frozenset({InvoiceSource.PDF}))),
        _case("scan-only", ("scan",), _state(frozenset({InvoiceSource.SCAN}))),
        _case(
            "needs-checking",
            ALL_LISTED,
            _state(everything, needs_checking=True),
            extra=("--needs-checking",),
        ),
        _case(
            "seller",
            ALL_LISTED,
            _state(everything, seller=seller),
            extra=("--seller", seller),
        ),
        _case(
            "sort-total-desc",
            ALL_LISTED,
            _state(everything, sort=InvoiceSort.TOTAL_DESC),
            extra=("--sort", SortChoice.TOTAL_DESC.value),
        ),
        _case(
            "sort-seller",
            ALL_LISTED,
            _state(everything, sort=InvoiceSort.SELLER_ASC),
            extra=("--sort", SortChoice.SELLER.value),
        ),
        _case("second-page", ALL_LISTED, _state(everything), size=2, page=1),
        _case(
            "matches-nothing",
            ALL_LISTED,
            _state(everything, seller=NO_SUCH_SELLER),
            extra=("--seller", NO_SUCH_SELLER),
        ),
    )


@pytest.fixture(scope="module")
def cases(record_set: RecordSet) -> tuple[Case, ...]:
    return build_cases(record_set)


def _cli_totals(line: dict[str, Any]) -> Totals:
    """One currency's totals from the JSON, shown as the view shows them (the same text)."""
    currency = str(line["currency"])
    return (
        currency,
        int(line["count"]),
        format_amount(Decimal(line["subtotal"]), currency),
        format_amount(Decimal(line["vat"]), currency),
        format_amount(Decimal(line["total"]), currency),
        int(line["to_check"]),
        int(line["copies"]),
    )


def _cli_outcome(runner: CliRunner, case: Case) -> tuple[Outcome, int, dict[str, Any]]:
    """The ``--json`` list of the case, its exit code and its payload."""
    result = runner.invoke(app, ["--json", "invoices", "list", *case.cli])
    payload: dict[str, Any] = json.loads(result.stdout)
    outcome = Outcome(
        refs=tuple(str(row["ref"]) for row in payload["invoices"]),
        total=int(payload["total"]),
        page=int(payload["offset"]) // case.size,
        totals=tuple(_cli_totals(line) for line in payload["totals"]),
        without_currency=int(payload["without_currency"]),
        empty=int(payload["total"]) == 0,
    )
    return outcome, result.exit_code, payload


def _vm_outcome(service: InvoiceListService, answers: FieldAnswerService, case: Case) -> Outcome:
    """The list the view model shows for the case, after moving it to the case's page."""
    vm = InvoicesViewModel(
        service,
        answers,
        _NoOpener(),
        english_catalog(),
        runner=sync_runner,
        page_size=case.size,
    )
    vm.set_filters(case.state)
    for _ in range(case.page):
        vm.next_page()
    assert vm.filter_error is None, case.name
    assert vm.error is None, case.name
    view = vm.current
    return Outcome(
        refs=tuple(row.row_ref for row in view.rows),
        total=view.total,
        page=view.page,
        totals=tuple(
            (
                line.currency,
                line.count,
                line.subtotal_text,
                line.vat_text,
                line.total_text,
                line.to_check,
                line.copies,
            )
            for line in view.totals
        ),
        without_currency=view.without_currency,
        empty=view.total == 0,
    )


def _exit_code_of(outcome: Outcome) -> int:
    return int(NO_RESULTS_EXIT if outcome.empty else ExitCode.OK)


def test_every_case_gives_the_same_refs_count_page_totals_and_empty_result(
    runner: CliRunner, record_set: RecordSet, cases: tuple[Case, ...]
) -> None:
    service, answers = _services(record_set.db)
    mismatches: list[str] = []
    for case in cases:
        cli, cli_code, _payload = _cli_outcome(runner, case)
        app_side = _vm_outcome(service, answers, case)
        if cli != app_side or cli_code != _exit_code_of(app_side):
            mismatches.append(f"{case.name}: cli={cli} app={app_side}")
    assert mismatches == [], f"{len(mismatches)} of {len(cases)} cases differ: {mismatches}"


def test_the_all_sources_case_lists_xml_pdf_and_scan_rows(
    runner: CliRunner, cases: tuple[Case, ...]
) -> None:
    """Without rows of each kind the mixed comparison would prove little."""
    case = next(item for item in cases if item.name == "all-sources")
    _outcome, _code, payload = _cli_outcome(runner, case)
    assert {str(row["source"]) for row in payload["invoices"]} == set(ALL_LISTED)


def test_the_cases_are_meaningful(record_set: RecordSet, cases: tuple[Case, ...]) -> None:
    """Most cases must list rows and one must come out empty, or the comparison proves little."""
    service, answers = _services(record_set.db)
    with_rows = [case.name for case in cases if _vm_outcome(service, answers, case).refs]
    assert len(with_rows) >= 7, with_rows
    assert any(_vm_outcome(service, answers, case).empty for case in cases)


def test_the_refs_of_a_mixed_list_are_all_distinct(
    runner: CliRunner, cases: tuple[Case, ...]
) -> None:
    """``12`` (XML) and ``r12`` (record) are two rows: a list never repeats a ref."""
    case = next(item for item in cases if item.name == "all-sources")
    outcome, _code, _payload = _cli_outcome(runner, case)
    assert len(outcome.refs) == len(set(outcome.refs))
    assert all(parse_ref(ref) is not None for ref in outcome.refs)


def test_case_names_are_unique(cases: tuple[Case, ...]) -> None:
    names = [case.name for case in cases]
    assert len(names) == len(set(names))


def test_an_answer_through_the_view_model_reads_the_same_as_the_command(
    runner: CliRunner, record_set: RecordSet, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Confirm one field that needs checking; the list, the totals and the counts still agree."""
    data = tmp_path / "app-data"
    data.mkdir()
    db = data / DB_FILE_NAME
    shutil.copy(record_set.db, db)
    monkeypatch.setenv(ENV_DATA_DIR, str(data))
    service, answers = _services(db)
    vm = InvoicesViewModel(
        service, answers, _NoOpener(), english_catalog(), runner=sync_runner, page_size=ENTIRE_LIST
    )
    vm.set_filters(InvoiceFilterState(sources=frozenset(ALL_SOURCES), needs_checking=True))
    assert vm.current.rows, "the set has a record with a field to check"
    vm.select(parse_ref(vm.current.rows[0].row_ref))
    view = vm.selected
    assert view is not None
    to_check = next(field for field in view.fields if field.state_key == "contracts.state_check")
    vm.confirm(to_check.key)
    assert vm.error is None
    assert vm.answer_error is None
    everything = _case("all-sources", ALL_LISTED, _state(frozenset(ALL_SOURCES)))
    cli, cli_code, _payload = _cli_outcome(runner, everything)
    app_side = _vm_outcome(service, answers, everything)
    assert cli == app_side
    assert cli_code == _exit_code_of(app_side)
