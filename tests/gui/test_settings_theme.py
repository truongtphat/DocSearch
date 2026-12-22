"""The colour theme in the settings (M14-T16): chosen on Save, kept after a restart, shown at once.

The save goes to a real config file in the temp folder; the pictures are checked on the rendered
pixels of the open Settings tab, in both directions. Names and values are fictional or generic.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication, QComboBox
from pytestqt.qtbot import QtBot

from docsearch.config.loader import load_settings, write_settings
from docsearch.config.settings import Settings
from docsearch.gui.i18n import Catalog
from docsearch.gui.theme import DARK_TOKENS, LIGHT_TOKENS, ThemeController
from docsearch.gui.viewmodels.settings_rules import ERROR_SAVE
from docsearch.gui.viewmodels.settings_vm import SettingsViewModel
from docsearch.gui.views.settings_general import THEME_CHOICES
from docsearch.gui.views.settings_panel import SettingsPanel
from docsearch.gui.widgets.card import Card
from tests.gui.search_fakes import english_catalog
from tests.gui.test_dialog_look import themed  # noqa: F401 - pytest fixture: restores the app style
from tests.gui.test_settings_vm import FakeIndexer, FakeMaintenance, FakeSave, Log

pytestmark = pytest.mark.gui


class Calls:
    """Records the theme names handed to the theme hook."""

    def __init__(self) -> None:
        self.themes: list[str] = []

    def __call__(self, theme: str) -> None:
        self.themes.append(theme)


def _vm(
    catalog: Catalog,
    *,
    base: Settings | None = None,
    save: FakeSave | None = None,
    calls: Calls | None = None,
) -> SettingsViewModel:
    log = Log()
    return SettingsViewModel(
        base=Settings() if base is None else base,
        save=save if save is not None else FakeSave(log),
        indexer=FakeIndexer(log),
        maintenance=FakeMaintenance(log),
        catalog=catalog,
        on_theme_changed=calls,
    )


def _file_saver(config_file: Path) -> Callable[[Settings], None]:
    """A save function that writes the config file, as the app does."""

    def save(settings: Settings) -> None:
        write_settings(settings, config_file)

    return save


def test_the_theme_offers_system_light_and_dark_in_that_order() -> None:
    assert [value for value, _key in THEME_CHOICES] == ["system", "light", "dark"]


def test_a_chosen_theme_is_saved_on_apply_and_kept_after_a_restart(tmp_path: Path) -> None:
    config_file = tmp_path / "config.toml"
    write_settings(Settings(), config_file)
    vm = SettingsViewModel(
        base=load_settings(config_file),
        save=_file_saver(config_file),
        indexer=FakeIndexer(Log()),
        maintenance=FakeMaintenance(Log()),
        catalog=english_catalog(),
    )
    vm.set_theme("dark")

    outcome = vm.apply()

    assert outcome.error is None
    assert outcome.changed == ("theme",)
    assert outcome.restarted is False
    assert load_settings(config_file).theme == "dark"
    reopened = _vm(english_catalog(), base=load_settings(config_file))
    assert reopened.theme == "dark"


def test_the_theme_hook_gets_the_new_theme_once_and_only_on_a_change() -> None:
    calls = Calls()
    vm = _vm(english_catalog(), calls=calls)
    vm.set_theme("light")
    assert vm.apply().changed == ("theme",)
    assert calls.themes == ["light"]

    vm.set_notifications(False)
    vm.apply()
    assert calls.themes == ["light"]


def test_a_failed_save_keeps_the_theme_of_the_app() -> None:
    calls = Calls()
    vm = _vm(english_catalog(), save=FakeSave(Log(), fail=True), calls=calls)
    vm.set_theme("dark")

    outcome = vm.apply()

    assert outcome.error == ERROR_SAVE
    assert calls.themes == []


def test_a_theme_change_does_not_restart_the_indexer() -> None:
    log = Log()
    vm = SettingsViewModel(
        base=Settings(),
        save=FakeSave(log),
        indexer=FakeIndexer(log),
        maintenance=FakeMaintenance(log),
        catalog=english_catalog(),
    )
    vm.set_theme("dark")
    assert vm.apply().restarted is False
    assert log.calls == ["save"]  # only the save; the indexer was not stopped or started


def test_the_theme_box_shows_the_saved_theme(qtbot: QtBot) -> None:
    catalog = english_catalog()
    panel = SettingsPanel(_vm(catalog, base=Settings(theme="dark")), catalog)
    qtbot.addWidget(panel)
    boxes = [box for box in panel.findChildren(QComboBox) if box.itemData(0) == "system"]

    assert len(boxes) == 1
    assert boxes[0].currentData() == "dark"


def _card_colour(panel: SettingsPanel, card: Card) -> QColor:
    """The colour of the rendered panel in the top padding of ``card``, away from its corners."""
    point = card.mapTo(panel, QPoint(card.width() // 2, 3))
    return panel.grab().toImage().pixelColor(point)


@pytest.mark.usefixtures("themed")
def test_the_open_settings_tab_changes_colour_at_once_both_ways(qtbot: QtBot) -> None:
    catalog = english_catalog()
    app = QApplication.instance()
    assert isinstance(app, QApplication)
    controller = ThemeController(app, None, "light", lambda: "light")
    panel = SettingsPanel(_vm(catalog), catalog)
    qtbot.addWidget(panel)
    panel.resize(1000, 700)
    panel.show()
    qtbot.waitExposed(panel)
    card = panel.findChild(Card)
    assert card is not None

    light = _card_colour(panel, card)
    controller.set_mode("dark")
    qtbot.wait(20)
    dark = _card_colour(panel, card)
    controller.set_mode("light")
    qtbot.wait(20)
    back = _card_colour(panel, card)

    assert light == QColor(LIGHT_TOKENS.card)
    assert dark == QColor(DARK_TOKENS.card)
    assert back == light
