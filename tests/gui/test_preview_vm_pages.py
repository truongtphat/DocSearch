"""Preview view model (M14-T11): the last shown hit, and page navigation between matching units.

The service is a fake with fixed matching units. Paths are fictional.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

import pytest

from docsearch.domain.enums import FileKind, TextSource
from docsearch.domain.models import SearchHit
from docsearch.gui.viewmodels.preview_vm import PreviewViewModel
from docsearch.services.preview import PagePreview
from tests.gui.search_fakes import DeferredRunner, sync_runner

pytestmark = pytest.mark.gui

FILE = Path("Contracts") / "hop-dong.pdf"


class PagesFake:
    """Text units with one match each; ``matching`` are the units of the file with a match."""

    def __init__(self, matching: tuple[int, ...], unit_count: int = 5) -> None:
        self.matching = matching
        self.unit_count = unit_count
        self.asked: list[int] = []

    def preview(
        self, file_path: Path, unit_number: int, words: Sequence[str], *, width_px: int = 900
    ) -> PagePreview:
        self.asked.append(unit_number)
        return PagePreview(
            image_png=None,
            text="hop dong",
            highlights=(),
            match_count=1,
            unit_count=self.unit_count,
            text_spans=((0, 3),),
        )

    def matches_in_file(self, file_path: Path, words: Sequence[str]) -> tuple[int, ...]:
        return self.matching

    def needs_layout(self, file_path: Path) -> bool:
        return False


def _hit(unit: int) -> SearchHit:
    return SearchHit(
        file_path=FILE,
        kind=FileKind.PDF,
        unit_label="page",
        unit_number=unit,
        snippet="hop dong",
        highlights=((0, 3),),
        source=TextSource.TEXT,
        ocr_confidence=None,
        score=1.0,
    )


def test_hit_is_none_before_the_first_show() -> None:
    vm = PreviewViewModel(service=PagesFake((1,)), runner=sync_runner)
    assert vm.hit is None


def test_hit_is_the_hit_last_shown_and_page_moves_do_not_change_it() -> None:
    vm = PreviewViewModel(service=PagesFake((1, 3)), runner=sync_runner)
    shown = _hit(1)
    vm.show(shown, "hop dong")
    assert vm.hit == shown
    vm.next_page()
    assert vm.unit == 3
    assert vm.hit == shown
    vm.show(_hit(3), "hop dong")
    assert vm.hit == _hit(3)


def test_next_page_steps_through_the_matching_units_and_wraps() -> None:
    service = PagesFake((1, 3, 4))
    vm = PreviewViewModel(service=service, runner=sync_runner)
    vm.show(_hit(1), "hop dong")
    vm.next_page()
    assert vm.unit == 3
    vm.next_page()
    assert vm.unit == 4
    vm.next_page()
    assert vm.unit == 1
    assert service.asked == [1, 3, 4, 1]


def test_previous_page_steps_back_and_wraps() -> None:
    vm = PreviewViewModel(service=PagesFake((1, 3, 4)), runner=sync_runner)
    vm.show(_hit(1), "hop dong")
    vm.previous_page()
    assert vm.unit == 4
    assert vm.position == (3, 3)
    vm.previous_page()
    assert vm.unit == 3


def test_page_moves_land_on_the_first_or_last_match_of_the_unit() -> None:
    vm = PreviewViewModel(service=PagesFake((1, 3)), runner=sync_runner)
    vm.show(_hit(1), "hop dong")
    vm.next_page()
    assert vm.highlight_index == 0
    vm.previous_page()
    assert vm.unit == 1
    assert vm.highlight_index == 0


def test_page_moves_do_nothing_with_one_matching_unit_or_nothing_shown() -> None:
    service = PagesFake((1,))
    vm = PreviewViewModel(service=service, runner=sync_runner)
    vm.next_page()
    vm.previous_page()
    assert service.asked == []
    vm.show(_hit(1), "hop dong")
    vm.next_page()
    assert vm.unit == 1
    assert service.asked == [1]


def test_page_moves_are_ignored_while_a_unit_loads() -> None:
    service = PagesFake((1, 3))
    runner = DeferredRunner()
    vm = PreviewViewModel(service=service, runner=runner)
    vm.show(_hit(1), "hop dong")
    vm.next_page()
    assert len(runner.jobs) == 1
    assert service.asked == []


def test_a_page_move_reports_the_new_page_to_subscribers() -> None:
    vm = PreviewViewModel(service=PagesFake((1, 3)), runner=sync_runner)
    vm.show(_hit(1), "hop dong")
    seen: list[int | None] = []
    vm.subscribe(lambda: seen.append(vm.unit))
    vm.next_page()
    assert seen and seen[-1] == 3


def test_replaced_hit_keeps_its_file_and_query() -> None:
    service = PagesFake((1, 3))
    vm = PreviewViewModel(service=service, runner=sync_runner)
    vm.show(replace(_hit(1), unit_number=1), "hop dong")
    assert vm.file == FILE
    vm.next_page()
    assert vm.file == FILE
    assert service.asked == [1, 3]
