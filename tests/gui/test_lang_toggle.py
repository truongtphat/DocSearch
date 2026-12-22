"""The ``VI | EN`` language toggle of the top bar (M14-T05): clicks, live texts, outside changes."""

from __future__ import annotations

import pytest
from PySide6.QtGui import QFontDatabase, QFontMetrics
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from docsearch.gui.i18n import Catalog
from docsearch.gui.theme import ThemeController
from docsearch.gui.theme.fonts import load_fonts
from docsearch.gui.views.main_window import TAB_OVERVIEW
from docsearch.gui.widgets.chips import ChipGroup, FilterChip
from docsearch.gui.widgets.lang_toggle import LanguageToggle
from docsearch.gui.widgets.pill import StatusPill
from tests.gui.search_fakes import english_catalog
from tests.gui.test_app_shell import _window

# The theme_app fixture puts the app style, palette, font and sheet back after the test.
from tests.gui.test_theme_dark import theme_app  # noqa: F401 - fixture used by the theme test
from tests.gui.test_theme_light import SAMPLE_TEXT

pytestmark = pytest.mark.gui


def _toggle(qtbot: QtBot, catalog: Catalog) -> LanguageToggle:
    toggle = LanguageToggle(catalog)
    qtbot.addWidget(toggle)
    return toggle


def _checked(toggle: LanguageToggle) -> list[str]:
    return [code for code in ("vi", "en") if toggle.button(code).isChecked()]


def test_two_buttons_vi_and_en_and_the_current_language_is_checked(qtbot: QtBot) -> None:
    catalog = english_catalog()
    toggle = _toggle(qtbot, catalog)
    assert toggle.button("vi").text() == "VI"
    assert toggle.button("en").text() == "EN"
    assert _checked(toggle) == ["en"]


def test_the_chips_carry_the_chip_role_and_the_language_tip(qtbot: QtBot) -> None:
    catalog = english_catalog()
    toggle = _toggle(qtbot, catalog)
    tip = catalog.t("topbar.language_tip")
    assert toggle.toolTip() == tip
    assert toggle.button("en").property("role") == "chip"
    assert toggle.button("vi").toolTip() == tip


def test_clicking_en_switches_the_catalog_and_every_top_bar_text(qtbot: QtBot) -> None:
    catalog = english_catalog()
    catalog.set_language("vi")
    window, _shell = _window(qtbot, catalog=catalog, with_overview=True)
    before = (
        window.top_bar.tab_button(TAB_OVERVIEW).text(),
        window.top_bar.help_button.toolTip(),
        window.top_bar.findChild(StatusPill).text(),
    )

    window.top_bar.language_toggle.button("en").click()

    assert catalog.language == "en"
    assert window.top_bar.tab_button(TAB_OVERVIEW).text() == catalog.t("tab.overview")
    assert window.top_bar.help_button.toolTip() == catalog.t("topbar.help_tip")
    assert window.top_bar.findChild(StatusPill).text() == catalog.t("topbar.offline")
    assert window.top_bar.language_toggle.toolTip() == catalog.t("topbar.language_tip")
    assert before != (
        window.top_bar.tab_button(TAB_OVERVIEW).text(),
        window.top_bar.help_button.toolTip(),
        window.top_bar.findChild(StatusPill).text(),
    )


def test_a_change_made_elsewhere_rechecks_vi_without_a_click(qtbot: QtBot) -> None:
    catalog = english_catalog()
    toggle = _toggle(qtbot, catalog)
    group = toggle.findChild(ChipGroup)
    assert group is not None
    with qtbot.assertNotEmitted(group.selection_changed):
        catalog.set_language("vi")
    assert _checked(toggle) == ["vi"]
    assert catalog.language == "vi"


def test_clicking_the_checked_language_changes_nothing(qtbot: QtBot) -> None:
    catalog = english_catalog()
    toggle = _toggle(qtbot, catalog)
    toggle.button("en").click()
    assert catalog.language == "en"
    assert _checked(toggle) == ["en"]


@pytest.mark.parametrize("mode", ["light", "dark"])
@pytest.mark.usefixtures("theme_app")
def test_stacked_diacritics_fit_the_toggle(qtbot: QtBot, mode: str) -> None:
    app = QApplication.instance()
    assert isinstance(app, QApplication)
    controller = ThemeController(app, load_fonts(QFontDatabase()), mode, lambda: "light")
    toggle = _toggle(qtbot, english_catalog())
    toggle.show()
    app.processEvents()
    for chip in toggle.findChildren(FilterChip):
        chip.setText(SAMPLE_TEXT)
        chip.ensurePolished()
        chip.adjustSize()
        metrics = QFontMetrics(chip.font())
        ink = metrics.tightBoundingRect(SAMPLE_TEXT).height()
        assert chip.height() >= ink, (mode, chip.text())
    controller.deleteLater()
