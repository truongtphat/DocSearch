"""The "Group by file" switch and the footer's Start and Details entries are gone (M14-T25).

The app always groups results by file, whatever the config file says; the key stays in the file
and the other savers keep it. The footer's menu holds Update now only, and the footer's one button
starts a stopped indexer. Qt is offscreen; the data folder is temporary (tests/gui/conftest.py).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

import pytest
from PySide6.QtWidgets import QCheckBox
from pytestqt.qtbot import QtBot

from docsearch.config.loader import load_settings, write_settings
from docsearch.config.settings import Settings
from docsearch.gui.container import GuiContainer, build_gui_container
from docsearch.gui.i18n import load_catalog
from docsearch.gui.indexer_process import IndexerProcess
from docsearch.gui.viewmodels.shell_vm import ShellViewModel
from docsearch.gui.views.main_window import MainWindow
from docsearch.gui.widgets.status_bar import StatusBar
from docsearch.services.daemon import DaemonState
from docsearch.services.status import StatusService
from tests.gui.search_fakes import sync_runner

# The removed label in both languages (the catalog key is gone, so the texts are written out).
GROUP_BY_FILE_LABELS = frozenset({"Group by file", "Gộp theo tệp"})


class _Handle:
    """A child process that never exits on its own."""

    def poll(self) -> int | None:
        return None

    def terminate(self) -> None:
        """Nothing to end in a test."""


def _stopped_indexer(launches: list[str]) -> IndexerProcess:
    """An indexer that is stopped; starting it records a launch and starts nothing."""

    def launch(args: Sequence[str]) -> _Handle:
        launches.append("started")
        return _Handle()

    return IndexerProcess(launcher=launch, state=lambda: DaemonState.STOPPED, stop=lambda: None)


def _gui(config_file: Path, settings: Settings) -> GuiContainer:
    write_settings(settings, config_file)
    indexer = _stopped_indexer([])
    return build_gui_container(load_settings(config_file), config_file=config_file, indexer=indexer)


@pytest.mark.parametrize("saved", [False, True])
def test_the_search_groups_by_file_whatever_the_config_says(tmp_path: Path, saved: bool) -> None:
    gui = _gui(tmp_path / "config.toml", Settings(group_by_file=saved))

    assert gui.search.current_request.grouped is True


def test_saving_another_setting_keeps_the_group_key(tmp_path: Path) -> None:
    config_file = tmp_path / "config.toml"
    gui = _gui(config_file, Settings(group_by_file=False))

    gui.save(replace(gui.load(), workers=3))

    stored = load_settings(config_file)
    assert stored.group_by_file is False
    assert stored.workers == 3


@pytest.mark.parametrize("code", ["en", "vi"])
def test_the_window_has_no_group_by_file_control(qtbot: QtBot, tmp_path: Path, code: str) -> None:
    gui = _gui(tmp_path / "config.toml", Settings(ui_language=code, group_by_file=False))
    window = MainWindow(gui.search, gui.shell, gui.catalog)
    qtbot.addWidget(window)
    boxes = window.findChildren(QCheckBox)
    texts = {box.text() for box in boxes}

    assert window.search_page.filters.panel.pdf in boxes
    assert texts.isdisjoint(GROUP_BY_FILE_LABELS)


def _stopped_footer(qtbot: QtBot, launches: list[str]) -> StatusBar:
    shell = ShellViewModel(
        status=StatusService(exists=lambda: False),
        indexer=_stopped_indexer(launches),
        runner=sync_runner,
    )
    shell.refresh()
    bar = StatusBar(shell, load_catalog("en"))
    qtbot.addWidget(bar)
    return bar


def test_the_footer_button_starts_a_stopped_indexer(qtbot: QtBot) -> None:
    launches: list[str] = []
    bar = _stopped_footer(qtbot, launches)

    bar._pause.click()

    assert launches == ["started"]


def test_update_now_in_the_footer_menu_starts_a_stopped_indexer(qtbot: QtBot) -> None:
    launches: list[str] = []
    bar = _stopped_footer(qtbot, launches)

    bar.menu.update_action.trigger()

    assert launches == ["started"]
