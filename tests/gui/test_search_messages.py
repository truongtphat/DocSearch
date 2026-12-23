"""The text above the results: "No matches." only after a search has found nothing."""

from __future__ import annotations

import pytest

from docsearch.gui.i18n import load_catalog
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.views.search_messages import message_text
from tests.gui.search_fakes import FakeSearchService, FakeStatusSource, sync_runner

pytestmark = pytest.mark.gui

NONE = "No matches."


def _search(*, index_exists: bool = True) -> SearchViewModel:
    """A search page model whose service finds nothing."""
    return SearchViewModel(
        service=FakeSearchService(total=0),
        status=FakeStatusSource(),
        index_exists=lambda: index_exists,
        catalog=load_catalog("en"),
        runner=sync_runner,
    )


def _message(search: SearchViewModel) -> str:
    return message_text(search, load_catalog("en"))


def test_typing_before_the_first_search_says_nothing() -> None:
    search = _search()
    search.set_query("hop do")
    assert _message(search) == ""


@pytest.mark.parametrize("index_exists", [True, False])
def test_a_search_that_finds_nothing_says_so(index_exists: bool) -> None:
    search = _search(index_exists=index_exists)
    search.set_query("hop dong")
    search.run()
    assert _message(search) == NONE


def test_editing_the_text_after_an_empty_search_takes_the_message_away() -> None:
    search = _search()
    search.set_query("hop dong")
    search.run()
    search.set_query("hop dong thue")
    assert _message(search) == ""
    search.run()
    assert _message(search) == NONE
