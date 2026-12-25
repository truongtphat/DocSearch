"""The invoices view model over PDF and scan records (M15-T34): refs, selection, answers, open.

No Qt. The list source is the fake of ``test_invoices_vm`` (records are domain rows given by the
test); the answers are the contracts' fake, which answers by record id. Paths are fictional
(``Invoices/record-12.pdf``) and the tax codes are made up.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from docsearch.common.errors import FieldAnswerCode
from docsearch.domain.contract_query import ContractCopy
from docsearch.domain.document_fields import (
    DocumentField,
    DocumentRecord,
    DocumentType,
    FieldLevel,
    RecordSource,
)
from docsearch.domain.document_lists import StoredDocument
from docsearch.domain.invoice import InvoiceFlag
from docsearch.domain.invoice_list import (
    ALL_SOURCES,
    InvoiceListTotals,
    InvoiceListTotalsReport,
    InvoiceRow,
    InvoiceSource,
)
from docsearch.domain.invoice_record import InvoiceRecordDetail, InvoiceRef, RefKind
from docsearch.gui.viewmodels.background import Runner
from docsearch.gui.viewmodels.invoice_filters import InvoiceFilterState
from docsearch.gui.viewmodels.invoice_record_views import InvoiceRecordView
from docsearch.gui.viewmodels.invoice_views import InvoiceDetailView, row_of
from docsearch.gui.viewmodels.invoices_vm import InvoicesViewModel
from docsearch.text.amounts import format_amount
from tests.gui.search_fakes import DeferredRunner, english_catalog, sync_runner
from tests.gui.test_contracts_vm import FakeAnswers as RecordAnswers
from tests.gui.test_contracts_vm import _read
from tests.gui.test_invoices_vm import (
    FakeInvoiceSource,
    FakeOpener,
    detail,
    summary,
    xml,
)

ALL = InvoiceFilterState(sources=ALL_SOURCES)
KEY = ("total", 0)
GONE_KEY = "invoices.error_gone"


def record_ref(record_id: int) -> InvoiceRef:
    """The ref of PDF or scan record ``record_id`` (``r12``)."""
    return InvoiceRef(RefKind.RECORD, record_id)


def path_of(record_id: int) -> Path:
    return Path(f"Invoices/record-{record_id}.pdf")


def record(
    record_id: int,
    *,
    source: InvoiceSource = InvoiceSource.PDF,
    checks: int = 0,
    copies: int = 0,
    total: Decimal | None = Decimal("1000"),
    currency: str | None = "VND",
) -> InvoiceRow:
    """The domain row of one record of the list; a record with a check is not settled."""
    return InvoiceRow(
        source=source,
        id=record_id,
        file_id=record_id,
        form="1",
        serial="C26TAA",
        number=f"{record_id:07d}",
        issue_date=date(2026, 3, 15),
        seller_name="Seller Alpha",
        seller_tax_code="9900000001",
        buyer_name="Buyer Beta",
        buyer_tax_code="9900000002",
        currency=currency,
        subtotal=total,
        vat_total=Decimal("0") if total is not None else None,
        total=total,
        settled=checks == 0,
        check_count=checks,
        copies=copies,
        pdf_file_id=record_id,
    )


def record_detail(
    record_id: int, *, checks: int = 0, copies: tuple[int, ...] = ()
) -> InvoiceRecordDetail:
    """A record with its fields; ``checks`` 1 makes the total a field to check."""
    level = FieldLevel.CHECK if checks else FieldLevel.SURE
    reasons = ("low_confidence",) if checks else ("labelled",)
    fields = (
        DocumentField(_read("invoice_number", f"{record_id:07d}")),
        DocumentField(_read("seller_name", "Seller Alpha")),
        DocumentField(_read("total", Decimal("1000"), level=level, reasons=reasons)),
        DocumentField(_read("currency", "VND")),
    )
    document = DocumentRecord(
        doc_type=DocumentType.INVOICE,
        source=RecordSource.TEXT,
        rules_version=1,
        fields=fields,
    )
    stored = StoredDocument(
        id=record_id, file_id=record_id, content_hash=f"hash-{record_id}", record=document
    )
    flag = InvoiceFlag("total", "invoice.flag.total", (("expected", "1000"), ("found", "1001")))
    return InvoiceRecordDetail(
        stored=stored,
        row=record(record_id, checks=checks, copies=len(copies)),
        path=path_of(record_id),
        copies=tuple(ContractCopy(id=copy, path=path_of(copy)) for copy in copies),
        flags=(flag,),
    )


def source_with(
    *,
    rows: tuple[InvoiceRow, ...] = (),
    details: dict[int, InvoiceRecordDetail] | None = None,
) -> FakeInvoiceSource:
    """The fake of the list with the given records and their details; one XML invoice too."""
    return FakeInvoiceSource(
        (summary(12),),
        details={12: detail(12)},
        records=rows,
        record_details=details,
    )


def vm_with(
    source: FakeInvoiceSource,
    answers: RecordAnswers | None = None,
    *,
    runner: Runner = sync_runner,
    opener: FakeOpener | None = None,
) -> tuple[InvoicesViewModel, RecordAnswers, FakeOpener]:
    """A view model over ``source`` with the given answers; every row fits one page."""
    fake_answers = answers if answers is not None else RecordAnswers()
    fake_opener = opener if opener is not None else FakeOpener()
    vm = InvoicesViewModel(
        source, fake_answers, fake_opener, english_catalog(), runner=runner, page_size=10
    )
    return vm, fake_answers, fake_opener


# Rows and refs


def test_xml_12_and_record_12_are_two_rows_and_each_selection_shows_its_own() -> None:
    source = source_with(rows=(record(12),), details={12: record_detail(12)})
    vm, _, _ = vm_with(source)
    vm.set_filters(ALL)
    assert [row.row_ref for row in vm.current.rows] == ["12", "r12"]
    assert [row.source_key for row in vm.current.rows] == [
        "invoices.source_xml",
        "invoices.source_pdf",
    ]
    vm.select(xml(12))
    assert isinstance(vm.selected, InvoiceDetailView)
    assert vm.selected.id == 12
    assert vm.selected_ref == xml(12)
    vm.select(record_ref(12))
    assert isinstance(vm.selected, InvoiceRecordView)
    assert vm.selected.ref == "r12"
    assert vm.selected_ref == record_ref(12)


def test_record_rows_show_the_settled_check_count_and_copies() -> None:
    view = row_of(record(7, checks=2, copies=1))
    assert (view.settled, view.to_check, view.copies) == (False, 2, 1)
    assert (view.has_pdf, view.flag_badge, view.row_ref) == (True, "", "r7")


def test_a_missing_value_is_an_empty_text_and_a_missing_number_part_is_a_dash() -> None:
    row = InvoiceRow(
        source=InvoiceSource.SCAN,
        id=5,
        file_id=5,
        form=None,
        serial="C26",
        number=None,
        issue_date=None,
        seller_name=None,
        seller_tax_code=None,
        buyer_name=None,
        buyer_tax_code=None,
        currency=None,
        subtotal=None,
        vat_total=None,
        total=Decimal("1000.50"),
        settled=False,
        check_count=1,
        copies=0,
        pdf_file_id=5,
    )
    view = row_of(row)
    assert (view.date_text, view.seller, view.buyer, view.currency) == ("", "", "", "")
    assert view.number_text == "-/C26/-"
    assert view.total_text == "1000.50"
    assert row_of(record(6, total=None, currency=None)).total_text == ""


def test_a_list_reads_its_page_and_its_totals_once_and_nothing_per_row() -> None:
    source = source_with(rows=(record(12), record(13)))
    vm, _, _ = vm_with(source)
    vm.set_filters(ALL)
    assert len(source.list_queries) == 1
    assert len(source.totals_queries) == 1


def test_totals_show_the_records_to_check_the_copies_and_those_without_a_currency() -> None:
    report = InvoiceListTotalsReport(
        lines=(
            InvoiceListTotals(
                currency="VND",
                count=2,
                subtotal=Decimal("1000"),
                vat_total=Decimal("0"),
                total=Decimal("1000"),
                to_check=1,
                copies=2,
            ),
        ),
        without_currency=3,
    )
    vm, _, _ = vm_with(FakeInvoiceSource(totals_report=report))
    vm.set_filters(ALL)
    (line,) = vm.current.totals
    assert (line.to_check, line.copies) == (1, 2)
    assert line.total_text == format_amount(Decimal("1000"), "VND")
    assert vm.current.without_currency == 3


def test_no_source_is_refused_with_a_text_and_runs_nothing() -> None:
    source = source_with(rows=(record(12),))
    vm, _, _ = vm_with(source)
    vm.set_filters(InvoiceFilterState(sources=frozenset()))
    assert vm.filter_error == "invoices.error_sources"
    assert source.list_queries == []


def test_a_single_record_source_lists_only_that_kind() -> None:
    rows = (record(12), record(13, source=InvoiceSource.SCAN))
    source = source_with(rows=rows)
    vm, _, _ = vm_with(source)
    vm.set_filters(InvoiceFilterState(sources=frozenset({InvoiceSource.SCAN})))
    assert [row.row_ref for row in vm.current.rows] == ["r13"]


def test_needs_checking_lists_only_records_with_a_field_to_check() -> None:
    rows = (record(12), record(13, checks=1))
    source = source_with(rows=rows)
    vm, _, _ = vm_with(source)
    vm.set_filters(InvoiceFilterState(sources=ALL_SOURCES, needs_checking=True))
    assert [row.row_ref for row in vm.current.rows] == ["r13"]


# Selection


def test_a_record_selection_shows_the_record_in_full_with_its_file_and_fields() -> None:
    source = source_with(rows=(record(12),), details={12: record_detail(12, copies=(13,))})
    vm, _, _ = vm_with(source)
    vm.select(record_ref(12))
    view = vm.selected
    assert isinstance(view, InvoiceRecordView)
    assert (view.file_name, view.path) == ("record-12.pdf", str(path_of(12)))
    assert (view.settled, view.to_check) == (True, 0)
    assert view.copies == (str(path_of(13)),)
    assert view.flags == ("The total is 1.001, but the lines add up to 1.000.",)
    assert [field.key for field in view.fields] == [
        ("invoice_number", 0),
        ("seller_name", 0),
        ("total", 0),
        ("currency", 0),
    ]
    assert view.fields[2].label_key == "invoices.read_total"


def test_a_record_that_is_gone_clears_the_selection_and_reads_the_list_again() -> None:
    source = source_with(rows=(record(12),), details={})
    vm, _, _ = vm_with(source)
    before = len(source.list_queries)
    vm.select(record_ref(12))
    assert vm.selected is None
    assert vm.error == GONE_KEY
    assert source.shown_records == [12]
    assert len(source.list_queries) == before + 1


def test_a_late_record_read_is_dropped() -> None:
    runner = DeferredRunner()
    source = source_with(
        rows=(record(12), record(13)), details={12: record_detail(12), 13: record_detail(13)}
    )
    vm, _, _ = vm_with(source, runner=runner)
    vm.select(record_ref(12))
    vm.select(record_ref(13))
    runner.run_at(1)
    runner.run_at(0)
    assert vm.selected_ref == record_ref(13)


def test_passage_of_a_record_field_is_its_file_and_read_field() -> None:
    source = source_with(rows=(record(12),), details={12: record_detail(12)})
    vm, _, _ = vm_with(source)
    vm.select(record_ref(12))
    found = vm.passage_of(KEY)
    assert found is not None
    path, read = found
    assert (path, read.name) == (path_of(12), "total")


def test_passage_of_an_xml_invoice_is_none() -> None:
    vm, _, _ = vm_with(source_with(details={12: detail(12)}))
    vm.select(xml(12))
    assert vm.passage_of(KEY) is None


# Answers


@pytest.mark.parametrize(
    ("method", "call"),
    [
        ("confirm", lambda vm: vm.confirm(KEY)),
        ("reject", lambda vm: vm.reject(KEY)),
        ("correct", lambda vm: vm.correct(KEY, "1.200")),
        ("undo", lambda vm: vm.undo(KEY)),
    ],
)
def test_every_answer_goes_to_the_record_id_and_reads_the_list_and_the_record_again(
    method: str, call: Callable[[InvoicesViewModel], None]
) -> None:
    source = source_with(rows=(record(12, checks=1),), details={12: record_detail(12, checks=1)})
    vm, answers, _ = vm_with(source)
    vm.set_filters(ALL)
    vm.select(record_ref(12))
    lists, shown = len(source.list_queries), len(source.shown_records)
    call(vm)
    assert [item[:3] for item in answers.calls] == [(method, 12, KEY)]
    assert vm.notice == "invoices.answered"
    assert len(source.list_queries) == lists + 1
    assert len(source.shown_records) == shown + 1


def test_a_refused_correction_keeps_its_text_and_shows_the_invoice_text_of_the_code() -> None:
    answers = RecordAnswers(refuse=FieldAnswerCode.NO_INDEX)
    source = source_with(rows=(record(12, checks=1),), details={12: record_detail(12, checks=1)})
    vm, _, _ = vm_with(source, answers)
    vm.select(record_ref(12))
    vm.correct(KEY, "1.200")
    assert vm.answer_text == "1.200"
    assert vm.answer_error == "invoices.answer_no_index"
    assert vm.answer_error_key == KEY
    assert vm.notice is None


def test_an_unknown_record_refusal_has_the_invoice_text_and_other_codes_keep_theirs() -> None:
    source = source_with(rows=(record(12),), details={12: record_detail(12)})
    vm, _, _ = vm_with(source, RecordAnswers(refuse=FieldAnswerCode.UNKNOWN_RECORD))
    vm.select(record_ref(12))
    vm.confirm(KEY)
    assert vm.answer_error == "invoices.answer_unknown_record"
    other, _, _ = vm_with(source, RecordAnswers(refuse=FieldAnswerCode.AMOUNT_FORM))
    other.select(record_ref(12))
    other.correct(KEY, "x")
    assert other.answer_error == "contracts.answer_amount_form"


def test_read_again_reloads_the_record_and_keeps_the_refusal_on_its_field() -> None:
    source = source_with(rows=(record(12),), details={12: record_detail(12)})
    vm, _, _ = vm_with(source, RecordAnswers(refuse=FieldAnswerCode.READ_AGAIN))
    vm.select(record_ref(12))
    shown = len(source.shown_records)
    vm.reject(KEY)
    assert len(source.shown_records) == shown + 1
    assert vm.answer_error == "contracts.answer_read_again"


def test_answers_on_an_xml_invoice_do_nothing() -> None:
    answers = RecordAnswers()
    vm, _, _ = vm_with(source_with(details={12: detail(12)}), answers)
    vm.select(xml(12))
    vm.confirm(KEY)
    vm.correct(KEY, "1")
    vm.reject(KEY)
    vm.undo(KEY)
    assert answers.calls == []
    assert vm.answer_error is None


def test_an_answer_that_ends_after_the_selection_changed_updates_the_list_only() -> None:
    runner = DeferredRunner()
    answers = RecordAnswers()
    source = source_with(
        rows=(record(12, checks=1), record(13)),
        details={12: record_detail(12, checks=1), 13: record_detail(13)},
    )
    vm, _, _ = vm_with(source, answers, runner=runner)
    vm.set_filters(ALL)
    runner.run_at(0)
    vm.select(record_ref(12))
    runner.run_at(0)
    vm.confirm(KEY)
    vm.select(record_ref(13))
    runner.run_at(1)  # the record 13 is shown
    runner.run_at(0)  # the answer for record 12 ends now
    assert vm.selected_ref == record_ref(13)
    assert len(answers.calls) == 1
    assert source.shown_records == [12, 13]


def test_a_record_that_leaves_the_list_by_its_answer_stays_open() -> None:
    answers = RecordAnswers()
    source = source_with(rows=(record(12, checks=1),), details={12: record_detail(12, checks=1)})
    answers.on_answer = lambda: setattr(source, "records", ())
    vm, _, _ = vm_with(source, answers)
    vm.set_filters(InvoiceFilterState(sources=ALL_SOURCES, needs_checking=True))
    vm.select(record_ref(12))
    vm.confirm(KEY)
    assert vm.current.rows == ()
    assert vm.selected_ref == record_ref(12)


# Open and export


def test_open_and_show_in_folder_use_the_record_file_and_open_xml_does_nothing() -> None:
    opener = FakeOpener()
    source = source_with(rows=(record(12),), details={12: record_detail(12)})
    vm, _, _ = vm_with(source, opener=opener)
    vm.select(record_ref(12))
    vm.open_pdf()
    vm.open_xml()
    vm.show_in_folder()
    assert opener.calls == [(path_of(12), 1, False), (path_of(12), 1, True)]


def test_export_counts_the_rows_of_every_source_the_filters_name() -> None:
    source = source_with(rows=(record(12), record(13, source=InvoiceSource.SCAN)))
    vm, _, _ = vm_with(source)
    vm.set_filters(ALL)
    target = Path("Exports/invoices.xlsx")
    vm.export(target)
    assert vm.notice_count == 3
    assert vm.error is None
