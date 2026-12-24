"""Tests for the Contracts pictures (M15-T26): the choice of the field to check, pure logic only."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from docsearch.common.errors import DocSearchError
from docsearch.services.preview_layout import WordLayout

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import shot_contracts  # noqa: E402 - the harness lives in ../scripts, not in an importable package

SURE = "contracts.state_sure"
CHECK = "contracts.state_check"


def test_the_first_field_to_check_is_picked() -> None:
    assert shot_contracts.pick_index([SURE, CHECK, CHECK]) == 1


def test_no_field_to_check_gives_none() -> None:
    assert shot_contracts.pick_index([SURE, SURE]) is None


def test_an_empty_list_gives_none() -> None:
    assert shot_contracts.pick_index([]) is None


@pytest.mark.parametrize("state", [SURE, "contracts.state_confirmed"])
def test_a_field_that_is_not_to_check_is_never_picked(state: str) -> None:
    assert shot_contracts.pick_index([state]) is None


def test_word_cannot_lay_files_out_only_inside_the_picture() -> None:
    original = WordLayout.pdf_for
    layout = WordLayout.__new__(WordLayout)
    with shot_contracts._word_layout_unavailable(), pytest.raises(DocSearchError):
        layout.pdf_for(Path("synthetic.docx"))
    assert WordLayout.pdf_for is original
