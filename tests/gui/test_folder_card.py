"""The "Thư mục theo dõi" card of the Overview (M14-T14): rows, Mở, the second-click Xóa, Add, the
scan button and the ⋯ menu. The card runs on the folders view model over fakes; no file is opened.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import pytest
from PySide6.QtWidgets import QLabel, QToolButton
from pytestqt.qtbot import QtBot

from docsearch.domain.status import FolderStatus
from docsearch.gui.i18n import Catalog
from docsearch.gui.views.folder_card import MORE_TEXT, FolderCard
from docsearch.gui.widgets.buttons import ActionButton, ConfirmButton
from tests.gui.search_fakes import english_catalog
from tests.gui.test_folders_vm import FakeConfig, FakeReader, Harness

pytestmark = pytest.mark.gui

T0 = datetime(2026, 1, 10, 9, 0, tzinfo=UTC)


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


def _card(
    qtbot: QtBot,
    harness: Harness,
    catalog: Catalog,
    *,
    choose: Callable[[], str] | None = None,
    on_archives: Callable[[], None] | None = None,
) -> FolderCard:
    card = FolderCard(harness.vm, catalog, on_archives=on_archives, choose=choose)
    qtbot.addWidget(card)
    harness.vm.refresh()
    return card


def _texts(card: FolderCard) -> list[str]:
    return [label.text() for label in card.findChildren(QLabel)]


def _button(card: FolderCard, text: str) -> ActionButton:
    return _buttons(card, text)[0]


def _buttons(card: FolderCard, text: str) -> list[ActionButton]:
    return [b for b in card.findChildren(ActionButton) if b.text() == text]


def test_each_row_shows_its_name_count_last_check_and_offline_state(
    qtbot: QtBot, catalog: Catalog, first: Path, second: Path
) -> None:
    config = FakeConfig((first, second), names=((str(first), "Hợp đồng"),))
    reader = FakeReader(
        fixed=(
            FolderStatus(path=first, files=12, last_checked=T0, online=True),
            FolderStatus(path=second, files=0, last_checked=None, online=False),
        )
    )
    harness = Harness(config, catalog, reader)
    card = _card(qtbot, harness, catalog)

    texts = _texts(card)
    named = [label for label in card.findChildren(QLabel) if label.text() == "Hợp đồng"]
    local = T0.astimezone().strftime("%d/%m/%Y %H:%M")
    details = " | ".join(texts)
    assert len(named) == 1
    assert named[0].toolTip() == str(first)
    assert catalog.t("folders.files", count="12") in details
    assert catalog.t("folders.last_checked", time=local) in details
    assert catalog.t("folders.never_checked") in details
    assert catalog.t("folders.offline") in details


def test_remove_needs_a_second_click_and_says_no_file_is_deleted(
    qtbot: QtBot, catalog: Catalog, first: Path, second: Path
) -> None:
    config = FakeConfig((first, second))
    harness = Harness(config, catalog)
    card = _card(qtbot, harness, catalog)
    (_first_remove, remove) = card.findChildren(ConfirmButton)
    (second / "kept.txt").write_text("kept", encoding="utf-8")

    remove.click()

    assert remove.armed
    assert remove.text() == catalog.t("folders.remove_confirm")
    assert remove.toolTip() == catalog.t("folders.remove_tip")
    assert config.saves == 0
    remove.click()
    assert config.settings.roots == (first,)
    assert (second / "kept.txt").read_text(encoding="utf-8") == "kept"


def test_open_asks_the_platform_for_an_existing_folder(
    qtbot: QtBot, catalog: Catalog, first: Path, second: Path
) -> None:
    harness = Harness(FakeConfig((first, second)), catalog)
    card = _card(qtbot, harness, catalog)

    _buttons(card, catalog.t("folders.open"))[1].click()

    assert harness.platform.opened == [second]


def test_open_of_a_missing_folder_says_it_moved(
    qtbot: QtBot, catalog: Catalog, first: Path, tmp_path: Path
) -> None:
    gone = tmp_path / "Gone folder"
    harness = Harness(FakeConfig((first, gone)), catalog)
    card = _card(qtbot, harness, catalog)

    _buttons(card, catalog.t("folders.open"))[1].click()

    assert harness.platform.opened == []
    assert catalog.t("error.moved") in _texts(card)


def test_add_refuses_a_missing_folder_and_accepts_a_new_one(
    qtbot: QtBot, catalog: Catalog, first: Path, second: Path, tmp_path: Path
) -> None:
    config = FakeConfig((first,))
    harness = Harness(config, catalog)
    choices = iter([str(tmp_path / "not there"), "", str(second)])
    card = _card(qtbot, harness, catalog, choose=lambda: next(choices))

    _button(card, catalog.t("folders.add")).click()
    assert catalog.t("folder.missing") in _texts(card)
    assert config.saves == 0

    _button(card, catalog.t("folders.add")).click()
    assert config.saves == 0

    _button(card, catalog.t("folders.add")).click()
    assert config.settings.roots == (first, second)
    assert catalog.t("folder.missing") not in _texts(card)


def test_scan_again_starts_one_pass_over_all_folders(
    qtbot: QtBot, catalog: Catalog, first: Path
) -> None:
    harness = Harness(FakeConfig((first,)), catalog)
    card = _card(qtbot, harness, catalog)

    _button(card, catalog.t("overview.folders_rescan")).click()

    assert harness.scan.calls == 1


def test_extract_archives_is_in_the_card_menu(qtbot: QtBot, catalog: Catalog, first: Path) -> None:
    calls: list[None] = []
    harness = Harness(FakeConfig((first,)), catalog)
    card = _card(qtbot, harness, catalog, on_archives=lambda: calls.append(None))
    (more,) = [button for button in card.findChildren(QToolButton) if button.text() == MORE_TEXT]

    (archives,) = [
        a for a in more.menu().actions() if a.text() == catalog.t("overview.extract_archives")
    ]
    archives.trigger()

    assert calls == [None]


def test_an_empty_list_says_how_to_start(qtbot: QtBot, catalog: Catalog) -> None:
    harness = Harness(FakeConfig(()), catalog)
    card = _card(qtbot, harness, catalog)

    assert catalog.t("folders.none") in _texts(card)
