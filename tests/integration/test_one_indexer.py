"""Only one background indexer works on an index, however many are started (real processes)."""

from __future__ import annotations

import os
import subprocess
import sys
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import psutil
import pytest

from docsearch.common.paths import ENV_DATA_DIR
from docsearch.config.loader import write_settings
from docsearch.config.settings import Settings
from docsearch.index.db import connect
from docsearch.index.migrate import open_migrated_index
from docsearch.services.daemon import DaemonState, daemon_state, request_stop

START_SECONDS = 40.0

type Indexer = subprocess.Popen[bytes]


def _wait(condition: Callable[[], bool], seconds: float = START_SECONDS) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.1)
    return condition()


def _running(indexers: list[Indexer]) -> list[Indexer]:
    return [indexer for indexer in indexers if indexer.poll() is None]


def _kill(indexer: Indexer) -> None:
    """End the indexer and, with a virtual environment, the real Python below its launcher."""
    if indexer.poll() is None:
        family = [*psutil.Process(indexer.pid).children(recursive=True), indexer]
        for process in family:
            process.kill()
    indexer.wait()


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "data" / "index.db"


@pytest.fixture
def start(tmp_path: Path) -> Iterator[Callable[[], Indexer]]:
    docs = tmp_path / "docs"
    docs.mkdir()
    config = tmp_path / "config.toml"
    write_settings(Settings(roots=(docs,)), config)
    env = {**os.environ, ENV_DATA_DIR: str(tmp_path / "data"), "DOCSEARCH_CONFIG": str(config)}
    started: list[Indexer] = []

    def run() -> Indexer:
        started.append(
            subprocess.Popen(
                [sys.executable, "-m", "docsearch", "index", "--daemon"],
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        )
        return started[-1]

    yield run
    for indexer in started:
        _kill(indexer)


def _state(db_path: Path) -> DaemonState:
    if not db_path.exists():
        return DaemonState.STOPPED
    conn = connect(db_path)
    try:
        return daemon_state(conn)
    finally:
        conn.close()


@pytest.mark.parametrize("existing", [True, False], ids=["existing index", "new index"])
def test_two_indexers_started_together_leave_one(
    start: Callable[[], Indexer], db_path: Path, existing: bool
) -> None:
    if existing:
        db_path.parent.mkdir()
        open_migrated_index(db_path).close()
    both = [start(), start()]
    assert _wait(lambda: len(_running(both)) == 1)
    assert [indexer.returncode for indexer in both if indexer.returncode is not None] == [0]
    assert _wait(lambda: _state(db_path) is not DaemonState.STOPPED)
    time.sleep(2)  # the one that left must not have marked the other as stopped
    assert len(_running(both)) == 1
    assert _state(db_path) is not DaemonState.STOPPED
    conn = connect(db_path)
    try:
        request_stop(conn)
    finally:
        conn.close()
    assert _wait(lambda: not _running(both))


def test_a_killed_indexer_does_not_block_the_next_one(
    start: Callable[[], Indexer], db_path: Path
) -> None:
    first = start()
    assert _wait(lambda: _state(db_path) is DaemonState.IDLE)
    _kill(first)
    second = start()
    time.sleep(8)  # longer than a second indexer waits for its turn
    assert second.poll() is None
    assert _state(db_path) is not DaemonState.STOPPED
