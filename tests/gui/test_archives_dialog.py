"""The Extract archives dialog and its Overview button (M9-T10), with Qt.

Most tests use a fake planner and a synchronous runner, so each stage can be shown at once. The
parity test runs the real archive service twice, once through the dialog and once through the CLI
command, on two identical folders, and compares the numbers. Paths and names are synthetic.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtWidgets import QDialog, QLabel, QMenu, QPushButton, QToolButton, QWidget
from pytestqt.qtbot import QtBot
from typer.testing import CliRunner

from docsearch.cli.app import app
from docsearch.common.errors import ArchiveCorruptError
from docsearch.config.loader import write_settings
from docsearch.config.settings import Settings
from docsearch.domain.archives import (
    ArchivePlan,
    ArchiveProgress,
    ArchiveRunSummary,
    PlanAction,
    PlannedArchive,
)
from docsearch.domain.enums import ArchiveKind, FailureReason
from docsearch.domain.status import StatusReport
from docsearch.gui.container import build_archives_view_model, build_gui_container
from docsearch.gui.i18n import Catalog, load_catalog
from docsearch.gui.viewmodels.archives_vm import ArchivesStage, ArchivesViewModel
from docsearch.gui.viewmodels.background import run_now
from docsearch.gui.viewmodels.overview_vm import OverviewViewModel
from docsearch.gui.viewmodels.shell_vm import ShellState
from docsearch.gui.views.archives_dialog import DONE_LINES_NAME, ArchivesDialog
from docsearch.gui.views.overview_page import OverviewPage
from docsearch.services.daemon import DaemonState
from docsearch_testkit.archives import write_truncated_zip, write_zip
from tests.gui.test_folders_vm import FakeConfig, Harness

pytestmark = pytest.mark.gui

ROOT = Path("synthetic-root")
WAIT_MS = 60_000


class DeferredRunner:
    """Holds the work until the test runs it, as a worker thread would finish later."""

    def __init__(self) -> None:
        self.pending: list[tuple[Callable[[], Any], Callable[[Any], None]]] = []

    def __call__[T](self, work: Callable[[], T], done: Callable[[T], None]) -> None:
        self.pending.append((work, done))

    def run_pending(self) -> None:
        """Run the queued jobs in order."""
        while self.pending:
            work, done = self.pending.pop(0)
            done(work())


@dataclass
class FakePlanner:
    plan_result: ArchivePlan | None = None
    summary_result: ArchiveRunSummary | None = None
    plan_error: Exception | None = None
    extract_calls: list[ArchivePlan] = field(default_factory=list)
    cancel_answers: list[bool] = field(default_factory=list)

    def plan(self, roots: Sequence[Path] | None = None) -> ArchivePlan:
        if self.plan_error is not None:
            raise self.plan_error
        assert self.plan_result is not None
        return self.plan_result

    def extract(
        self,
        plan: ArchivePlan,
        *,
        progress: Callable[[ArchiveProgress], None] | None = None,
        cancel: Callable[[], bool] | None = None,
    ) -> ArchiveRunSummary:
        self.extract_calls.append(plan)
        if cancel is not None:
            self.cancel_answers.append(cancel())
        assert self.summary_result is not None
        return self.summary_result


class FakeShell:
    """Holds one indexed report, so the Overview page shows its tiles."""

    def __init__(self) -> None:
        self._state = ShellState(status=StatusReport(indexed=True), daemon=DaemonState.STOPPED)

    @property
    def state(self) -> ShellState:
        return self._state

    def subscribe(self, callback: Callable[[ShellState], None]) -> Callable[[], None]:
        return lambda: None


def _plan(extract: int) -> ArchivePlan:
    items = [
        PlannedArchive(
            path=ROOT / f"archive_{n}.zip",
            kind=ArchiveKind.ZIP,
            size=1024 * 1024,
            mtime_ns=0,
            target=ROOT / f"archive_{n}",
            action=PlanAction.EXTRACT,
        )
        for n in range(extract)
    ]
    items.append(
        PlannedArchive(
            path=ROOT / "old.zip",
            kind=ArchiveKind.ZIP,
            size=1024,
            mtime_ns=0,
            target=ROOT / "old",
            action=PlanAction.SKIP_DONE,
        )
    )
    return ArchivePlan(items=tuple(items), unreadable=0)


def _summary(failed: dict[FailureReason, int] | None = None) -> ArchiveRunSummary:
    return ArchiveRunSummary(
        extracted=2,
        skipped_done=1,
        skipped_target_exists=0,
        changed=0,
        failed=failed or {},
        files_written=9,
        bytes_written=2048,
        nested=0,
        too_deep=0,
        cancelled=False,
    )


def _catalog() -> Catalog:
    catalog = load_catalog()
    catalog.set_language("en")
    return catalog


def _dialog(
    qtbot: QtBot,
    planner: FakePlanner,
    *,
    runner: Callable[..., None] = run_now,
    updates: list[int] | None = None,
) -> tuple[ArchivesDialog, ArchivesViewModel]:
    catalog = _catalog()
    vm = ArchivesViewModel(
        service=planner,
        runner=runner,
        roots=lambda: (ROOT,),
        update_now=lambda: None if updates is None else updates.append(1),
    )
    dialog = ArchivesDialog(vm, catalog)
    qtbot.addWidget(dialog)
    return dialog, vm


def _button(parent: QWidget, text: str) -> QPushButton:
    for button in parent.findChildren(QPushButton):
        if button.text() == text:
            return button
    raise AssertionError(f"no button named {text!r}")


def _visible_buttons(dialog: QDialog) -> set[str]:
    """The texts of the buttons on the page the dialog shows."""
    return {
        button.text() for button in dialog.findChildren(QPushButton) if button.isVisibleTo(dialog)
    }


def _visible_text(dialog: QDialog) -> list[str]:
    return [label.text() for label in dialog.findChildren(QLabel) if label.isVisibleTo(dialog)]


def test_planning_page_offers_only_close_until_the_plan_arrives(qtbot: QtBot) -> None:
    planner = FakePlanner(plan_result=_plan(2))
    runner = DeferredRunner()
    dialog, vm = _dialog(qtbot, planner, runner=runner)

    assert vm.stage is ArchivesStage.PLANNING
    assert _visible_buttons(dialog) == {"Close"}
    runner.run_pending()

    assert _visible_buttons(dialog) == {"Extract", "Cancel"}


def test_ready_page_shows_the_counts_and_the_explanation(qtbot: QtBot) -> None:
    dialog, _vm = _dialog(qtbot, FakePlanner(plan_result=_plan(2)))

    texts = "\n".join(_visible_text(dialog))

    assert "To extract: 2" in texts
    assert "Already extracted: 1" in texts
    assert "Nothing is overwritten and the archives themselves are not changed." in texts
    assert _visible_buttons(dialog) == {"Extract", "Cancel"}


def test_nothing_page_offers_only_close(qtbot: QtBot) -> None:
    dialog, vm = _dialog(qtbot, FakePlanner(plan_result=_plan(0)))

    assert vm.stage is ArchivesStage.NOTHING
    assert "No new archives to extract." in _visible_text(dialog)
    assert _visible_buttons(dialog) == {"Close"}


def test_error_page_shows_plain_text_and_no_path(qtbot: QtBot) -> None:
    planner = FakePlanner(plan_error=ArchiveCorruptError("/synthetic/secret-name.zip"))
    dialog, vm = _dialog(qtbot, planner)

    assert vm.stage is ArchivesStage.ERROR
    assert vm.error == "ArchiveCorruptError"
    assert _visible_text(dialog) == [_catalog().t("archives.error")]
    assert _visible_buttons(dialog) == {"Close"}


def test_extract_button_runs_the_plan_and_shows_the_summary(qtbot: QtBot) -> None:
    planner = FakePlanner(plan_result=_plan(2), summary_result=_summary())
    dialog, vm = _dialog(qtbot, planner)

    _button(dialog, "Extract").click()

    assert len(planner.extract_calls) == 1
    assert vm.stage is ArchivesStage.DONE
    done = dialog.findChild(QLabel, DONE_LINES_NAME)
    assert done is not None
    assert done.text().splitlines()[:4] == [
        "Extracted: 2",
        "Files written: 9",
        "Skipped: 1",
        "Failed: 0",
    ]


def test_stop_calls_cancel_while_extracting(qtbot: QtBot) -> None:
    planner = FakePlanner(plan_result=_plan(2), summary_result=_summary())
    runner = DeferredRunner()
    dialog, vm = _dialog(qtbot, planner, runner=runner)
    runner.run_pending()
    _button(dialog, "Extract").click()

    assert vm.stage is ArchivesStage.EXTRACTING
    assert _visible_buttons(dialog) == {"Stop"}
    _button(dialog, "Stop").click()
    runner.run_pending()

    assert planner.cancel_answers == [True]
    assert vm.stage is ArchivesStage.DONE


def test_escape_does_not_close_the_dialog_while_extracting(qtbot: QtBot) -> None:
    planner = FakePlanner(plan_result=_plan(2), summary_result=_summary())
    runner = DeferredRunner()
    dialog, _vm = _dialog(qtbot, planner, runner=runner)
    finished: list[int] = []
    dialog.finished.connect(finished.append)
    runner.run_pending()
    _button(dialog, "Extract").click()

    dialog.reject()
    assert finished == []

    runner.run_pending()
    dialog.reject()
    assert len(finished) == 1


def test_check_now_starts_an_index_pass_and_closes(qtbot: QtBot) -> None:
    updates: list[int] = []
    planner = FakePlanner(plan_result=_plan(2), summary_result=_summary())
    dialog, _vm = _dialog(qtbot, planner, updates=updates)
    _button(dialog, "Extract").click()

    _button(dialog, "Check for new files now").click()

    assert updates == [1]
    assert dialog.result() == QDialog.DialogCode.Accepted


def test_done_page_lists_each_failure_reason_by_its_text(qtbot: QtBot) -> None:
    planner = FakePlanner(
        plan_result=_plan(2),
        summary_result=_summary({FailureReason.ARCHIVE_ENCRYPTED: 2}),
    )
    dialog, _vm = _dialog(qtbot, planner)

    _button(dialog, "Extract").click()

    catalog = _catalog()
    done = dialog.findChild(QLabel, DONE_LINES_NAME)
    assert done is not None
    lines = done.text().splitlines()
    assert "Failed: 2" in lines
    assert f"    {catalog.t('failure.archive_encrypted')}: 2" in lines


def test_overview_button_is_shown_with_an_index_and_calls_back(qtbot: QtBot) -> None:
    calls: list[int] = []
    catalog = _catalog()
    page = OverviewPage(
        OverviewViewModel(FakeShell()),
        catalog,
        on_problems=lambda: None,
        on_settings=lambda: None,
        on_extract_archives=lambda: calls.append(1),
        folders=Harness(FakeConfig(()), catalog).vm,
    )
    qtbot.addWidget(page)
    page.show()

    # M14-T14 locator edit: the action moved from a button to the menu of the folder card.
    (more,) = page.findChildren(QToolButton)
    assert more.isVisibleTo(page)
    menu = more.menu()
    assert isinstance(menu, QMenu)
    (action,) = menu.actions()
    assert action.text() == catalog.t("overview.extract_archives")
    action.trigger()

    assert calls == [1]


def test_cli_and_dialog_report_the_same_numbers(qtbot: QtBot, tmp_path: Path) -> None:
    """The dialog and ``docsearch extract-archives --yes --json`` count the same archives."""
    gui_folder = _write_folder(tmp_path / "gui-docs")
    cli_folder = _write_folder(tmp_path / "cli-docs")
    config_file = tmp_path / "config.toml"
    settings = Settings(roots=(gui_folder,), ui_language="en")
    write_settings(settings, config_file)
    gui = build_gui_container(settings, config_file=config_file)
    catalog = gui.catalog
    vm = build_archives_view_model(gui)
    dialog = ArchivesDialog(vm, catalog)
    qtbot.addWidget(dialog)
    qtbot.waitUntil(lambda: vm.stage is ArchivesStage.READY, timeout=WAIT_MS)
    assert vm.plan is not None
    gui_counts = {action.value: n for action, n in vm.plan.counts_by_action().items()}

    _button(dialog, catalog.t("archives.extract")).click()
    qtbot.waitUntil(lambda: vm.stage is ArchivesStage.DONE, timeout=WAIT_MS)
    done = dialog.findChild(QLabel, DONE_LINES_NAME)
    assert done is not None

    cli = _cli_result(cli_folder)
    assert gui_counts == cli["plan"]["counts"]
    summary = cli["summary"]
    failed_total = sum(summary["failed"].values())
    skipped = summary["skipped_done"] + summary["skipped_target_exists"] + summary["changed"]
    expected = [
        catalog.t("archives.extracted", count=f"{summary['extracted']:,}"),
        catalog.t("archives.files_written", count=f"{summary['files_written']:,}"),
        catalog.t("archives.skipped", count=f"{skipped:,}"),
        catalog.t("archives.failed", count=f"{failed_total:,}"),
    ]
    assert done.text().splitlines()[: len(expected)] == expected
    assert failed_total > 0  # the broken archive is in the folder, so the parity covers failures


def _write_folder(folder: Path) -> Path:
    """Two readable archives and one cut short, so that it fails; all fictional."""
    folder.mkdir(parents=True)
    write_zip(folder / "alpha.zip", {"notes/alpha.txt": b"synthetic alpha text"})
    write_zip(folder / "beta.zip", {"beta.txt": b"synthetic beta text"})
    write_truncated_zip(folder / "cut.zip")
    return folder


def _cli_result(folder: Path) -> dict[str, Any]:
    """Run the CLI command on ``folder`` and return its JSON: the plan and the summary."""
    result = CliRunner().invoke(app, ["--json", "extract-archives", "--yes", str(folder)])
    payload: dict[str, Any] = json.loads(result.stdout)
    return payload
