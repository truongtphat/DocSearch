"""The passage pane (M15-T26), offscreen: the line of each state, the note, the canvas, the language
change, the focus, and ``dispose``. The view model is real; the service is the fake of
``test_passage_vm`` (synthetic data only).
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QWidget
from pytestqt.qtbot import QtBot

from docsearch.domain.document_fields import ReadField
from docsearch.gui.i18n import Catalog, load_catalog
from docsearch.gui.viewmodels.background import Runner
from docsearch.gui.viewmodels.contract_ports import FieldKey
from docsearch.gui.viewmodels.passage_vm import PassageViewModel
from docsearch.gui.views.passage_pane import PassagePane
from docsearch.gui.widgets.page_canvas import PageCanvas
from docsearch.services.preview import PagePreview, PreviewMissingError
from tests.gui.search_fakes import DeferredRunner, english_catalog, sync_runner
from tests.gui.test_passage_vm import FILE, FakeLayout, FakePassageService, field, page_with_mark

pytestmark = pytest.mark.gui

PASSAGE_WAIT_MS = 300  # longer than the 150 ms wait before a page loads
EN_UNMARKED = "DocSearch cannot point to the passage on this page."
VI_UNMARKED = "DocSearch không chỉ ra được đoạn này trên trang."


def _catalog(language: str) -> Catalog:
    catalog = load_catalog()
    catalog.set_language(language)
    return catalog


def _pane(
    qtbot: QtBot,
    *,
    service: FakePassageService | None = None,
    runner: Runner = sync_runner,
    catalog: Catalog | None = None,
    layout: FakeLayout | None = None,
) -> tuple[PassagePane, PassageViewModel]:
    text = english_catalog() if catalog is None else catalog
    vm = PassageViewModel(
        service=FakePassageService() if service is None else service,
        layout=FakeLayout() if layout is None else layout,
        runner=runner,
    )
    pane = PassagePane(vm, text, _request)
    qtbot.addWidget(pane)
    pane.resize(360, 420)
    return pane, vm


def _request(key: FieldKey) -> tuple[Path, ReadField] | None:
    """The file and the field of any chosen field: a page 2 field of the synthetic file."""
    return (FILE, field(page=2, name=key[0]))


def _texts(pane: QWidget) -> set[str]:
    return {label.text() for label in pane.findChildren(QLabel)}


def _with_page(page: PagePreview | None = None) -> FakePassageService:
    service = FakePassageService()
    if page is not None:
        service.previews[FILE] = page
    return service


def test_nothing_chosen_says_so(qtbot: QtBot) -> None:
    pane, _vm = _pane(qtbot)
    assert english_catalog().t("passage.nothing") in _texts(pane)


def test_a_page_shows_its_page_number(qtbot: QtBot) -> None:
    pane, vm = _pane(qtbot, service=_with_page())
    vm.show(FILE, field(page=2))
    assert "Page 2" in _texts(pane)
    assert english_catalog().t("passage.nothing") not in _texts(pane)


def test_a_word_layout_page_shows_its_number_and_the_count(qtbot: QtBot) -> None:
    service = _with_page(page_with_mark(layout_page=2, layout_page_count=3))
    pane, vm = _pane(qtbot, service=service)
    vm.show(FILE, field(page=5))
    assert "Page 2 of 3" in _texts(pane)


def test_busy_line_while_the_page_loads(qtbot: QtBot) -> None:
    runner = DeferredRunner()
    pane, vm = _pane(qtbot, runner=runner)
    vm.show(FILE, field())
    assert english_catalog().t("preview.busy") in _texts(pane)
    runner.run_at(0)
    assert english_catalog().t("preview.busy") not in _texts(pane)


def test_preparing_line_while_word_lays_the_file_out(qtbot: QtBot) -> None:
    runner = DeferredRunner()
    pane, vm = _pane(qtbot, runner=runner, layout=FakeLayout(needs=True))
    vm.show(FILE, field())
    assert english_catalog().t("preview.preparing_layout") in _texts(pane)
    runner.run_at(0)
    assert english_catalog().t("preview.preparing_layout") not in _texts(pane)


def test_an_error_line_with_its_catalog_text(qtbot: QtBot) -> None:
    service = FakePassageService()
    service.error = PreviewMissingError("gone", path=FILE)
    pane, vm = _pane(qtbot, service=service)
    vm.show(FILE, field())
    assert english_catalog().t("error.preview_missing") in _texts(pane)


def test_an_unmarked_page_says_so_in_english(qtbot: QtBot) -> None:
    pane, vm = _pane(qtbot, service=_with_page(page_with_mark(match_count=0)))
    vm.show(FILE, field())
    assert EN_UNMARKED in _texts(pane)


def test_an_unmarked_page_says_so_in_vietnamese(qtbot: QtBot) -> None:
    pane, vm = _pane(
        qtbot, service=_with_page(page_with_mark(match_count=0)), catalog=_catalog("vi")
    )
    vm.show(FILE, field())
    assert VI_UNMARKED in _texts(pane)


def test_a_marked_page_has_no_unmarked_sentence(qtbot: QtBot) -> None:
    pane, vm = _pane(qtbot)
    vm.show(FILE, field())
    assert EN_UNMARKED not in _texts(pane)


def test_the_layout_note_is_the_text_the_preview_has(qtbot: QtBot) -> None:
    text_page = PagePreview(
        image_png=None,
        text="synthetic text",
        highlights=(),
        match_count=0,
        unit_count=1,
        layout_note=True,
    )
    pane, vm = _pane(qtbot, service=_with_page(text_page))
    vm.show(FILE, field())
    assert english_catalog().t("preview.layout_unavailable") in _texts(pane)


def test_the_canvas_draws_the_marked_page(qtbot: QtBot) -> None:
    pane, vm = _pane(qtbot)
    vm.show(FILE, field())
    canvas = pane.findChild(PageCanvas)
    assert canvas is not None
    assert len(canvas.highlight_items()) == 1


def test_clearing_the_page_empties_the_canvas(qtbot: QtBot) -> None:
    pane, vm = _pane(qtbot)
    vm.show(FILE, field())
    vm.clear()
    canvas = pane.findChild(PageCanvas)
    assert canvas is not None
    assert canvas.highlight_items() == ()
    assert english_catalog().t("passage.nothing") in _texts(pane)


def test_a_language_change_redraws_the_page_line(qtbot: QtBot) -> None:
    catalog = _catalog("en")
    pane, vm = _pane(qtbot, catalog=catalog)
    vm.show(FILE, field(page=2))
    assert "Page 2" in _texts(pane)
    catalog.set_language("vi")
    assert "Trang 2" in _texts(pane)


def test_the_pane_takes_no_focus_while_a_page_loads(qtbot: QtBot) -> None:
    host = QWidget()
    qtbot.addWidget(host)
    button = QPushButton("answer", host)
    runner = DeferredRunner()
    vm = PassageViewModel(service=FakePassageService(), layout=FakeLayout(), runner=runner)
    pane = PassagePane(vm, english_catalog(), _request, host)
    host.resize(700, 480)
    host.show()
    qtbot.waitExposed(host)
    button.setFocus()
    qtbot.waitUntil(button.hasFocus)
    vm.show(FILE, field())
    runner.run_at(0)
    QApplication.processEvents()
    assert button.hasFocus()
    assert pane.findChild(PageCanvas) is not None


def test_the_focus_chain_is_the_page_views(qtbot: QtBot) -> None:
    pane, _vm = _pane(qtbot)
    assert len(pane.focus_chain()) == 2


def test_dispose_stops_the_redraws_and_the_language_changes(qtbot: QtBot) -> None:
    catalog = _catalog("en")
    pane, vm = _pane(qtbot, catalog=catalog)
    pane.dispose()
    vm.show(FILE, field(page=2))
    catalog.set_language("vi")
    assert english_catalog().t("passage.nothing") in _texts(pane)
    assert "Page 2" not in _texts(pane)


def test_a_chosen_field_loads_its_page_after_a_short_wait(qtbot: QtBot) -> None:
    service = FakePassageService()
    pane, vm = _pane(qtbot, service=service)
    pane.choose(("party_name", 1))
    assert service.calls == []
    qtbot.waitUntil(lambda: len(service.calls) == 1)
    assert service.calls[0][1].name == "party_name"
    assert vm.current is not None


def test_no_chosen_field_clears_the_page_at_once(qtbot: QtBot) -> None:
    service = FakePassageService()
    pane, vm = _pane(qtbot, service=service)
    pane.choose(("party_name", 1))
    qtbot.waitUntil(lambda: vm.current is not None)
    pane.choose(None)
    assert vm.current is None
    assert vm.path is None


def test_dispose_stops_the_wait_before_a_page_loads(qtbot: QtBot) -> None:
    service = FakePassageService()
    pane, _vm = _pane(qtbot, service=service)
    pane.choose(("party_name", 1))
    pane.dispose()
    qtbot.wait(PASSAGE_WAIT_MS)
    assert service.calls == []
