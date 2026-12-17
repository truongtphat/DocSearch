"""Restrict a folder to the current Windows user with ``icacls`` (M6-T08).

This is the only module that changes folder permissions. On other systems it does nothing.
The process runner and the platform check are injected, so tests fake them and never change
real permissions. Arguments are passed as a list, never through a shell.
"""

from __future__ import annotations

import getpass
import subprocess
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

from docsearch.common.errors import DocSearchError
from docsearch.common.subprocess_flags import NO_WINDOW

ICACLS = "icacls"
ICACLS_TIMEOUT_SECONDS = 60
# Inherited rights are removed; the current user keeps full control of the folder and its files.
INHERITANCE_OFF = "/inheritance:r"
GRANT_REPLACE = "/grant:r"
FULL_CONTROL_FLAGS = "(OI)(CI)F"

Runner = Callable[[Sequence[str]], int]
UserName = Callable[[], str]
IsWindows = Callable[[], bool]


class AclError(DocSearchError):
    """The folder permissions could not be changed (or the current user is unknown)."""


def _on_windows() -> bool:
    return sys.platform == "win32"


def current_user() -> str:
    """Login name of the user running the app (from the environment, never hard-coded)."""
    try:
        return getpass.getuser()
    except (OSError, KeyError) as exc:
        raise AclError("cannot find the current user") from exc


def _run_icacls(argv: Sequence[str]) -> int:
    """Run icacls and return its exit code. Output is discarded (it lists permissions only)."""
    completed = subprocess.run(
        list(argv),
        check=False,
        capture_output=True,
        timeout=ICACLS_TIMEOUT_SECONDS,
        creationflags=NO_WINDOW,
    )
    return completed.returncode


def grant_argv(path: Path, user: str) -> list[str]:
    """The icacls command line that leaves ``path`` to ``user`` only."""
    return [ICACLS, str(path), INHERITANCE_OFF, GRANT_REPLACE, f"{user}:{FULL_CONTROL_FLAGS}"]


def restrict_to_current_user(
    path: Path,
    *,
    run: Runner = _run_icacls,
    user: UserName = current_user,
    is_windows: IsWindows = _on_windows,
) -> bool:
    """Restrict ``path`` (and what it holds) to the current user.

    Returns ``True`` when the permissions were changed and ``False`` on other systems (no-op).
    Idempotent: running it again gives the same result. Raises :class:`AclError` when icacls
    fails (judged by its exit code) or cannot be started.
    """
    if not is_windows():
        return False
    argv = grant_argv(path, user())
    try:
        code = run(argv)
    except (OSError, subprocess.SubprocessError) as exc:
        raise AclError("cannot run icacls", path=path) from exc
    if code != 0:
        raise AclError("icacls could not restrict the folder", path=path)
    return True
