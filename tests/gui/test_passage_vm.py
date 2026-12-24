"""The passage view model (M15-T26), without Qt: the page of a read field, its errors, its order.

The service is a fake that returns a fixed page per file (synthetic paths). ``DeferredRunner`` keeps
the loads until the test runs them, so a late result can be sent after a newer request.
"""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pymupdf
import pytest

from docsearch.domain.document_fields import FieldLevel, ReadField, TextSpan
from docsearch.domain.preview import Highlight
from docsearch.gui.viewmodels.background import Runner
from docsearch.gui.viewmodels.passage_vm import PassageViewModel
from docsearch.services.preview import PagePreview, PreviewError, PreviewMissingError
from tests.gui.search_fakes import DeferredRunner, sync_runner

pytestmark = pytest.mark.gui

FILE = Path("Contracts") / "hop-dong.docx"
OTHER = Path("Contracts") / "hop-dong-2.docx"
PAGE_PX = (300, 400)
DEFAULT_WIDTH_PX = 900
MISSING_KEY = "error.preview_missing"
PREVIEW_KEY = "error.preview"


def _png() -> bytes:
    doc = pymupdf.open()
    page = doc.new_page(width=PAGE_PX[0], height=PAGE_PX[1])
    return page.get_pixmap(dpi=72, alpha=False).tobytes("png")


PNG = _png()


def field(page: int = 1, name: str = "contract_value") -> ReadField:
    """A synthetic read field on ``page``; the raw text is fictional."""
    raw = "1.000.000"
    return ReadField(
        name=name,
        raw=raw,
        value=Decimal("1000000.00"),
        page=page,
        level=FieldLevel.SURE,
        span=TextSpan(0, len(raw)),
    )


def page_with_mark(
    *,
    match_count: int = 1,
    unit_count: int = 1,
    layout_page: int | None = None,
    layout_page_count: int | None = None,
) -> PagePreview:
    """A page image with one marked passage (none when ``match_count`` is 0)."""
    marks = (Highlight(0.1, 0.1, 0.4, 0.15),) if match_count else ()
    return replace(
        PagePreview(
            image_png=PNG,
            text=None,
            highlights=marks,
            match_count=match_count,
            unit_count=unit_count,
        ),
        layout_page=layout_page,
        layout_page_count=layout_page_count,
    )


class FakePassageService:
    """Returns the page of each file (one marked page by default); records every call."""

    def __init__(self, previews: dict[Path, PagePreview] | None = None) -> None:
        self.previews: dict[Path, PagePreview] = {} if previews is None else previews
        self.error: Exception | None = None
        self.calls: list[tuple[Path, ReadField, int]] = []

    def show(self, file_path: Path, field: ReadField, *, width_px: int = 900) -> PagePreview:
        self.calls.append((file_path, field, width_px))
        if self.error is not None:
            raise self.error
        return self.previews.get(file_path, page_with_mark())


class FakeLayout:
    """Says whether Word still has to lay a file out."""

    def __init__(self, needs: bool = False) -> None:
        self.needs = needs

    def needs_layout(self, file_path: Path) -> bool:
        return self.needs


def _vm(
    service: FakePassageService | None = None,
    *,
    runner: Runner = sync_runner,
    layout: FakeLayout | None = None,
) -> tuple[PassageViewModel, FakePassageService]:
    fake = FakePassageService() if service is None else service
    vm = PassageViewModel(
        service=fake, layout=FakeLayout() if layout is None else layout, runner=runner
    )
    return vm, fake


def test_show_loads_the_page_of_the_field() -> None:
    vm, service = _vm()
    vm.show(FILE, field(page=2))
    assert vm.current is not None
    assert vm.current.match_count == 1
    assert service.calls == [(FILE, field(page=2), DEFAULT_WIDTH_PX)]
    assert vm.shown_page == 2
    assert vm.shown_pages is None


def test_the_same_path_field_and_width_are_not_loaded_again() -> None:
    vm, service = _vm()
    vm.show(FILE, field())
    vm.show(FILE, field())
    assert len(service.calls) == 1


def test_another_field_loads_again() -> None:
    vm, service = _vm()
    vm.show(FILE, field(name="contract_value"))
    vm.show(FILE, field(name="party_name"))
    assert len(service.calls) == 2


def test_clear_drops_the_page_and_the_next_show_loads_again() -> None:
    vm, service = _vm()
    vm.show(FILE, field())
    vm.clear()
    assert vm.current is None
    assert vm.path is None
    assert vm.field is None
    vm.show(FILE, field())
    assert len(service.calls) == 2


