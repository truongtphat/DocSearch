"""``LogBundleService``: the zip of the last days' DocSearch log files (M13-T23).

Synthetic lines in the test's own temporary folders. Today is fixed at 18 December 2026.
"""

from __future__ import annotations

import io
import logging
import zipfile
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import IO

import pytest

from docsearch.common.logging import log_file_name
from docsearch.services.log_bundle import (
    REASON_BAD_DAYS,
    REASON_CANNOT_WRITE,
    REASON_NO_LOGS,
    REASON_TARGET_EXISTS,
    LogBundleError,
    LogBundleService,
)

TODAY = date(2026, 12, 18)
LOG_TEXT = "2026-12-18 09:00:00,000 [7] INFO docsearch.start: fictional line\n"


def _log(folder: Path, day: date, text: str = LOG_TEXT) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / log_file_name(day)
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def _service(folder: Path, open_log: Callable[[Path], IO[bytes]] | None = None) -> LogBundleService:
    if open_log is None:
        return LogBundleService(folder, today=lambda: TODAY)
    return LogBundleService(folder, today=lambda: TODAY, open_log=open_log)


def _names(zip_path: Path) -> list[str]:
    with zipfile.ZipFile(zip_path) as archive:
        return sorted(archive.namelist())


def _reason(error: pytest.ExceptionInfo[LogBundleError]) -> str:
    return error.value.reason


def test_zip_holds_exactly_the_logs_of_the_last_days(tmp_path: Path) -> None:
    folder = tmp_path / "logs"
    for day in (TODAY, date(2026, 12, 17), date(2026, 12, 12), date(2026, 12, 11)):
        _log(folder, day)
    (folder / "notes.txt").write_text("fictional notes", encoding="utf-8")
    (folder / "docsearch.log").write_text("old single file", encoding="utf-8")
    target = tmp_path / "out" / "bundle.zip"
    target.parent.mkdir()

    result = _service(folder).save(target, days=7)

    expected = sorted(log_file_name(day) for day in (TODAY, date(2026, 12, 17), date(2026, 12, 12)))
    assert _names(target) == expected
    assert result.files == 3
    assert result.bytes == target.stat().st_size


def test_entries_hold_the_file_content_and_no_folder(tmp_path: Path) -> None:
    folder = tmp_path / "logs"
    _log(folder, TODAY, LOG_TEXT)
    target = tmp_path / "bundle.zip"

    _service(folder).save(target, days=1)

    with zipfile.ZipFile(target) as archive:
        assert archive.namelist() == [log_file_name(TODAY)]
        assert archive.read(log_file_name(TODAY)).decode("utf-8") == LOG_TEXT


def test_one_day_is_today_only(tmp_path: Path) -> None:
    folder = tmp_path / "logs"
    _log(folder, TODAY)
    _log(folder, date(2026, 12, 17))
    target = tmp_path / "bundle.zip"

    result = _service(folder).save(target, days=1)

    assert _names(target) == [log_file_name(TODAY)]
    assert result.files == 1


def test_empty_folder_gives_no_logs(tmp_path: Path) -> None:
    folder = tmp_path / "logs"
    folder.mkdir()
    target = tmp_path / "bundle.zip"

    with pytest.raises(LogBundleError) as error:
        _service(folder).save(target)

    assert _reason(error) == REASON_NO_LOGS
    assert not target.exists()


def test_missing_folder_gives_no_logs(tmp_path: Path) -> None:
    with pytest.raises(LogBundleError) as error:
        _service(tmp_path / "never-made").save(tmp_path / "bundle.zip")

    assert _reason(error) == REASON_NO_LOGS


def test_only_old_files_give_no_logs(tmp_path: Path) -> None:
    folder = tmp_path / "logs"
    _log(folder, date(2026, 11, 1))

    with pytest.raises(LogBundleError) as error:
        _service(folder).save(tmp_path / "bundle.zip", days=30)

    assert _reason(error) == REASON_NO_LOGS


def test_target_folder_gives_cannot_write(tmp_path: Path) -> None:
    folder = tmp_path / "logs"
    _log(folder, TODAY)
    target = tmp_path / "a-folder"
    target.mkdir()

    with pytest.raises(LogBundleError) as error:
        _service(folder).save(target, overwrite=True)

    assert _reason(error) == REASON_CANNOT_WRITE
    assert error.value.message == "the target is a folder"


