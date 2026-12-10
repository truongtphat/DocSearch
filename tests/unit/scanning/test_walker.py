"""Tests for the streaming folder walker (M1-T03)."""

from __future__ import annotations

import ctypes
import getpass
import os
import subprocess
import tracemalloc
import unicodedata
from collections.abc import Iterable
from pathlib import Path

import pytest

from docsearch.common.errors import RootOfflineError
from docsearch.common.fs import to_os_path
from docsearch.domain.enums import FailureReason
from docsearch.scanning import walker
from docsearch.scanning.walker import WalkEntry, Walker, WalkError, WalkEvent

DEFAULT_INCLUDE = ("*.pdf", "*.docx", "*.doc")
MEMORY_LIMIT_BYTES = 20 * 1024 * 1024
_FILE_ATTRIBUTE_HIDDEN = 0x2
_FILE_ATTRIBUTE_SYSTEM = 0x4


def _write(path: Path, content: bytes = b"") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)


def _entries(events: Iterable[WalkEvent]) -> list[WalkEntry]:
    return [event for event in events if isinstance(event, WalkEntry)]


def _errors(events: Iterable[WalkEvent]) -> list[WalkError]:
    return [event for event in events if isinstance(event, WalkError)]


def _relative_names(events: Iterable[WalkEvent], root: Path) -> list[str]:
    return [entry.path.relative_to(root).as_posix() for entry in _entries(events)]


def _set_windows_attributes(path: Path, attributes: int) -> None:
    ok = ctypes.windll.kernel32.SetFileAttributesW(str(path), attributes)
    assert ok, "SetFileAttributesW failed"


def _run_icacls(path: Path, *args: str) -> bool:
    result = subprocess.run(
        ["icacls", str(path), *args], capture_output=True, check=False, text=True
    )
    return result.returncode == 0


