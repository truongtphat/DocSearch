"""Short folder labels (M14-T09): relative to the watched folder, display names, case, nesting."""

from __future__ import annotations

from pathlib import Path

from docsearch.domain.folder_label import short_label

ROOT = Path("D:/Papers/Work")
CONTRACTS = Path("D:/Papers/Work/Hợp đồng")


def test_folder_under_a_root_shows_the_path_relative_to_it() -> None:
    label = short_label(CONTRACTS / "2024", [ROOT], {})
    assert label.text == "Hợp đồng\\2024"


def test_full_path_is_kept_for_the_tooltip() -> None:
    label = short_label(CONTRACTS / "2024", [ROOT], {})
    assert label.full == str(CONTRACTS / "2024")


def test_root_itself_shows_its_last_segment() -> None:
    assert short_label(ROOT, [ROOT], {}).text == "Work"


def test_root_display_name_replaces_its_last_segment() -> None:
    names = {str(ROOT): "Contracts"}
    assert short_label(ROOT, [ROOT], names).text == "Contracts"
    assert short_label(CONTRACTS, [ROOT], names).text == "Hợp đồng"


def test_blank_display_name_is_ignored() -> None:
    assert short_label(ROOT, [ROOT], {str(ROOT): "   "}).text == "Work"


def test_nested_roots_choose_the_deepest_root() -> None:
    outer = Path("D:/A")
    inner = Path("D:/A/B")
    folder = Path("D:/A/B/C")
    assert short_label(folder, [outer, inner], {}).text == "C"
    assert short_label(folder, [inner, outer], {}).text == "C"


def test_overlapping_root_is_chosen_by_depth_not_by_order() -> None:
    folder = Path("D:/A/B/C/D")
    assert short_label(folder, [Path("D:/A"), Path("D:/A/B/C")], {}).text == "D"


def test_sibling_roots_with_the_same_last_name_do_not_mix() -> None:
    first = Path("D:/One/Docs")
    second = Path("E:/Two/Docs")
    names = {str(second): "Second"}
    assert short_label(first / "x", [first, second], names).text == "x"
    assert short_label(second / "x", [first, second], names).text == "x"
    assert short_label(second, [first, second], names).text == "Second"
    assert short_label(first, [first, second], names).text == "Docs"


def test_comparison_ignores_case() -> None:
    label = short_label(Path("d:/papers/work/sub"), [ROOT], {str(ROOT).upper(): "Name"})
    assert label.text == "sub"


def test_trailing_separators_are_ignored() -> None:
    assert short_label(Path("D:/Papers/Work/"), [Path("D:/Papers/Work\\")], {}).text == "Work"


def test_display_name_matches_the_root_text_without_case() -> None:
    names = {"d:\\papers\\work": "Office"}
    assert short_label(ROOT, [ROOT], names).text == "Office"


def test_path_under_no_root_shows_the_full_path() -> None:
    outside = Path("E:/Elsewhere/Box")
    label = short_label(outside, [ROOT], {})
    assert label.text == str(outside)
    assert label.full == str(outside)


def test_empty_roots_show_the_full_path() -> None:
    assert short_label(CONTRACTS, [], {}).text == str(CONTRACTS)


def test_a_sibling_with_a_shared_prefix_is_not_a_child() -> None:
    other = Path("D:/Papers/Work2/x")
    assert short_label(other, [ROOT], {}).text == str(other)
