"""Nightly scheduled task (M6-T03): exact ``schtasks`` calls through a fake runner.

The fake records every argument list and returns the exit code it was given, so no task is
created in these tests. The ``windows``-marked test at the end registers a real task under a
unique name and always removes it.
"""

from __future__ import annotations

import subprocess
import sys
import uuid
from collections.abc import Sequence
from pathlib import Path

import pytest

from docsearch.common.paths import cli_program
from docsearch.platform.scheduler import (
    SCHEDULED_ARGS,
    TASK_NAME,
    ScheduleError,
    TaskScheduler,
    task_command,
)

EXE = Path("D:/Apps/DocSearch/docsearch.exe")
AT = "02:00"


class FakeSchtasks:
    """Records each argument list; ``codes`` gives the exit codes in call order."""

    def __init__(self, *codes: int, raises: bool = False) -> None:
        self._codes = list(codes)
        self._raises = raises
        self.calls: list[list[str]] = []

    def __call__(self, argv: Sequence[str]) -> subprocess.CompletedProcess[str]:
        self.calls.append(list(argv))
        if self._raises:
            raise FileNotFoundError("schtasks")
        code = self._codes.pop(0) if self._codes else 0
        return subprocess.CompletedProcess(list(argv), code, stdout="", stderr="")


def _expected_command(exe: Path) -> str:
    return f'"{exe}" index --scheduled'


def test_register_asks_schtasks_for_a_daily_per_user_task_with_the_exe() -> None:
    fake = FakeSchtasks(0)

    TaskScheduler(fake, EXE).register(AT)

    assert fake.calls == [
        [
            "schtasks",
            "/Create",
            "/SC",
            "DAILY",
            "/ST",
            AT,
            "/TN",
            TASK_NAME,
            "/TR",
            _expected_command(EXE),
            "/F",
        ]
    ]


def test_register_never_asks_for_system_or_admin_rights() -> None:
    fake = FakeSchtasks(0)

    TaskScheduler(fake, EXE).register(AT)

    flags = set(fake.calls[0])
    assert "/RU" not in flags
    assert "/RL" not in flags


def test_register_failure_is_a_schedule_error() -> None:
    fake = FakeSchtasks(1)

    with pytest.raises(ScheduleError):
        TaskScheduler(fake, EXE).register(AT)


@pytest.mark.parametrize("bad", ["", "2:00", "0200", "24:00", "23:60", "ab:cd", "02:00 ", "0a:00"])
def test_bad_time_is_rejected_before_schtasks_is_called(bad: str) -> None:
    fake = FakeSchtasks()

    with pytest.raises(ScheduleError):
        TaskScheduler(fake, EXE).register(bad)
    assert fake.calls == []


def test_unregister_deletes_the_named_task() -> None:
    fake = FakeSchtasks(0)

    TaskScheduler(fake, EXE).unregister()

    assert fake.calls == [["schtasks", "/Delete", "/TN", TASK_NAME, "/F"]]


def test_unregister_of_an_absent_task_is_not_an_error() -> None:
    fake = FakeSchtasks(1, 1)  # delete fails, query says the task is not there

    TaskScheduler(fake, EXE).unregister()

    assert fake.calls[1] == ["schtasks", "/Query", "/TN", TASK_NAME]


def test_unregister_that_fails_while_the_task_exists_is_an_error() -> None:
    fake = FakeSchtasks(1, 0)  # delete fails, query finds the task

    with pytest.raises(ScheduleError):
        TaskScheduler(fake, EXE).unregister()


def test_is_registered_follows_the_query_exit_code() -> None:
    found = FakeSchtasks(0)
    missing = FakeSchtasks(1)

    assert TaskScheduler(found, EXE).is_registered() is True
    assert TaskScheduler(missing, EXE).is_registered() is False
    assert found.calls == [["schtasks", "/Query", "/TN", TASK_NAME]]


def test_a_missing_schtasks_program_is_a_schedule_error() -> None:
    fake = FakeSchtasks(raises=True)

    with pytest.raises(ScheduleError):
        TaskScheduler(fake, EXE).is_registered()


def test_task_name_can_be_changed_for_tests() -> None:
    fake = FakeSchtasks(0)

    TaskScheduler(fake, EXE, task_name="other name").unregister()

    assert fake.calls[0][3] == "other name"


def test_task_command_for_the_installed_exe_runs_index_scheduled() -> None:
    assert task_command(EXE) == f'"{EXE}" ' + " ".join(SCHEDULED_ARGS)


def test_task_command_in_development_runs_the_module(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delattr(sys, "frozen", raising=False)

    assert task_command() == f'"{sys.executable}" -m docsearch index --scheduled'


def test_task_command_in_a_frozen_build_runs_the_cli_program(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The GUI program is sys.executable in a packaged build; the task must run the CLI next to it.
    monkeypatch.setattr(sys, "frozen", True, raising=False)

    assert task_command() == f'"{cli_program()}" index --scheduled'


@pytest.mark.windows
def test_real_task_is_registered_queried_and_removed() -> None:
    name = f"{TASK_NAME} test {uuid.uuid4().hex[:8]}"
    scheduler = TaskScheduler(task_name=name)
    try:
        scheduler.register(AT)
        assert scheduler.is_registered() is True
    finally:
        scheduler.unregister()
    assert scheduler.is_registered() is False
