"""The per-user Windows scheduled task for the nightly check (M6-T03).

``schtasks`` runs without administrator rights: the task belongs to the current user and runs
only while that user is logged on. Every call goes through an injected runner, so tests need no
real task. Only the exit code of ``schtasks`` is read; its text is localised and not parsed.
No Win32 call is made here: the scheduler is a command-line tool wrapper, not a Win32 binding.
"""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

from docsearch.common.errors import DocSearchError
from docsearch.common.paths import cli_program, is_frozen
from docsearch.common.subprocess_flags import NO_WINDOW
from docsearch.config.settings import is_clock_time

TASK_NAME = "DocSearch nightly check"
SCHTASKS = "schtasks"
SCHEDULED_ARGS: tuple[str, ...] = ("index", "--scheduled")
DEV_MODULE_ARGS: tuple[str, ...] = ("-m", "docsearch")
Runner = Callable[[Sequence[str]], subprocess.CompletedProcess[str]]


class ScheduleError(DocSearchError):
    """The scheduled task could not be changed: a bad time, or ``schtasks`` failed."""


def run_schtasks(argv: Sequence[str]) -> subprocess.CompletedProcess[str]:
    """Run ``schtasks`` with ``argv`` and wait for it; no console window is opened.

    Output is decoded with ``errors="replace"`` because it is localised and may hold bytes that
    the console code page cannot decode; the output is never shown to the user.
    """
    return subprocess.run(
        list(argv),
        capture_output=True,
        text=True,
        errors="replace",
        check=False,
        creationflags=NO_WINDOW,
    )


def task_command(exe: Path | None = None) -> str:
    """The command line the task runs, quoted for ``/TR``.

    With ``exe`` (the installed application) the line is ``"<exe>" index --scheduled``. Without
    it, a frozen build runs the CLI program next to the GUI program (M6-T09); a development
    run runs ``"<python>" -m docsearch index --scheduled``.
    """
    args = " ".join(SCHEDULED_ARGS)
    if exe is not None:
        return f'"{exe}" {args}'
    if is_frozen():
        return f'"{cli_program()}" {args}'
    return f'"{sys.executable}" {" ".join(DEV_MODULE_ARGS)} {args}'


class TaskScheduler:
    """Registers, removes and queries the nightly task. ``run`` is injected (a fake in tests)."""

    def __init__(
        self,
        run: Runner = run_schtasks,
        exe: Path | None = None,
        *,
        task_name: str = TASK_NAME,
    ) -> None:
        self._run = run
        self._exe = exe
        self._task_name = task_name

    def register(self, at: str) -> None:
        """Create (or replace) the daily task at ``at`` (``HH:MM``), for the current user only."""
        if not is_clock_time(at):
            raise ScheduleError("the nightly time must be written HH:MM")
        args = [
            "/Create",
            "/SC",
            "DAILY",
            "/ST",
            at,
            "/TN",
            self._task_name,
            "/TR",
            task_command(self._exe),
            "/F",
        ]
        if self._exit_code(args) != 0:
            raise ScheduleError("the nightly task could not be registered")

    def unregister(self) -> None:
        """Remove the task. A task that does not exist is not an error."""
        if self._exit_code(["/Delete", "/TN", self._task_name, "/F"]) == 0:
            return
        if self.is_registered():
            raise ScheduleError("the nightly task could not be removed")

    def is_registered(self) -> bool:
        """True when ``schtasks /Query`` finds the task."""
        return self._exit_code(["/Query", "/TN", self._task_name]) == 0

    def _exit_code(self, args: Sequence[str]) -> int:
        try:
            completed = self._run([SCHTASKS, *args])
        except OSError as exc:
            raise ScheduleError("schtasks cannot be started") from exc
        return completed.returncode
