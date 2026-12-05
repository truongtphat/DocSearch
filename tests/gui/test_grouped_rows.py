"""Row mapping of the grouped result list (M8-T12): pure logic, no Qt.

A brute-force list of visible rows is the reference: every mapping is checked against it, so the
bisection in :class:`GroupedRows` is tested on many expanded files, not on one example.
"""

from __future__ import annotations

import random

import pytest

from docsearch.gui.viewmodels.grouped_rows import (
    SHOWN_UNITS,
    FileRow,
    GroupedRows,
    GroupRow,
    HitRow,
    shown_units,
)

pytestmark = pytest.mark.gui


def _rows_over(file_count: int, counts: dict[int, int | None] | None = None) -> GroupedRows:
    """Rows over ``file_count`` files; a file missing from ``counts`` has one hit."""
    given = {} if counts is None else counts
    return GroupedRows(lambda file_index: given.get(file_index, 1), file_count=file_count)


def _reference_rows(file_count: int, expanded: dict[int, int]) -> list[GroupRow]:
    """The visible rows, built the slow obvious way: every file, then its hits if expanded."""
    rows: list[GroupRow] = []
    for file_index in range(file_count):
        rows.append(FileRow(file_index))
        rows.extend(HitRow(file_index, hit) for hit in range(expanded.get(file_index, 0)))
    return rows


def test_collapsed_rows_are_one_row_per_file() -> None:
    rows = GroupedRows(lambda _file: 3, file_count=5)

    assert rows.row_count() == 5
    assert [rows.row_at(row) for row in range(5)] == [FileRow(index) for index in range(5)]


def test_expanding_inserts_one_sub_row_per_hit_right_under_the_file() -> None:
    rows = _rows_over(3, {1: 2})

    change = rows.toggle(1)

    assert change.inserted is True
    assert change.first_row == 2
    assert change.count == 2
    assert rows.row_count() == 5
    assert rows.row_at(1) == FileRow(1)
    assert rows.row_at(2) == HitRow(1, 0)
    assert rows.row_at(3) == HitRow(1, 1)
    assert rows.row_at(4) == FileRow(2)


def test_collapsing_removes_the_rows_it_inserted() -> None:
    rows = _rows_over(2, {0: 3})
    rows.toggle(0)

    change = rows.toggle(0)

    assert change.inserted is False
    assert change.count == 3
    assert change.first_row == 1
    assert rows.row_count() == 2
    assert not rows.is_expanded(0)


def test_plan_toggle_changes_nothing() -> None:
    rows = _rows_over(2, {0: 4})

    planned = rows.plan_toggle(0)

    assert planned.count == 4
    assert rows.row_count() == 2
    assert not rows.is_expanded(0)


def test_placeholder_file_without_loaded_page_does_not_expand() -> None:
    rows = _rows_over(3, {2: None})

    change = rows.toggle(2)

    assert change.count == 0
    assert not rows.is_expanded(2)
    assert rows.row_count() == 3


def test_row_outside_the_list_is_an_error() -> None:
    rows = _rows_over(2)

    with pytest.raises(IndexError):
        rows.row_at(rows.row_count())


def test_reset_collapses_every_file_and_sets_the_new_count() -> None:
    rows = _rows_over(3, {0: 2, 1: 2, 2: 2})
    rows.toggle(0)
    rows.toggle(2)

    rows.reset(7)

    assert rows.row_count() == 7
    assert not rows.is_expanded(0)
    assert not rows.is_expanded(2)
    assert rows.row_at(6) == FileRow(6)


def test_negative_file_count_is_refused() -> None:
    with pytest.raises(ValueError):
        GroupedRows(lambda _file: 1).reset(-1)


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_many_expanded_files_match_the_reference_rows(seed: int) -> None:
    generator = random.Random(seed)
    file_count = 400
    counts = {index: generator.randint(1, 5) for index in range(file_count)}
    rows = GroupedRows(lambda file_index: counts[file_index], file_count=file_count)
    expanded: dict[int, int] = {}
    for _step in range(300):
        file_index = generator.randrange(file_count)
        rows.toggle(file_index)
        if file_index in expanded:
            del expanded[file_index]
        else:
            expanded[file_index] = counts[file_index]

    reference = _reference_rows(file_count, expanded)

    assert rows.row_count() == len(reference)
    assert [rows.row_at(row) for row in range(len(reference))] == reference


def test_ten_thousand_files_map_in_order_with_many_groups_open() -> None:
    file_count = 10_000
    rows = GroupedRows(lambda _file: 2, file_count=file_count)
    for file_index in range(0, file_count, 10):
        rows.toggle(file_index)

    expected_total = file_count + 2 * (file_count // 10)
    assert rows.row_count() == expected_total
    assert rows.row_at(expected_total - 1) == FileRow(9999)
    assert rows.row_at(rows.row_of_file(9990) + 2) == HitRow(9990, 1)
    assert rows.row_at(rows.row_of_file(5000)) == FileRow(5000)
    assert rows.row_at(rows.row_of_file(9999)) == FileRow(9999)


def test_shown_units_list_at_most_ten_numbers_and_count_the_rest() -> None:
    twelve = tuple(range(1, 13))

    shown, left = shown_units(twelve)

    assert shown == tuple(range(1, SHOWN_UNITS + 1))
    assert left == 2


def test_few_units_are_all_shown() -> None:
    assert shown_units((25, 27)) == ((25, 27), 0)
