"""The invoices view model (M13-T10): filters, paging, totals, selection, actions, export. No Qt.

The source and the opener are fakes; the English catalog is the real ``en.toml``. Paths are
fictional (``Invoices/alpha.pdf``) and the tax codes are made up.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from docsearch.common.errors import DocSearchError
from docsearch.domain.invoice import (
    CurrencyTotals,
    EInvoice,
    InvoiceFlag,
    InvoiceLine,
    InvoiceSort,
    InvoiceSummary,
    Party,
    RateSummary,
    StoredInvoice,
)
from docsearch.domain.invoice_list import (
    InvoiceListPage,
    InvoiceListQuery,
    InvoiceListTotals,
    InvoiceListTotalsReport,
    InvoiceRow,
    InvoiceSource,
)
from docsearch.domain.invoice_query import InvoiceDetail, InvoiceQuery
from docsearch.domain.invoice_record import InvoiceRecordDetail, InvoiceRef, RefKind
from docsearch.domain.search_spec import Period
from docsearch.gui.viewmodels.background import Runner
from docsearch.gui.viewmodels.invoice_filters import InvoiceFilterState
from docsearch.gui.viewmodels.invoice_views import TotalsRow
from docsearch.gui.viewmodels.invoices_vm import InvoicesViewModel
from docsearch.services.export import ExportError, TargetExistsError
from docsearch.services.opening import FileMovedError
from tests.gui.search_fakes import DeferredRunner, english_catalog, sync_runner

XML = Path("Invoices/alpha.xml")
PDF = Path("Invoices/alpha.pdf")
TARGET = Path("Exports/invoices.xlsx")


def summary(
    invoice_id: int,
    *,
    seller: str = "Seller Alpha",
    total: str = "1000",
    currency: str = "VND",
    flags: tuple[str, ...] = (),
    pdf: int | None = None,
) -> InvoiceSummary:
    return InvoiceSummary(
        id=invoice_id,
        file_id=invoice_id,
        form="1",
        serial="C26TAA",
        number=f"{invoice_id:07d}",
        issue_date=date(2026, 3, 15),
        seller_name=seller,
        seller_tax_code="9900000001",
        buyer_name="Buyer Beta",
        buyer_tax_code="9900000002",
        currency=currency,
        subtotal=Decimal(total),
        vat_total=Decimal("0"),
        total=Decimal(total),
        flag_codes=flags,
        pdf_file_id=pdf,
    )


def einvoice() -> EInvoice:
    return EInvoice(
        form="1",
        serial="C26TAA",
        number="0000001",
        issue_date=date(2026, 3, 15),
        currency="VND",
        seller=Party("Seller Alpha", "9900000001", "1 Test Street"),
        buyer=Party("Buyer Beta", "9900000002", "2 Test Street"),
        lines=(
            InvoiceLine(
                number=1,
                name="Paper",
                unit="Box",
                quantity=Decimal("10"),
                unit_price=Decimal("2399600"),
                discount=None,
                amount=Decimal("23996000"),
                vat_rate="10%",
            ),
        ),
        rate_summaries=(RateSummary("10%", Decimal("23996000"), Decimal("2399600")),),
        subtotal=Decimal("23996000"),
        vat_total=Decimal("2399600"),
        discount_total=None,
        total=Decimal("26395601"),
        total_in_words="Twenty six million",
        signature_present=True,
    )


def detail(invoice_id: int, *, with_pdf: bool = True) -> InvoiceDetail:
    flag = InvoiceFlag(
        "total", "invoice.flag.total", (("expected", "26395600"), ("found", "26395601"))
    )
    stored = StoredInvoice(
        id=invoice_id,
        file_id=invoice_id,
        invoice=einvoice(),
        flags=(flag,),
        pdf_file_id=invoice_id if with_pdf else None,
        pdf_link="stem" if with_pdf else "none",
    )
    return InvoiceDetail(stored=stored, xml_path=XML, pdf_path=PDF if with_pdf else None)


def xml(invoice_id: int) -> InvoiceRef:
    """The ref of XML invoice ``invoice_id`` (``12``; the record ``r12`` is another ref)."""
    return InvoiceRef(RefKind.XML, invoice_id)


def xml_row(item: InvoiceSummary) -> InvoiceRow:
    """The row of the combined list for one XML invoice summary (always settled)."""
    return InvoiceRow(
        source=InvoiceSource.XML,
        id=item.id,
        file_id=item.file_id,
        form=item.form,
        serial=item.serial,
        number=item.number,
        issue_date=item.issue_date,
        seller_name=item.seller_name,
        seller_tax_code=item.seller_tax_code,
        buyer_name=item.buyer_name,
        buyer_tax_code=item.buyer_tax_code,
        currency=item.currency,
        subtotal=item.subtotal,
        vat_total=item.vat_total,
        total=item.total,
        settled=True,
        flag_codes=item.flag_codes,
        pdf_file_id=item.pdf_file_id,
    )


def list_totals(totals: tuple[CurrencyTotals, ...]) -> InvoiceListTotalsReport:
    """The totals report of the given XML totals (nothing to check, no copies)."""
    lines = tuple(
        InvoiceListTotals(
            currency=line.currency,
            count=line.count,
            subtotal=line.subtotal,
            vat_total=line.vat_total,
            total=line.total,
            to_check=0,
            copies=0,
        )
        for line in totals
    )
    return InvoiceListTotalsReport(lines=lines, without_currency=0)


class FakeInvoiceSource:
    """The list service's read side: serves the XML rows whose seller contains ``query.seller``.

    ``records`` are PDF and scan rows of the combined list (domain rows, given by the tests). Every
    call records the base query (the M13 filters, sort and paging), so the assertions read it.
    """

    def __init__(
        self,
        rows: tuple[InvoiceSummary, ...] = (),
        *,
        details: dict[int, InvoiceDetail] | None = None,
        totals: tuple[CurrencyTotals, ...] = (),
        error: Exception | None = None,
        show_error: Exception | None = None,
        export_error: Exception | None = None,
        records: tuple[InvoiceRow, ...] = (),
        record_details: dict[int, InvoiceRecordDetail] | None = None,
        totals_report: InvoiceListTotalsReport | None = None,
    ) -> None:
        self.rows = list(rows)
        self.details = dict(details or {})
        self.totals_rows = totals
        self.totals_report = totals_report
        self.sources_read: list[frozenset[InvoiceSource]] = []
        self.error = error
        self.show_error = show_error
        self.export_error = export_error
        self.records = records
        self.record_details = dict(record_details or {})
        self.list_queries: list[InvoiceQuery] = []
        self.totals_queries: list[InvoiceQuery] = []
        self.shown: list[int] = []
        self.shown_records: list[int] = []
        self.exports: list[tuple[InvoiceQuery, Path, bool]] = []

    def _matching(self, query: InvoiceListQuery) -> list[InvoiceRow]:
        combined = [xml_row(row) for row in self.rows] + list(self.records)
        combined = [row for row in combined if row.source in query.sources]
        if query.needs_checking:
            combined = [row for row in combined if row.source is not InvoiceSource.XML]
            combined = [row for row in combined if row.check_count > 0]
        if query.base.seller is None:
            return combined
        return [row for row in combined if query.base.seller in (row.seller_name or "")]

    def list(self, query: InvoiceListQuery) -> InvoiceListPage:
        self.list_queries.append(query.base)
        self.sources_read.append(query.sources)
        if self.error is not None:
            raise self.error
        matching = self._matching(query)
        offset, limit = query.base.offset, query.base.limit
        items = tuple(matching[offset : offset + limit])
        return InvoiceListPage(items=items, total=len(matching), offset=offset)

    def totals(self, query: InvoiceListQuery) -> InvoiceListTotalsReport:
        self.totals_queries.append(query.base)
        if self.error is not None:
            raise self.error
        if self.totals_report is not None:
            return self.totals_report
        return list_totals(self.totals_rows)

    def show_xml(self, invoice_id: int) -> InvoiceDetail | None:
        self.shown.append(invoice_id)
        if self.show_error is not None:
            raise self.show_error
        return self.details.get(invoice_id)

    def show_record(self, record_id: int) -> InvoiceRecordDetail | None:
        self.shown_records.append(record_id)
        if self.show_error is not None:
            raise self.show_error
        return self.record_details.get(record_id)

    def export_xlsx(self, query: InvoiceListQuery, target: Path, *, overwrite: bool = False) -> int:
        self.exports.append((query.base, target, overwrite))
        if self.export_error is not None:
            raise self.export_error
        return len(self._matching(query))


class FakeAnswers:
    """The answer service's side the view model uses: every answer is recorded, none is refused."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, int, object]] = []

    def confirm(self, record_id: int, key: tuple[str, int], *, seen: object = None) -> object:
        self.calls.append(("confirm", record_id, key))
        raise DocSearchError("the default fake answers nothing")

    def correct(
        self, record_id: int, key: tuple[str, int], text: str, *, seen: object = None
    ) -> object:
        self.calls.append(("correct", record_id, key))
        raise DocSearchError("the default fake answers nothing")

    def reject(self, record_id: int, key: tuple[str, int], *, seen: object = None) -> object:
        self.calls.append(("reject", record_id, key))
        raise DocSearchError("the default fake answers nothing")

    def undo(self, record_id: int, key: tuple[str, int]) -> object:
        self.calls.append(("undo", record_id, key))
        raise DocSearchError("the default fake answers nothing")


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
    source: FakeInvoiceSource,
    *,
    opener: FakeOpener | None = None,
    runner: Runner = sync_runner,
    page_size: int = 2,
) -> tuple[InvoicesViewModel, FakeOpener]:
    fake_opener = opener if opener is not None else FakeOpener()
    vm = InvoicesViewModel(
        source,
        FakeAnswers(),
        fake_opener,
        english_catalog(),
        runner=runner,
        page_size=page_size,
    )
    return vm, fake_opener


