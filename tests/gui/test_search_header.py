"""The header of the Search tab (M14-T08): type chips with counts, the Advanced chip, the history
menu, the "Searching for" strip, the search box, and the results ⋯ menu.

The fakes are synthetic (``Contracts/file-N.pdf``); the counts test uses the shared GUI index.
"""

from __future__ import annotations

from typing import Any

import pytest
from PySide6.QtGui import QFontDatabase, QFontMetrics
from PySide6.QtWidgets import (
    QApplication,
)
from pytestqt.qtbot import QtBot

from docsearch.cli.commands.search_print import searching_for_line
from docsearch.config.settings import Settings
from docsearch.domain.enums import FileKind
from docsearch.domain.search_spec import SortOrder
from docsearch.gui.i18n import Catalog
from docsearch.gui.theme import ThemeController
from docsearch.gui.theme.fonts import load_fonts
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.widgets.keycap import Keycap
from docsearch.services.search import SearchService
from tests.gui.baseline_support import first_hit_case, golden, indexed, world  # noqa: F401
from tests.gui.search_fakes import FICTIONAL_FOLDER, english_catalog
from tests.gui.search_header_support import (
    EXCEL_TOTAL,
    PDF_TOTAL,
    WORD_TOTAL,
    FakeSaved,
    KindedService,
    chip,
    make_page,
    make_search,
)

pytestmark = pytest.mark.gui


@pytest.fixture
def catalog() -> Catalog:
    return english_catalog()


@pytest.fixture
def kinded(catalog: Catalog) -> tuple[KindedService, SearchViewModel]:
    service = KindedService()
    return service, make_search(service, catalog)


def test_each_chip_sets_its_types_and_runs_one_search(
    qtbot: QtBot, catalog: Catalog, kinded: tuple[KindedService, SearchViewModel]
) -> None:
    service, search = kinded
    page = make_page(qtbot, search, catalog)
    page._edit.setText("hop dong")
    expected = {
        "PDF": frozenset({FileKind.PDF}),
        "Word": frozenset({FileKind.DOCX, FileKind.DOC}),
        "Excel": frozenset({FileKind.XLSX}),
    }
    for label, kinds in expected.items():
        search.set_types(())
        calls_before = len(service.calls)
        chip(page, label).click()
        assert search.types == kinds, label
        assert len(service.calls) == calls_before + 1, label
        assert chip(page, label).isChecked()
        assert not chip(page, "All").isChecked()


def test_all_clears_the_kinds_and_two_chips_together_add_up(
    qtbot: QtBot, catalog: Catalog, kinded: tuple[KindedService, SearchViewModel]
) -> None:
    _service, search = kinded
    page = make_page(qtbot, search, catalog)
    chip(page, "PDF").click()
    chip(page, "Word").click()
    assert search.types == frozenset({FileKind.PDF, FileKind.DOCX, FileKind.DOC})
    assert chip(page, "PDF").isChecked() and chip(page, "Word").isChecked()
    chip(page, "All").click()
    assert search.types == frozenset()
    assert chip(page, "All").isChecked()
    assert not chip(page, "PDF").isChecked()


def test_chip_click_keeps_query_sort_folder_and_dates(
    qtbot: QtBot, catalog: Catalog, kinded: tuple[KindedService, SearchViewModel]
) -> None:
    _service, search = kinded
    page = make_page(qtbot, search, catalog)
    page._edit.setText("hop dong")
    search.set_sort(SortOrder.NEWEST)
    search.set_folder(FICTIONAL_FOLDER)
    search.set_dates(search.date_from, None)
    chip(page, "PDF").click()
    assert search.query == "hop dong"
    assert search.sort is SortOrder.NEWEST
    assert search.folder == FICTIONAL_FOLDER
    assert search.types == frozenset({FileKind.PDF})


def test_chips_and_the_advanced_boxes_stay_in_step_both_ways(
    qtbot: QtBot, catalog: Catalog, kinded: tuple[KindedService, SearchViewModel]
) -> None:
    _service, search = kinded
    page = make_page(qtbot, search, catalog)
    chip(page, "Excel").click()
    page.filters.panel.pdf.setChecked(True)
    assert search.types == frozenset({FileKind.XLSX, FileKind.PDF})
    assert chip(page, "PDF").isChecked() and chip(page, "Excel").isChecked()
    page.filters.panel.word.setChecked(True)
    assert search.types == frozenset({FileKind.XLSX, FileKind.PDF, FileKind.DOCX, FileKind.DOC})
    chip(page, "PDF").click()
    assert not page.filters.panel.pdf.isChecked()
    assert page.filters.panel.word.isChecked()


def test_chip_counts_show_the_type_counts_and_hide_when_none(
    qtbot: QtBot, catalog: Catalog, kinded: tuple[KindedService, SearchViewModel]
) -> None:
    _service, search = kinded
    page = make_page(qtbot, search, catalog)
    page._edit.setText("hop dong")
    search.run()
    counts = search.type_counts
    assert counts is not None
    assert chip(page, "PDF").text() == f"PDF ({PDF_TOTAL})"
    assert chip(page, "Word").text() == f"Word ({WORD_TOTAL})"
    assert chip(page, "Excel").text() == f"Excel ({EXCEL_TOTAL})"
    assert chip(page, "All").text() == f"All ({counts.total})"
    page._edit.clear()
    search.set_folder(FICTIONAL_FOLDER)
    search.run()  # a browse has no words, so no counts
    assert search.type_counts is None
    assert chip(page, "PDF").text() == "PDF"


