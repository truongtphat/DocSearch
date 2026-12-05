"""Overview numbers (M8-T06): the pure ``overview_of`` figures, the hidden-tab rule, and parity
with ``docsearch status --json`` on the same synthetic index.

The status seed is the one of the StatusService tests: synthetic file names, no real data.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from docsearch.cli.app import app
from docsearch.cli.output import ExitCode
from docsearch.common.paths import ENV_DATA_DIR
from docsearch.domain.enums import FailureReason, FileKind, FileState
from docsearch.domain.status import OcrProgress, StatusReport
from docsearch.gui.viewmodels import overview_vm
from docsearch.gui.viewmodels.overview_vm import (
    REASON_LIMIT,
    Overview,
    OverviewViewModel,
    kind_count,
    overview_of,
)
from docsearch.gui.viewmodels.shell_vm import ShellState
from docsearch.services.daemon import DaemonState
from docsearch.services.status import StatusService
from tests.unit.services._status_seed import open_seeded

pytestmark = pytest.mark.gui

ENV_CONFIG = "DOCSEARCH_CONFIG"


class FakeShell:
    """A shell source: holds the last report, and publishes new reads to its subscribers."""

    def __init__(self, report: StatusReport) -> None:
        self._state = ShellState(status=report, daemon=DaemonState.STOPPED)
        self.subscribers: list[Callable[[ShellState], None]] = []

    @property
    def state(self) -> ShellState:
        return self._state

    def subscribe(self, callback: Callable[[ShellState], None]) -> Callable[[], None]:
        self.subscribers.append(callback)
        return lambda: self.subscribers.remove(callback)

    def publish(self, report: StatusReport) -> None:
        self._state = ShellState(status=report, daemon=DaemonState.STOPPED)
        for callback in tuple(self.subscribers):
            callback(self._state)


def _report(**changes: Any) -> StatusReport:
    """An indexed report with 12 pages; ``changes`` replace fields of :class:`StatusReport`."""
    return replace(StatusReport(indexed=True, pages=12), **changes)


def test_files_are_summed_and_word_kinds_are_one_slice() -> None:
    report = _report(
        files_by_kind={
            FileKind.PDF: 3,
            FileKind.DOC: 1,
            FileKind.DOCX: 2,
            FileKind.XLSX: 0,
            FileKind.UNKNOWN: 0,
        }
    )
    overview = overview_of(report)
    assert overview.files == 6
    assert overview.by_kind == ((FileKind.PDF, 3), (FileKind.DOCX, 3))
    assert kind_count(overview, FileKind.DOCX) == 3
    assert kind_count(overview, FileKind.XLSX) == 0


def test_all_zero_kinds_keep_every_slice() -> None:
    overview = overview_of(_report(files_by_kind={kind: 0 for kind in FileKind}))
    assert overview.files == 0
    assert [count for _, count in overview.by_kind] == [0, 0, 0, 0]


def test_states_skip_failed_and_zero_in_fixed_order() -> None:
    report = _report(
        files_by_state={
            FileState.FAILED: 4,
            FileState.PENDING: 0,
            FileState.COMPLETE: 5,
            FileState.OCR_PENDING: 2,
            FileState.TEXT_DONE: 1,
            FileState.OFFLINE: 0,
        }
    )
    assert overview_of(report).by_state == (
        (FileState.COMPLETE, 5),
        (FileState.TEXT_DONE, 1),
        (FileState.OCR_PENDING, 2),
    )


def test_reasons_are_sorted_capped_and_counted_in_problems() -> None:
    failures = {
        FailureReason.TIMEOUT: 1,
        FailureReason.ENCRYPTED: 9,
        FailureReason.CORRUPT: 4,
        FailureReason.LOCKED: 4,
        FailureReason.EMPTY_FILE: 3,
        FailureReason.OCR_FAILED: 2,
        FailureReason.UNSUPPORTED: 2,
        FailureReason.INTERNAL_ERROR: 1,
    }
    overview = overview_of(_report(failures_by_reason=failures))
    assert overview.problems == sum(failures.values())
    assert [reason for reason, _ in overview.by_reason] == [
        FailureReason.ENCRYPTED,
        FailureReason.CORRUPT,
        FailureReason.LOCKED,
        FailureReason.EMPTY_FILE,
        FailureReason.OCR_FAILED,
        FailureReason.UNSUPPORTED,
    ]
    assert len(overview.by_reason) == REASON_LIMIT
    assert overview.more_reasons == 2


def test_pages_and_ocr_come_from_the_report() -> None:
    ocr = OcrProgress(done=3, total=10, failed=1, paused=True)
    overview = overview_of(_report(pages=40, ocr=ocr))
    assert overview.pages == 40
    assert overview.ocr_waiting == 6
    assert overview.ocr_paused is True


def test_empty_report_is_not_indexed() -> None:
    overview = overview_of(StatusReport(indexed=False))
    assert overview == Overview(
        indexed=False,
        files=0,
        pages=0,
        ocr_waiting=0,
        ocr_paused=False,
        problems=0,
        by_kind=((FileKind.PDF, 0), (FileKind.DOCX, 0), (FileKind.XLSX, 0), (FileKind.UNKNOWN, 0)),
        by_state=(),
        by_reason=(),
        more_reasons=0,
    )


def test_hidden_view_model_ignores_shell_reads() -> None:
    shell = FakeShell(_report(pages=1))
    vm = OverviewViewModel(shell)
    notified: list[None] = []
    vm.subscribe(lambda: notified.append(None))
    before = vm.overview
    shell.publish(_report(pages=2))
    assert vm.overview is before
    assert notified == []


def test_hidden_view_model_does_no_work_on_shell_reads(monkeypatch: pytest.MonkeyPatch) -> None:
    computed: list[StatusReport] = []
    real = overview_vm.overview_of

    def counting(report: StatusReport) -> Overview:
        computed.append(report)
        return real(report)

    shell = FakeShell(_report(pages=1))
    vm = OverviewViewModel(shell)
    monkeypatch.setattr(overview_vm, "overview_of", counting)
    shell.publish(_report(pages=2))
    shell.publish(_report(pages=3))
    assert computed == []
    vm.set_visible(True)
    assert len(computed) == 1


def test_showing_the_overview_takes_the_current_numbers() -> None:
    shell = FakeShell(_report(pages=1))
    vm = OverviewViewModel(shell)
    notified: list[None] = []
    vm.subscribe(lambda: notified.append(None))
    shell.publish(_report(pages=7))
    vm.set_visible(True)
    assert vm.overview.pages == 7
    assert notified == [None]


def test_visible_view_model_follows_shell_and_stops_after_hide() -> None:
    shell = FakeShell(_report(pages=1))
    vm = OverviewViewModel(shell)
    vm.set_visible(True)
    notified: list[None] = []
    vm.subscribe(lambda: notified.append(None))
    shell.publish(_report(pages=5))
    assert vm.overview.pages == 5
    assert notified == [None]
    vm.set_visible(False)
    shell.publish(_report(pages=9))
    assert vm.overview.pages == 5
    assert notified == [None]


def test_numbers_equal_status_json_on_the_same_index(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data_dir = tmp_path / "app-data"
    data_dir.mkdir()
    open_seeded(data_dir).close()
    monkeypatch.setenv(ENV_DATA_DIR, str(data_dir))
    monkeypatch.delenv(ENV_CONFIG, raising=False)
    result = CliRunner().invoke(app, ["--json", "status"])
    assert result.exit_code == ExitCode.OK
    payload = json.loads(result.stdout)
    overview = overview_of(StatusService().snapshot())
    ocr = payload["ocr"]
    assert overview.files == sum(payload["files_by_kind"].values())
    assert overview.pages == payload["pages"]
    assert overview.ocr_waiting == ocr["total"] - ocr["done"] - ocr["failed"]
    assert overview.problems == sum(payload["failures_by_reason"].values())
    assert overview.files > 0
    assert overview.ocr_waiting > 0
    assert overview.problems > 0