FIVE = tuple(summary(i, seller=f"Seller {'Alpha' if i % 2 else 'Beta'} {i}") for i in range(1, 6))


# Filters


def test_default_query_has_no_filters_and_first_page() -> None:
    source = FakeInvoiceSource(FIVE)
    vm, _ = make_vm(source)
    vm.refresh()
    query = source.list_queries[-1]
    assert (query.seller, query.buyer, query.tax_code, query.currency) == (None, None, None, None)
    assert (query.total_min, query.total_max, query.period) == (None, None, None)
    assert (query.date_from, query.date_to, query.flagged_only) == (None, None, False)
    assert (query.sort, query.offset, query.limit) == (InvoiceSort.DATE_DESC, 0, 2)


def test_default_filters_list_every_source() -> None:
    # M15-T36: the default sources are all three (XML, PDF and scan), as the command's default.
    source = FakeInvoiceSource(FIVE)
    vm, _ = make_vm(source)
    vm.refresh()
    assert source.sources_read[-1] == frozenset(InvoiceSource)
    assert InvoiceFilterState().sources == frozenset(InvoiceSource)


@pytest.mark.parametrize(
    ("state", "field", "expected"),
    [
        (InvoiceFilterState(seller="  Alpha "), "seller", "Alpha"),
        (InvoiceFilterState(buyer="Beta"), "buyer", "Beta"),
        (InvoiceFilterState(tax_code="9900000001"), "tax_code", "9900000001"),
        (InvoiceFilterState(total_min="1000"), "total_min", Decimal("1000")),
        (InvoiceFilterState(total_max="2000.50"), "total_max", Decimal("2000.50")),
        (InvoiceFilterState(period=Period.TODAY), "period", Period.TODAY),
        (InvoiceFilterState(date_from="2026-01-01"), "date_from", date(2026, 1, 1)),
        (InvoiceFilterState(date_to="2026-02-28"), "date_to", date(2026, 2, 28)),
        (InvoiceFilterState(flagged_only=True), "flagged_only", True),
        (InvoiceFilterState(currency="usd"), "currency", "USD"),
        (InvoiceFilterState(sort=InvoiceSort.TOTAL_ASC), "sort", InvoiceSort.TOTAL_ASC),
    ],
)
def test_each_filter_alone_reaches_the_query(
    state: InvoiceFilterState, field: str, expected: object
) -> None:
    source = FakeInvoiceSource(FIVE)
    vm, _ = make_vm(source)
    vm.set_filters(state)
    query = source.list_queries[-1]
    assert getattr(query, field) == expected
    assert vm.filter_error is None


