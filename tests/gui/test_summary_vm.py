"""Morning summary banner (M5-T09): the view model, the sentence and the dismissal. Offscreen Qt.

The catalog is English, so the sentence is checked word for word.
"""

from __future__ import annotations

from PySide6.QtWidgets import QPushButton
from pytestqt.qtbot import QtBot

from docsearch.common.errors import DocSearchError
from docsearch.gui.viewmodels.summary_vm import SummaryViewModel, summary_text
from docsearch.gui.views.summary_banner import SummaryBanner
from docsearch.services.summary import MorningSummary
from tests.gui.search_fakes import english_catalog, sync_runner

SUMMARY = MorningSummary(runs=1, new=25, changed=3, deleted=2, failed=1)


class FakeSummaryService:
    """Holds one summary to hand out and counts the dismissals."""

    def __init__(self, summary: MorningSummary | None, *, fail: bool = False) -> None:
        self.summary = summary
        self.fail = fail
        self.seen_marks = 0

    def pending(self) -> MorningSummary | None:
        if self.fail:
            raise DocSearchError("index busy")
        return self.summary

    def mark_seen(self) -> None:
        self.seen_marks += 1


def test_the_banner_sentence_has_the_counts_in_plain_words() -> None:
    text = summary_text(SUMMARY, english_catalog())

    assert text == "Last night: 25 new files, 3 updated, 2 removed, 1 could not be read"


def test_the_sentence_formats_large_numbers_with_separators() -> None:
    big = MorningSummary(runs=1, new=12480, changed=0, deleted=0, failed=0)

    assert summary_text(big, english_catalog()).startswith("Last night: 12,480 new files")


def test_loading_shows_the_summary_and_the_listeners_hear_it() -> None:
    vm = SummaryViewModel(FakeSummaryService(SUMMARY), runner=sync_runner)
    heard: list[int] = []
    vm.subscribe(lambda: heard.append(1))

    vm.load()

    assert vm.summary == SUMMARY
    assert heard == [1]


def test_no_summary_means_no_banner() -> None:
    vm = SummaryViewModel(FakeSummaryService(None), runner=sync_runner)

    vm.load()

    assert vm.summary is None


def test_a_failed_read_means_no_banner_and_no_crash() -> None:
    vm = SummaryViewModel(FakeSummaryService(SUMMARY, fail=True), runner=sync_runner)

    vm.load()

    assert vm.summary is None


def test_dismissing_hides_the_banner_and_stores_the_time_once() -> None:
    service = FakeSummaryService(SUMMARY)
    vm = SummaryViewModel(service, runner=sync_runner)
    vm.load()

    vm.dismiss()

    assert vm.summary is None
    assert service.seen_marks == 1


def test_the_banner_widget_shows_the_sentence_and_dismisses_on_click(qtbot: QtBot) -> None:
    catalog = english_catalog()
    vm = SummaryViewModel(FakeSummaryService(SUMMARY), runner=sync_runner)
    banner = SummaryBanner(vm, catalog)
    qtbot.addWidget(banner)
    assert banner.isHidden()

    vm.load()

    assert not banner.isHidden()
    assert banner.label_text() == summary_text(SUMMARY, catalog)

    button = banner.findChild(QPushButton)
    assert button is not None
    assert button.text() == catalog.t("summary.dismiss")
    button.click()

    assert banner.isHidden()
    assert banner.label_text() == ""
    banner.dispose()
