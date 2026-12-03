"""Snapshot tests: enum codes are persisted and translated, so they must never change silently."""

from __future__ import annotations

from enum import StrEnum

import pytest

from docsearch.domain.enums import (
    FailureReason,
    FileKind,
    FileState,
    JobState,
    OcrMode,
    PageKind,
    RunKind,
    TextSource,
)

EXPECTED_CODES: dict[type[StrEnum], dict[str, str]] = {
    FileKind: {
        "PDF": "pdf",
        "DOCX": "docx",
        "DOC": "doc",
        "XLSX": "xlsx",
        "UNKNOWN": "unknown",
    },
    TextSource: {"TEXT": "text", "OCR": "ocr"},
    PageKind: {"TEXT": "text", "SCANNED": "scanned", "MIXED": "mixed"},
    FileState: {
        "PENDING": "pending",
        "TEXT_DONE": "text_done",
        "OCR_PENDING": "ocr_pending",
        "COMPLETE": "complete",
        "FAILED": "failed",
        "OFFLINE": "offline",
    },
    JobState: {"PENDING": "pending", "RUNNING": "running", "DONE": "done", "FAILED": "failed"},
    OcrMode: {"INDEX_ONLY": "index-only", "INDEX_AND_COPY": "index+copy", "ON_DEMAND": "on-demand"},
    RunKind: {"MANUAL": "manual", "STARTUP": "startup", "WATCH": "watch", "NIGHTLY": "nightly"},
    FailureReason: {
        "ENCRYPTED": "encrypted",
        "CORRUPT": "corrupt",
        "EMPTY_FILE": "empty_file",
        "UNSUPPORTED": "unsupported",
        "FAKE_EXTENSION": "fake_extension",
        "LOCKED": "locked",
        "PERMISSION_DENIED": "permission_denied",
        "CHANGED_WHILE_READING": "changed_while_reading",
        "PATH_TOO_LONG": "path_too_long",
        "TIMEOUT": "timeout",
        "OCR_FAILED": "ocr_failed",
        "CONVERTER_MISSING": "converter_missing",
        "INTERNAL_ERROR": "internal_error",
    },
}


@pytest.mark.parametrize("enum_cls", list(EXPECTED_CODES), ids=lambda cls: cls.__name__)
def test_enum_codes_are_stable(enum_cls: type[StrEnum]) -> None:
    actual = {member.name: member.value for member in enum_cls}
    assert actual == EXPECTED_CODES[enum_cls]


@pytest.mark.parametrize("enum_cls", list(EXPECTED_CODES), ids=lambda cls: cls.__name__)
def test_enum_values_are_strings(enum_cls: type[StrEnum]) -> None:
    assert all(isinstance(member.value, str) for member in enum_cls)


def test_failure_reason_values_unique() -> None:
    values = [member.value for member in FailureReason]
    assert len(values) == len(set(values))
    # Aliases hide duplicate values from iteration, so compare against every named member too.
    assert len(FailureReason.__members__) == len(values)
