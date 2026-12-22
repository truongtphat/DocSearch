"""The IT section of the settings (M14-T16): the figures, the log folder, the commands, the buttons.

The section runs on fakes: the activity source, the log source, the indexer, the maintenance
service and the save function. Names, messages and folders are fictional.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QPushButton
from pytestqt.qtbot import QtBot

from docsearch.common.logging import log_file_name
from docsearch.config.settings import Settings
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.activity_vm import ActivityViewModel
from docsearch.gui.viewmodels.log_vm import LogViewModel
from docsearch.gui.viewmodels.settings_vm import SettingsViewModel
from docsearch.gui.views.settings_it import (
    COMMAND_EXAMPLES,
    RESOURCE_REFRESH_MS,
    ITSection,
    ItSources,
)
from docsearch.services.metrics import ResourceFigures
from tests.gui.search_fakes import english_catalog, sync_runner
from tests.gui.test_log_vm import TODAY, FakeLogSource, entry
from tests.gui.test_settings_vm import FakeIndexer, FakeMaintenance, FakeSave, Log

pytestmark = pytest.mark.gui

FOLDER = Path("fictional-logs")
MB = 1024 * 1024


class NoRuns:
    """The run history is not under test here."""

    def recent_runs(self, limit: int = 0) -> tuple[()]:
        """No runs."""
        return ()


class CountingFigures:
    """A resource reader that counts its reads and always returns the same figures."""

    def __init__(self) -> None:
        self.reads = 0

    def __call__(self) -> ResourceFigures:
        self.reads += 1
        return ResourceFigures(3, 300 * MB, None, 55, None)


class RecordingOpener:
    """Records the files asked to be selected in Explorer."""

    def __init__(self) -> None:
        self.opened: list[Path] = []

    def open_file(self, path: Path, page: int, *, in_folder: bool = False) -> object:
        """Record the file; nothing is opened."""
        self.opened.append(path)
        return None


def _vm(catalog: Catalog) -> SettingsViewModel:
    log = Log()
    return SettingsViewModel(
        base=Settings(),
        save=FakeSave(log),
        indexer=FakeIndexer(log),
        maintenance=FakeMaintenance(log),
        catalog=catalog,
    )


def it_section(
    qtbot: QtBot,
    sources: ItSources,
    *,
    catalog: Catalog | None = None,
) -> ITSection:
    """An IT section over fakes, texts set, not shown yet; the test keeps it alive."""
    used = english_catalog() if catalog is None else catalog
    section = ITSection(_vm(used), used, None, show=lambda _key: None, sources=sources)
    qtbot.addWidget(section)
    section.apply_texts()
    return section


def _button(section: ITSection, text: str) -> QPushButton:
    for button in section.findChildren(QPushButton):
        if button.text() == text:
            return button
    raise AssertionError(f"no button with the text {text!r}")


def _activity(reader: CountingFigures) -> ActivityViewModel:
    return ActivityViewModel(NoRuns(), runner=sync_runner, resources=reader)


def _log(opener: RecordingOpener | None = None) -> LogViewModel:
    return LogViewModel(
        FakeLogSource({TODAY: [entry(1, "Indexed folder")]}),
        english_catalog(),
        runner=sync_runner,
        today=lambda: TODAY,
        opener=opener,
        folder=FOLDER,
    )


def test_figures_are_read_every_two_seconds_only_while_the_section_is_shown(qtbot: QtBot) -> None:
    reader = CountingFigures()
    section = it_section(qtbot, ItSources(activity=_activity(reader)))
    assert section._resource_timer.interval() == RESOURCE_REFRESH_MS == 2000
    assert reader.reads == 0

    section.show()
    assert section._resource_timer.isActive()
    assert reader.reads == 1
    section._resource_timer.timeout.emit()
    assert reader.reads == 2

    section.hide()
    assert not section._resource_timer.isActive()
    assert reader.reads == 2


def test_memory_and_processor_lines_are_the_same_texts_as_before(qtbot: QtBot) -> None:
    reader = CountingFigures()
    section = it_section(qtbot, ItSources(activity=_activity(reader)))
    section.show()

    assert section.resource_texts() == (
        "DocSearch uses 300 MB of memory",
        "This computer: 55% of memory in use",
    )
    section.hide()


def test_without_an_activity_source_the_resource_lines_are_hidden(qtbot: QtBot) -> None:
    section = it_section(qtbot, ItSources())
    section.show()

    assert section.resource_texts() == ("", "")
    assert section._app_use.isHidden()
    assert section._machine_use.isHidden()


def test_the_log_folder_is_shown_and_open_selects_the_newest_log(qtbot: QtBot) -> None:
    opener = RecordingOpener()
    section = it_section(qtbot, ItSources(log=_log(opener)))

    assert section._folder.text() == str(FOLDER)
    _button(section, english_catalog().t("log.open_folder")).click()

    assert opener.opened == [FOLDER / log_file_name(TODAY)]


def test_without_a_log_the_folder_row_is_hidden(qtbot: QtBot) -> None:
    section = it_section(qtbot, ItSources())

    assert section._folder.isHidden()
    assert section._open_folder.isHidden()


def test_save_logs_for_support_calls_the_callback(qtbot: QtBot) -> None:
    calls: list[int] = []
    section = it_section(qtbot, ItSources(on_save_logs=lambda: calls.append(1)))
    section.show()

    _button(section, english_catalog().t("log.save")).click()

    assert calls == [1]


def test_save_logs_is_not_offered_without_a_callback(qtbot: QtBot) -> None:
    section = it_section(qtbot, ItSources())
    section.show()

    assert section._save_logs.isHidden()


def test_the_command_examples_are_read_only_selectable_text(qtbot: QtBot) -> None:
    section = it_section(qtbot, ItSources())
    section.show()

    assert section._commands.text().split("\n") == list(COMMAND_EXAMPLES)
    flags = section._commands.textInteractionFlags()
    assert flags & Qt.TextInteractionFlag.TextSelectableByMouse
    assert not section._commands.hasFocus()
    assert "docsearch-cli status" in COMMAND_EXAMPLES
    assert "docsearch-cli logs --level error" in COMMAND_EXAMPLES


def test_copy_puts_the_command_examples_on_the_clipboard(qtbot: QtBot) -> None:
    section = it_section(qtbot, ItSources())
    section.show()

    _button(section, english_catalog().t("settings.it_copy")).click()

    assert QGuiApplication.clipboard().text() == "\n".join(COMMAND_EXAMPLES)


def test_rebuild_and_delete_are_the_buttons_of_the_section(qtbot: QtBot) -> None:
    section = it_section(qtbot, ItSources())
    catalog = english_catalog()
    labels = {button.text() for button in section.findChildren(QPushButton)}

    assert {catalog.t("settings.rebuild"), catalog.t("settings.delete")} <= labels


def test_the_section_texts_follow_the_language(qtbot: QtBot) -> None:
    catalog = english_catalog()
    section = it_section(qtbot, ItSources(), catalog=catalog)
    english_copy = section._copy.text()
    catalog.set_language("vi")
    section.apply_texts()

    assert section._copy.text() == catalog.t("settings.it_copy")
    assert section._copy.text() != english_copy
