"""Widths of the search page's cards once the Searches card is gone (M14-T26, step 2).

A list saved with the old four cards (folder, Searches, results, preview) keeps the widths the user
had: the Searches width goes to the preview. Any other wrong length gives the defaults.
"""

from __future__ import annotations

import pytest

from docsearch.gui.views.preview_split import card_sizes

DEFAULTS = [240, 560, 900]  # folder, results, preview


def test_four_saved_widths_give_the_searches_width_to_the_preview() -> None:
    assert card_sizes((240, 220, 560, 680), DEFAULTS) == [240, 560, 900]


def test_a_collapsed_searches_card_adds_nothing_to_the_preview() -> None:
    assert card_sizes((240, 0, 560, 680), DEFAULTS) == [240, 560, 680]


def test_three_saved_widths_are_used_as_they_are() -> None:
    assert card_sizes((250, 600, 700), DEFAULTS) == [250, 600, 700]


@pytest.mark.parametrize(
    "saved",
    [
        (),
        (240, 560),
        (240, 220, 560, 680, 100),
        (240, -1, 560, 680),
        (0, 0, 0, 0),
        (0, 0, 0),
    ],
)
def test_any_other_saved_list_gives_the_defaults(saved: tuple[int, ...]) -> None:
    assert card_sizes(saved, DEFAULTS) == DEFAULTS
