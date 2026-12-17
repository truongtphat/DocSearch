"""``docsearch status``, ``pause`` and ``resume`` through the root app (M3-T11)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from typer.testing import CliRunner

from docsearch.cli.app import app
from docsearch.cli.output import ExitCode
from docsearch.domain.enums import FailureReason, FileKind, FileState
from docsearch.index.control import (
    OCR_UNAVAILABLE_KEY,
    delete_control,
    read_control,
    write_control,
)
from docsearch.index.migrate import open_migrated_index
from docsearch.jobs.control import OCR_KEY
from docsearch.ocr.availability import LANGUAGE_DATA_MISSING, TESSERACT_MISSING
from docsearch.services.status import OCR_PAUSED_NOTICE
from docsearch_testkit.pdf_gen import generate_set_a
from tests.unit.search._index_seed import add_file, local_ns, make_page, open_index
from tests.unit.services._status_seed import (
    FAILURES,
    LAST_RUN_FAILED,
    LAST_RUN_NEW,
    OCR_DONE,
    OCR_FAILED,
    OCR_PAGES,
    OCR_RUNNING,
    SEED_ETA_SECONDS,
    SEED_FOLDER,
    SEED_RATE_PER_MINUTE,
    open_seeded,
)


def _seed(data_dir: Path) -> None:
    """Seed with completions at the real current time: the CLI reads the real clock."""
    data_dir.mkdir(parents=True, exist_ok=True)
    open_seeded(data_dir, datetime.now(UTC)).close()


def _value(stdout: str, label: str) -> str:
    for line in stdout.splitlines():
        if line.startswith(label):
            return line[len(label) :].strip()
    raise AssertionError(f"row not found: {label}")


def _has_row(stdout: str, label: str, value: str) -> bool:
    return any(line.split() == [label, value] for line in stdout.splitlines())


def _stored_state(data_dir: Path) -> str | None:
    conn = open_migrated_index(data_dir / "index.db")
    try:
        return read_control(conn, OCR_KEY)
    finally:
        conn.close()


def test_status_help_describes_the_report(runner: CliRunner) -> None:
    result = runner.invoke(app, ["status", "--help"])

    assert result.exit_code == ExitCode.OK
    assert "Show the files by state" in result.stdout


def test_status_without_index_is_friendly_and_exits_zero(
    runner: CliRunner, isolated_data_dir: Path
) -> None:
    result = runner.invoke(app, ["status"])

    assert result.exit_code == ExitCode.OK
    assert "no index yet" in result.stderr
    assert result.stdout == ""
    assert "Traceback" not in result.stderr


def test_status_json_without_index_reports_it(runner: CliRunner, isolated_data_dir: Path) -> None:
    result = runner.invoke(app, ["--json", "status"])

    assert result.exit_code == ExitCode.OK
    assert result.stderr == ""
    assert json.loads(result.stdout) == {
        "schema_version": 1,
        "indexed": False,
        "files_by_state": {},
        "files_by_kind": {},
        "pages": 0,
        "ocr": {
            "done": 0,
            "total": 0,
            "running": 0,
            "failed": 0,
            "paused": False,
            "pages_per_minute": None,
            "eta_seconds": None,
            "unavailable": None,
        },
        "last_run": None,
        "failures_by_reason": {},
    }


def test_status_table_shows_files_ocr_run_and_failures(
    runner: CliRunner, isolated_data_dir: Path
) -> None:
    _seed(isolated_data_dir)

    result = runner.invoke(app, ["status"])

    assert result.exit_code == ExitCode.OK
    assert _value(result.stdout, "complete") == "2"
    assert _value(result.stdout, "pending") == "1"
    assert _value(result.stdout, "Pages done") == str(OCR_DONE)
    assert _value(result.stdout, "Pages total") == str(OCR_PAGES)
    assert _value(result.stdout, "Running") == str(OCR_RUNNING)
    assert _has_row(result.stdout, "Failed", str(OCR_FAILED))
    assert _value(result.stdout, "Paused") == "no"
    assert _value(result.stdout, "Pages per minute") == str(SEED_RATE_PER_MINUTE)
    assert _value(result.stdout, "ETA (seconds)") == str(SEED_ETA_SECONDS)
    assert _value(result.stdout, "New") == str(LAST_RUN_NEW)
    assert _value(result.stdout, "Kind") == "watch"
    assert _has_row(result.stdout, "Failed", str(LAST_RUN_FAILED))
    assert _value(result.stdout, FailureReason.ENCRYPTED.value) == str(
        FAILURES[FailureReason.ENCRYPTED]
    )
    assert _value(result.stdout, FailureReason.LOCKED.value) == str(FAILURES[FailureReason.LOCKED])


def _seed_kinds(data_dir: Path) -> None:
    """Two PDFs and one DOCX, all with pages (synthetic names)."""
    data_dir.mkdir(parents=True, exist_ok=True)
    conn = open_index(data_dir)
    try:
        add_file(
            conn,
            Path("D:/Synthetic/kinds/a.pdf"),
            kind=FileKind.PDF,
            mtime_ns=local_ns(2024, 1, 1),
            pages=[make_page(1, "hop dong"), make_page(2, "phu luc")],
        )
        add_file(
            conn,
            Path("D:/Synthetic/kinds/b.pdf"),
            kind=FileKind.PDF,
            mtime_ns=local_ns(2024, 1, 2),
            pages=[make_page(1, "bien ban")],
        )
        add_file(
            conn,
            Path("D:/Synthetic/kinds/c.docx"),
            kind=FileKind.DOCX,
            mtime_ns=local_ns(2024, 1, 3),
            pages=[make_page(1, "ghi chu"), make_page(2, "bang")],
        )
    finally:
        conn.close()


def test_status_table_shows_file_types_and_pages(
    runner: CliRunner, isolated_data_dir: Path
) -> None:
    _seed_kinds(isolated_data_dir)

    result = runner.invoke(app, ["status"])

    assert result.exit_code == ExitCode.OK
    assert "Type" in result.stdout
    assert _has_row(result.stdout, "pdf", "2")
    assert _has_row(result.stdout, "docx", "1")
    assert _has_row(result.stdout, "doc", "0")
    assert _value(result.stdout, "Pages stored:") == "5"
    assert not any(line.startswith("unknown") for line in result.stdout.splitlines())


def test_status_json_has_kinds_and_pages(runner: CliRunner, isolated_data_dir: Path) -> None:
    _seed_kinds(isolated_data_dir)

    payload = json.loads(runner.invoke(app, ["--json", "status"]).stdout)

    assert payload["files_by_kind"] == {
        "pdf": 2,
        "docx": 1,
        "doc": 0,
        "xlsx": 0,
        "einvoice": 0,
        "other_xml": 0,
        "unknown": 0,
    }
    assert payload["pages"] == 5


def test_status_table_leaves_out_paths(runner: CliRunner, isolated_data_dir: Path) -> None:
    _seed(isolated_data_dir)

    result = runner.invoke(app, ["status"])

    assert str(SEED_FOLDER) not in result.stdout
    assert "synthetic" not in result.stdout
    assert "broken-" not in result.stdout


def test_status_json_matches_the_seeded_counts(runner: CliRunner, isolated_data_dir: Path) -> None:
    _seed(isolated_data_dir)

    result = runner.invoke(app, ["--json", "status"])

    assert result.exit_code == ExitCode.OK
    assert result.stderr == ""
    payload = json.loads(result.stdout)
    assert payload["indexed"] is True
    assert payload["files_by_state"]["complete"] == 2
    assert payload["files_by_state"]["offline"] == 1
    assert payload["files_by_kind"] == {
        "pdf": 2 + len(FileState) - 2,
        "docx": 0,
        "doc": 0,
        "xlsx": 0,
        "einvoice": 0,
        "other_xml": 0,
        "unknown": 0,
    }
    assert payload["pages"] == 0
    assert payload["ocr"] == {
        "done": OCR_DONE,
        "total": OCR_PAGES,
        "running": OCR_RUNNING,
        "failed": OCR_FAILED,
        "paused": False,
        "pages_per_minute": SEED_RATE_PER_MINUTE,
        "eta_seconds": SEED_ETA_SECONDS,
        "unavailable": None,
    }
    assert payload["last_run"]["kind"] == "watch"
    assert payload["last_run"]["new"] == LAST_RUN_NEW
    assert payload["last_run"]["failed"] == LAST_RUN_FAILED
    assert payload["failures_by_reason"] == {"encrypted": 2, "locked": 1}
    assert "synthetic" not in result.stdout


def test_pause_prints_the_new_state_and_stores_it(
    runner: CliRunner, isolated_data_dir: Path
) -> None:
    _seed(isolated_data_dir)

    result = runner.invoke(app, ["pause"])

    assert result.exit_code == ExitCode.OK
    assert result.stdout.strip() == "OCR state: paused"
    assert _stored_state(isolated_data_dir) == "paused"


def test_pause_twice_is_harmless(runner: CliRunner, isolated_data_dir: Path) -> None:
    _seed(isolated_data_dir)
    runner.invoke(app, ["pause"])

    result = runner.invoke(app, ["pause"])

    assert result.exit_code == ExitCode.OK
    assert result.stdout.strip() == "OCR state: paused"


def test_resume_prints_run_and_clears_the_pause(runner: CliRunner, isolated_data_dir: Path) -> None:
    _seed(isolated_data_dir)
    runner.invoke(app, ["pause"])

    result = runner.invoke(app, ["resume"])

    assert result.exit_code == ExitCode.OK
    assert result.stdout.strip() == "OCR state: run"
    assert _stored_state(isolated_data_dir) == "run"


def test_resume_twice_is_harmless(runner: CliRunner, isolated_data_dir: Path) -> None:
    _seed(isolated_data_dir)

    first = runner.invoke(app, ["resume"])
    second = runner.invoke(app, ["resume"])

    assert first.exit_code == ExitCode.OK
    assert second.exit_code == ExitCode.OK
    assert second.stdout.strip() == "OCR state: run"


def test_status_shows_the_pause(runner: CliRunner, isolated_data_dir: Path) -> None:
    _seed(isolated_data_dir)
    runner.invoke(app, ["pause"])

    payload = json.loads(runner.invoke(app, ["--json", "status"]).stdout)

    assert payload["ocr"]["paused"] is True


def test_pause_json_reports_the_state(runner: CliRunner, isolated_data_dir: Path) -> None:
    _seed(isolated_data_dir)

    result = runner.invoke(app, ["--json", "pause"])

    assert result.exit_code == ExitCode.OK
    assert json.loads(result.stdout) == {"ocr_state": "paused"}
    assert result.stderr == ""


def test_pause_without_index_creates_it_and_exits_zero(
    runner: CliRunner, isolated_data_dir: Path
) -> None:
    result = runner.invoke(app, ["pause"])

    assert result.exit_code == ExitCode.OK
    assert result.stdout.strip() == "OCR state: paused"
    assert _stored_state(isolated_data_dir) == "paused"


def test_index_after_pause_says_so_and_leaves_the_pages_waiting(
    runner: CliRunner, isolated_data_dir: Path, tmp_path: Path
) -> None:
    _seed(isolated_data_dir)
    docs = tmp_path / "docs"
    generate_set_a(docs, count=1)
    runner.invoke(app, ["pause"])

    result = runner.invoke(app, ["index", str(docs)])

    assert result.exit_code == ExitCode.OK
    assert OCR_PAUSED_NOTICE in result.stderr
    payload = json.loads(runner.invoke(app, ["--json", "status"]).stdout)
    assert payload["ocr"]["paused"] is True
    assert payload["ocr"]["total"] == OCR_PAGES
    # The seeded completions have no stored page, so they are re-queued as lost results (D-040)
    # and no worker touches them while paused.
    assert payload["ocr"]["done"] == 0


def _set_unavailable(data_dir: Path, code: str | None) -> None:
    """Store (or clear) the OCR unavailable key the way the OCR pass does (M13-T17)."""
    conn = open_migrated_index(data_dir / "index.db")
    try:
        if code is None:
            delete_control(conn, OCR_UNAVAILABLE_KEY)
        else:
            write_control(conn, OCR_UNAVAILABLE_KEY, code)
    finally:
        conn.close()


def test_status_table_shows_ocr_not_available_while_the_key_is_set(
    runner: CliRunner, isolated_data_dir: Path
) -> None:
    _seed(isolated_data_dir)
    _set_unavailable(isolated_data_dir, TESSERACT_MISSING)

    result = runner.invoke(app, ["status"])

    assert result.exit_code == ExitCode.OK
    assert _value(result.stdout, "OCR not available") == TESSERACT_MISSING


def test_status_table_has_no_ocr_not_available_row_when_ocr_is_usable(
    runner: CliRunner, isolated_data_dir: Path
) -> None:
    _seed(isolated_data_dir)

    result = runner.invoke(app, ["status"])

    assert result.exit_code == ExitCode.OK
    assert "OCR not available" not in result.stdout


def test_status_json_reports_the_unavailable_reason(
    runner: CliRunner, isolated_data_dir: Path
) -> None:
    _seed(isolated_data_dir)
    _set_unavailable(isolated_data_dir, LANGUAGE_DATA_MISSING)

    payload = json.loads(runner.invoke(app, ["--json", "status"]).stdout)

    assert payload["ocr"]["unavailable"] == LANGUAGE_DATA_MISSING


def test_status_json_unavailable_is_null_when_ocr_is_usable(
    runner: CliRunner, isolated_data_dir: Path
) -> None:
    _seed(isolated_data_dir)

    payload = json.loads(runner.invoke(app, ["--json", "status"]).stdout)

    assert "unavailable" in payload["ocr"]
    assert payload["ocr"]["unavailable"] is None
