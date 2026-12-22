"""Fakes and builders shared by the first-run wizard tests (M14-T18).

The save and the indexer are fakes; the folders are temporary folders the test makes. The catalog
is a fresh one per test, so one test never changes the language of another.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from pytestqt.qtbot import QtBot

from docsearch.common.errors import ConfigError
from docsearch.config.settings import Settings
from docsearch.gui.i18n import Catalog, load_catalog
from docsearch.gui.viewmodels.wizard_vm import SuggestedFolder, WizardViewModel
from docsearch.gui.views.wizard import FirstRunWizard


class StartLog:
    """Counts the indexer starts the wizard asks for; the wizard never stops the indexer."""

    def __init__(self) -> None:
        self.starts = 0

    def start(self) -> None:
        self.starts += 1

    def stop(self) -> None:
        raise AssertionError("the first-run wizard never stops the indexer")


class FakeSave:
    """Keeps every settings object the wizard asked to write; ``fail`` makes every save fail."""

    def __init__(self, *, fail: bool = False) -> None:
        self.saved: list[Settings] = []
        self._fail = fail

    def __call__(self, settings: Settings) -> None:
        if self._fail:
            raise ConfigError("cannot write config file")
        self.saved.append(settings)


def catalog_in(code: str) -> Catalog:
    """A fresh catalog that shows ``code``."""
    catalog = load_catalog()
    catalog.set_language(code)
    return catalog


@dataclass
class WizardRig:
    """A wizard with the fakes it talks to."""

    wizard: FirstRunWizard
    vm: WizardViewModel
    save: FakeSave
    indexer: StartLog
    catalog: Catalog


def build_wizard(
    qtbot: QtBot,
    *,
    language: str = "vi",
    base: Settings | None = None,
    suggested: Sequence[SuggestedFolder] = (),
    fail_save: bool = False,
) -> WizardRig:
    """A shown wizard whose view model writes to a fake and starts a fake indexer."""
    catalog = catalog_in(language)
    save = FakeSave(fail=fail_save)
    indexer = StartLog()
    settings = Settings(ui_language=language) if base is None else base
    vm = WizardViewModel(
        base=settings,
        save=save,
        indexer=indexer,
        catalog=catalog,
        suggested=suggested,
    )
    wizard = FirstRunWizard(vm, catalog)
    qtbot.addWidget(wizard)
    wizard.show()  # Qt sets the first page only when the wizard is shown
    return WizardRig(wizard=wizard, vm=vm, save=save, indexer=indexer, catalog=catalog)


def make_folder(parent: Path, name: str) -> Path:
    """A real, empty folder with a fictional name under ``parent``."""
    folder = parent / name
    folder.mkdir(parents=True, exist_ok=True)
    return folder
