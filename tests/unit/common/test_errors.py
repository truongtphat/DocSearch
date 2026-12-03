"""Tests for the error hierarchy and its string form."""

from __future__ import annotations

from pathlib import Path

from docsearch.common.errors import (
    ConfigError,
    CorruptFileError,
    DocSearchError,
    EncryptedFileError,
    ExtractionError,
    FileLockedError,
    RootOfflineError,
    UnsupportedFileError,
)


def test_str_includes_path() -> None:
    error = DocSearchError("cannot read", path=Path("folder") / "report.pdf")
    assert str(error) == f"cannot read ({Path('folder') / 'report.pdf'})"
    assert error.message == "cannot read"
    assert error.path == Path("folder") / "report.pdf"


def test_str_without_path_is_message() -> None:
    assert str(DocSearchError("plain")) == "plain"


def test_hierarchy() -> None:
    assert issubclass(EncryptedFileError, ExtractionError)
    assert issubclass(ExtractionError, DocSearchError)
    assert issubclass(EncryptedFileError, DocSearchError)
    assert issubclass(CorruptFileError, ExtractionError)
    assert issubclass(UnsupportedFileError, ExtractionError)
    assert issubclass(ConfigError, DocSearchError)
    assert issubclass(FileLockedError, DocSearchError)
    assert not issubclass(FileLockedError, ExtractionError)
    assert issubclass(RootOfflineError, DocSearchError)
