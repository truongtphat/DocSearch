"""Result model: lazy pages, generations, bounded cache, retry after failure (M5-T03). No Qt."""

from __future__ import annotations

import pytest

from docsearch.gui.viewmodels.result_model import (
    MAX_CACHED_PAGES,
    PAGE_SIZE,
    ResultChange,
    ResultModel,
)
from tests.gui.search_fakes import make_hit

pytestmark = pytest.mark.gui


class Recorder:
    """Keeps the page requests the model sends."""

    def __init__(self) -> None:
        self.requests: list[tuple[int, int]] = []

    def __call__(self, generation: int, page: int) -> None:
        self.requests.append((generation, page))

    def pages(self) -> list[int]:
        return [page for _generation, page in self.requests]


def _page_hits(page: int, count: int = PAGE_SIZE) -> list:
    first = (page - 1) * PAGE_SIZE
    return [make_hit(first + offset + 1) for offset in range(count)]


def test_row_count_is_the_total_and_asking_loads_nothing() -> None:
    recorder = Recorder()
    model = ResultModel(recorder)
    model.reset(10_000)

    assert model.row_count() == 10_000
    assert recorder.requests == []


def test_only_the_pages_that_are_shown_are_requested() -> None:
    recorder = Recorder()
    model = ResultModel(recorder)
    generation = model.reset(10_000)

    assert model.hit_at(0) is None
    assert model.hit_at(5) is None  # same page: no second request
    assert model.hit_at(9_999) is None

    assert recorder.requests == [(generation, 1), (generation, 100)]


def test_supplied_page_fills_its_rows_and_says_which_rows_changed() -> None:
    model = ResultModel(Recorder())
    changes: list[ResultChange] = []
    model.subscribe(changes.append)
    generation = model.reset(250)

    assert model.supply(generation, 2, _page_hits(2))

    assert model.hit_at(100) is not None
    assert model.hit_at(199) is not None
    assert model.hit_at(200) is None  # page 3 not loaded
    assert changes[-1] == ResultChange(reset=False, rows=range(100, 200))


def test_last_page_is_shorter_and_its_rows_stop_at_the_total() -> None:
    model = ResultModel(Recorder())
    generation = model.reset(150)
    model.hit_at(120)

    model.supply(generation, 2, _page_hits(2, count=50))

    assert model.hit_at(149) is not None
    assert model.hit_at(150) is None


def test_a_page_of_a_superseded_search_is_ignored() -> None:
    recorder = Recorder()
    model = ResultModel(recorder)
    old = model.reset(500)
    model.hit_at(150)
    model.reset(500)

    assert model.supply(old, 2, _page_hits(2)) is False
    assert model.loaded_pages() == ()
    assert model.hit_at(150) is None
    assert recorder.pages() == [2, 2]


def test_reset_drops_loaded_pages_and_starts_a_new_generation() -> None:
    model = ResultModel(Recorder())
    first = model.reset(100)
    model.supply(first, 1, _page_hits(1))

    second = model.reset(40)

    assert second == first + 1
    assert model.loaded_pages() == ()
    assert model.total == 40


def test_loaded_pages_are_capped_and_the_oldest_is_dropped() -> None:
    model = ResultModel(Recorder())
    generation = model.reset(PAGE_SIZE * (MAX_CACHED_PAGES + 5))
    for page in range(1, MAX_CACHED_PAGES + 6):
        model.supply(generation, page, _page_hits(page))

    loaded = model.loaded_pages()

    assert len(loaded) == MAX_CACHED_PAGES
    assert 1 not in loaded
    assert model.hit_at(PAGE_SIZE * (MAX_CACHED_PAGES + 4)) is not None


def test_a_failed_request_is_asked_again_when_the_row_is_shown() -> None:
    recorder = Recorder()
    model = ResultModel(recorder)
    generation = model.reset(300)
    model.hit_at(0)

    model.release(generation, 1)
    model.hit_at(0)

    assert recorder.pages() == [1, 1]


def test_rows_outside_the_list_have_no_hit_and_send_no_request() -> None:
    recorder = Recorder()
    model = ResultModel(recorder)
    model.reset(10)

    assert model.hit_at(-1) is None
    assert model.hit_at(10) is None
    assert recorder.requests == []


def test_a_negative_total_and_a_zero_page_size_are_refused() -> None:
    model = ResultModel(Recorder())

    with pytest.raises(ValueError, match="negative"):
        model.reset(-1)
    with pytest.raises(ValueError, match="at least 1"):
        ResultModel(Recorder(), page_size=0)
