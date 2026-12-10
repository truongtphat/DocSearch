"""The indexer daemon loop, its control keys and its CLI option (M5-T01).

The services are fakes that record their calls. The control table is a real index database
in ``tmp_path``, so the keys really round-trip through SQLite.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from typer.testing import CliRunner

from docsearch.cli.app import app
from docsearch.cli.output import ExitCode
from docsearch.common.errors import DocSearchError
from docsearch.common.paths import ENV_DATA_DIR
from docsearch.domain.enums import RunKind
from docsearch.domain.models import RunSummary
from docsearch.index.control import WAKE_KEY, read_control, write_control
from docsearch.index.db import IndexConnection
from docsearch.index.migrate import open_migrated_index
from docsearch.services.daemon import (
    ACTIVITY_KEY,
    DAEMON_KEY,
    ERROR_KEY,
    HEARTBEAT_KEY,
    DaemonActivity,
    DaemonConfig,
    DaemonState,
    IndexerDaemon,
    daemon_state,
    request_stop,
    request_wake,
)


class FakeIndexing:
    """Pass 1 stand-in: records its calls and can raise on every call."""

    def __init__(self, log: list[str], error: DocSearchError | None = None) -> None:
        self.log = log
        self.error = error
        self.calls: list[tuple[RunKind, tuple[Path, ...]]] = []

    def run(
        self, kind: RunKind = RunKind.MANUAL, roots: Sequence[Path] | None = None
    ) -> RunSummary:
        self.calls.append((kind, tuple(roots or ())))
        self.log.append("scan")
        if self.error is not None:
            raise self.error
        return RunSummary(kind=kind, started=datetime.now(UTC))


class FakeOcr:
    """Pass 2 stand-in: records its calls."""

    def __init__(self, log: list[str]) -> None:
        self.log = log
        self.runs = 0

    def run(self) -> object:
        self.runs += 1
        self.log.append("ocr")
        return None


class FakeSleep:
    """Records the requested sleeps; runs ``on_call`` before each one (to request a stop)."""

    def __init__(self, on_call: Callable[[], None] | None = None) -> None:
        self.seconds: list[float] = []
        self.on_call = on_call

    def __call__(self, seconds: float) -> None:
        self.seconds.append(seconds)
        if self.on_call is not None:
            self.on_call()


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "index.db"


@pytest.fixture
def conn(db_path: Path) -> IndexConnection:
    connection = open_migrated_index(db_path)
    yield connection
    connection.close()


def _connect(db_path: Path) -> Callable[[], IndexConnection]:
    def connect() -> IndexConnection:
        return open_migrated_index(db_path)

    return connect


def _daemon(
    db_path: Path,
    indexing: FakeIndexing,
    ocr: FakeOcr,
    sleep: FakeSleep,
    idle_seconds: float = 3.0,
) -> IndexerDaemon:
    return IndexerDaemon(
        indexing=indexing,
        ocr_pass=lambda: ocr,
        connect=_connect(db_path),
        roots=(Path("roots/one"),),
        sleep=sleep,
        config=DaemonConfig(idle_seconds=idle_seconds),
    )


def test_stop_key_ends_the_loop_before_any_pass(db_path: Path, conn: IndexConnection) -> None:
    log: list[str] = []
    indexing = FakeIndexing(log)
    ocr = FakeOcr(log)
    request_stop(conn)

    _daemon(db_path, indexing, ocr, FakeSleep()).run()

    assert indexing.calls == []
    assert ocr.runs == 0
    assert read_control(conn, DAEMON_KEY) == "stopped"


def test_stop_key_written_during_a_sleep_ends_the_loop(
    db_path: Path, conn: IndexConnection
) -> None:
    log: list[str] = []
    indexing = FakeIndexing(log)
    ocr = FakeOcr(log)
    sleep = FakeSleep(on_call=lambda: request_stop(conn))

    _daemon(db_path, indexing, ocr, sleep, idle_seconds=10.0).run()

    assert len(indexing.calls) == 1
    assert sleep.seconds == [1.0]
    assert read_control(conn, DAEMON_KEY) == "stopped"


def test_idle_sleep_is_split_into_one_second_slices(db_path: Path, conn: IndexConnection) -> None:
    sleep: FakeSleep

    def stop_after_three_slices() -> None:
        if len(sleep.seconds) == 3:
            request_stop(conn)

    sleep = FakeSleep(on_call=stop_after_three_slices)
    daemon = _daemon(db_path, FakeIndexing([]), FakeOcr([]), sleep, idle_seconds=2.5)

    daemon.run()

    assert sleep.seconds == [1.0, 1.0, 0.5]
    assert read_control(conn, ACTIVITY_KEY) == "idle"


def test_one_pass_runs_scan_then_ocr_with_the_roots(db_path: Path, conn: IndexConnection) -> None:
    log: list[str] = []
    indexing = FakeIndexing(log)
    ocr = FakeOcr(log)

    _daemon(db_path, indexing, ocr, FakeSleep()).run_once()

    assert log == ["scan", "ocr"]
    assert indexing.calls == [(RunKind.MANUAL, (Path("roots/one"),))]
    assert ocr.runs == 1
    assert read_control(conn, ERROR_KEY) == ""


def test_pass_error_is_recorded_by_class_name_and_the_loop_goes_on(
    db_path: Path, conn: IndexConnection
) -> None:
    log: list[str] = []
    indexing = FakeIndexing(log, error=DocSearchError("secret file name in the message"))
    ocr = FakeOcr(log)
    daemon = _daemon(db_path, indexing, ocr, FakeSleep())

    daemon.run_once()

    assert log == ["scan", "ocr"]
    assert read_control(conn, ERROR_KEY) == "DocSearchError"
    assert "secret" not in (read_control(conn, ERROR_KEY) or "")


def test_a_later_clean_pass_clears_the_recorded_error(db_path: Path, conn: IndexConnection) -> None:
    indexing = FakeIndexing([], error=DocSearchError("first run fails"))
    daemon = _daemon(db_path, indexing, FakeOcr([]), FakeSleep())
    daemon.run_once()
    indexing.error = None

    daemon.run_once()

    assert read_control(conn, ERROR_KEY) == ""


def test_daemon_state_is_stopped_without_a_heartbeat(conn: IndexConnection) -> None:
    assert daemon_state(conn) is DaemonState.STOPPED


def test_daemon_state_is_running_with_a_fresh_heartbeat(conn: IndexConnection) -> None:
    now = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)
    write_control(conn, DAEMON_KEY, "run")
    write_control(conn, HEARTBEAT_KEY, (now - timedelta(seconds=14)).isoformat())
    write_control(conn, ACTIVITY_KEY, DaemonActivity.SCANNING)

    assert daemon_state(conn, now) is DaemonState.RUNNING


def test_daemon_state_is_idle_when_the_loop_sleeps(conn: IndexConnection) -> None:
    now = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)
    write_control(conn, DAEMON_KEY, "run")
    write_control(conn, HEARTBEAT_KEY, now.isoformat())
    write_control(conn, ACTIVITY_KEY, DaemonActivity.IDLE)

    assert daemon_state(conn, now) is DaemonState.IDLE


def test_heartbeat_older_than_15_seconds_counts_as_stopped(conn: IndexConnection) -> None:
    now = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)
    write_control(conn, DAEMON_KEY, "run")
    write_control(conn, HEARTBEAT_KEY, (now - timedelta(seconds=16)).isoformat())
    write_control(conn, ACTIVITY_KEY, DaemonActivity.SCANNING)

    assert daemon_state(conn, now) is DaemonState.STOPPED


def test_stopped_key_means_stopped_even_with_a_fresh_heartbeat(conn: IndexConnection) -> None:
    now = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)
    write_control(conn, DAEMON_KEY, "stopped")
    write_control(conn, HEARTBEAT_KEY, now.isoformat())

    assert daemon_state(conn, now) is DaemonState.STOPPED


def test_index_daemon_option_without_roots_is_a_usage_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(ENV_DATA_DIR, str(tmp_path / "app-data"))
    monkeypatch.delenv("DOCSEARCH_CONFIG", raising=False)

    result = CliRunner().invoke(app, ["index", "--daemon"])

    assert result.exit_code == ExitCode.USAGE
    assert "no roots" in result.stderr


def test_wake_request_ends_an_idle_sleep_early_and_is_cleared(
    db_path: Path, conn: IndexConnection
) -> None:
    log: list[str] = []
    indexing = FakeIndexing(log)

    def wake_after_first_pass_then_stop() -> None:
        if len(indexing.calls) == 1:
            request_wake(conn)
        else:
            request_stop(conn)

    sleep = FakeSleep(on_call=wake_after_first_pass_then_stop)

    _daemon(db_path, indexing, FakeOcr(log), sleep, idle_seconds=10.0).run()

    assert len(indexing.calls) == 2  # the wake started a second pass at once
    assert len(sleep.seconds) == 2  # one slice of the first sleep, one of the second
    assert read_control(conn, WAKE_KEY) == ""


def test_first_pass_is_start_up_and_later_passes_are_manual(
    db_path: Path, conn: IndexConnection
) -> None:
    indexing = FakeIndexing([])
    sleep_count: list[int] = []

    def stop_after_two_sleeps() -> None:
        sleep_count.append(1)
        if len(sleep_count) == 2:
            request_stop(conn)

    sleep = FakeSleep(on_call=stop_after_two_sleeps)

    _daemon(db_path, indexing, FakeOcr([]), sleep, idle_seconds=1.0).run()

    assert [kind for kind, _roots in indexing.calls] == [RunKind.STARTUP, RunKind.MANUAL]


def test_no_start_up_pass_means_no_scan_before_the_first_idle(
    db_path: Path, conn: IndexConnection
) -> None:
    log: list[str] = []
    indexing = FakeIndexing(log)
    ocr = FakeOcr(log)
    scans_at_each_sleep: list[int] = []

    def stop_after_two_sleeps() -> None:
        scans_at_each_sleep.append(len(indexing.calls))
        if len(scans_at_each_sleep) == 2:
            request_stop(conn)

    daemon = IndexerDaemon(
        indexing=indexing,
        ocr_pass=lambda: ocr,
        connect=_connect(db_path),
        roots=(Path("roots/one"),),
        sleep=FakeSleep(on_call=stop_after_two_sleeps),
        config=DaemonConfig(idle_seconds=1.0),
        first_kind=None,
    )

    daemon.run()

    assert scans_at_each_sleep == [0, 1]  # no scan while idling the first time
    assert log == ["ocr", "scan", "ocr"]  # pass 2 runs once before the first scan
    assert indexing.calls == [(RunKind.MANUAL, (Path("roots/one"),))]


class FakeMetrics:
    """Records what the daemon asks of its metrics sampler (M10-T07)."""

    def __init__(self, log: list[str]) -> None:
        self.log = log

    def start(self) -> None:
        self.log.append("metrics-start")

    def sample(self, event: str) -> None:
        self.log.append(f"metrics-{event}")

    def stop(self) -> None:
        self.log.append("metrics-stop")


def test_metrics_start_with_the_loop_follow_each_pass_and_stop_at_the_end(
    db_path: Path, conn: IndexConnection
) -> None:
    log: list[str] = []
    daemon = IndexerDaemon(
        indexing=FakeIndexing(log),
        ocr_pass=lambda: FakeOcr(log),
        connect=_connect(db_path),
        roots=(Path("roots/one"),),
        sleep=FakeSleep(on_call=lambda: request_stop(conn)),
        config=DaemonConfig(idle_seconds=1.0),
        metrics=FakeMetrics(log),
    )

    daemon.run()

    assert log == ["metrics-start", "scan", "ocr", "metrics-after-pass", "metrics-stop"]
