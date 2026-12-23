"""Error hierarchy. Services map these to stable FailureReason codes at the boundary."""

from __future__ import annotations

from enum import StrEnum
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


class ArchiveError(DocSearchError):
    """An archive cannot be read or extracted safely."""


class ArchiveEncryptedError(ArchiveError):
    """The archive is password protected."""


class ArchiveCorruptError(ArchiveError):
    """The archive is damaged or uses a form that cannot be read."""


class ArchiveUnsafePathError(ArchiveError):
    """The archive holds a member path, name or link that is unsafe to extract."""


class ArchiveTooLargeError(ArchiveError):
    """The archive exceeds the member, size or compression-ratio limits."""


class ArchiveToolMissingError(ArchiveError):
    """The external tool needed for this archive format is not installed."""


class ArchiveTimeoutError(ArchiveError):
    """The external archive tool did not finish within its time limit."""


class ArchiveTargetExistsError(ArchiveError):
    """The folder the archive would be extracted into already exists."""


class DiskFullError(ArchiveError):
    """There is not enough free disk space for the extraction."""


class XmlUnsafeError(DocSearchError):
    """An e-invoice XML file is refused before parsing: DTD or entities, too large or too deep.

    The message is a code (``too_large``, ``dtd``, ``too_deep``); never file content.
    """


class EInvoiceInvalidError(DocSearchError):
    """An e-invoice XML file is not well formed, or a required field is missing or bad.

    The message is a code (``not_well_formed``, ``missing:<Element>``, ``bad_number:<Element>``,
    ``bad_date:<Element>``, ``invalid:fields``); never file content.
    """


class FieldAnswerCode(StrEnum):
    """Why an answer to a read field was refused. The app shows a text chosen by this code.

    Stored nowhere; the values are stable so that catalogs and tests can name them.
    """

    NO_INDEX = "no_index"
    UNKNOWN_RECORD = "unknown_record"
    UNKNOWN_FIELD = "unknown_field"
    READ_AGAIN = "read_again"
    NOTHING_TO_UNDO = "nothing_to_undo"
    EMPTY = "empty"
    DATE_FORM = "date_form"
    YEAR_RANGE = "year_range"
    AMOUNT_FORM = "amount_form"
    AMOUNT_NEGATIVE = "amount_negative"
    AMOUNT_TOO_LARGE = "amount_too_large"
    AMOUNT_CENTS = "amount_cents"
    TEXT_TOO_LONG = "text_too_long"
    CURRENCY_FORM = "currency_form"
    TAX_CODE_FORM = "tax_code_form"


class FieldAnswerError(DocSearchError):
    """An answer to a read field is refused: a bad value, a stale view, or nothing to undo.

    The message is plain words and an example of the right form; it never repeats the value
    the person typed (M15-T10). ``code`` says which refusal it is (M15-T11); the message is
    what the CLI prints.
    """

    def __init__(self, message: str, code: FieldAnswerCode) -> None:
        super().__init__(message)
        self.code = code
