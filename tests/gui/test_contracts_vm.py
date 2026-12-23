"""The contracts view model (M15-T11): filters, paging, totals, selection, answers, open, export.

No Qt. The services are fakes that hold fictional contracts; the English catalog is the real
``en.toml``. Paths are fictional (``Contracts/contract-1.docx``) and the parties are made up. The
fixtures of this module are imported by the other contract view tests.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from docsearch.common.errors import DocSearchError, FieldAnswerCode, FieldAnswerError
from docsearch.domain.contract_query import (
    ContractCopy,
    ContractDetail,
    ContractPage,
    ContractQuery,
    ContractRow,
)
from docsearch.domain.document_fields import (
    DocumentField,
    DocumentRecord,
    DocumentType,
    FieldAnswer,
    FieldLevel,
    FieldState,
    FieldValue,
    ReadField,
    RecordSource,
    TextSpan,
)
from docsearch.domain.document_lists import (
    DocumentSummary,
    DocumentTotals,
    ListSort,
    StoredDocument,
)
from docsearch.gui.viewmodels.background import Runner
from docsearch.gui.viewmodels.contract_filters import (
    ERROR_AMOUNT,
    ERROR_DATE,
    ContractFilterState,
)
from docsearch.gui.viewmodels.contract_ports import FieldKey
from docsearch.gui.viewmodels.contracts_vm import ContractsViewModel
from docsearch.services.export import TargetExistsError
from docsearch.services.opening import FileMovedError
from docsearch.text.amounts import format_amount
from tests.gui.search_fakes import DeferredRunner, english_catalog, sync_runner

FILES = Path("Contracts")
TARGET = Path("Exports/contracts.xlsx")
ANSWER_TIME = datetime(2026, 6, 1, 9, 0, tzinfo=UTC)
VALUE: FieldKey = ("contract_value", 0)
PARTY_B: FieldKey = ("party_name", 1)
PARTIES = ("Alpha Co", "Beta Co")


def path_of(record_id: int) -> Path:
    return FILES / f"contract-{record_id}.docx"


def _read(
    name: str,
    value: FieldValue,
    *,
    index: int = 0,
    level: FieldLevel = FieldLevel.SURE,
    reasons: tuple[str, ...] = (),
) -> ReadField:
    raw = value.isoformat() if isinstance(value, date) else str(value)
    return ReadField(
        name=name,
        raw=raw,
        value=value,
        page=1,
        level=level,
        index=index,
        span=TextSpan(0, len(raw)),
        reasons=reasons,
    )


def detail_of(
    record_id: int,
    *,
    checks: int = 0,
    value: Decimal | None = Decimal("1000000.00"),
    currency: str | None = "VND",
    copies: tuple[int, ...] = (),
) -> ContractDetail:
    """A contract with its fields; ``checks`` 1 makes the value a field to check."""
    level = FieldLevel.CHECK if checks else FieldLevel.SURE
    fields: list[DocumentField] = [
        DocumentField(_read("contract_number", f"HD-{record_id}")),
        DocumentField(_read("signing_date", date(2026, 3, 4))),
        DocumentField(_read("party_name", PARTIES[0], index=0)),
        DocumentField(_read("party_name", PARTIES[1], index=1)),
    ]
    if value is not None:
        reasons = ("no_label",) if checks else ("labelled",)
        fields.append(DocumentField(_read("contract_value", value, level=level, reasons=reasons)))
    if currency is not None:
        fields.append(DocumentField(_read("currency", currency)))
    record = DocumentRecord(
        doc_type=DocumentType.CONTRACT,
        source=RecordSource.TEXT,
        rules_version=1,
        fields=tuple(fields),
    )
    summary = DocumentSummary(
        id=record_id,
        file_id=record_id,
        doc_type=DocumentType.CONTRACT,
        title="Sale of goods",
        number=f"HD-{record_id}",
        main_date=date(2026, 3, 4),
        end_date=date(2027, 3, 4),
        currency=currency,
        value=value,
        value_settled=checks == 0 and value is not None,
        check_count=checks,
        copies=len(copies),
    )
    row = ContractRow(summary=summary, path=path_of(record_id), parties=PARTIES, appendix_of=None)
    stored = StoredDocument(
        id=record_id, file_id=record_id, content_hash=f"hash-{record_id}", record=record
    )
    found = tuple(ContractCopy(id=copy, path=path_of(copy)) for copy in copies)
    return ContractDetail(stored=stored, row=row, copies=found)


class FakeContractSource:
    """Serves the contracts it holds; records every call. Filters: party text and needs checking."""

    def __init__(
        self,
        details: tuple[ContractDetail, ...] = (),
        *,
        totals: tuple[DocumentTotals, ...] = (),
        error: Exception | None = None,
        show_error: Exception | None = None,
        export_error: Exception | None = None,
    ) -> None:
        self.details: dict[int, ContractDetail] = {item.stored.id: item for item in details}
        self.totals_rows = totals
        self.error = error
        self.show_error = show_error
        self.export_error = export_error
        self.list_queries: list[ContractQuery] = []
        self.totals_queries: list[ContractQuery] = []
        self.shown: list[int] = []
        self.exports: list[tuple[ContractQuery, Path, bool]] = []

    def _matching(self, query: ContractQuery) -> list[ContractRow]:
        rows = [item.row for _, item in sorted(self.details.items())]
        if query.party is not None:
            rows = [
                row for row in rows if query.party.casefold() in " ".join(row.parties).casefold()
            ]
        if query.needs_checking:
            rows = [row for row in rows if row.summary.check_count]
        return rows

    def list(self, query: ContractQuery) -> ContractPage:
        self.list_queries.append(query)
        if self.error is not None:
            raise self.error
        matching = self._matching(query)
        items = tuple(matching[query.offset : query.offset + query.limit])
        return ContractPage(items=items, total=len(matching), offset=query.offset)

    def totals(self, query: ContractQuery) -> tuple[DocumentTotals, ...]:
        self.totals_queries.append(query)
        if self.error is not None:
            raise self.error
        return self.totals_rows

    def show(self, record_id: int) -> ContractDetail | None:
        self.shown.append(record_id)
        if self.show_error is not None:
            raise self.show_error
        return self.details.get(record_id)

    def export_xlsx(self, query: ContractQuery, target: Path, *, overwrite: bool = False) -> int:
        self.exports.append((query, target, overwrite))
        if self.export_error is not None:
            raise self.export_error
        return len(self._matching(query))


class FakeAnswers:
    """Records every answer; refuses with ``refuse`` or fails with ``error`` when set.

    ``on_answer`` runs before the answer is decided, so a test can change the source meanwhile.
    """

    def __init__(
        self,
        *,
        refuse: FieldAnswerCode | None = None,
        error: Exception | None = None,
        on_answer: Callable[[], None] | None = None,
    ) -> None:
        self.refuse = refuse
        self.error = error
        self.on_answer = on_answer
        self.calls: list[tuple[str, int, FieldKey, FieldValue | None, str | None]] = []

    def _answer(
        self,
        method: str,
        record_id: int,
        key: FieldKey,
        seen: FieldValue | None = None,
        text: str | None = None,
    ) -> DocumentField:
        self.calls.append((method, record_id, key, seen, text))
        if self.on_answer is not None:
            self.on_answer()
        if self.error is not None:
            raise self.error
        if self.refuse is not None:
            raise FieldAnswerError("refused in the test", self.refuse)
        read = _read(key[0], "answered", index=key[1])
        return DocumentField(read, FieldAnswer(FieldState.CONFIRMED, ANSWER_TIME))

    def confirm(self, record_id: int, key: FieldKey, *, seen: FieldValue | None = None) -> Any:
        return self._answer("confirm", record_id, key, seen)

    def correct(
        self, record_id: int, key: FieldKey, text: str, *, seen: FieldValue | None = None
    ) -> Any:
        return self._answer("correct", record_id, key, seen, text)

    def reject(self, record_id: int, key: FieldKey, *, seen: FieldValue | None = None) -> Any:
        return self._answer("reject", record_id, key, seen)

    def undo(self, record_id: int, key: FieldKey) -> Any:
        return self._answer("undo", record_id, key)


class FakeOpener:
    """Records every open; raises ``error`` when one is set."""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.calls: list[tuple[Path, int, bool]] = []

    def open_file(self, path: Path, page: int, *, in_folder: bool = False) -> object:
        self.calls.append((path, page, in_folder))
        if self.error is not None:
            raise self.error
        return None


def make_vm(
    source: FakeContractSource,
    *,
    answers: FakeAnswers | None = None,
    opener: FakeOpener | None = None,
    runner: Runner = sync_runner,
    page_size: int = 2,
) -> tuple[ContractsViewModel, FakeAnswers]:
    fake_answers = answers if answers is not None else FakeAnswers()
    vm = ContractsViewModel(
        source,
        fake_answers,
        opener if opener is not None else FakeOpener(),
        english_catalog(),
        runner=runner,
        page_size=page_size,
    )
    return vm, fake_answers


def totals_of(currency: str = "VND", count: int = 2, copies: int = 1) -> DocumentTotals:
    return DocumentTotals(
        currency=currency,
        count=count,
        total=Decimal("2000000.00"),
        to_check=1,
        copies=copies,
    )


FIVE = tuple(detail_of(record_id) for record_id in range(1, 6))


# Filters and list


def test_default_query_has_no_filters_and_first_page() -> None:
    source = FakeContractSource(FIVE)
    vm, _ = make_vm(source)
    vm.refresh()
    query = source.list_queries[-1]
    assert (query.party, query.tax_code, query.currency) == (None, None, None)
    assert (query.value_min, query.value_max, query.needs_checking) == (None, None, False)
    assert (query.date_from, query.end_to, query.sort) == (None, None, ListSort.DATE_DESC)
    assert (query.offset, query.limit) == (0, 2)


def test_each_filter_reaches_the_query_as_typed_and_checked() -> None:
    source = FakeContractSource(FIVE)
    vm, _ = make_vm(source)
    vm.set_filters(
        ContractFilterState(
            party="  Alpha ",
            tax_code="5555555555",
            value_min="1000",
            value_max="2000.50",
            date_from="2026-01-01",
            date_to="2026-02-28",
            end_from="2027-01-01",
            end_to="2027-12-31",
            currency="VND",
            needs_checking=True,
            sort=ListSort.VALUE_ASC,
        )
    )
    query = source.list_queries[-1]
    assert query.party == "Alpha"
    assert query.tax_code == "5555555555"
    assert (query.value_min, query.value_max) == (Decimal("1000"), Decimal("2000.50"))
    assert (query.date_from, query.date_to) == (date(2026, 1, 1), date(2026, 2, 28))
    assert (query.end_from, query.end_to) == (date(2027, 1, 1), date(2027, 12, 31))
    assert (query.currency, query.needs_checking, query.sort) == ("VND", True, ListSort.VALUE_ASC)
    assert query.offset == 0


@pytest.mark.parametrize(
    ("state", "key"),
    [
        (ContractFilterState(value_min="abc"), ERROR_AMOUNT),
        (ContractFilterState(value_max="1000000000000000"), "contracts.error_range"),
        (ContractFilterState(date_from="2026-02-30"), ERROR_DATE),
        (ContractFilterState(end_to="soon"), ERROR_DATE),
        (ContractFilterState(value_min="2000", value_max="1000"), "contracts.error_range"),
    ],
)
def test_refused_filters_set_a_key_and_run_no_search(state: ContractFilterState, key: str) -> None:
    source = FakeContractSource(FIVE)
    vm, _ = make_vm(source)
    vm.set_filters(state)
    assert vm.filter_error == key
    assert source.list_queries == []
    assert vm.filters == state


def test_a_valid_state_clears_the_filter_error_and_loads() -> None:
    source = FakeContractSource(FIVE)
    vm, _ = make_vm(source)
    vm.set_filters(ContractFilterState(value_min="abc"))
    vm.set_filters(ContractFilterState())
    assert vm.filter_error is None
    assert len(source.list_queries) == 1


def test_reset_filters_is_the_default_state() -> None:
    source = FakeContractSource(FIVE)
    vm, _ = make_vm(source)
    vm.set_filters(ContractFilterState(party="Alpha"))
    vm.reset_filters()
    assert vm.filters == ContractFilterState()
    assert source.list_queries[-1].party is None


def test_rows_are_one_page_with_the_values_of_each_contract() -> None:
    vm, _ = make_vm(FakeContractSource(FIVE))
    vm.refresh()
    assert [row.id for row in vm.current.rows] == [1, 2]
    first = vm.current.rows[0]
    assert first.number_text == "HD-1"
    assert first.date_text == "2026-03-04"
    assert first.end_date_text == "2027-03-04"
    assert first.parties == PARTIES
    assert first.value_text == format_amount(Decimal("1000000.00"), "VND")
    assert (first.currency, first.value_settled, first.to_check, first.copies) == (
        "VND",
        True,
        0,
        0,
    )
    assert first.appendix_of is None
    assert vm.current.total == 5
    assert vm.current.page_count == 3


def test_a_row_without_value_or_number_shows_the_none_word() -> None:
    bare = detail_of(7, value=None, currency=None)
    vm, _ = make_vm(FakeContractSource((bare,)))
    vm.refresh()
    row = vm.current.rows[0]
    assert row.value_text == "none"
    assert row.currency is None


def test_a_value_to_check_is_not_settled_and_counted() -> None:
    vm, _ = make_vm(FakeContractSource((detail_of(3, checks=1),)))
    vm.refresh()
    row = vm.current.rows[0]
    assert (row.value_settled, row.to_check) == (False, 1)


def test_paging_moves_between_pages_and_stops_at_the_ends() -> None:
    vm, _ = make_vm(FakeContractSource(FIVE))
    vm.refresh()
    vm.previous_page()
    assert vm.current.page == 0
    vm.next_page()
    vm.next_page()
    assert vm.current.page == 2
    assert [row.id for row in vm.current.rows] == [5]
    vm.next_page()
    assert vm.current.page == 2


def test_page_is_clamped_when_the_list_shrank() -> None:
    source = FakeContractSource(FIVE)
    vm, _ = make_vm(source)
    vm.refresh()
    vm.next_page()
    vm.next_page()
    source.details = {1: detail_of(1)}
    vm.refresh()
    assert vm.current.page == 0
    assert [row.id for row in vm.current.rows] == [1]


def test_totals_come_from_the_service_per_currency() -> None:
    totals = (totals_of("VND", count=2, copies=1), totals_of("USD", count=1, copies=0))
    vm, _ = make_vm(FakeContractSource(FIVE, totals=totals))
    vm.refresh()
    assert [line.currency for line in vm.current.totals] == ["VND", "USD"]
    line = vm.current.totals[0]
    assert line.count == 2
    assert line.total_text == format_amount(Decimal("2000000.00"), "VND")
    assert (line.to_check, line.copies) == (1, 1)


def test_stale_list_result_is_dropped() -> None:
    runner = DeferredRunner()
    source = FakeContractSource((detail_of(1), detail_of(2)))
    vm, _ = make_vm(source, runner=runner)
    vm.set_filters(ContractFilterState(needs_checking=True))
    vm.set_filters(ContractFilterState())
    runner.run_at(1)
    runner.run_at(0)
    assert [row.id for row in vm.current.rows] == [1, 2]
    assert vm.current.loading is False


def test_loading_is_true_while_the_read_runs() -> None:
    runner = DeferredRunner()
    vm, _ = make_vm(FakeContractSource(FIVE), runner=runner)
    vm.refresh()
    assert vm.current.loading is True
    runner.run_at(0)
    assert vm.current.loading is False


def test_read_failure_sets_error_and_does_not_raise() -> None:
    vm, _ = make_vm(FakeContractSource(FIVE, error=DocSearchError("boom")))
    vm.refresh()
    assert vm.error == "contracts.error_read"
    assert vm.current.loading is False


def test_subscribers_are_told_after_a_change() -> None:
    vm, _ = make_vm(FakeContractSource(FIVE))
    seen: list[int] = []
    vm.subscribe(lambda: seen.append(1))
    vm.refresh()
    assert seen


# Selection and the contract in full


def test_selection_shows_the_contract_in_full() -> None:
    source = FakeContractSource(FIVE)
    vm, _ = make_vm(source)
    vm.select(2)
    assert vm.selected_id == 2
    assert vm.selected is not None
    assert vm.selected.id == 2
    assert vm.selected.file_name == "contract-2.docx"
    assert source.shown == [2]


def test_stale_detail_result_is_dropped() -> None:
    runner = DeferredRunner()
    vm, _ = make_vm(FakeContractSource(FIVE), runner=runner)
    vm.select(1)
    vm.select(3)
    runner.run_at(1)
    runner.run_at(0)
    assert vm.selected is not None
    assert vm.selected.id == 3


def test_vanished_contract_sets_gone_and_refreshes_the_list() -> None:
    source = FakeContractSource(FIVE)
    vm, _ = make_vm(source)
    vm.refresh()
    source.details.pop(4)
    lists_before = len(source.list_queries)
    vm.select(4)
    assert vm.error == "contracts.error_gone"
    assert vm.selected is None
    assert vm.selected_id is None
    assert len(source.list_queries) == lists_before + 1


def test_show_failure_sets_read_error() -> None:
    vm, _ = make_vm(FakeContractSource(FIVE, show_error=DocSearchError("boom")))
    vm.select(1)
    assert vm.error == "contracts.error_read"
    assert vm.selected is None


def test_clearing_the_selection() -> None:
    vm, _ = make_vm(FakeContractSource(FIVE))
    vm.select(1)
    vm.select(None)
    assert vm.selected is None
    assert vm.selected_id is None


# Answers


def test_confirm_sends_the_value_on_screen_and_reads_again() -> None:
    source = FakeContractSource(FIVE)
    answers = FakeAnswers()
    vm, _ = make_vm(source, answers=answers)
    vm.select(1)
    lists_before = len(source.list_queries)
    shown_before = len(source.shown)
    vm.confirm(VALUE)
    assert answers.calls == [("confirm", 1, VALUE, Decimal("1000000.00"), None)]
    assert vm.notice == "contracts.answered"
    assert vm.answer_error is None
    assert len(source.list_queries) == lists_before + 1
    assert len(source.shown) == shown_before + 1
    assert vm.selected_id == 1


def test_the_selection_and_the_page_stay_after_an_answer() -> None:
    source = FakeContractSource(FIVE)
    vm, _ = make_vm(source)
    vm.refresh()
    vm.next_page()
    vm.select(3)
    vm.confirm(VALUE)
    assert vm.current.page == 1
    assert vm.selected_id == 3


def test_a_refused_correction_keeps_the_text_and_changes_nothing() -> None:
    source = FakeContractSource(FIVE)
    answers = FakeAnswers(refuse=FieldAnswerCode.AMOUNT_FORM)
    vm, _ = make_vm(source, answers=answers)
    vm.select(1)
    lists_before = len(source.list_queries)
    shown_before = len(source.shown)
    vm.correct(VALUE, "12 abc")
    assert vm.answer_error == "contracts.answer_amount_form"
    assert vm.answer_error_key == VALUE
    assert vm.answer_text == "12 abc"
    assert vm.notice is None
    assert len(source.list_queries) == lists_before
    assert len(source.shown) == shown_before
    assert vm.selected is not None


def test_a_refusal_removes_the_message_of_the_answer_before() -> None:
    answers = FakeAnswers()
    vm, _ = make_vm(FakeContractSource(FIVE), answers=answers)
    vm.select(1)
    vm.confirm(VALUE)
    assert vm.notice == "contracts.answered"

    answers.refuse = FieldAnswerCode.AMOUNT_FORM
    vm.correct(VALUE, "12 abc")

    assert vm.notice is None
    assert vm.answer_error == "contracts.answer_amount_form"


def test_a_correction_that_works_clears_the_typed_text() -> None:
    vm, answers = make_vm(FakeContractSource(FIVE))
    vm.select(1)
    vm.correct(VALUE, "1500000")
    assert answers.calls[-1][4] == "1500000"
    assert vm.answer_text == ""
    assert vm.answer_error is None


def test_read_again_reloads_the_detail_and_keeps_the_error_on_the_field() -> None:
    source = FakeContractSource(FIVE)
    vm, _ = make_vm(source, answers=FakeAnswers(refuse=FieldAnswerCode.READ_AGAIN))
    vm.select(2)
    shown_before = len(source.shown)
    vm.reject(VALUE)
    assert vm.answer_error == "contracts.answer_read_again"
    assert len(source.shown) == shown_before + 1
    assert vm.selected_id == 2


def test_an_answer_that_fails_for_another_reason_sets_the_failure_key() -> None:
    vm, _ = make_vm(FakeContractSource(FIVE), answers=FakeAnswers(error=DocSearchError("boom")))
    vm.select(1)
    vm.reject(VALUE)
    assert vm.answer_error == "contracts.answer_failed"
    assert vm.answer_error_key == VALUE


def test_a_second_answer_is_ignored_while_one_runs() -> None:
    runner = DeferredRunner()
    answers = FakeAnswers()
    vm, _ = make_vm(FakeContractSource(FIVE), answers=answers, runner=runner)
    vm.select(1)
    runner.run_at(0)
    vm.confirm(VALUE)
    assert vm.answering is True
    vm.reject(VALUE)
    assert len(runner.jobs) == 1
    runner.run_at(0)
    assert [call[0] for call in answers.calls] == ["confirm"]
    assert vm.answering is False


def test_an_answer_without_a_selected_contract_runs_nothing() -> None:
    answers = FakeAnswers()
    vm, _ = make_vm(FakeContractSource(FIVE), answers=answers)
    vm.confirm(VALUE)
    vm.undo(VALUE)
    assert answers.calls == []


def test_undo_sends_the_key_only() -> None:
    answers = FakeAnswers()
    vm, _ = make_vm(FakeContractSource(FIVE), answers=answers)
    vm.select(1)
    vm.undo(VALUE)
    assert answers.calls == [("undo", 1, VALUE, None, None)]


def test_an_answer_that_ends_after_the_selection_changed_updates_the_list_only() -> None:
    runner = DeferredRunner()
    source = FakeContractSource(FIVE)
    vm, _ = make_vm(source, answers=FakeAnswers(), runner=runner)
    vm.select(1)
    runner.run_at(0)
    vm.confirm(VALUE)
    vm.select(2)
    runner.run_at(0)
    while runner.jobs:
        runner.run_at(0)
    assert source.shown == [1, 2]
    assert vm.selected_id == 2
    assert vm.selected is not None
    assert vm.selected.id == 2
    assert vm.notice == "contracts.answered"


def test_a_refusal_that_ends_after_the_selection_changed_shows_nothing() -> None:
    runner = DeferredRunner()
    answers = FakeAnswers(refuse=FieldAnswerCode.AMOUNT_FORM)
    vm, _ = make_vm(FakeContractSource(FIVE), answers=answers, runner=runner)
    vm.select(1)
    runner.run_at(0)
    vm.correct(VALUE, "x")
    vm.select(2)
    runner.run_at(0)
    while runner.jobs:
        runner.run_at(0)
    assert vm.answer_error is None
    assert vm.answer_text == ""


def test_a_contract_that_no_longer_matches_the_filter_stays_open() -> None:
    source = FakeContractSource((detail_of(1, checks=1), detail_of(2)))

    def settle() -> None:
        source.details[1] = detail_of(1)

    vm, _ = make_vm(source, answers=FakeAnswers(on_answer=settle))
    vm.set_filters(ContractFilterState(needs_checking=True))
    vm.select(1)
    vm.confirm(VALUE)
    assert [row.id for row in vm.current.rows] == []
    assert vm.selected_id == 1
    assert vm.selected is not None


# Open and export


def test_open_and_show_in_folder_use_the_contracts_file_at_page_one() -> None:
    opener = FakeOpener()
    vm, _ = make_vm(FakeContractSource(FIVE), opener=opener)
    vm.open_file()
    vm.show_in_folder()
    vm.select(1)
    vm.open_file()
    vm.show_in_folder()
    assert opener.calls == [(path_of(1), 1, False), (path_of(1), 1, True)]


def test_a_moved_file_sets_error_moved_and_other_failures_error_action() -> None:
    vm, _ = make_vm(FakeContractSource(FIVE), opener=FakeOpener(FileMovedError("gone")))
    vm.select(1)
    vm.open_file()
    assert vm.error == "error.moved"
    vm2, _ = make_vm(FakeContractSource(FIVE), opener=FakeOpener(DocSearchError("boom")))
    vm2.select(1)
    vm2.open_file()
    assert vm2.error == "error.action"


def test_export_writes_every_match_not_only_this_page() -> None:
    source = FakeContractSource(FIVE)
    vm, _ = make_vm(source)
    vm.set_filters(ContractFilterState(needs_checking=False))
    vm.export(TARGET, overwrite=True)
    query, target, overwrite = source.exports[-1]
    assert (query.offset, target, overwrite) == (0, TARGET, True)
    assert vm.notice == "contracts.exported"
    assert vm.notice_count == 5


def test_existing_target_sets_export_exists() -> None:
    vm, _ = make_vm(FakeContractSource(FIVE, export_error=TargetExistsError("exists")))
    vm.export(TARGET)
    assert vm.error == "error.export_exists"
    assert vm.notice is None


def test_nothing_to_export_sets_export_empty_and_writes_nothing() -> None:
    source = FakeContractSource(FIVE)
    vm, _ = make_vm(source)
    vm.set_filters(ContractFilterState(party="No such party"))
    vm.export(TARGET)
    assert vm.error == "error.export_empty"
    assert source.exports == []


def test_export_failure_sets_error_export_without_raising() -> None:
    vm, _ = make_vm(FakeContractSource(FIVE, export_error=DocSearchError("boom")))
    vm.export(TARGET)
    assert vm.error == "error.export"


def test_a_service_error_is_never_raised_out_of_the_view_model() -> None:
    vm, _ = make_vm(FakeContractSource(FIVE, error=DocSearchError("boom")))
    vm.refresh()
    vm.select(1)
    vm.export(TARGET)
    assert vm.error == "error.export"


@pytest.mark.parametrize(
    "module",
    ["contracts_vm", "contract_answers", "contract_filters", "contract_views", "contract_ports"],
)
def test_contract_view_modules_have_no_qt_import(module: str) -> None:
    root = Path(__file__).resolve().parents[2]
    text = (root / "src" / "docsearch" / "gui" / "viewmodels" / f"{module}.py").read_text(
        encoding="utf-8"
    )
    assert "PySide6" not in text
