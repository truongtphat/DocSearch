"""Folder restriction with icacls (M6-T08). Fake runners for the logic; real icacls on Windows.

The fake tests never change permissions. The ``windows`` test restricts a temporary folder and
reads the result back with ``icacls``.
"""

from __future__ import annotations

import getpass
import subprocess
from collections.abc import Sequence
from pathlib import Path

import pytest

from docsearch.common.subprocess_flags import NO_WINDOW
from docsearch.platform import acl
from docsearch.platform.acl import AclError, grant_argv, restrict_to_current_user

FAKE_USER = "fake-owner"


class FakeIcacls:
    """Records each command line and returns a fixed exit code (or raises)."""

    def __init__(self, code: int = 0, error: Exception | None = None) -> None:
        self.code = code
        self.error = error
        self.calls: list[list[str]] = []

    def __call__(self, argv: Sequence[str]) -> int:
        self.calls.append(list(argv))
        if self.error is not None:
            raise self.error
        return self.code


def _user() -> str:
    return FAKE_USER


def _windows() -> bool:
    return True


def _elsewhere() -> bool:
    return False


def test_grant_argv_leaves_the_folder_to_one_user_only() -> None:
    argv = grant_argv(Path("data-folder"), FAKE_USER)

    assert argv == [
        "icacls",
        "data-folder",
        "/inheritance:r",
        "/grant:r",
        f"{FAKE_USER}:(OI)(CI)F",
    ]


def test_restrict_runs_icacls_once_for_the_current_user(tmp_path: Path) -> None:
    fake = FakeIcacls(code=0)

    changed = restrict_to_current_user(tmp_path, run=fake, user=_user, is_windows=_windows)

    assert changed is True
    assert fake.calls == [grant_argv(tmp_path, FAKE_USER)]


def test_restrict_is_a_noop_off_windows(tmp_path: Path) -> None:
    fake = FakeIcacls(code=0)

    changed = restrict_to_current_user(tmp_path, run=fake, user=_user, is_windows=_elsewhere)

    assert changed is False
    assert fake.calls == []


def test_nonzero_exit_code_raises_acl_error(tmp_path: Path) -> None:
    fake = FakeIcacls(code=5)

    with pytest.raises(AclError) as caught:
        restrict_to_current_user(tmp_path, run=fake, user=_user, is_windows=_windows)

    assert caught.value.path == tmp_path


def test_missing_icacls_raises_acl_error(tmp_path: Path) -> None:
    fake = FakeIcacls(error=FileNotFoundError("icacls"))

    with pytest.raises(AclError):
        restrict_to_current_user(tmp_path, run=fake, user=_user, is_windows=_windows)


def test_timeout_raises_acl_error(tmp_path: Path) -> None:
    fake = FakeIcacls(error=subprocess.TimeoutExpired(cmd="icacls", timeout=1))

    with pytest.raises(AclError):
        restrict_to_current_user(tmp_path, run=fake, user=_user, is_windows=_windows)


def test_unknown_current_user_raises_acl_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def no_user() -> str:
        raise KeyError("LOGNAME")

    monkeypatch.setattr(getpass, "getuser", no_user)

    with pytest.raises(AclError):
        acl.current_user()


def test_current_user_comes_from_the_environment() -> None:
    assert acl.current_user() == getpass.getuser()


@pytest.mark.windows
def test_icacls_leaves_only_the_current_user(tmp_path: Path) -> None:
    changed = restrict_to_current_user(tmp_path)

    listing = subprocess.run(
        ["icacls", str(tmp_path)], capture_output=True, text=True, check=False
    ).stdout
    assert changed is True
    assert f"{getpass.getuser()}:" in listing
    for group in ("Everyone", "BUILTIN\\Users", "Authenticated Users"):
        assert group not in listing


def test_icacls_runs_without_a_window(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    flags: list[object] = []

    def recording(args: list[str], **kwargs: object) -> subprocess.CompletedProcess[bytes]:
        flags.append(kwargs.get("creationflags"))
        return subprocess.CompletedProcess(args, 0, b"", b"")

    monkeypatch.setattr(acl.subprocess, "run", recording)
    assert restrict_to_current_user(tmp_path, user=_user, is_windows=_windows) is True
    assert flags == [NO_WINDOW]
