"""Summary helpers of the archive domain: skipped and failed totals, failed rows, megabytes."""

from __future__ import annotations

from docsearch.domain.archives import ArchiveRunSummary, megabytes
from docsearch.domain.enums import FailureReason


def _summary(
    *,
    skipped_done: int = 0,
    skipped_target_exists: int = 0,
    changed: int = 0,
    failed: dict[FailureReason, int] | None = None,
) -> ArchiveRunSummary:
    return ArchiveRunSummary(
        extracted=0,
        skipped_done=skipped_done,
        skipped_target_exists=skipped_target_exists,
        changed=changed,
        failed=failed or {},
        files_written=0,
        bytes_written=0,
        nested=0,
        too_deep=0,
        cancelled=False,
    )


def test_skipped_total_adds_the_three_kinds_of_skip() -> None:
    summary = _summary(skipped_done=1, skipped_target_exists=2, changed=4)

    assert summary.skipped_total == 7


def test_skipped_total_is_zero_without_skips() -> None:
    assert _summary().skipped_total == 0


def test_failed_total_adds_every_reason() -> None:
    summary = _summary(
        failed={FailureReason.ARCHIVE_ENCRYPTED: 2, FailureReason.DISK_FULL: 1},
    )

    assert summary.failed_total == 3


def test_failed_rows_keep_only_reasons_with_a_count_in_enum_order() -> None:
    summary = _summary(
        failed={
            FailureReason.DISK_FULL: 1,
            FailureReason.ARCHIVE_ENCRYPTED: 2,
            FailureReason.TIMEOUT: 0,
        },
    )

    assert summary.failed_rows() == (
        (FailureReason.ARCHIVE_ENCRYPTED, 2),
        (FailureReason.DISK_FULL, 1),
    )


def test_failed_rows_and_total_are_empty_without_failures() -> None:
    summary = _summary(failed={FailureReason.TIMEOUT: 0})

    assert summary.failed_rows() == ()
    assert summary.failed_total == 0


def test_megabytes_rounds_to_one_decimal() -> None:
    assert megabytes(2 * 1024 * 1024) == 2.0
    assert megabytes(1536 * 1024) == 1.5
    assert megabytes(0) == 0.0
    assert megabytes(1024 * 1024 // 3) == 0.3
