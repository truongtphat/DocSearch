"""Break points for long words (M15-T36, fix round 1): the text reads the same, short words are not
changed, and a long word without a space gets break points every few characters."""

from __future__ import annotations

import pytest

from docsearch.gui.widgets.text_wrap import ZERO_WIDTH_SPACE, breakable

pytestmark = pytest.mark.gui


def test_a_short_text_is_not_changed() -> None:
    assert breakable("Contract 12 of 2026") == "Contract 12 of 2026"


def test_a_long_word_gets_a_break_point_every_chunk_and_reads_the_same() -> None:
    word = "x" * 45
    cut = breakable(word, every=20)
    assert cut.count(ZERO_WIDTH_SPACE) == 2
    assert cut.replace(ZERO_WIDTH_SPACE, "") == word


def test_the_spaces_between_words_are_kept() -> None:
    text = "file " + "y" * 30 + " end"
    assert breakable(text, every=10).replace(ZERO_WIDTH_SPACE, "") == text
    assert breakable(text, every=10).startswith("file ")