def test_empty_text_means_no_filter() -> None:
    source = FakeInvoiceSource(FIVE)
    vm, _ = make_vm(source)
    vm.set_filters(InvoiceFilterState(seller="  ", total_min="", date_from=" ", currency=""))
    query = source.list_queries[-1]
    assert (query.seller, query.total_min, query.date_from, query.currency) == (
        None,
        None,
        None,
        None,
    )


@pytest.mark.parametrize(
    ("state", "key"),
    [
        (InvoiceFilterState(total_min="1e3"), "invoices.error_amount"),
        (InvoiceFilterState(total_max="1,000"), "invoices.error_amount"),
        (InvoiceFilterState(total_min="abc"), "invoices.error_amount"),
        (InvoiceFilterState(date_from="2026-02-30"), "invoices.error_date"),
        (InvoiceFilterState(date_to="15/03/2026"), "invoices.error_date"),
        (InvoiceFilterState(date_from="2026-03-02", date_to="2026-03-01"), "invoices.error_range"),
        (InvoiceFilterState(period=Period.TODAY, date_from="2026-01-01"), "invoices.error_range"),
        (InvoiceFilterState(total_min="2000", total_max="1000"), "invoices.error_range"),
    ],
)
def test_refused_filters_set_a_key_and_run_no_search(state: InvoiceFilterState, key: str) -> None:
    source = FakeInvoiceSource(FIVE)
    vm, _ = make_vm(source)
    vm.set_filters(state)
    assert vm.filter_error == key
    assert source.list_queries == []
    assert vm.filters == state


