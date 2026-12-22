"""The "Cần xử lý" card of the Overview (M14-T15): reasons, problem list, Open folder, reads.

The problem source and the file opener are fakes; the view models run on the synchronous runner.
File names are fictional. Counts and texts are read back from the widgets, as the user sees them.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtWidgets import QLabel, QPushButton, QTableView
from pytestqt.qtbot import QtBot

from docsearch.domain.enums import FailureReason
from docsearch.domain.status import Problem, StatusReport
from docsearch.gui.viewmodels.overview_vm import Overview, overview_of
from docsearch.gui.viewmodels.problems_vm import CARD_PAGE_SIZE, ProblemsViewModel
from docsearch.gui.views.attention_card import AttentionCard
from docsearch.gui.widgets.problem_list import ProblemListWidget
from docsearch.services.opening import FileMovedError
from tests.gui.search_fakes import english_catalog, sync_runner

pytestmark = pytest.mark.gui

FOLDER = Path("Synthetic")


class FakeProblemSource:
    """Failed files in a list; counts the reads and the retries."""

    def __init__(self, rows: list[Problem]) -> None:
        self.rows = rows
        self.count_reads = 0
        self.retried: list[int] = []
        self.retry_all_calls = 0

    def problems(self, limit: int, offset: int) -> tuple[Problem, ...]:
        return tuple(self.rows[offset : offset + limit])

    def problem_count(self) -> int:
        self.count_reads += 1
        return len(self.rows)

    def retry(self, file_id: int) -> None:
        self.retried.append(file_id)

    def retry_all(self) -> int:
        self.retry_all_calls += 1
        return len(self.rows)


class FakeFiles:
    """Records every open request; paths not in ``existing`` are gone, as the real opener says."""

    def __init__(self, existing: set[Path]) -> None:
        self.existing = existing
        self.calls: list[tuple[Path, int, bool]] = []

    def open_file(self, path: Path, page: int, *, in_folder: bool = False) -> object:
        self.calls.append((path, page, in_folder))
        if path not in self.existing:
            raise FileMovedError("moved or deleted", path=path)
        return path


def _problem(number: int) -> Problem:
    return Problem(
        file_id=number,
        path=FOLDER / f"HD_mau_{number:03}.pdf",
        reason=FailureReason.ENCRYPTED,
    )


def _overview(problems: int, reasons: dict[FailureReason, int] | None = None) -> Overview:
    failures = {FailureReason.ENCRYPTED: problems} if reasons is None else reasons
    return overview_of(StatusReport(indexed=True, failures_by_reason=failures))


def _card(
    qtbot: QtBot, source: FakeProblemSource, files: FakeFiles | None = None
) -> tuple[AttentionCard, ProblemListWidget]:
    vm = ProblemsViewModel(source, runner=sync_runner, page_size=CARD_PAGE_SIZE, files=files)
    card = AttentionCard(english_catalog(), vm)
    qtbot.addWidget(card)
    listing = card.findChild(ProblemListWidget)
    assert listing is not None
    return card, listing


def _label_texts(card: AttentionCard) -> list[str]:
    return [label.text() for label in card.findChildren(QLabel)]


def test_reasons_come_first_and_the_problem_list_is_under_them(qtbot: QtBot) -> None:
    source = FakeProblemSource([_problem(1), _problem(2)])
    card, listing = _card(qtbot, source)
    card.show_overview(_overview(2))
    card.show()
    qtbot.waitExposed(card)

    (lines,) = [
        label for label in card.findChildren(QLabel) if label.text() == "Password protected: 2"
    ]
    assert lines.isVisibleTo(card)
    assert listing.isVisibleTo(card)
    assert listing.row_count == 2
    assert lines.geometry().bottom() <= listing.geometry().top()


def test_more_reasons_line_counts_the_reasons_left_out(qtbot: QtBot) -> None:
    reasons = {
        FailureReason.ENCRYPTED: 1,
        FailureReason.CORRUPT: 1,
        FailureReason.EMPTY_FILE: 1,
        FailureReason.UNSUPPORTED: 1,
        FailureReason.FAKE_EXTENSION: 1,
        FailureReason.LOCKED: 1,
        FailureReason.PERMISSION_DENIED: 1,
    }
    card, _listing = _card(qtbot, FakeProblemSource([_problem(1)]))
    card.show_overview(_overview(7, reasons))
    card.show()

    more = english_catalog().t("overview.more_reasons", count=1)
    assert more in _label_texts(card)


def test_no_problem_shows_only_the_no_problems_line(qtbot: QtBot) -> None:
    catalog = english_catalog()
    card, listing = _card(qtbot, FakeProblemSource([]))
    card.show_overview(_overview(0, {}))
    card.show()

    visible = [label.text() for label in card.findChildren(QLabel) if label.isVisibleTo(card)]
    assert listing.isHidden()
    assert catalog.t("overview.no_problems") in visible
    assert catalog.t("overview.by_reason") not in visible


def test_open_folder_selects_the_file_in_explorer_through_the_runner(qtbot: QtBot) -> None:
    files = FakeFiles({_problem(1).path})
    card, listing = _card(qtbot, FakeProblemSource([_problem(1), _problem(2)]), files)
    card.show_overview(_overview(2))
    card.show()

    (first, _second) = listing.open_buttons()
    first.click()

    assert files.calls == [(_problem(1).path, 1, True)]
    assert listing.error_text() == ""


def test_a_moved_file_shows_the_moved_text_on_the_card(qtbot: QtBot) -> None:
    files = FakeFiles(set())
    card, listing = _card(qtbot, FakeProblemSource([_problem(1)]), files)
    card.show_overview(_overview(1))
    card.show()

    listing.open_buttons()[0].click()

    assert listing.error_text() == english_catalog().t("error.moved")
    assert listing.error_text() != ""


def test_there_is_no_open_button_without_a_file_opener(qtbot: QtBot) -> None:
    card, listing = _card(qtbot, FakeProblemSource([_problem(1)]))
    card.show_overview(_overview(1))
    card.show()

    assert listing.open_buttons() == []


def test_retry_and_retry_all_still_requeue_through_the_card(qtbot: QtBot) -> None:
    source = FakeProblemSource([_problem(1), _problem(2)])
    card, listing = _card(qtbot, source)
    card.show_overview(_overview(2))
    card.show()

    listing.retry_buttons()[1].click()
    retry_all = [
        button for button in card.findChildren(QPushButton) if button.text() == "Retry all"
    ]
    retry_all[0].click()

    assert source.retried == [2]
    assert source.retry_all_calls == 1


def test_the_problem_page_is_read_only_while_the_card_is_shown(qtbot: QtBot) -> None:
    source = FakeProblemSource([_problem(1)])
    card, _listing = _card(qtbot, source)
    card.show_overview(_overview(1))
    card.show()
    shown_reads = source.count_reads
    assert shown_reads >= 1

    card.hide()
    card.show_overview(_overview(3))
    assert source.count_reads == shown_reads

    card.show()
    assert source.count_reads > shown_reads


def test_the_list_shows_at_most_ten_rows_without_an_inner_scroll_bar(qtbot: QtBot) -> None:
    source = FakeProblemSource([_problem(number) for number in range(1, 13)])
    card, listing = _card(qtbot, source)
    card.show_overview(_overview(12))
    card.show()
    qtbot.waitExposed(card)

    table = listing.findChild(QTableView)
    assert table is not None
    assert listing.row_count == CARD_PAGE_SIZE == 10
    assert table.verticalScrollBar().maximum() == 0
    assert table.height() >= sum(table.rowHeight(row) for row in range(listing.row_count))
