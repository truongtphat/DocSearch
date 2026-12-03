"""Error hierarchy. Services map these to stable FailureReason codes at the boundary."""

from __future__ import annotations

from pathlib import Path


class DocSearchError(Exception):
    """Base class for all errors raised by DocSearch code.

    ``message`` is a short, document-free description. ``path`` is optional and,
    when set, is appended to the string form.
    """

    def __init__(self, message: str, *, path: Path | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.path = path

    def __str__(self) -> str:
        if self.path is None:
            return self.message
        return f"{self.message} ({self.path})"


class ConfigError(DocSearchError):
    """The configuration file or a setting is invalid."""


class ExtractionError(DocSearchError):
    """A file could not be turned into text."""


class EncryptedFileError(ExtractionError):
    """The file is password-protected and cannot be read."""


class CorruptFileError(ExtractionError):
    """The file is damaged or not in the format its extension claims."""


class UnsupportedFileError(ExtractionError):
    """No extractor exists for this file type."""


class FileLockedError(DocSearchError):
    """The file is open elsewhere or the OS denied read access."""


class RootOfflineError(DocSearchError):
    """A configured source folder is not reachable (drive unplugged, share down)."""