def test_missing_target_folder_gives_cannot_write(tmp_path: Path) -> None:
    folder = tmp_path / "logs"
    _log(folder, TODAY)
    target = tmp_path / "no-such-folder" / "bundle.zip"

    with pytest.raises(LogBundleError) as error:
        _service(folder).save(target)

    assert _reason(error) == REASON_CANNOT_WRITE
    assert not target.exists()


def test_existing_target_needs_overwrite(tmp_path: Path) -> None:
    folder = tmp_path / "logs"
    _log(folder, TODAY)
    target = tmp_path / "bundle.zip"
    target.write_bytes(b"earlier bundle")

    with pytest.raises(LogBundleError) as error:
        _service(folder).save(target)

    assert _reason(error) == REASON_TARGET_EXISTS
    assert target.read_bytes() == b"earlier bundle"


def test_overwrite_replaces_the_target(tmp_path: Path) -> None:
    folder = tmp_path / "logs"
    _log(folder, TODAY)
    target = tmp_path / "bundle.zip"
    target.write_bytes(b"earlier bundle")

    _service(folder).save(target, overwrite=True)

    assert _names(target) == [log_file_name(TODAY)]


def test_failed_write_leaves_no_temp_file(tmp_path: Path) -> None:
    folder = tmp_path / "logs"
    _log(folder, TODAY)
    target = tmp_path / "bundle.zip"

    def broken(_path: Path) -> IO[bytes]:
        return _BrokenStream()

    with pytest.raises(LogBundleError) as error:
        _service(folder, broken).save(target)

    assert _reason(error) == REASON_CANNOT_WRITE
    assert list(tmp_path.iterdir()) == [folder]


def test_locked_file_is_skipped_and_the_rest_saved(tmp_path: Path) -> None:
    folder = tmp_path / "logs"
    _log(folder, TODAY)
    locked = _log(folder, date(2026, 12, 17))
    target = tmp_path / "bundle.zip"

    result = _service(folder, _locking(locked)).save(target, days=7)

    assert _names(target) == [log_file_name(TODAY)]
    assert result.files == 1


def test_all_files_locked_gives_no_logs_and_no_temp(tmp_path: Path) -> None:
    folder = tmp_path / "logs"
    locked = _log(folder, TODAY)
    target = tmp_path / "bundle.zip"

    with pytest.raises(LogBundleError) as error:
        _service(folder, _locking(locked)).save(target)

    assert _reason(error) == REASON_NO_LOGS
    assert not target.exists()
    assert list(tmp_path.iterdir()) == [folder]


def test_logs_record_counts_never_content(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    folder = tmp_path / "logs"
    _log(folder, TODAY, "2026-12-18 09:00:00,000 [7] INFO docsearch.x: secret-phrase-zz\n")
    caplog.set_level(logging.INFO, logger="docsearch")

    _service(folder).save(tmp_path / "bundle.zip")

    messages = [record.getMessage() for record in caplog.records]
    assert any("1 files" in message for message in messages)
    assert all("secret-phrase-zz" not in message for message in messages)


@pytest.mark.parametrize("days", [0, -1, 366])
def test_days_out_of_range_give_bad_days(tmp_path: Path, days: int) -> None:
    folder = tmp_path / "logs"
    _log(folder, TODAY)

    with pytest.raises(LogBundleError) as error:
        _service(folder).save(tmp_path / "bundle.zip", days=days)

    assert _reason(error) == REASON_BAD_DAYS


def test_limits_of_the_day_range_are_accepted(tmp_path: Path) -> None:
    folder = tmp_path / "logs"
    _log(folder, TODAY)

    _service(folder).save(tmp_path / "one.zip", days=1)
    _service(folder).save(tmp_path / "max.zip", days=365)

    assert _names(tmp_path / "max.zip") == [log_file_name(TODAY)]


class _BrokenStream(io.BytesIO):
    """A log file whose read fails in the middle of the copy."""

    def read(self, size: int | None = -1) -> bytes:
        raise OSError("read failed")


def _locking(*locked: Path) -> Callable[[Path], IO[bytes]]:
    """An opener that refuses the given files, as a program holding them exclusively does."""
    names = {path.name for path in locked}

    def open_log(path: Path) -> IO[bytes]:
        if path.name in names:
            raise PermissionError("locked by another program")
        return path.open("rb")

    return open_log
