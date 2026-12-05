"""Auto-pause wiring (M6-T04): the setting, the config keys and the daemon start and stop.

The daemon's services are fakes; the control table is a real index database in ``tmp_path``.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from datetime import UTC, datetime
from pathlib import Path

import pytest

from docsearch.common.errors import ConfigError
from docsearch.config.loader import load_settings, write_settings
from docsearch.config.settings import Settings
from docsearch.domain.enums import RunKind
from docsearch.domain.models import RunSummary
from docsearch.index.db import IndexConnection
from docsearch.index.migrate import open_migrated_index
from docsearch.jobs.autopause import AutoPauseRunner
from docsearch.services.daemon import DaemonConfig, IndexerDaemon, build_auto_pause, request_stop


class FakePauser:
    """Records start and stop; the daemon must call both around its loop."""

    def __init__(self, log: list[str]) -> None:
        self.log = log

    def start(self) -> None:
        self.log.append("pause-start")

    def stop(self) -> None:
        self.log.append("pause-stop")


class FakeIndexing:
    """Pass 1 stand-in; nothing to index."""

    def run(
        self, kind: RunKind = RunKind.MANUAL, roots: Sequence[Path] | None = None
    ) -> RunSummary:
        return RunSummary(kind=kind, started=datetime.now(UTC))


class FakeOcr:
    """Pass 2 stand-in; nothing to OCR."""

    def run(self) -> None:
        return None


class StopOnSleep:
    """Asks the daemon to stop on its first idle sleep."""

    def __init__(self, conn: IndexConnection) -> None:
        self._conn = conn

    def __call__(self, seconds: float) -> None:
        request_stop(self._conn)


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "index.db"


@pytest.fixture
def conn(db_path: Path) -> Iterator[IndexConnection]:
    connection = open_migrated_index(db_path)
    yield connection
    connection.close()


def test_auto_pause_is_off_by_default_and_no_runner_is_built() -> None:
    settings = Settings()
    assert settings.auto_pause is False
    assert settings.auto_pause_cpu_percent == 70
    assert build_auto_pause(settings) is None


def test_auto_pause_on_builds_a_runner_with_the_cpu_limit() -> None:
    runner = build_auto_pause(Settings(auto_pause=True, auto_pause_cpu_percent=50))
    assert isinstance(runner, AutoPauseRunner)


def test_daemon_starts_the_pauser_before_the_loop_and_stops_it_after(
    db_path: Path, conn: IndexConnection
) -> None:
    log: list[str] = []
    daemon = IndexerDaemon(
        indexing=FakeIndexing(),
        ocr_pass=FakeOcr,
        connect=lambda: open_migrated_index(db_path),
        roots=(Path("roots/one"),),
        sleep=StopOnSleep(conn),
        config=DaemonConfig(idle_seconds=1.0),
        first_kind=None,
        pauser=FakePauser(log),
    )
    daemon.run()
    assert log == ["pause-start", "pause-stop"]


def test_daemon_without_a_pauser_runs_as_before(db_path: Path, conn: IndexConnection) -> None:
    daemon = IndexerDaemon(
        indexing=FakeIndexing(),
        ocr_pass=FakeOcr,
        connect=lambda: open_migrated_index(db_path),
        roots=(Path("roots/one"),),
        sleep=StopOnSleep(conn),
        config=DaemonConfig(idle_seconds=1.0),
        first_kind=None,
    )
    daemon.run()


def test_auto_pause_settings_round_trip_through_the_config_file(tmp_path: Path) -> None:
    target = tmp_path / "config.toml"
    write_settings(Settings(auto_pause=True, auto_pause_cpu_percent=55), target)
    loaded = load_settings(target)
    assert loaded.auto_pause is True
    assert loaded.auto_pause_cpu_percent == 55


def test_cpu_limit_outside_ten_to_hundred_is_refused_when_loading(tmp_path: Path) -> None:
    target = tmp_path / "config.toml"
    write_settings(Settings(), target)
    text = target.read_text(encoding="utf-8").replace(
        "auto_pause_cpu_percent = 70", "auto_pause_cpu_percent = 5"
    )
    target.write_text(text, encoding="utf-8")
    with pytest.raises(ConfigError):
        load_settings(target)
