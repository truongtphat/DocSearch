"""Feature baseline, part 7 (M14-T23): invoices filters, sort, totals and export.

The synthetic e-invoice set is indexed once for the module through the real index; the invoices
view model reads it through the real invoice service. Features are reached through
``baseline_locators``.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from openpyxl import load_workbook

from docsearch.common.paths import ENV_DATA_DIR
from docsearch.domain.invoice import InvoiceSort
from docsearch.gui.viewmodels.background import run_now
from docsearch.gui.viewmodels.invoice_filters import InvoiceFilterState
from docsearch.services.indexing import open_default_index
from tests.gui.baseline_locators import locate
from tests.gui.baseline_support import indexed, world  # noqa: F401 - pytest fixtures and helpers from baseline_support
from tests.gui.search_fakes import (
    english_catalog,
)
from tests.gui.test_invoices_vm import FakeAnswers
from tests.support.cli_env import ENV_CONFIG
from tests.support.invoice_index import Truth, index_dataset, load_truth

pytestmark = pytest.mark.gui


pytestmark = pytest.mark.gui


InvoicesViewModel = locate("invoices_vm")


InvoiceSearch = locate("invoice_list_service")


@dataclass(frozen=True, slots=True)
class InvoiceWorld:
    """The indexed e-invoice set: the app-data folder that holds it and the truth of each file."""

    data_dir: Path
    truth: tuple[Truth, ...]


@pytest.fixture(scope="module")
def invoice_world(tmp_path_factory: pytest.TempPathFactory) -> Iterator[InvoiceWorld]:
    """The synthetic e-invoice set, indexed once for this module through the real index."""
    data_dir = tmp_path_factory.mktemp("baseline_invoices") / "app-data"
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv(ENV_DATA_DIR, str(data_dir))
        patch.delenv(ENV_CONFIG, raising=False)
        dataset = index_dataset(
            tmp_path_factory.mktemp("baseline_docs") / "docs", open_default_index
        )
        yield InvoiceWorld(data_dir, load_truth(dataset, open_default_index))


class _NoOpener:
    """The invoices test opens no file."""

    def open_file(self, path: Path, page: int, *, in_folder: bool = False) -> None:
        raise AssertionError(f"the baseline opens no file: {path}")


def test_invoices_filters_sort_totals_and_export(
    invoice_world: InvoiceWorld, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(ENV_DATA_DIR, str(invoice_world.data_dir))
    invoice_truth = invoice_world.truth
    today = max(item.invoice.issue_date for item in invoice_truth)
    service = InvoiceSearch(open_default_index, today=lambda: today, index_exists=lambda: True)
    vm = InvoicesViewModel(service, FakeAnswers(), _NoOpener(), english_catalog(), runner=run_now)

    vm.refresh()
    everything = vm.current.total
    assert everything == len(invoice_truth)
    assert vm.current.totals, "totals are shown per currency"

    vm.set_filters(InvoiceFilterState(flagged_only=True))
    flagged = vm.current.total
    assert flagged == sum(1 for item in invoice_truth if item.flags)
    assert 0 < flagged <= everything

    vm.set_filters(InvoiceFilterState(sort=InvoiceSort.DATE_ASC))
    oldest_first = vm.current.rows[0].id
    vm.set_filters(InvoiceFilterState(sort=InvoiceSort.DATE_DESC))
    newest_first = vm.current.rows[0].id
    assert oldest_first != newest_first

    vm.reset_filters()
    assert vm.current.total == everything

    target = tmp_path / "invoices.xlsx"
    vm.export(target)
    assert target.is_file()
    workbook = load_workbook(target, read_only=True)
    try:
        sheet = workbook.active
        assert sheet is not None
        data_rows = sum(1 for _ in sheet.iter_rows(min_row=2, values_only=True))
    finally:
        workbook.close()
    assert data_rows == everything
