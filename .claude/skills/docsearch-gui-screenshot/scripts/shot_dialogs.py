"""Settings sections, the first-run wizard and the dialogs of the screenshot tool (M14-T20 split).

Each function opens one dialog or one page of the main window, grabs it and closes it again. The
wizard's folder boxes point at fictional folders of the work folder, never at the user's folders.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QApplication
from shot_base import SETTINGS_SECTIONS, WIZARD_SCREENS, ShotSet
from shot_capture import _prepare, _save_grab, settle

from docsearch.config.settings import Settings
from docsearch.gui.container import GuiContainer, build_archives_view_model
from docsearch.gui.standard_folders import DESKTOP_NAME_KEY, DOCUMENTS_NAME_KEY
from docsearch.gui.viewmodels.agents_vm import AgentWarning
from docsearch.gui.viewmodels.wizard_vm import SuggestedFolder, WizardViewModel
from docsearch.gui.views.agent_connect_dialog import AgentConnectDialog
from docsearch.gui.views.agent_warning_dialog import AgentWarningDialog
from docsearch.gui.views.archives_dialog import ArchivesDialog
from docsearch.gui.views.main_window import TAB_SEARCH, MainWindow
from docsearch.gui.views.wizard import FirstRunWizard


def _capture_settings_sections(
    app: QApplication, window: MainWindow, gui: GuiContainer, shots: ShotSet
) -> list[bool]:
    """The Settings tab opened on each section, grabbed as ``<lang>-settings-<section>.png``.

    The AI agents section lists the fictional agent apps, so the agents are read first. The
    Search tab is shown again at the end, as the later captures expect.
    """
    results: list[bool] = []
    for section in SETTINGS_SECTIONS:
        if section == "agents":
            gui.agents.refresh()
        window.open_settings(section)
        app.processEvents()
        results.append(_save_grab(app, window, shots.out, shots.name(f"settings-{section}")))
    window.show_tab(TAB_SEARCH)
    app.processEvents()
    return results


def _capture_agent_dialog(
    app: QApplication, gui: GuiContainer, shots: ShotSet, warning: AgentWarning, screen: str
) -> bool:
    """One AI agent warning with its tick box empty, grabbed as ``<lang>-<screen>.png``."""
    dialog = AgentWarningDialog(warning, gui.catalog)
    _prepare(dialog)
    dialog.show()
    ok = _save_grab(app, dialog, shots.out, shots.name(screen))
    dialog.close()
    app.processEvents()
    return ok


def _capture_agent_connect(app: QApplication, gui: GuiContainer, shots: ShotSet) -> bool:
    """The "How to connect" dialog, grabbed as ``<lang>-agent-connect.png``."""
    dialog = AgentConnectDialog(gui.agents.connect_snippets(), gui.catalog)
    _prepare(dialog)
    dialog.show()
    ok = _save_grab(app, dialog, shots.out, shots.name("agent-connect"))
    dialog.close()
    app.processEvents()
    return ok


def _capture_wizard(
    app: QApplication, gui: GuiContainer, settings: Settings, shots: ShotSet, work: Path
) -> list[bool]:
    """Show the first-run wizard on each of its pages, grab each as ``<lang>-wizard-<page>.png``.

    The Documents and Desktop boxes point at fictional folders made in the work folder, never at
    the user's own folders.
    """
    suggested = (
        SuggestedFolder(DOCUMENTS_NAME_KEY, _fictional_folder(work, "Documents")),
        SuggestedFolder(DESKTOP_NAME_KEY, _fictional_folder(work, "Desktop")),
    )
    vm = WizardViewModel(
        base=settings,
        save=gui.save,
        indexer=gui.indexer,
        catalog=gui.catalog,
        suggested=suggested,
    )
    wizard = FirstRunWizard(vm, gui.catalog)
    _prepare(wizard)
    wizard.show()
    results: list[bool] = []
    for page_id, screen in zip(wizard.pageIds(), WIZARD_SCREENS, strict=True):
        wizard.setCurrentId(page_id)
        results.append(_save_grab(app, wizard, shots.out, shots.name(screen)))
    wizard.close()
    app.processEvents()
    return results


def _fictional_folder(work: Path, name: str) -> Path:
    """An empty folder of the work folder that stands for one of the user's folders."""
    folder = work / "wizard" / name
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _capture_archives(app: QApplication, gui: GuiContainer, shots: ShotSet) -> bool:
    """Open the Extract archives dialog, wait for the plan, grab it as ``<lang>-archives.png``.

    The dialog stays on its READY page: nothing is extracted.
    """
    dialog = ArchivesDialog(build_archives_view_model(gui), gui.catalog)
    _prepare(dialog)
    dialog.show()
    settle(app)
    ok = _save_grab(app, dialog, shots.out, shots.name("archives"))
    dialog.close()
    app.processEvents()
    return ok
