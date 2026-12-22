"""Folder changes of the Overview with the app's real thread pool (M14-T14).

The save belongs to the UI thread, and the indexer restart must finish although the settings view
model that asked for it is dropped at once. Built with the container's own factory.
"""

from __future__ import annotations

import gc
import threading
import time
from pathlib import Path
from typing import NoReturn

import pytest
from pytestqt.qtbot import QtBot

from docsearch.config.settings import Settings
from docsearch.gui import container as gui_container
from docsearch.gui.container import build_gui_container
from docsearch.gui.indexer_process import IndexerProcess
from docsearch.services.daemon import DaemonState

pytestmark = pytest.mark.gui


def _no_launch(args: object) -> NoReturn:
    raise AssertionError(f"no process may start in this test: {args!r}")


def test_add_saves_on_the_ui_thread_and_the_restart_is_not_lost(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "app"))
    first, second = tmp_path / "one", tmp_path / "two"
    first.mkdir()
    second.mkdir()
    calls: list[tuple[str, int]] = []

    class SlowIndexer(IndexerProcess):
        def stop(self) -> None:
            time.sleep(0.2)
            calls.append(("stop", threading.get_ident()))

        def start(self) -> None:
            calls.append(("start", threading.get_ident()))

    def config_saver(_file: Path | None) -> object:
        def save(settings: Settings) -> None:
            calls.append(("save", threading.get_ident()))
            saved.append(settings)

        return save

    saved = [Settings(roots=(first,))]
    monkeypatch.setattr(gui_container, "config_saver", config_saver)
    monkeypatch.setattr(gui_container, "config_loader", lambda _file: lambda: saved[-1])
    indexer = SlowIndexer(launcher=_no_launch, state=lambda: DaemonState.STOPPED, stop=lambda: None)
    gui = build_gui_container(saved[0], config_file=tmp_path / "config.toml", indexer=indexer)
    assert gui.folders is not None
    errors: list[str | None] = []

    gui.folders.add(second, errors.append)
    gc.collect()

    qtbot.waitUntil(lambda: len(calls) == 3, timeout=5000)
    assert errors == [None]
    assert saved[-1].roots == (first, second)
    ui = threading.get_ident()
    assert calls[0] == ("save", ui)
    assert [name for name, _thread in calls] == ["save", "stop", "start"]
    assert all(thread != ui for _name, thread in calls[1:])
    folders = gui.folders
    qtbot.waitUntil(lambda: len(folders.rows) == 2, timeout=5000)
