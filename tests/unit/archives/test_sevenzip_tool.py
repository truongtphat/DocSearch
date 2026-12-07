"""7-Zip program lookup, timeouts and the hidden runner (M9-T07). No real 7-Zip is needed."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from docsearch.archives.sevenzip_tool import (
    SEVENZIP_EXE,
    SEVENZIP_SUBDIR,
    extract_timeout,
    find_7z,
    run_hidden,
)
from docsearch.common.errors import ArchiveTimeoutError

NOT_ON_PATH = {"which": lambda name: None}


def _touch(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"MZ fake program")
    return path


def _bundled(resource: Path) -> Path:
    return resource.joinpath(*SEVENZIP_SUBDIR, SEVENZIP_EXE)


def test_find_7z_prefers_the_bundled_copy(tmp_path: Path) -> None:
    resource = tmp_path / "docsearch"
    bundled = _touch(_bundled(resource))
    on_path = _touch(tmp_path / "path" / "7z.exe")
    program_files = _touch(tmp_path / "pf" / "7-Zip" / "7z.exe")
    environ = {"ProgramFiles": str(tmp_path / "pf")}

    found = find_7z(resource, environ, which=lambda name: str(on_path))

    assert found == bundled
    assert found != program_files


def test_find_7z_uses_the_path_when_nothing_is_bundled(tmp_path: Path) -> None:
    on_path = _touch(tmp_path / "path" / "7z.exe")
    program_files = _touch(tmp_path / "pf" / "7-Zip" / "7z.exe")
    environ = {"ProgramFiles": str(tmp_path / "pf")}

    found = find_7z(tmp_path / "docsearch", environ, which=lambda name: str(on_path))

    assert found == on_path
    assert found != program_files


def test_find_7z_ignores_a_path_hit_that_does_not_exist(tmp_path: Path) -> None:
    program_files = _touch(tmp_path / "pf" / "7-Zip" / "7z.exe")
    environ = {"ProgramFiles": str(tmp_path / "pf")}
    missing = str(tmp_path / "gone" / "7z.exe")

    found = find_7z(tmp_path / "docsearch", environ, which=lambda name: missing)

    assert found == program_files


def test_find_7z_checks_program_files_before_program_files_x86(tmp_path: Path) -> None:
    x64 = _touch(tmp_path / "pf" / "7-Zip" / "7z.exe")
    x86 = _touch(tmp_path / "pf86" / "7-Zip" / "7z.exe")
    environ = {"ProgramFiles": str(tmp_path / "pf"), "ProgramFiles(x86)": str(tmp_path / "pf86")}

    assert find_7z(tmp_path / "docsearch", environ, **NOT_ON_PATH) == x64
    x64.unlink()
    assert find_7z(tmp_path / "docsearch", environ, **NOT_ON_PATH) == x86


def test_find_7z_uses_program_files_x86_when_only_it_has_the_program(tmp_path: Path) -> None:
    x86 = _touch(tmp_path / "pf86" / "7-Zip" / "7z.exe")
    environ = {
        "ProgramFiles": str(tmp_path / "pf-empty"),
        "ProgramFiles(x86)": str(tmp_path / "pf86"),
    }

    assert find_7z(tmp_path / "docsearch", environ, **NOT_ON_PATH) == x86


def test_find_7z_returns_none_when_nothing_is_installed(tmp_path: Path) -> None:
    environ = {"ProgramFiles": str(tmp_path / "pf"), "ProgramFiles(x86)": str(tmp_path / "pf86")}

    assert find_7z(tmp_path / "docsearch", environ, **NOT_ON_PATH) is None


def test_find_7z_skips_program_files_variables_that_are_not_set(tmp_path: Path) -> None:
    assert find_7z(tmp_path / "docsearch", {}, **NOT_ON_PATH) is None


def test_extract_timeout_has_a_base_and_grows_with_the_archive_size() -> None:
    megabyte = 1024**2

    assert extract_timeout(0) == 120.0
    assert extract_timeout(5 * megabyte) == pytest.approx(121.0)
    assert extract_timeout(500 * megabyte) > extract_timeout(5 * megabyte)


def test_run_hidden_turns_a_timeout_into_an_archive_timeout_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def expired(*args: object, **kwargs: object) -> None:
        raise subprocess.TimeoutExpired(cmd="7z", timeout=1.0)

    monkeypatch.setattr(subprocess, "run", expired)

    with pytest.raises(ArchiveTimeoutError):
        run_hidden(["7z.exe", "l", "archive.7z"], 1.0)


def test_run_hidden_passes_a_closed_stdin_and_an_argument_list(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: dict[str, object] = {}

    def fake_run(argv: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        seen["argv"] = argv
        seen.update(kwargs)
        return subprocess.CompletedProcess(argv, 0, stdout="ok\n", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)

    result = run_hidden(["7z.exe", "l", "a b.7z"], 5.0)

    assert result.returncode == 0
    assert result.stdout == "ok\n"
    assert seen["argv"] == ["7z.exe", "l", "a b.7z"]
    assert seen["stdin"] == subprocess.DEVNULL
    assert seen["encoding"] == "utf-8"
    assert seen["timeout"] == 5.0
    assert seen.get("shell") in (None, False)