def test_a_late_result_is_dropped_when_a_newer_request_was_made() -> None:
    runner = DeferredRunner()
    service = FakePassageService(
        {FILE: page_with_mark(unit_count=1), OTHER: page_with_mark(unit_count=7)}
    )
    vm, _ = _vm(service, runner=runner)
    vm.show(FILE, field())
    vm.show(OTHER, field())
    runner.run_at(1)
    assert vm.current is not None
    assert vm.current.unit_count == 7
    runner.run_at(0)
    assert vm.current is not None
    assert vm.current.unit_count == 7
    assert vm.busy is False


def test_a_result_after_clear_is_dropped() -> None:
    runner = DeferredRunner()
    vm, _ = _vm(runner=runner)
    vm.show(FILE, field())
    vm.clear()
    runner.run_at(0)
    assert vm.current is None
    assert vm.busy is False


def test_busy_is_true_until_the_load_is_done() -> None:
    runner = DeferredRunner()
    vm, _ = _vm(runner=runner)
    vm.show(FILE, field())
    assert vm.busy is True
    assert vm.current is None
    runner.run_at(0)
    assert vm.busy is False
    assert vm.current is not None


def test_a_missing_file_gives_the_missing_key() -> None:
    service = FakePassageService()
    service.error = PreviewMissingError("gone", path=FILE)
    vm, _ = _vm(service)
    vm.show(FILE, field())
    assert vm.error == MISSING_KEY
    assert vm.current is None
    assert vm.busy is False


def test_another_preview_error_gives_the_preview_key_and_raises_nothing() -> None:
    service = FakePassageService()
    service.error = PreviewError("damaged", path=FILE)
    vm, _ = _vm(service)
    vm.show(FILE, field())
    assert vm.error == PREVIEW_KEY
    assert vm.current is None


def test_a_new_request_clears_the_old_error() -> None:
    service = FakePassageService()
    service.error = PreviewError("damaged", path=FILE)
    vm, _ = _vm(service)
    vm.show(FILE, field())
    service.error = None
    vm.show(FILE, field(name="party_name"))
    assert vm.error is None
    assert vm.current is not None


def test_a_page_without_a_mark_is_unmarked() -> None:
    service = FakePassageService({FILE: page_with_mark(match_count=0)})
    vm, _ = _vm(service)
    vm.show(FILE, field())
    assert vm.current is not None
    assert vm.unmarked is True


def test_a_marked_page_is_not_unmarked() -> None:
    vm, _ = _vm()
    vm.show(FILE, field())
    assert vm.unmarked is False


def test_nothing_is_unmarked_while_nothing_is_shown() -> None:
    vm, _ = _vm()
    assert vm.unmarked is False


def test_preparing_comes_from_the_layout_probe_while_the_load_runs() -> None:
    runner = DeferredRunner()
    vm, _ = _vm(runner=runner, layout=FakeLayout(needs=True))
    vm.show(FILE, field())
    assert vm.preparing is True
    runner.run_at(0)
    assert vm.preparing is False


def test_a_word_layout_page_shows_its_number_and_the_count() -> None:
    service = FakePassageService({FILE: page_with_mark(layout_page=2, layout_page_count=3)})
    vm, _ = _vm(service)
    vm.show(FILE, field(page=5))
    assert vm.shown_page == 2
    assert vm.shown_pages == 3


def test_the_page_is_rendered_at_twice_a_narrow_view_width() -> None:
    vm, service = _vm()
    vm.use_view_width(lambda: 700)
    vm.show(FILE, field())
    assert service.calls[-1][2] == 1400


def test_subscribers_are_told_after_each_change() -> None:
    vm, _ = _vm()
    seen: list[int] = []
    vm.subscribe(lambda: seen.append(1))
    vm.show(FILE, field())
    vm.clear()
    assert len(seen) >= 3


def test_unsubscribe_stops_the_callbacks() -> None:
    vm, _ = _vm()
    seen: list[int] = []
    unsubscribe = vm.subscribe(lambda: seen.append(1))
    unsubscribe()
    vm.show(FILE, field())
    assert seen == []


def test_the_view_model_has_no_qt_import() -> None:
    source = Path("src/docsearch/gui/viewmodels/passage_vm.py").read_text(encoding="utf-8")
    assert "PySide6" not in source