def _make_directory_link(link: Path, target: Path) -> None:
    try:
        if os.name == "nt":
            subprocess.run(
                ["cmd", "/c", "mklink", "/J", str(link), str(target)],
                capture_output=True,
                check=True,
            )
        else:
            link.symlink_to(target, target_is_directory=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        pytest.skip(f"cannot create a directory link: {type(exc).__name__}")


def _remove_directory_link(link: Path) -> None:
    if os.name == "nt":
        Path(to_os_path(link)).rmdir()  # removes the junction, not its target
    else:
        link.unlink()


def test_yields_matching_files_with_size_and_mtime(tmp_path: Path) -> None:
    _write(tmp_path / "report.pdf", b"12345")
    _write(tmp_path / "notes.txt", b"ignored")
    mtime_ns = 1_700_000_000_123_456_700
    os.utime(tmp_path / "report.pdf", ns=(mtime_ns, mtime_ns))

    events = list(Walker(DEFAULT_INCLUDE).walk([tmp_path]))

    assert events == [WalkEntry(tmp_path / "report.pdf", 5, mtime_ns)]


def test_include_exclude_and_excluded_folders_case_insensitive(tmp_path: Path) -> None:
    _write(tmp_path / "REPORT.PDF")
    _write(tmp_path / "old_DRAFT.pdf")
    _write(tmp_path / "Archive" / "2019.pdf")
    _write(tmp_path / "private" / "x.pdf")
    _write(tmp_path / "plain.txt")
    walker = Walker(
        include_globs=("*.pdf",),
        exclude_globs=("*draft*", "*/PRIVATE/*"),
        excluded_folders=("archive",),
    )

    names = _relative_names(walker.walk([tmp_path]), tmp_path)

    assert names == ["REPORT.PDF"]


def test_skips_office_temp_files(tmp_path: Path) -> None:
    _write(tmp_path / "final.pdf")
    _write(tmp_path / "~$final.docx")
    _write(tmp_path / ".~lock.final.pdf#")
    _write(tmp_path / "scratch.tmp")

    names = _relative_names(Walker(("*",)).walk([tmp_path]), tmp_path)

    assert names == ["final.pdf"]


@pytest.mark.windows
def test_skips_office_temp_and_hidden_files(tmp_path: Path) -> None:
    _write(tmp_path / "visible.docx")
    _write(tmp_path / "~$visible.docx")
    _write(tmp_path / "hidden.pdf")
    _write(tmp_path / "system.pdf")
    _write(tmp_path / "protected.pdf")
    _set_windows_attributes(tmp_path / "hidden.pdf", _FILE_ATTRIBUTE_HIDDEN)
    _set_windows_attributes(tmp_path / "system.pdf", _FILE_ATTRIBUTE_SYSTEM)
    _set_windows_attributes(
        tmp_path / "protected.pdf", _FILE_ATTRIBUTE_HIDDEN | _FILE_ATTRIBUTE_SYSTEM
    )

    names = _relative_names(Walker(DEFAULT_INCLUDE).walk([tmp_path]), tmp_path)

    # M10-T08: the system mark alone no longer hides a file; hidden ones stay skipped.
    assert names == ["system.pdf", "visible.docx"]


@pytest.mark.windows
def test_folders_marked_system_are_scanned_with_their_subfolders(tmp_path: Path) -> None:
    # M10-T08: on a second PC every region folder (custom icon) was marked system and skipped.
    _write(tmp_path / "Vùng A" / "Khách hàng X" / "Hồ sơ 01" / "Bản ký" / "Thư xác nhận.pdf")
    _write(tmp_path / "Vùng B" / "a.pdf")
    _set_windows_attributes(tmp_path / "Vùng A", _FILE_ATTRIBUTE_SYSTEM)
    _set_windows_attributes(tmp_path / "Vùng A" / "Khách hàng X", _FILE_ATTRIBUTE_SYSTEM | 0x1)

    names = _relative_names(Walker(DEFAULT_INCLUDE).walk([tmp_path]), tmp_path)

    assert names == ["Vùng A/Khách hàng X/Hồ sơ 01/Bản ký/Thư xác nhận.pdf", "Vùng B/a.pdf"]


@pytest.mark.windows
def test_skipped_hidden_folder_is_logged(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    # M10-T07: a skipped folder must be visible in the log.
    _write(tmp_path / "secret" / "sub" / "a.pdf")
    _set_windows_attributes(tmp_path / "secret", _FILE_ATTRIBUTE_HIDDEN)

    with caplog.at_level("INFO", logger="docsearch.scanning"):
        names = _relative_names(Walker(DEFAULT_INCLUDE).walk([tmp_path]), tmp_path)

    assert names == []
    assert f"skipped hidden folder: {tmp_path / 'secret'}" in caplog.text


def test_unicode_names(tmp_path: Path) -> None:
    nfc = unicodedata.normalize("NFC", "Hồ sơ nhân sự.pdf")
    nfd = unicodedata.normalize("NFD", "Hồ sơ nhân sự.pdf")
    assert nfc != nfd
    _write(tmp_path / nfc, b"a")
    _write(tmp_path / nfd, b"bb")

    entries = _entries(Walker(("*.pdf",)).walk([tmp_path]))

    assert sorted(entry.path.name for entry in entries) == sorted([nfc, nfd])
    assert sorted(entry.size for entry in entries) == [1, 2]


def test_long_path_300_chars(tmp_path: Path) -> None:
    deep = tmp_path
    while len(str(deep)) < 310:
        deep = deep / ("d" * 50)
        Path(to_os_path(deep)).mkdir()
    target = deep / "deep report.pdf"
    Path(to_os_path(target)).write_bytes(b"x")
    assert len(str(target)) > 300

    events = list(Walker(("*.pdf",)).walk([tmp_path]))

    assert [entry.path for entry in _entries(events)] == [target]
    assert _errors(events) == []


@pytest.mark.windows
def test_denied_folder_yields_error_not_raise(tmp_path: Path) -> None:
    _write(tmp_path / "open.pdf")
    locked = tmp_path / "locked"
    _write(locked / "secret.pdf")
    user = getpass.getuser()
    if not _run_icacls(locked, "/deny", f"{user}:(RX)"):
        pytest.skip("icacls could not set a deny entry on the test folder")
    try:
        events = list(Walker(("*.pdf",)).walk([tmp_path]))
    finally:
        _run_icacls(locked, "/remove:d", user)

    errors = _errors(events)
    assert [error.path for error in errors] == [locked]
    assert errors[0].reason is FailureReason.PERMISSION_DENIED
    assert [entry.path.name for entry in _entries(events)] == ["open.pdf"]


def test_directory_loop_does_not_hang(tmp_path: Path) -> None:
    root = tmp_path / "root"
    _write(root / "a" / "one.pdf")
    _write(root / "a" / "sub" / "two.pdf")
    loop = root / "a" / "sub" / "back"
    _make_directory_link(loop, root / "a")
    try:
        events = list(Walker(("*.pdf",)).walk([root]))
    finally:
        _remove_directory_link(loop)

    names = sorted(entry.path.name for entry in _entries(events))
    assert names == ["one.pdf", "two.pdf"]


def test_missing_root_raises_root_offline(tmp_path: Path) -> None:
    missing = tmp_path / "gone"

    with pytest.raises(RootOfflineError) as info:
        list(Walker(("*.pdf",)).walk([missing]))

    assert info.value.path == missing


def test_root_that_is_a_file_is_offline(tmp_path: Path) -> None:
    not_a_folder = tmp_path / "file.pdf"
    _write(not_a_folder, b"x")

    with pytest.raises(RootOfflineError) as info:
        Walker(("*.pdf",)).check_root(not_a_folder)

    assert info.value.path == not_a_folder


def test_offline_root_stops_before_its_events(tmp_path: Path) -> None:
    good = tmp_path / "good"
    missing = tmp_path / "missing"
    _write(good / "a.pdf")
    collected: list[WalkEvent] = []

    with pytest.raises(RootOfflineError) as info:
        for event in Walker(("*.pdf",)).walk([good, missing]):
            collected.append(event)

    assert _relative_names(collected, good) == ["a.pdf"]
    assert info.value.path == missing


def test_order_is_deterministic(tmp_path: Path) -> None:
    _write(tmp_path / "b.pdf")
    _write(tmp_path / "A.pdf")
    _write(tmp_path / "Zeta" / "one.pdf")
    _write(tmp_path / "alpha" / "two.pdf")
    _write(tmp_path / "alpha" / "deep" / "three.pdf")
    walker = Walker(("*.pdf",))

    first = _relative_names(walker.walk([tmp_path]), tmp_path)
    second = _relative_names(walker.walk([tmp_path]), tmp_path)

    assert first == second
    assert first == [
        "A.pdf",
        "b.pdf",
        "alpha/two.pdf",
        "alpha/deep/three.pdf",
        "Zeta/one.pdf",
    ]


@pytest.mark.slow
def test_memory_is_flat(tmp_path: Path) -> None:
    for folder_index in range(500):
        folder = tmp_path / f"folder{folder_index:03d}"
        folder.mkdir()
        for file_index in range(100):
            (folder / f"file{file_index:03d}.pdf").touch()
    walker = Walker(("*.pdf",))

    tracemalloc.start()
    try:
        count = sum(1 for _ in walker.walk([tmp_path]))
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert count == 50_000
    assert peak < MEMORY_LIMIT_BYTES, f"peak {peak} bytes"


@pytest.mark.parametrize(
    ("winerror", "expected"),
    [
        (32, FailureReason.LOCKED),
        (33, FailureReason.LOCKED),
        (5, FailureReason.PERMISSION_DENIED),
        (206, FailureReason.PATH_TOO_LONG),
        (1, FailureReason.INTERNAL_ERROR),
    ],
)
def test_classify_os_error_maps_windows_codes(winerror: int, expected: FailureReason) -> None:
    exc = PermissionError(13, "denied") if winerror in (5, 32, 33) else OSError(0, "x")
    exc.winerror = winerror  # type: ignore[attr-defined]
    assert walker.classify_os_error(exc) is expected
