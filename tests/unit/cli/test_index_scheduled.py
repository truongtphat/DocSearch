"""``docsearch index --scheduled``: the nightly pass writes a ``nightly`` run row (M6-T03).

Each test runs in its own app-data folder (see ``conftest.py``) on generated synthetic PDFs.
"""

from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from docsearch.cli.app import app
from docsearch.cli.output import ExitCode
from docsearch.common.paths import db_path
from docsearch.domain.enums import RunKind
from docsearch.index.bookkeeping import RunRepository
from docsearch.index.control import DAEMON_KEY, HEARTBEAT_KEY, write_control
from docsearch.index.migrate import open_migrated_index
from docsearch.services.daemon import RUN_VALUE
from docsearch.services.indexing import utc_now
from docsearch_testkit.pdf_gen import generate_set_a

DOC_COUNT = 2


def _docs(tmp_path: Path) -> Path:
    folder = tmp_path / "docs"
    generate_set_a(folder, count=DOC_COUNT)
    return folder


def _latest_run() -> tuple[RunKind, int, int] | None:
    """Kind, new and failed counts of the newest run in the index, or None when no run exists."""
    conn = open_migrated_index(db_path())
    try:
        latest = RunRepository(conn).latest()
    finally:
        conn.close()
    if latest is None:
        return None
    return latest.kind, latest.new, latest.failed


def test_scheduled_pass_writes_a_nightly_run_row(runner: CliRunner, tmp_path: Path) -> None:
    docs = _docs(tmp_path)

    result = runner.invoke(app, ["index", "--scheduled", str(docs)])

    assert result.exit_code == ExitCode.OK
    assert result.stdout == ""
    assert _latest_run() == (RunKind.NIGHTLY, DOC_COUNT, 0)


def test_scheduled_pass_with_no_roots_is_a_config_problem_not_a_prompt(
    runner: CliRunner,
) -> None:
    result = runner.invoke(app, ["index", "--scheduled"])

    assert result.exit_code == ExitCode.USAGE
    assert "no roots" in result.stderr


def test_scheduled_pass_exits_zero_when_a_file_cannot_be_read(
    runner: CliRunner, tmp_path: Path
) -> None:
    docs = _docs(tmp_path)
    (docs / "broken.pdf").write_bytes(b"this is not a pdf")

    result = runner.invoke(app, ["index", "--scheduled", str(docs)])

    assert result.exit_code == ExitCode.OK
    latest = _latest_run()
    assert latest is not None
    assert latest[0] is RunKind.NIGHTLY
    assert latest[2] == 1  # the failure is recorded, the run still succeeded


def test_scheduled_pass_does_nothing_while_the_indexer_runs(
    runner: CliRunner, tmp_path: Path
) -> None:
    docs = _docs(tmp_path)
    conn = open_migrated_index(db_path())
    try:
        write_control(conn, DAEMON_KEY, RUN_VALUE)
        write_control(conn, HEARTBEAT_KEY, utc_now().isoformat())
    finally:
        conn.close()

    result = runner.invoke(app, ["index", "--scheduled", str(docs)])

    assert result.exit_code == ExitCode.OK
    assert result.stdout == ""
    assert _latest_run() is None


def test_scheduled_and_daemon_together_is_a_usage_error(runner: CliRunner, tmp_path: Path) -> None:
    result = runner.invoke(app, ["index", "--scheduled", "--daemon", str(_docs(tmp_path))])

    assert result.exit_code == ExitCode.USAGE
    assert "not both" in result.stderr
