"""Privacy checks (M6-T08): logs never hold document text, and "Delete index" really deletes.

The corpus is generated from synthetic text in a temporary folder. The data folder is a
temporary folder too (``DOCSEARCH_DATA_DIR``), so no real index, log or config is touched.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Iterator
from logging.handlers import RotatingFileHandler
from pathlib import Path

import pytest
from typer.testing import CliRunner

from docsearch.cli.app import app
from docsearch.cli.output import ExitCode
from docsearch.common.errors import DocSearchError
from docsearch.common.paths import CONFIG_FILE_NAME, ENV_DATA_DIR, LOGS_DIR_NAME
from docsearch.config.loader import write_settings
from docsearch.config.settings import Settings
from docsearch.domain.status import StatusReport
from docsearch.platform.acl import AclError
from docsearch.services.maintenance import DeleteReport, MaintenanceService
from docsearch.services.privacy import secure_data_dir
from tests.integration.indexing_support import write_pdf, write_scanned_pdf

ENV_CONFIG = "DOCSEARCH_CONFIG"
CANARY = "zqxcanarywordvn"
CANARY_VN = "zqxcanaryhợpđồngtiếngviệt"
BROKEN_NAME = "broken.pdf"
LOG_NAME = "docsearch.log"


class FakeStatus:
    """Stands in for the status service; the delete does not read it."""

    def snapshot(self) -> StatusReport:
        return StatusReport(indexed=False)


@pytest.fixture(autouse=True)
def _detach_log_handlers() -> Iterator[None]:
    """Each test adds a file handler for its own temporary folder; remove it afterwards."""
    yield
    logger = logging.getLogger("docsearch")
    for handler in list(logger.handlers):
        if isinstance(handler, RotatingFileHandler):
            logger.removeHandler(handler)
            handler.close()


@pytest.fixture
def data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    folder = tmp_path / "app-data"
    monkeypatch.setenv(ENV_DATA_DIR, str(folder))
    monkeypatch.delenv(ENV_CONFIG, raising=False)
    return folder


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


@pytest.fixture
def docs(tmp_path: Path) -> Path:
    """Text PDFs with the canary words, a scanned PDF (OCR pending) and a broken file."""
    folder = tmp_path / "Tai lieu"
    write_pdf(folder / "hop-dong.pdf", [f"Hop dong mua ban {CANARY} so 12", CANARY_VN])
    write_pdf(folder / "ghi-chu.pdf", ["Ghi chu ve hop dong thu hai"])
    write_scanned_pdf(folder / "scan.pdf")
    (folder / BROKEN_NAME).write_bytes(b"this is not a pdf")
    return folder


def _log_text(folder: Path) -> str:
    files = [path for path in sorted(folder.rglob("*")) if path.is_file()]
    assert files, "no log file was written, so the privacy check would prove nothing"
    return "\n".join(path.read_text(encoding="utf-8") for path in files)


def test_logs_keep_paths_and_reason_codes_but_never_document_text(
    runner: CliRunner, data_dir: Path, docs: Path
) -> None:
    indexed = runner.invoke(app, ["--verbose", "--json", "index", str(docs)])
    searched = runner.invoke(app, ["--verbose", "--json", "search", "--no-group", CANARY])

    assert indexed.exit_code == ExitCode.OK
    assert json.loads(searched.stdout)["total"] >= 1, "the canary must really be indexed"
    log_text = _log_text(data_dir / LOGS_DIR_NAME)
    assert BROKEN_NAME in log_text, "path lines must appear, so the check cannot pass on empty logs"
    assert "not indexed:" in log_text, "reason-code lines must appear"
    assert CANARY not in log_text
    assert CANARY_VN not in log_text


def test_delete_index_removes_database_copies_caches_and_logs(
    runner: CliRunner, data_dir: Path, docs: Path, tmp_path: Path
) -> None:
    config = data_dir / CONFIG_FILE_NAME
    write_settings(Settings(roots=(docs,)), config)
    assert runner.invoke(app, ["--json", "index", str(docs)]).exit_code == ExitCode.OK
    copy = data_dir / "copies" / "ab" / "abcdef.pdf"
    copy.parent.mkdir(parents=True)
    copy.write_bytes(b"%PDF-1.4 synthetic")
    cache_file = data_dir / "cache" / "thumb.bin"
    cache_file.parent.mkdir(parents=True)
    cache_file.write_bytes(b"cache")
    log_file = data_dir / LOGS_DIR_NAME / LOG_NAME
    log_file.parent.mkdir(parents=True, exist_ok=True)
    log_file.write_text("2026-01-01 INFO docsearch: not indexed: x.pdf (x)\n", encoding="utf-8")

    report = _service(data_dir).delete_index((docs,))

    assert list(data_dir.rglob("*.db*")) == []
    assert not (data_dir / "copies").exists()
    assert not (data_dir / "cache").exists()
    assert not log_file.exists()
    assert config.is_file(), "the configuration file is kept"
    assert report.folders == 2
    assert report.files >= 4


def test_rebuild_keeps_caches_and_logs(data_dir: Path, docs: Path) -> None:
    log_file = data_dir / LOGS_DIR_NAME / LOG_NAME
    log_file.parent.mkdir(parents=True)
    log_file.write_text("kept\n", encoding="utf-8")

    _service(data_dir).rebuild_index((docs,))

    assert log_file.read_text(encoding="utf-8") == "kept\n"


def _service(data_dir: Path) -> MaintenanceService:
    return MaintenanceService(FakeStatus(), data_dir=lambda: data_dir)


def test_delete_report_holds_counts_only() -> None:
    report = DeleteReport(files=3, folders=1)

    assert (report.files, report.folders) == (3, 1)


def test_secure_data_dir_reports_a_failure_and_keeps_going(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    def refuse(path: Path) -> bool:
        raise AclError("icacls could not restrict the folder", path=path)

    with caplog.at_level(logging.WARNING, logger="docsearch.privacy"):
        restricted = secure_data_dir(tmp_path, restrict=refuse)

    assert restricted is False
    assert "data folder not restricted to the current user" in caplog.text
    assert str(tmp_path) not in caplog.text, "the warning carries the reason, not the path"


def test_secure_data_dir_passes_success_through(tmp_path: Path) -> None:
    assert secure_data_dir(tmp_path, restrict=lambda path: True) is True


def test_acl_error_is_a_docsearch_error() -> None:
    assert issubclass(AclError, DocSearchError)