def test_a_valid_state_clears_the_filter_error_and_loads() -> None:
    source = FakeInvoiceSource(FIVE)
    vm, _ = make_vm(source)
    vm.set_filters(InvoiceFilterState(total_min="abc"))
    vm.set_filters(InvoiceFilterState(total_min="10"))
    assert vm.filter_error is None
    assert len(source.list_queries) == 1


def test_a_new_filter_goes_back_to_the_first_page() -> None:
    source = FakeInvoiceSource(FIVE)
    vm, _ = make_vm(source)
    vm.refresh()
    vm.next_page()
    vm.set_filters(InvoiceFilterState(seller="Alpha"))
    assert vm.current.page == 0
    assert source.list_queries[-1].offset == 0


def test_reset_filters_is_the_default_state() -> None:
    source = FakeInvoiceSource(FIVE)
    vm, _ = make_vm(source)
    vm.set_filters(InvoiceFilterState(seller="Alpha", flagged_only=True))
    vm.reset_filters()
    assert vm.filters == InvoiceFilterState()
    assert source.list_queries[-1].seller is None
    assert source.list_queries[-1].flagged_only is False


# List, paging and totals


def test_rows_are_one_page_with_the_text_of_each_invoice() -> None:
    source = FakeInvoiceSource((summary(1, flags=("total",), pdf=9),))
    vm, _ = make_vm(source)
    vm.refresh()
    row = vm.current.rows[0]
    assert (row.id, row.date_text, row.number_text) == (1, "2026-03-15", "1/C26TAA/0000001")
    assert (row.seller, row.buyer, row.total_text) == ("Seller Alpha", "Buyer Beta", "1.000")
    assert (row.flag_count, row.flag_badge, row.has_pdf) == (1, "!", True)


def test_paging_moves_between_pages_and_stops_at_the_ends() -> None:
    vm, _ = make_vm(FakeInvoiceSource(FIVE))
    vm.refresh()
    assert (vm.current.page, vm.current.page_count, vm.current.total) == (0, 3, 5)
    vm.previous_page()
    assert vm.current.page == 0
    vm.next_page()
    assert [row.id for row in vm.current.rows] == [3, 4]
    vm.next_page()
    assert [row.id for row in vm.current.rows] == [5]
    vm.next_page()
    assert vm.current.page == 2
    vm.previous_page()
    assert vm.current.page == 1


def test_page_is_clamped_when_the_list_shrank() -> None:
    source = FakeInvoiceSource(FIVE)
    vm, _ = make_vm(source)
    vm.refresh()
    vm.next_page()
    vm.next_page()
    source.rows = source.rows[:2]
    vm.refresh()
    assert (vm.current.page, vm.current.page_count) == (0, 1)
    assert [row.id for row in vm.current.rows] == [1, 2]


def test_totals_come_from_the_service_per_currency() -> None:
    totals = (
        CurrencyTotals("VND", 2, Decimal("1000000"), Decimal("100000"), Decimal("1100000")),
        CurrencyTotals("USD", 1, Decimal("1234.5"), Decimal("0"), Decimal("1234.5")),
    )
    source = FakeInvoiceSource(FIVE, totals=totals)
    vm, _ = make_vm(source)
    vm.refresh()
    assert vm.current.totals == (
        TotalsRow("VND", 2, "1.000.000", "100.000", "1.100.000"),
        TotalsRow("USD", 1, "1.234,50", "0,00", "1.234,50"),
    )
    assert source.totals_queries[-1].offset == 0


