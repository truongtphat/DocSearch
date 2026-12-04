"""PoolRunner: work runs on a pool thread; its result reaches ``done`` on the UI thread."""

from __future__ import annotations

import threading

import pytest
from PySide6.QtCore import QThreadPool
from pytestqt.qtbot import QtBot

from docsearch.gui.workers import PoolRunner

pytestmark = pytest.mark.gui


def test_work_runs_off_the_ui_thread_and_done_runs_on_it(qtbot: QtBot) -> None:
    pool = QThreadPool()
    runner = PoolRunner(pool)
    ui_thread = threading.get_ident()
    threads: dict[str, int] = {}
    results: list[int] = []

    def work() -> int:
        threads["work"] = threading.get_ident()
        return 42

    def done(value: int) -> None:
        threads["done"] = threading.get_ident()
        results.append(value)

    runner(work, done)

    qtbot.waitUntil(lambda: results == [42], timeout=5000)
    assert threads["work"] != ui_thread
    assert threads["done"] == ui_thread
    pool.waitForDone(5000)


def test_each_job_is_delivered_once(qtbot: QtBot) -> None:
    pool = QThreadPool()
    runner = PoolRunner(pool)
    delivered: list[str] = []

    for name in ("first", "second", "third"):
        runner(lambda name=name: name, delivered.append)

    qtbot.waitUntil(lambda: len(delivered) == 3, timeout=5000)
    assert sorted(delivered) == ["first", "second", "third"]
    pool.waitForDone(5000)
