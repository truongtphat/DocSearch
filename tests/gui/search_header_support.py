"""Shared fakes and fixtures of the search header tests (M14-T08).

The fakes are synthetic (``Contracts/file-N.pdf``); nothing here reads an index or a document.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

import pytest
from PySide6.QtWidgets import (
    QMainWindow,
)
from pytestqt.qtbot import QtBot

from docsearch.domain.saved_search import SavedSearch, SavedSearchKind
from docsearch.domain.search_explain import SearchExplanation
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.views.search_page import SearchPage
from docsearch.gui.widgets.chips import FilterChip
from docsearch.search.query import FilterSpec, SearchMode
from docsearch.services.search import FileSearchResult, SearchResult
from tests.gui.search_fakes import (
    FakeSearchService,
    FakeStatusSource,
    english_catalog,
    sync_runner,
)

ALL_KEY = "all"
PDF_TOTAL = 12
WORD_TOTAL = 5
EXCEL_TOTAL = 2
KIND_TOTALS: dict[tuple[str, ...], int] = {
    (): PDF_TOTAL + WORD_TOTAL + EXCEL_TOTAL,
    ("pdf",): PDF_TOTAL,
    ("doc", "docx"): WORD_TOTAL,
    ("xlsx",): EXCEL_TOTAL,
}
SAVED_TIME = datetime(2026, 1, 1, tzinfo=UTC)


class KindedService(FakeSearchService):
    """Per-kind file totals for the chips, and one explanation for every result."""

    def __init__(self, *, explanation: SearchExplanation | None = None) -> None:
        super().__init__(total=3)
        self.explanation = explanation
        self.count_calls: list[tuple[str, ...]] = []

    def search(self, text: str, **kwargs: Any) -> SearchResult:
        result = super().search(text, **kwargs)
        return replace(result, explanation=self.explanation)

    def search_files(
        self, text: str, *, filters: FilterSpec | None = None, page: int = 1, **kwargs: Any
    ) -> FileSearchResult:
        kinds = () if filters is None else tuple(sorted(filters.kinds))
        self.count_calls.append(kinds)
        total = KIND_TOTALS.get(kinds, 0)
        return FileSearchResult(
            groups=(),
            total_files=total,
            total_hits=total,
            page=page,
            page_size=kwargs.get("page_size", 1),
            elapsed=0.0,
            filters=filters,
            explanation=self.explanation,
        )


class FakeSaved:
    """Stands in for ``SavedSearchesViewModel``: lists, and the calls the header makes."""

    def __init__(
        self, recent: tuple[SavedSearch, ...] = (), saved: tuple[SavedSearch, ...] = ()
    ) -> None:
        self.recent = recent
        self.saved = saved
        self.error: str | None = None
        self.rerun_calls: list[int] = []
        self.renamed: list[tuple[int, str]] = []
        self.deleted: list[int] = []

    def subscribe(self, callback: Callable[[], None]) -> Callable[[], None]:
        del callback
        return lambda: None

    def refresh(self) -> None:
        """Nothing to read in the fake."""

    def rerun(self, search_id: int) -> None:
        self.rerun_calls.append(search_id)

    def rename(self, search_id: int, name: str) -> None:
        self.renamed.append((search_id, name))

    def delete(self, search_id: int) -> None:
        self.deleted.append(search_id)


def saved_entry(search_id: int, name: str, query: str = "hop dong") -> SavedSearch:
    return SavedSearch(
        id=search_id,
        name=name,
        kind=SavedSearchKind.SAVED,
        query=query,
        mode=SearchMode.NORMAL,
        filters=FilterSpec(),
        created_at=SAVED_TIME,
        last_used_at=SAVED_TIME,
    )


def make_search(service: Any, catalog: Catalog) -> SearchViewModel:
    return SearchViewModel(
        service=service,
        status=FakeStatusSource(),
        index_exists=lambda: True,
        catalog=catalog,
        runner=sync_runner,
        counts_enabled=True,
    )


def make_page(
    qtbot: QtBot,
    search: SearchViewModel,
    catalog: Catalog,
    saved: Any = None,
) -> SearchPage:
    host = QMainWindow()
    qtbot.addWidget(host)
    page = SearchPage(search, catalog, host, saved=saved)
    host.setCentralWidget(page)
    host.resize(900, 700)
    host.show()
    qtbot.waitExposed(host)
    return page


def chip(page: SearchPage, label: str) -> FilterChip:
    matches = [item for item in page.findChildren(FilterChip) if item.label == label]
    assert len(matches) == 1, label
    return matches[0]


@pytest.fixture
def catalog() -> Catalog:
    return english_catalog()


@pytest.fixture
def kinded(catalog: Catalog) -> tuple[KindedService, SearchViewModel]:
    service = KindedService()
    return service, make_search(service, catalog)