def test_counts_equal_the_grouped_totals_per_type_on_the_synthetic_corpus(
    catalog: Catalog,
    indexed: Any,  # noqa: F811 - pytest fixture from baseline_support
    golden: Any,  # noqa: F811 - pytest fixture from baseline_support
) -> None:
    case = first_hit_case(golden, indexed.root)
    service = SearchService(Settings())
    search = make_search(service, catalog)
    search.set_grouped(True)
    search.set_query(case.text)
    search.run()
    counts = search.type_counts
    assert counts is not None and counts.total > 0
    for kinds, expected in (
        ((FileKind.PDF,), counts.pdf),
        ((FileKind.DOCX, FileKind.DOC), counts.word),
        ((FileKind.XLSX,), counts.excel),
    ):
        search.set_types(kinds)
        search.run()
        assert search.total == expected, kinds
    assert counts.total >= counts.pdf and counts.total >= counts.word


def test_clear_button_empties_the_box_and_the_query(
    qtbot: QtBot, catalog: Catalog, kinded: tuple[KindedService, SearchViewModel]
) -> None:
    _service, search = kinded
    page = make_page(qtbot, search, catalog)
    assert page._edit.isClearButtonEnabled()
    page._edit.setText("hop dong")
    assert search.query == "hop dong"
    page._edit.clear()
    assert search.query == ""


def test_enter_keycap_follows_the_text(
    qtbot: QtBot, catalog: Catalog, kinded: tuple[KindedService, SearchViewModel]
) -> None:
    _service, search = kinded
    page = make_page(qtbot, search, catalog)
    keycap = next(item for item in page.findChildren(Keycap) if item.text() == "Enter")
    assert keycap.isHidden()
    page._edit.setText("abc")
    assert not keycap.isHidden()
    page._edit.setText("")
    assert keycap.isHidden()


def test_strip_names_the_explanation_words_like_the_cli_line(
    qtbot: QtBot, catalog: Catalog
) -> None:
    explanation = SearchService(Settings()).explain("thanh toán 1.500.000 15/03/2024")
    service = KindedService(explanation=explanation)
    search = make_search(service, catalog)
    page = make_page(qtbot, search, catalog)
    search.set_query("thanh toán 1.500.000 15/03/2024")
    search.run()
    assert search.explanation is explanation
    strip = page._header._strip
    assert not strip.isHidden()
    cli_line = searching_for_line(explanation) or ""
    for group in (explanation.words, explanation.amounts, explanation.dates):
        for word in group:
            assert word in strip.text(), word
            assert word in cli_line, word
    assert strip.text().startswith("Searching for: ")


def test_strip_is_hidden_without_an_explanation(
    qtbot: QtBot, catalog: Catalog, kinded: tuple[KindedService, SearchViewModel]
) -> None:
    _service, search = kinded
    page = make_page(qtbot, search, catalog)
    assert page._header._strip.isHidden()
    page._edit.setText("")
    search.run()
    assert search.explanation is None
    assert page._header._strip.isHidden()


def test_options_chip_folds_the_panel_and_keeps_the_badge(
    qtbot: QtBot, catalog: Catalog, kinded: tuple[KindedService, SearchViewModel]
) -> None:
    _service, search = kinded
    page = make_page(qtbot, search, catalog)
    toggle = page.filters._toggle
    assert toggle.property("role") == "chip"
    assert page.filters.panel.isHidden()
    toggle.click()
    assert not page.filters.panel.isHidden()
    search.set_types([FileKind.PDF])
    assert toggle.text().endswith(catalog.t("advanced.badge", count=1))


def test_header_texts_come_from_the_catalog_in_both_languages(
    qtbot: QtBot, catalog: Catalog, kinded: tuple[KindedService, SearchViewModel]
) -> None:
    _service, search = kinded
    page = make_page(qtbot, search, catalog, saved=FakeSaved())
    toggles: dict[str, str] = {}
    for language in ("vi", "en"):
        catalog.set_language(language)
        assert chip(page, catalog.t("chips.word")).text() == catalog.t("chips.word")
        assert page._edit.placeholderText() == catalog.t("search.placeholder")
        assert page.filters._toggle.text() == catalog.t("advanced.toggle_closed")
        toggles[language] = page.filters._toggle.text()
    assert toggles == {"vi": "Thêm tùy chọn ▾", "en": "Advanced ▾"}


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_header_chips_and_strip_fit_stacked_diacritics(
    qtbot: QtBot, catalog: Catalog, mode: str
) -> None:
    app = QApplication.instance()
    assert isinstance(app, QApplication)
    controller = ThemeController(app, load_fonts(QFontDatabase()), mode, lambda: "light")
    explanation = SearchService(Settings()).explain("hợp đồng thuê nhà")
    search = make_search(KindedService(explanation=explanation), catalog)
    page = make_page(qtbot, search, catalog)
    search.set_query("hợp đồng thuê nhà")
    search.run()
    app.processEvents()
    metrics = QFontMetrics(page._header._strip.font())
    text_height = metrics.ascent() + metrics.descent()
    strip = page._header._strip
    assert strip.sizeHint().height() >= text_height, mode
    assert strip.minimumSizeHint().height() >= text_height, mode
    pdf = chip(page, "PDF")
    assert pdf.sizeHint().height() >= text_height, mode
    controller.deleteLater()
