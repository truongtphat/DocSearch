"""Locator map of the M14 feature baseline (M14-T23).

Each entry names the feature the baseline tests drive and where today's code keeps it: a module
and an attribute path inside it (``Class.method`` or a function). The baseline tests reach every
feature through :func:`locate`, so a later M14 task that moves a widget or renames a view model
edits this file only. Assertions never change with it.

This file holds names and paths only. It imports nothing from the app, so importing it is cheap.
"""

from __future__ import annotations

from dataclasses import dataclass
from importlib import import_module
from typing import Any


@dataclass(frozen=True, slots=True)
class Locator:
    """Where a feature lives today: ``module`` and the dotted ``attribute`` inside it."""

    module: str
    attribute: str


FEATURES: dict[str, Locator] = {
    "search_vm": Locator("docsearch.gui.viewmodels.search_vm", "SearchViewModel"),
    "search_service": Locator("docsearch.services.search", "SearchService"),
    "saved_searches_vm": Locator(
        "docsearch.gui.viewmodels.saved_searches_vm", "SavedSearchesViewModel"
    ),
    "saved_search_service": Locator("docsearch.services.saved_searches", "SavedSearchService"),
    "export_excel": Locator("docsearch.services.export", "ExportService"),
    "result_actions": Locator("docsearch.gui.actions", "ActionsViewModel"),
    "open_service": Locator("docsearch.services.opening", "OpenService"),
    "preview_vm": Locator("docsearch.gui.viewmodels.preview_vm", "PreviewViewModel"),
    "shell_vm": Locator("docsearch.gui.viewmodels.shell_vm", "ShellViewModel"),
    "footer_status_line": Locator("docsearch.gui.viewmodels.activity_vm", "status_line"),
    "overview_numbers": Locator("docsearch.gui.viewmodels.overview_vm", "overview_of"),
    "status_service": Locator("docsearch.services.status", "StatusService"),
    "status_cli": Locator("docsearch.cli.commands.status_cmd", "report_to_dict"),
    "activity_vm": Locator("docsearch.gui.viewmodels.activity_vm", "ActivityViewModel"),
    "activity_run_rows": Locator("docsearch.gui.viewmodels.activity_vm", "run_rows"),
    "problems_vm": Locator("docsearch.gui.viewmodels.problems_vm", "ProblemsViewModel"),
    "log_vm": Locator("docsearch.gui.viewmodels.log_vm", "LogViewModel"),
    "log_service": Locator("docsearch.services.logs", "LogService"),
    "settings_vm": Locator("docsearch.gui.viewmodels.settings_vm", "SettingsViewModel"),
    "agent_access_service": Locator("docsearch.services.agent_access", "AgentAccessService"),
    "agents_vm": Locator("docsearch.gui.viewmodels.agents_vm", "AgentsViewModel"),
    "archives_build": Locator("docsearch.gui.container", "build_archives_view_model"),
    "gui_container": Locator("docsearch.gui.container", "build_gui_container"),
    "wizard_vm": Locator("docsearch.gui.viewmodels.wizard_vm", "WizardViewModel"),
    "wizard_needed": Locator("docsearch.gui.viewmodels.wizard_vm", "needs_wizard"),
    "tray_notices": Locator("docsearch.gui.viewmodels.tray_vm", "tray_notices"),
    "tray_widget": Locator("docsearch.gui.tray", "DesktopTray"),
    "tray_menu_keys": Locator("docsearch.gui.tray", "MENU_TEXT_KEYS"),
    "hotkey_key": Locator("docsearch.platform.hotkey", "SEARCH_KEY"),
    "hotkey_modifiers": Locator("docsearch.platform.hotkey", "SEARCH_MODIFIERS"),
    "invoices_vm": Locator("docsearch.gui.viewmodels.invoices_vm", "InvoicesViewModel"),
    "invoice_service": Locator("docsearch.services.invoices", "InvoiceService"),
}


def locate(feature: str) -> Any:
    """The object the map names for ``feature``. The caller knows its type from the entry."""
    entry = FEATURES[feature]
    target: Any = import_module(entry.module)
    for part in entry.attribute.split("."):
        target = getattr(target, part)
    return target
