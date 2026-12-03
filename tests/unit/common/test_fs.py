"""Tests for read-only file access, long-path handling and temp-file detection."""

from __future__ import annotations

import builtins
import io
import os
from pathlib import Path
from typing import BinaryIO

import pytest

from docsearch.common.errors import DocSearchError, FileLockedError
from docsearch.common.fs import is_temp_office_file, open_readonly, to_os_path


@pytest.mark.skipif(os.name != "nt", reason="drive-letter paths are Windows-only")
def test_to_os_path_short_unchanged() -> None:
    assert to_os_path(Path("C:/short/file.pdf")) == str(Path("C:/short/file.pdf").absolute())


@pytest.mark.skipif(os.name != "nt", reason="drive-letter paths are Windows-only")
def test_to_os_path_long_gets_prefix() -> None:
    long_path = Path("C:/") / ("d" * 250) / "file.pdf"
    assert to_os_path(long_path) == "\\\\?\\" + str(long_path.absolute())


@pytest.mark.skipif(os.name != "nt", reason="UNC paths are Windows-only")
def test_to_os_path_unc() -> None:
    unc = Path("\\\\server\\share") / ("d" * 250) / "file.pdf"
    assert to_os_path(unc) == "\\\\?\\UNC\\server\\share\\" + ("d" * 250) + "\\file.pdf"


@pytest.mark.skipif(os.name != "nt", reason="long-path support test is Windows-only")
def test_open_readonly_reads_long_path(tmp_path: Path) -> None:
    nested = tmp_path
    for index in range(6):
        nested = nested / (f"segment-{index}-" + "x" * 50)
    target = nested / "long.bin"
    # Raw OS-level calls on purpose: they must receive the \\?\-prefixed string.
    os.makedirs(to_os_path(nested))  # noqa: PTH103
    assert len(to_os_path(target)) > 300
    with open(to_os_path(target), "wb") as out:  # noqa: PTH123
        out.write(b"long-path-bytes")
    with open_readonly(target) as handle:
        assert handle.read() == b"long-path-bytes"


def test_open_readonly_cannot_write(tmp_path: Path) -> None:
    target = tmp_path / "original.txt"
    target.write_bytes(b"keep")
    with open_readonly(target) as handle, pytest.raises(io.UnsupportedOperation):
        handle.write(b"overwrite")
    assert target.read_bytes() == b"keep"


def test_open_readonly_missing_file_propagates(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError), open_readonly(tmp_path / "absent.pdf"):
        pass


def test_locked_maps_to_file_locked_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    target = tmp_path / "locked.docx"
    target.write_bytes(b"data")

    def deny(*_args: object, **_kwargs: object) -> BinaryIO:
        raise PermissionError("denied")

    monkeypatch.setattr(builtins, "open", deny)
    with pytest.raises(FileLockedError) as caught, open_readonly(target):
        pass
    assert caught.value.path == target
    assert isinstance(caught.value, DocSearchError)


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("~$abc.docx", True),
        (".~lock.a.docx#", True),
        ("x.TMP", True),
        ("report.docx", False),
    ],
)
def test_is_temp_office_file(name: str, expected: bool) -> None:
    assert is_temp_office_file(name) is expected