def test_stale_list_result_is_dropped() -> None:
    runner = DeferredRunner()
    source = FakeInvoiceSource((summary(1, seller="Alpha one"), summary(2, seller="Beta two")))
    vm, _ = make_vm(source, runner=runner)
    vm.set_filters(InvoiceFilterState(seller="Alpha"))
    vm.set_filters(InvoiceFilterState(seller="Beta"))
    runner.run_at(1)
    runner.run_at(0)
    assert [row.id for row in vm.current.rows] == [2]
    assert vm.current.loading is False


def test_loading_is_true_while_the_read_runs() -> None:
    runner = DeferredRunner()
    vm, _ = make_vm(FakeInvoiceSource(FIVE), runner=runner)
    vm.refresh()
    assert vm.current.loading is True
    runner.run_at(0)
    assert vm.current.loading is False


def test_read_failure_sets_error_and_does_not_raise() -> None:
    vm, _ = make_vm(FakeInvoiceSource(FIVE, error=DocSearchError("boom")))
    vm.refresh()
    assert vm.error == "invoices.error_read"
    assert vm.current.loading is False


def test_subscribers_are_told_after_a_change() -> None:
    vm, _ = make_vm(FakeInvoiceSource(FIVE))
    calls: list[int] = []
    unsubscribe = vm.subscribe(lambda: calls.append(1))
    vm.refresh()
    assert calls
    unsubscribe()
    before = len(calls)
    vm.refresh()
    assert len(calls) == before


# Selection


def test_selection_shows_the_invoice_in_full() -> None:
    source = FakeInvoiceSource(FIVE, details={1: detail(1)})
    vm, _ = make_vm(source)
    vm.select(xml(1))
    view = vm.selected
    assert view is not None
    assert (view.number_text, view.date_text, view.currency) == (
        "1/C26TAA/0000001",
        "2026-03-15",
        "VND",
    )
    assert view.seller.name == "Seller Alpha"
    assert view.seller.tax_code == "9900000001"
    assert view.buyer.address == "2 Test Street"
    assert view.items[0].unit_price_text == "2.399.600"
    assert view.items[0].amount_text == "23.996.000"
    assert view.rates[0].vat_text == "2.399.600"
    assert view.total_text == "26.395.601"
    assert view.total_in_words == "Twenty six million"
    assert view.signed is True
    assert view.signature_note == "Signed. This program does not check the signature."
    assert view.flags == ("The total is 26.395.601, but the lines add up to 26.395.600.",)
    assert view.pdf_note == "Linked by file name"
    assert view.can_open_pdf is True


def test_stale_detail_result_is_dropped() -> None:
    runner = DeferredRunner()
    source = FakeInvoiceSource(FIVE, details={1: detail(1), 2: detail(2)})
    vm, _ = make_vm(source, runner=runner)
    vm.select(xml(1))
    vm.select(xml(2))
    runner.run_at(1)
    runner.run_at(0)
    assert vm.selected is not None
    assert vm.selected.id == 2


def test_vanished_invoice_sets_gone_and_refreshes_the_list() -> None:
    source = FakeInvoiceSource(FIVE)
    vm, _ = make_vm(source)
    vm.select(xml(9))
    assert vm.selected is None
    assert vm.error == "invoices.error_gone"
    assert len(source.list_queries) == 1


def test_show_failure_sets_read_error() -> None:
    vm, _ = make_vm(FakeInvoiceSource(FIVE, show_error=DocSearchError("boom")))
    vm.select(xml(1))
    assert vm.selected is None
    assert vm.error == "invoices.error_read"


def test_clearing_the_selection() -> None:
    vm, _ = make_vm(FakeInvoiceSource(FIVE, details={1: detail(1)}))
    vm.select(xml(1))
    vm.select(None)
    assert vm.selected is None


def test_detail_without_pdf_cannot_open_pdf() -> None:
    vm, _ = make_vm(FakeInvoiceSource(FIVE, details={1: detail(1, with_pdf=False)}))
    vm.select(xml(1))
    assert vm.selected is not None
    assert vm.selected.can_open_pdf is False
    assert vm.selected.pdf_note == "No PDF found"


# Actions on the selected invoice


