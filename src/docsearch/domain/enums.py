"""String enums shared by every layer.

Enum values are stable codes: they are stored in the database and translated by the GUI.
Never rename or change a value; only add new members. ``tests/unit/domain/test_enums.py``
locks every value.
"""

from __future__ import annotations

from enum import StrEnum


class FileKind(StrEnum):
    """Kind of a user file, decided by its magic bytes (not only its extension)."""

    PDF = "pdf"
    DOCX = "docx"
    DOC = "doc"
    XLSX = "xlsx"
    EINVOICE = "einvoice"
    OTHER_XML = "other_xml"
    UNKNOWN = "unknown"


class TextSource(StrEnum):
    """Where the text of a page came from."""

    TEXT = "text"
    OCR = "ocr"


class PageKind(StrEnum):
    """Classification of a PDF page: has a text layer, is scanned, or is mixed."""

    TEXT = "text"
    SCANNED = "scanned"
    MIXED = "mixed"


class FileState(StrEnum):
    """Indexing state of a file. Stored in ``files.state``."""

    PENDING = "pending"
    TEXT_DONE = "text_done"
    OCR_PENDING = "ocr_pending"
    COMPLETE = "complete"
    FAILED = "failed"
    OFFLINE = "offline"


class JobState(StrEnum):
    """State of a queued OCR job. Stored in ``ocr_jobs.state``."""

    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


class OcrMode(StrEnum):
    """How scanned pages are handled: index only, index and keep a searchable copy, or on demand."""

    INDEX_ONLY = "index-only"
    INDEX_AND_COPY = "index+copy"
    ON_DEMAND = "on-demand"


class DaemonActivity(StrEnum):
    """The step the indexer daemon is in. Stored in the control key ``daemon_activity``."""

    SCANNING = "scanning"
    READING = "reading"
    FIELDS = "fields"
    IDLE = "idle"


class RunKind(StrEnum):
    """Why an indexing run started. Stored in ``runs.kind``."""

    MANUAL = "manual"
    STARTUP = "startup"
    WATCH = "watch"
    NIGHTLY = "nightly"


class ArchiveKind(StrEnum):
    """Archive format of a file that can be extracted (M9, D-073)."""

    ZIP = "zip"
    SEVEN_ZIP = "7z"
    RAR = "rar"


class FailureReason(StrEnum):
    """Why a file could not be indexed. Stored in ``failures.reason``.

    These codes are persisted and translated by the GUI. Never rename or change a code;
    only add new ones. Every value must be unique.
    """

    ENCRYPTED = "encrypted"
    CORRUPT = "corrupt"
    EMPTY_FILE = "empty_file"
    UNSUPPORTED = "unsupported"
    FAKE_EXTENSION = "fake_extension"
    LOCKED = "locked"
    PERMISSION_DENIED = "permission_denied"
    CHANGED_WHILE_READING = "changed_while_reading"
    PATH_TOO_LONG = "path_too_long"
    TIMEOUT = "timeout"
    OCR_FAILED = "ocr_failed"
    CONVERTER_MISSING = "converter_missing"
    INTERNAL_ERROR = "internal_error"
    ARCHIVE_ENCRYPTED = "archive_encrypted"
    ARCHIVE_CORRUPT = "archive_corrupt"
    ARCHIVE_UNSAFE_PATH = "archive_unsafe_path"
    ARCHIVE_TOO_LARGE = "archive_too_large"
    ARCHIVE_TOOL_MISSING = "archive_tool_missing"
    TARGET_EXISTS = "target_exists"
    ARCHIVE_CHANGED = "archive_changed"
    DISK_FULL = "disk_full"
    XML_UNSAFE = "xml_unsafe"
    EINVOICE_INVALID = "einvoice_invalid"
