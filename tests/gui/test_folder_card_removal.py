"""The Overview card while a folder's documents are taken out of the index (M14-T24).

The settings view model is a stub that keeps the result callback, so the test decides when the
removal finishes. Nothing is written to disk; the card is a real Qt widget.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import cast

import pytest
from pytestqt.qtbot import QtBot

from docsearch.config.settings import Settings
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.folders_vm import FoldersViewModel
from docsearch.gui.viewmodels.settings_outcome import ApplyOutcome, RemovalOutcome
from docsearch.gui.viewmodels.settings_vm import SettingsViewModel
from docsearch.gui.views.folder_card import FolderCard
from docsearch.gui.widgets.buttons import ConfirmButton
from docsearch.gui.widgets.card import format_count
from tests.gui.search_fakes import english_catalog
from tests.gui.test_folders_vm import FakeConfig, FakeReader, FakeScan, FakeShell

pytestmark = pytest.mark.gui


class StubSettings:
    """Stands in for ``SettingsViewModel``: keeps the removal callback until the test calls it."""

    def __init__(self, config: FakeConfig, pending: list[Callable[[RemovalOutcome], None]]) -> None:
        self._config = config
        self._pending = pending
        self._path: Path | None = None

    def remove_root(self, path: Path) -> None:
        self._path = path

    def apply(self, on_removed: Callable[[RemovalOutcome], None]) -> ApplyOutcome:
        assert self._path is not None
        remaining = tuple(root for root in self._config.settings.roots if root != self._path)
        self._config.settings = Settings(roots=remaining)
        self._pending.append(on_removed)
        return ApplyOutcome(changed=("roots",), restarted=True, removed=(self._path,))


class Rig:
    def __init__(self, first: Path, second: Path) -> None:
        self.config = FakeConfig((first, second))
        self.pending: list[Callable[[RemovalOutcome], None]] = []
        self.refreshes = 0
        self.vm = FoldersViewModel(
            reader=FakeReader(),
            opener=_NoOpener(),
            scan=FakeScan(),
            settings=lambda: cast(SettingsViewModel, StubSettings(self.config, self.pending)),
            load=self.config.load,
            shell=FakeShell(),
            after_removal=self._count_pane,
        )

    def _count_pane(self) -> None:
        self.refreshes += 1


class _NoOpener:
    def open_folder(self, path: Path) -> None:
        """Opening is not part of removal."""


@pytest.fixture
def catalog() -> Catalog:
    return english_catalog()


@pytest.fixture
def first(tmp_path: Path) -> Path:
    folder = tmp_path / "Folder one"
    folder.mkdir()
    return folder


@pytest.fixture
def second(tmp_path: Path) -> Path:
    folder = tmp_path / "Folder two"
    folder.mkdir()
    return folder


def _card(qtbot: QtBot, rig: Rig, catalog: Catalog) -> FolderCard:
    card = FolderCard(rig.vm, catalog)
    qtbot.addWidget(card)
    rig.vm.refresh()
    return card


def _confirm_remove(card: FolderCard) -> None:
    (_first_remove, remove) = card.findChildren(ConfirmButton)
    remove.click()
    remove.click()


def test_removing_shows_the_running_text_then_the_number_of_files(
    qtbot: QtBot, catalog: Catalog, first: Path, second: Path
) -> None:
    rig = Rig(first, second)
    card = _card(qtbot, rig, catalog)

    _confirm_remove(card)

    assert _message_text(card) == catalog.t("folders.removing")
    rig.pending[0](RemovalOutcome(folders=(first,), files=1234))
    assert _message_text(card) == catalog.t("folders.removed", count=format_count(1234))
    assert rig.refreshes == 1


def test_a_failed_removal_says_it_is_finished_at_the_next_update(
    qtbot: QtBot, catalog: Catalog, first: Path, second: Path
) -> None:
    rig = Rig(first, second)
    card = _card(qtbot, rig, catalog)

    _confirm_remove(card)
    rig.pending[0](RemovalOutcome(folders=(first,), failed=True))

    assert _message_text(card) == catalog.t("folders.removal_later")


def test_a_result_for_a_closed_page_is_dropped_without_error(
    qtbot: QtBot, catalog: Catalog, first: Path, second: Path
) -> None:
    rig = Rig(first, second)
    card = _card(qtbot, rig, catalog)
    _confirm_remove(card)
    before = _message_text(card)

    card.dispose()
    rig.pending[0](RemovalOutcome(folders=(first,), files=5))

    assert _message_text(card) == before
    assert rig.refreshes == 1


def _message_text(card: FolderCard) -> str:
    """The text of the card's message line (the line the removal result is shown in)."""
    return card._message.text()  # the test reads the line the card shows