def test_open_pdf_xml_and_folder_call_the_opener_with_the_right_path() -> None:
    vm, opener = make_vm(FakeInvoiceSource(FIVE, details={1: detail(1)}))
    vm.select(xml(1))
    vm.open_pdf()
    vm.open_xml()
    vm.show_in_folder()
    assert opener.calls == [(PDF, 1, False), (XML, 1, False), (XML, 1, True)]
    assert vm.error is None


def test_moved_file_sets_error_moved() -> None:
    opener = FakeOpener(error=FileMovedError("moved", path=XML))
    vm, _ = make_vm(FakeInvoiceSource(FIVE, details={1: detail(1)}), opener=opener)
    vm.select(xml(1))
    vm.open_xml()
    assert vm.error == "error.moved"


def test_other_open_failure_sets_error_action_and_success_clears_it() -> None:
    opener = FakeOpener(error=DocSearchError("boom"))
    vm, _ = make_vm(FakeInvoiceSource(FIVE, details={1: detail(1)}), opener=opener)
    vm.select(xml(1))
    vm.open_pdf()
    assert vm.error == "error.action"
    opener.error = None
    vm.open_pdf()
    assert vm.error is None


def test_open_without_selection_or_pdf_does_nothing() -> None:
    vm, opener = make_vm(FakeInvoiceSource(FIVE, details={1: detail(1, with_pdf=False)}))
    vm.open_pdf()
    vm.open_xml()
    vm.show_in_folder()
    assert opener.calls == []
    vm.select(xml(1))
    vm.open_pdf()
    assert opener.calls == []
    vm.open_xml()
    assert opener.calls == [(XML, 1, False)]


# Export


def test_export_writes_every_match_with_no_offset_and_says_how_many() -> None:
    source = FakeInvoiceSource(FIVE)
    vm, _ = make_vm(source, page_size=2)
    vm.refresh()
    vm.next_page()
    vm.export(TARGET)
    query, target, overwrite = source.exports[-1]
    assert query.offset == 0
    assert (target, overwrite) == (TARGET, False)
    assert vm.notice == "invoices.exported"
    assert vm.notice_count == 5
    assert vm.error is None


def test_export_keeps_the_filters() -> None:
    source = FakeInvoiceSource(FIVE)
    vm, _ = make_vm(source)
    vm.set_filters(InvoiceFilterState(seller="Alpha"))
    vm.export(TARGET)
    assert source.exports[-1][0].seller == "Alpha"


def test_existing_target_sets_export_exists() -> None:
    source = FakeInvoiceSource(FIVE, export_error=TargetExistsError("exists", path=TARGET))
    vm, _ = make_vm(source)
    vm.export(TARGET)
    assert vm.error == "error.export_exists"
    assert vm.notice is None


def test_nothing_to_export_sets_export_empty_and_writes_nothing() -> None:
    source = FakeInvoiceSource(())
    vm, _ = make_vm(source)
    vm.export(TARGET)
    assert vm.error == "error.export_empty"
    assert source.exports == []


def test_export_failure_sets_error_export() -> None:
    source = FakeInvoiceSource(FIVE, export_error=ExportError("failed", path=TARGET))
    vm, _ = make_vm(source)
    vm.export(TARGET)
    assert vm.error == "error.export"


def test_read_error_while_exporting_sets_error_export_without_raising() -> None:
    source = FakeInvoiceSource(FIVE, error=DocSearchError("boom"))
    vm, _ = make_vm(source)
    vm.export(TARGET)
    assert vm.error == "error.export"


def test_service_error_is_never_raised_out_of_the_view_model() -> None:
    vm, _ = make_vm(FakeInvoiceSource(FIVE, error=DocSearchError("boom")))
    vm.refresh()
    vm.select(xml(1))
    vm.export(TARGET)
    assert vm.error == "error.export"


@pytest.mark.parametrize(
    "module",
    [
        "invoices_vm",
        "invoice_actions",
        "invoice_filters",
        "invoice_views",
        "invoice_text",
        "invoice_selection",
        "invoice_record_views",
        "invoice_list_reader",
        "field_views",
    ],
)
def test_invoice_view_modules_have_no_qt_import(module: str) -> None:
    root = Path(__file__).resolve().parents[2]
    text = (root / "src" / "docsearch" / "gui" / "viewmodels" / f"{module}.py").read_text(
        encoding="utf-8"
    )
    assert "PySide6" not in text
