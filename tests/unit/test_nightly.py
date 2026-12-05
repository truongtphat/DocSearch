"""Nightly check service (M6-T03): schedule sync, the skip rule and the one-time summary.

The index lives in ``tmp_path`` through the app-data environment variable. The schedule is a
fake that records its calls, so no task is created.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from docsearch.common.paths import ENV_DATA_DIR, db_path
from docsearch.config.settings import Settings
from docsearch.domain.enums import RunKind
from docsearch.platform.scheduler import ScheduleError
from docsearch.services.container import build_container
from docsearch.services.nightly import run_nightly_pass, sync_schedule
from docsearch.services.summary import MorningSummary, MorningSummaryService
from docsearch_testkit.pdf_gen import generate_set_a

DOC_COUNT = 2


class FakeSchedule:
    def __init__(self, *, fail: bool = False) -> None:
        self.calls: list[tuple[str, str]] = []
        self._fail = fail

    def register(self, at: str) -> None:
        self.calls.append(("register", at))
        if self._fail:
            raise ScheduleError("the nightly task could not be registered")

    def unregister(self) -> None:
        self.calls.append(("unregister", ""))


@pytest.fixture(autouse=True)
def data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    folder = tmp_path / "app-data"
    monkeypatch.setenv(ENV_DATA_DIR, str(folder))
    return folder


def test_enabled_settings_register_the_task_at_the_chosen_time() -> None:
    schedule = FakeSchedule()

    sync_schedule(schedule, enabled=True, at="03:30")

    assert schedule.calls == [("register", "03:30")]


def test_disabled_settings_remove_the_task() -> None:
    schedule = FakeSchedule()

    sync_schedule(schedule, enabled=False, at="03:30")

    assert schedule.calls == [("unregister", "")]


def test_a_failed_registration_reaches_the_caller() -> None:
    with pytest.raises(ScheduleError):
        sync_schedule(FakeSchedule(fail=True), enabled=True, at="03:30")


def test_nightly_pass_records_a_nightly_run(tmp_path: Path) -> None:
    docs = tmp_path / "docs"
    generate_set_a(docs, count=DOC_COUNT)
    container = build_container(Settings(roots=(docs,)))

    summary = run_nightly_pass(container, (docs,), running=lambda: False)

    assert summary is not None
    assert summary.kind is RunKind.NIGHTLY
    assert summary.new == DOC_COUNT


def test_nightly_pass_does_nothing_while_the_indexer_runs(tmp_path: Path) -> None:
    docs = tmp_path / "docs"
    generate_set_a(docs, count=DOC_COUNT)
    container = build_container(Settings(roots=(docs,)))

    summary = run_nightly_pass(container, (docs,), running=lambda: True)

    assert summary is None
    # The index is not even created: the running indexer is the only writer.
    assert not db_path().exists()


def test_morning_summary_of_the_nightly_run_is_shown_once(tmp_path: Path) -> None:
    docs = tmp_path / "docs"
    generate_set_a(docs, count=DOC_COUNT)
    container = build_container(Settings(roots=(docs,)))
    run_nightly_pass(container, (docs,), running=lambda: False)
    service = MorningSummaryService()

    first = service.pending()
    service.mark_seen()
    second = service.pending()

    assert first == MorningSummary(runs=1, new=DOC_COUNT, changed=0, deleted=0, failed=0)
    assert second is None
