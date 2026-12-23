"""The daemon and its lock: who may run, and what the one that may not leaves alone (D-111)."""

from __future__ import annotations

from pathlib import Path

from docsearch.index.control import read_control
from docsearch.index.migrate import open_migrated_index
from docsearch.platform.instance_lock import InstanceLock
from docsearch.services.daemon import DAEMON_KEY, STOPPED_VALUE, IndexerDaemon, request_stop
from tests.unit.test_daemon import FakeIndexing, FakeOcr


class FakeInstance:
    """Records its calls, and the daemon key at the moment of the release."""

    def __init__(self, db_path: Path, free: bool) -> None:
        self.db_path = db_path
        self.free = free
        self.key_at_release: str | None = None

    def acquire(self) -> bool:
        return self.free

    def release(self) -> None:
        self.key_at_release = _key(self.db_path)


def _key(db_path: Path) -> str | None:
    conn = open_migrated_index(db_path)
    try:
        return read_control(conn, DAEMON_KEY)
    finally:
        conn.close()


def _daemon(db_path: Path, log: list[str], instance: FakeInstance) -> IndexerDaemon:
    def stop(_seconds: float) -> None:
        conn = open_migrated_index(db_path)
        request_stop(conn)
        conn.close()

    return IndexerDaemon(
        FakeIndexing(log),
        lambda: FakeOcr(log),
        lambda: open_migrated_index(db_path),
        (),
        sleep=stop,
        instance=instance,
    )


def test_a_second_daemon_does_nothing_and_does_not_report_a_stop(tmp_path: Path) -> None:
    log: list[str] = []
    instance = FakeInstance(tmp_path / "index.db", free=False)
    _daemon(tmp_path / "index.db", log, instance).run()
    assert log == []
    assert _key(tmp_path / "index.db") is None


def test_the_lock_is_given_back_after_the_stop_is_reported(tmp_path: Path) -> None:
    """Otherwise the next daemon could be running when the old one writes ``stopped``."""
    log: list[str] = []
    instance = FakeInstance(tmp_path / "index.db", free=True)
    _daemon(tmp_path / "index.db", log, instance).run()
    assert log == ["scan", "ocr"]
    assert instance.key_at_release == STOPPED_VALUE


def test_a_lock_has_one_holder_until_it_is_released(tmp_path: Path) -> None:
    first = InstanceLock(tmp_path / "a.lock", 0.0)
    second = InstanceLock(tmp_path / "a.lock", 0.0)
    assert first.acquire()
    assert not second.acquire()
    first.release()
    assert second.acquire()
    second.release()


def test_a_waiting_lock_gets_its_turn(tmp_path: Path) -> None:
    first = InstanceLock(tmp_path / "a.lock", 0.0)
    assert first.acquire()
    second = InstanceLock(tmp_path / "a.lock", 5.0, sleep=lambda _seconds: first.release())
    assert second.acquire()
    second.release()
