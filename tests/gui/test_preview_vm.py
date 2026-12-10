"""Preview view model (M5-T04): units, highlights, next and previous across pages, errors.

The fake service answers from a table: each unit has a number of highlights (or none). A
synchronous runner gives the results at once; ``DeferredRunner`` holds them so a stale result can
be delivered late. Paths are fictional.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import pytest

from docsearch.common.errors import CorruptFileError
from docsearch.domain.enums import FileKind, TextSource
from docsearch.domain.models import SearchHit
from docsearch.domain.preview import Highlight
from docsearch.gui.viewmodels.preview_vm import (
    ERROR_MISSING,
    ERROR_PREVIEW,
    PreviewViewModel,
)
from docsearch.gui.viewmodels.search_vm import Runner
from docsearch.services.preview import PagePreview, PreviewMissingError
from tests.gui.search_fakes import DeferredRunner, sync_runner

pytestmark = pytest.mark.gui

FILE = Path("Contracts") / "hop-dong.pdf"
QUERY = "hop"
PNG = b"\x89PNG\r\n\x1a\n"


def _hit(unit: int) -> SearchHit:
    return SearchHit(
        file_path=FILE,
        kind=FileKind.PDF,
        unit_label="page",
        unit_number=unit,
        snippet="hop",
        highlights=((0, 3),),
        source=TextSource.TEXT,
        ocr_confidence=None,
        score=1.0,
    )


def _page(highlights: int) -> PagePreview:
    boxes = tuple(Highlight(0.1, 0.1 * i, 0.2, 0.1 * i + 0.05) for i in range(highlights))
    return PagePreview(
        image_png=PNG,
        text=None,
        highlights=boxes,
        match_count=highlights,
        unit_count=3,
    )


class FakeService:
    """Answers ``preview`` and ``matches_in_file`` from fixed tables."""

    def __init__(self, counts: dict[int, int], matches: Sequence[int]) -> None:
        self.counts = counts
        self.matches = tuple(matches)
        self.errors: dict[int, Exception] = {}
        self.preview_calls: list[int] = []
        self.layout = False

    def preview(
        self, file_path: Path, unit_number: int, words: Sequence[str], *, width_px: int = 900
    ) -> PagePreview:
        assert file_path == FILE
        self.preview_calls.append(unit_number)
        if unit_number in self.errors:
            raise self.errors[unit_number]
        return _page(self.counts.get(unit_number, 0))

    def matches_in_file(self, file_path: Path, words: Sequence[str]) -> tuple[int, ...]:
        assert words == (QUERY,)
        return self.matches

    def needs_layout(self, file_path: Path) -> bool:
        return self.layout


def _vm(service: FakeService, runner: Runner = sync_runner) -> PreviewViewModel:
    return PreviewViewModel(service=service, runner=runner)


def _open(service: FakeService, unit: int = 1) -> PreviewViewModel:
    vm = _vm(service)
    vm.show(_hit(unit), QUERY)
    return vm


def test_show_loads_the_unit_and_its_place_among_the_matches() -> None:
    service = FakeService({1: 2, 3: 1}, matches=(1, 3))
    vm = _open(service)
    assert vm.current is not None
    assert vm.position == (1, 2)
    assert vm.highlight == (1, 2)
    assert vm.file == FILE
    assert vm.error is None
    assert not vm.busy


def test_next_goes_through_the_matches_of_a_page_then_to_the_next_page() -> None:
    service = FakeService({1: 2, 3: 1}, matches=(1, 3))
    vm = _open(service)
    vm.next_match()
    assert vm.highlight == (2, 2)
    assert vm.position == (1, 2)
    vm.next_match()
    assert vm.position == (2, 2)
    assert vm.highlight == (1, 1)


def test_previous_from_the_first_match_goes_to_the_last_match_of_the_previous_page() -> None:
    service = FakeService({1: 2, 3: 3}, matches=(1, 3))
    vm = _open(service, unit=3)
    vm.previous_match()
    assert vm.position == (1, 2)
    assert vm.highlight == (2, 2)
    vm.previous_match()
    assert vm.highlight == (1, 2)


def test_next_wraps_around_from_the_last_match_to_the_first() -> None:
    service = FakeService({1: 1, 3: 1}, matches=(1, 3))
    vm = _open(service, unit=3)
    vm.next_match()
    assert vm.position == (1, 2)
    assert vm.highlight == (1, 1)


def test_previous_wraps_around_from_the_first_match_to_the_last() -> None:
    service = FakeService({1: 1, 3: 1}, matches=(1, 3))
    vm = _open(service, unit=1)
    vm.previous_match()
    assert vm.position == (2, 2)
    assert vm.highlight == (1, 1)


def test_a_page_without_a_highlight_is_skipped_while_moving() -> None:
    service = FakeService({1: 1, 2: 0, 3: 1}, matches=(1, 2, 3))
    vm = _open(service)
    vm.next_match()
    assert vm.position == (3, 3)
    assert vm.highlight == (1, 1)


def test_a_single_matching_page_cycles_its_own_matches() -> None:
    service = FakeService({1: 3}, matches=(1,))
    vm = _open(service)
    vm.next_match()
    vm.next_match()
    assert vm.highlight == (3, 3)
    vm.next_match()
    assert vm.highlight == (1, 3)
    assert service.preview_calls == [1]


def test_the_shown_page_joins_the_matches_when_the_index_missed_it() -> None:
    service = FakeService({2: 1, 3: 1}, matches=(3,))
    vm = _open(service, unit=2)
    assert vm.position == (1, 2)


def test_missing_file_gives_the_missing_error_and_no_page() -> None:
    service = FakeService({}, matches=())
    service.errors[1] = PreviewMissingError("gone", path=FILE)
    vm = _open(service)
    assert vm.current is None
    assert vm.error == ERROR_MISSING


def test_damaged_file_gives_the_preview_error() -> None:
    service = FakeService({}, matches=())
    service.errors[1] = CorruptFileError("damaged", path=FILE)
    vm = _open(service)
    assert vm.current is None
    assert vm.error == ERROR_PREVIEW


def test_navigation_before_any_page_is_a_no_op() -> None:
    vm = _vm(FakeService({}, matches=()))
    vm.next_match()
    vm.previous_match()
    assert vm.current is None
    assert vm.position == (0, 0)


def test_a_late_result_of_an_older_request_is_dropped() -> None:
    runner = DeferredRunner()
    service = FakeService({1: 1, 2: 2}, matches=(1, 2))
    vm = _vm(service, runner)
    vm.show(_hit(1), QUERY)
    vm.show(_hit(2), QUERY)
    assert vm.busy
    runner.run_at(1)
    runner.run_at(0)
    assert vm.current is not None
    assert vm.current.match_count == 2
    assert vm.position == (2, 2)
    assert not vm.busy


def test_subscribers_are_told_about_each_change() -> None:
    service = FakeService({1: 1}, matches=(1,))
    vm = _vm(service)
    seen: list[None] = []
    unsubscribe = vm.subscribe(lambda: seen.append(None))
    vm.show(_hit(1), QUERY)
    assert seen
    count = len(seen)
    unsubscribe()
    vm.next_match()
    assert len(seen) == count


def test_preparing_state_shows_on_a_layout_cache_miss_until_the_preview_arrives() -> None:
    service = FakeService({1: 2}, matches=(1,))
    service.layout = True
    runner = DeferredRunner()
    vm = _vm(service, runner)
    vm.show(_hit(1), QUERY)
    assert vm.preparing is True
    assert vm.busy is True
    runner.run_at(0)
    assert vm.preparing is False
    assert vm.busy is False
    assert vm.current is not None


def test_preparing_state_is_not_shown_on_a_layout_cache_hit() -> None:
    service = FakeService({1: 2}, matches=(1,))
    vm = _open(service)
    assert vm.preparing is False
    assert vm.current is not None


def test_stale_result_does_not_clear_the_preparing_state_of_a_newer_request() -> None:
    service = FakeService({1: 1, 2: 1}, matches=(1, 2))
    service.layout = True
    runner = DeferredRunner()
    vm = _vm(service, runner)
    vm.show(_hit(1), QUERY)
    vm.show(_hit(2), QUERY)
    runner.run_at(0)
    assert vm.preparing is True
    assert vm.current is None
    runner.run_at(0)
    assert vm.preparing is False
    assert vm.current is not None


def _browsed_hit() -> SearchHit:
    """A browsed file (M11-T13): unit 1, no snippet, shown with a blank query."""
    return SearchHit(
        file_path=FILE,
        kind=FileKind.PDF,
        unit_label="page",
        unit_number=1,
        snippet="",
        highlights=(),
        source=TextSource.TEXT,
        ocr_confidence=None,
        score=0.0,
    )


def test_preview_of_a_browsed_file_shows_page_1() -> None:
    service = FakeService({1: 0}, matches=())
    vm = _vm(service)
    vm.show(_browsed_hit(), "")
    assert vm.current is not None
    assert vm.error is None
    assert vm.position == (1, 1)
    assert vm.current.match_count == 0
    assert service.preview_calls == [1]
