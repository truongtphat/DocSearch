"""Pure search options of the app (M11-T07): badge count, filtered parts, disabled controls. No Qt.

Keys are catalog keys; the texts themselves are tested with the view model. Paths are fictional.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from docsearch.domain.enums import FileKind
from docsearch.domain.search_spec import Period, SortOrder
from docsearch.gui.viewmodels.search_options import (
    TIP_ACCENTS_TYPOS,
    TIP_CONTAINS_ACCENTS,
    TIP_TYPOS_ACCENTS,
    TIP_TYPOS_MATCH,
    Disabled,
    OptionsState,
    changed_count,
    disabled,
    filtered_parts,
    mode_for_match,
)
from docsearch.search.query import MatchType, SearchMode

ALL_SIX = OptionsState(
    match=MatchType.ANY,
    mode=SearchMode.EXACT,
    period=Period.LAST_QUARTER,
    kinds=frozenset({FileKind.DOCX, FileKind.PDF}),
    folder=Path("Contracts"),
    sort=SortOrder.NEWEST,
)

SINGLE_OPTIONS = [
    pytest.param(OptionsState(match=MatchType.ALL), id="match"),
    pytest.param(OptionsState(mode=SearchMode.EXACT), id="accents"),
    pytest.param(OptionsState(mode=SearchMode.FUZZY), id="ocr-typos"),
    pytest.param(OptionsState(period=Period.THIS_YEAR), id="period"),
    pytest.param(OptionsState(date_from=date(2026, 1, 1)), id="date-from"),
    pytest.param(OptionsState(kinds=frozenset({FileKind.PDF})), id="types"),
    pytest.param(OptionsState(folder=Path("Contracts")), id="folder"),
    pytest.param(OptionsState(sort=SortOrder.OLDEST), id="sort"),
]


def test_defaults_count_nothing_and_show_no_parts() -> None:
    assert changed_count(OptionsState()) == 0
    assert filtered_parts(OptionsState()) == ()


@pytest.mark.parametrize("state", SINGLE_OPTIONS)
def test_each_single_option_counts_once(state: OptionsState) -> None:
    assert changed_count(state) == 1


def test_a_period_with_both_dates_counts_once() -> None:
    state = OptionsState(
        period=Period.LAST_QUARTER, date_from=date(2026, 1, 1), date_to=date(2026, 3, 31)
    )
    assert changed_count(state) == 1


def test_all_six_options_count_six() -> None:
    assert changed_count(ALL_SIX) == 6


def test_filtered_parts_keep_their_order_and_keys() -> None:
    assert filtered_parts(ALL_SIX) == (
        ("advanced.match_any", {}),
        ("advanced.accents", {}),
        ("advanced.period_last_quarter", {}),
        ("advanced.types", {"types": "PDF, DOCX"}),
        ("advanced.folder", {"folder": "Contracts"}),
        ("advanced.sort_newest", {}),
    )


def test_ocr_typos_part_key() -> None:
    assert filtered_parts(OptionsState(mode=SearchMode.FUZZY)) == (("advanced.ocr_typos", {}),)


def test_a_period_wins_over_the_dates_in_the_parts() -> None:
    state = OptionsState(
        period=Period.LAST_QUARTER, date_from=date(2026, 1, 1), date_to=date(2026, 3, 31)
    )
    assert filtered_parts(state) == (("advanced.period_last_quarter", {}),)


def test_both_dates_show_as_one_range() -> None:
    state = OptionsState(date_from=date(2026, 1, 1), date_to=date(2026, 3, 31))
    assert filtered_parts(state) == (
        ("advanced.dates", {"start": "2026-01-01", "end": "2026-03-31"}),
    )


def test_date_from_only_shows_its_own_key() -> None:
    state = OptionsState(date_from=date(2026, 1, 1))
    assert filtered_parts(state) == (("advanced.date_from_only", {"start": "2026-01-01"}),)


def test_date_to_only_shows_its_own_key() -> None:
    state = OptionsState(date_to=date(2026, 3, 31))
    assert filtered_parts(state) == (("advanced.date_to_only", {"end": "2026-03-31"}),)


def test_defaults_enable_every_control() -> None:
    assert disabled(OptionsState()) == Disabled()


def test_contains_disables_accents_but_not_typos() -> None:
    # D-093: a match other than All words no longer blocks OCR typos; choosing them switches.
    result = disabled(OptionsState(match=MatchType.CONTAINS))
    assert result.accents == TIP_CONTAINS_ACCENTS
    assert result.ocr_typos is None
    assert result.matches == {}


def test_any_word_does_not_disable_typos() -> None:
    result = disabled(OptionsState(match=MatchType.ANY))
    assert result.accents is None
    assert result.ocr_typos is None


def test_default_phrase_leaves_every_control_enabled() -> None:
    result = disabled(OptionsState())
    assert result.accents is None
    assert result.ocr_typos is None
    assert result.matches == {}


def test_exact_accents_disable_typos_and_contains() -> None:
    result = disabled(OptionsState(mode=SearchMode.EXACT))
    assert result.accents is None
    assert result.ocr_typos == TIP_TYPOS_ACCENTS
    assert result.matches == {MatchType.CONTAINS: TIP_CONTAINS_ACCENTS}


def test_exact_accents_keep_their_typo_tip_with_any_word() -> None:
    result = disabled(OptionsState(mode=SearchMode.EXACT, match=MatchType.ANY))
    assert result.ocr_typos == TIP_TYPOS_ACCENTS


def test_all_words_is_one_changed_option_and_phrase_is_none() -> None:
    assert filtered_parts(OptionsState(match=MatchType.ALL)) == (("advanced.match_all", {}),)
    assert changed_count(OptionsState(match=MatchType.PHRASE)) == 0


def test_typos_disable_accents_and_every_match_type_but_all() -> None:
    result = disabled(OptionsState(mode=SearchMode.FUZZY))
    assert result.accents == TIP_ACCENTS_TYPOS
    assert result.ocr_typos is None
    assert result.matches == {
        match: TIP_TYPOS_MATCH for match in MatchType if match is not MatchType.ALL
    }


@pytest.mark.parametrize(
    ("mode", "match", "expected"),
    [
        (SearchMode.FUZZY, MatchType.ANY, SearchMode.NORMAL),
        (SearchMode.FUZZY, MatchType.ALL, SearchMode.FUZZY),
        (SearchMode.EXACT, MatchType.CONTAINS, SearchMode.NORMAL),
        (SearchMode.EXACT, MatchType.PHRASE, SearchMode.EXACT),
        (SearchMode.NORMAL, MatchType.CONTAINS, SearchMode.NORMAL),
    ],
)
def test_a_match_type_gives_way_to_a_mode_it_forbids(
    mode: SearchMode, match: MatchType, expected: SearchMode
) -> None:
    assert mode_for_match(mode, match) is expected
