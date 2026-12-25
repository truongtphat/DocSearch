"""Locator map of the M14 feature baseline (M14-T23).

Each entry names the feature the baseline tests drive and where today's code keeps it: a module
and an attribute path inside it (``Class.method`` or a function). The baseline tests reach every
feature through :func:`locate`, so a later M14 task that moves a widget or renames a view model
edits this file only. Assertions never change with it.

This file holds names and paths only. The feature-map table (``ACTIONS``, M14-T19) names each action
by its object name and the feature-map row it belongs to; ``test_feature_map.py`` finds them.
"""

from __future__ import annotations

from dataclasses import dataclass
from importlib import import_module
from typing import Any, Final

from docsearch.gui import object_names as names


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
    "invoice_list_service": Locator("docsearch.services.invoice_list", "InvoiceListService"),
}


@dataclass(frozen=True, slots=True)
class ActionLocator:
    """Where one action of the feature map lives: the screen, its object name and its row.

    ``screen`` is ``window`` (the main window, every tab), or the root the test builds on its own:
    ``log``, ``archives``, ``wizard`` or ``tray`` (the tray menu). ``row`` is the text of the
    feature-map row in ``docs/plan/M14-office-ui.md`` the action belongs to.
    """

    screen: str
    object_name: str
    row: str


# The row titles of the feature map, as written in the plan (the "Today" column).
ROW_TOP: Final = "Top bar: Overview · Search · Activity, ⚙ Settings button, Language menu, `?`"
ROW_SEARCH_BOX: Final = "Search box + Search button"
ROW_ADVANCED: Final = (
    "Advanced ▾ panel (match type, accents, OCR typos, period, From/To, sort, folder, type)"
)
ROW_SEARCHES: Final = "Searches panel (Recent / Saved; rename, delete)"
ROW_SAVE_EXPORT: Final = "Save search, Export to Excel…"
ROW_RESULT_ACTIONS: Final = (
    "Result row actions: Open at page, Show in folder, Copy path, Copy text, Print, "
    "Make searchable copy"
)
ROW_PREVIEW: Final = (
    'Preview: previous/next match, "Page x of y, match m of n", Word layout preview'
)
ROW_BANNER: Final = 'Banner "Index incomplete: …"'
ROW_FOOTER: Final = (
    "Footer: status line, Pause, Start, Update now, Details, version/author/GitHub link"
)
ROW_OVERVIEW: Final = (
    "Overview: 4 gradient tiles, 2 donuts, problems-by-reason bars, night summary banner"
)
ROW_ACTIVITY: Final = "Activity tab: Now and history, Problems, Log (M13)"
ROW_SETTINGS: Final = (
    "Settings dialog: General (folders, language, notifications, startup check, watch folders, "
    "nightly, auto pause), Advanced (OCR mode, dpi, workers, skip folders, rebuild/delete index), "
    "Agents"
)
ROW_AGENTS: Final = "Agents page: list, approve, allow text (second warning), revoke, last used"
ROW_ARCHIVES: Final = "Archives dialog"
ROW_WIZARD: Final = "First-run wizard: folders, start"
ROW_TRAY: Final = "Tray icon, `Ctrl+Alt+F` hot key, notifications"
ROW_INVOICES: Final = "Invoices tab (M13)"
ROW_CONTRACTS: Final = "Contracts screen (M15): switch, filters, list, answers"

_TABS: Final = {
    "tab.search": names.TAB_SEARCH_BUTTON,
    "tab.invoices": names.TAB_INVOICES_BUTTON,
    "tab.overview": names.TAB_OVERVIEW_BUTTON,
    "tab.settings": names.TAB_SETTINGS_BUTTON,
}

ACTIONS: dict[str, ActionLocator] = {
    **{key: ActionLocator("window", value, ROW_TOP) for key, value in _TABS.items()},
    "language.toggle": ActionLocator("window", names.LANGUAGE_TOGGLE, ROW_TOP),
    "help": ActionLocator("window", names.HELP_BUTTON, ROW_TOP),
    "search.box": ActionLocator("window", names.SEARCH_BOX, ROW_SEARCH_BOX),
    "search.button": ActionLocator("window", names.SEARCH_BUTTON, ROW_SEARCH_BOX),
    "options.chip": ActionLocator("window", names.OPTIONS_CHIP, ROW_ADVANCED),
    "advanced.panel": ActionLocator("window", names.ADVANCED_PANEL, ROW_ADVANCED),
    "advanced.match": ActionLocator("window", names.ADVANCED_MATCH, ROW_ADVANCED),
    "advanced.accents": ActionLocator("window", names.ADVANCED_ACCENTS, ROW_ADVANCED),
    "advanced.typos": ActionLocator("window", names.ADVANCED_TYPOS, ROW_ADVANCED),
    "advanced.period": ActionLocator("window", names.ADVANCED_PERIOD, ROW_ADVANCED),
    "advanced.from": ActionLocator("window", names.ADVANCED_FROM, ROW_ADVANCED),
    "advanced.to": ActionLocator("window", names.ADVANCED_TO, ROW_ADVANCED),
    "advanced.sort": ActionLocator("window", names.ADVANCED_SORT, ROW_ADVANCED),
    "advanced.folder": ActionLocator("window", names.ADVANCED_FOLDER, ROW_ADVANCED),
    "advanced.pdf": ActionLocator("window", names.ADVANCED_PDF, ROW_ADVANCED),
    "advanced.word": ActionLocator("window", names.ADVANCED_WORD, ROW_ADVANCED),
    "advanced.reset": ActionLocator("window", names.ADVANCED_RESET, ROW_ADVANCED),
    "type.all": ActionLocator("window", names.TYPE_CHIP_ALL, ROW_ADVANCED),
    "type.pdf": ActionLocator("window", names.TYPE_CHIP_PDF, ROW_ADVANCED),
    "type.word": ActionLocator("window", names.TYPE_CHIP_WORD, ROW_ADVANCED),
    "type.excel": ActionLocator("window", names.TYPE_CHIP_EXCEL, ROW_ADVANCED),
    "folder.pane": ActionLocator("window", names.FOLDER_PANE, ROW_ADVANCED),
    "folder.pane_toggle": ActionLocator("window", names.FOLDER_PANE_TOGGLE, ROW_ADVANCED),
    "history.button": ActionLocator("window", names.HISTORY_BUTTON, ROW_SEARCHES),
    "save.search": ActionLocator("window", names.ACTION_SAVE_SEARCH, ROW_SAVE_EXPORT),
    "export.excel": ActionLocator("window", names.ACTION_EXPORT_EXCEL, ROW_SAVE_EXPORT),
    "results.menu": ActionLocator("window", names.RESULTS_MENU, ROW_SAVE_EXPORT),
    "result.open_page": ActionLocator("window", names.RESULT_OPEN_AT_PAGE, ROW_RESULT_ACTIONS),
    "result.show_folder": ActionLocator("window", names.RESULT_SHOW_IN_FOLDER, ROW_RESULT_ACTIONS),
    "result.copy_path": ActionLocator("window", names.RESULT_COPY_PATH, ROW_RESULT_ACTIONS),
    "result.copy_text": ActionLocator("window", names.RESULT_COPY_TEXT, ROW_RESULT_ACTIONS),
    "result.print": ActionLocator("window", names.RESULT_PRINT, ROW_RESULT_ACTIONS),
    "result.make_copy": ActionLocator("window", names.RESULT_MAKE_COPY, ROW_RESULT_ACTIONS),
    "preview.open_page": ActionLocator("window", names.PREVIEW_OPEN_PAGE, ROW_RESULT_ACTIONS),
    "preview.open_folder": ActionLocator("window", names.PREVIEW_OPEN_FOLDER, ROW_RESULT_ACTIONS),
    "preview.copy_text": ActionLocator("window", names.PREVIEW_COPY_TEXT, ROW_RESULT_ACTIONS),
    "preview.more": ActionLocator("window", names.PREVIEW_MORE, ROW_RESULT_ACTIONS),
    "preview.prev_page": ActionLocator("window", names.PREVIEW_PREV_PAGE, ROW_PREVIEW),
    "preview.next_page": ActionLocator("window", names.PREVIEW_NEXT_PAGE, ROW_PREVIEW),
    "preview.prev_match": ActionLocator("window", names.PREVIEW_PREV_MATCH, ROW_PREVIEW),
    "preview.next_match": ActionLocator("window", names.PREVIEW_NEXT_MATCH, ROW_PREVIEW),
    "banner.dismiss": ActionLocator("window", names.BANNER_DISMISS, ROW_BANNER),
    "banner.strip": ActionLocator("window", names.INCOMPLETE_BANNER, ROW_BANNER),
    "footer.status": ActionLocator("window", names.STATUS_SENTENCE, ROW_FOOTER),
    "footer.pause": ActionLocator("window", names.FOOTER_PAUSE, ROW_FOOTER),
    "footer.menu": ActionLocator("window", names.FOOTER_MENU, ROW_FOOTER),
    "footer.update_now": ActionLocator("window", names.FOOTER_UPDATE_NOW, ROW_FOOTER),
    "footer.about": ActionLocator("window", names.ABOUT_LINK, ROW_FOOTER),
    "overview.open_settings": ActionLocator("window", names.OVERVIEW_OPEN_SETTINGS, ROW_OVERVIEW),
    "overview.folder_card": ActionLocator("window", names.FOLDER_CARD, ROW_OVERVIEW),
    "folder.add": ActionLocator("window", names.FOLDER_ADD, ROW_OVERVIEW),
    "folder.rescan": ActionLocator("window", names.FOLDER_RESCAN, ROW_OVERVIEW),
    "folder.more": ActionLocator("window", names.FOLDER_MORE, ROW_OVERVIEW),
    "folder.extract_archives": ActionLocator("window", names.FOLDER_EXTRACT_ARCHIVES, ROW_OVERVIEW),
    "folder.open": ActionLocator("window", names.FOLDER_OPEN, ROW_OVERVIEW),
    "folder.remove": ActionLocator("window", names.FOLDER_REMOVE, ROW_OVERVIEW),
    "ocr.card": ActionLocator("window", names.OCR_CARD, ROW_OVERVIEW),
    "ocr.pause": ActionLocator("window", names.OCR_PAUSE, ROW_OVERVIEW),
    "attention.card": ActionLocator("window", names.ATTENTION_CARD, ROW_OVERVIEW),
    "problems.retry_all": ActionLocator("window", names.PROBLEM_RETRY_ALL, ROW_OVERVIEW),
    "night.summary": ActionLocator("window", names.NIGHT_SUMMARY, ROW_OVERVIEW),
    "history.card": ActionLocator("window", names.HISTORY_CARD, ROW_ACTIVITY),
    "overview.view_log": ActionLocator("window", names.OVERVIEW_VIEW_LOG, ROW_ACTIVITY),
    "log.window": ActionLocator("log", names.LOG_WINDOW, ROW_ACTIVITY),
    "log.table": ActionLocator("log", names.LOG_TABLE, ROW_ACTIVITY),
    "log.copy": ActionLocator("log", names.LOG_COPY, ROW_ACTIVITY),
    "log.open_folder": ActionLocator("log", names.LOG_OPEN_FOLDER, ROW_ACTIVITY),
    "log.save": ActionLocator("log", names.LOG_SAVE, ROW_ACTIVITY),
    "settings.section.general": ActionLocator(
        "window", names.SETTINGS_SECTION_NAMES["general"], ROW_SETTINGS
    ),
    "settings.section.folders": ActionLocator(
        "window", names.SETTINGS_SECTION_NAMES["folders"], ROW_SETTINGS
    ),
    "settings.section.scans": ActionLocator(
        "window", names.SETTINGS_SECTION_NAMES["scans"], ROW_SETTINGS
    ),
    "settings.section.agents": ActionLocator(
        "window", names.SETTINGS_SECTION_NAMES["agents"], ROW_SETTINGS
    ),
    "settings.section.it": ActionLocator(
        "window", names.SETTINGS_SECTION_NAMES["it"], ROW_SETTINGS
    ),
    "settings.save": ActionLocator("window", names.SETTINGS_SAVE, ROW_SETTINGS),
    "settings.revert": ActionLocator("window", names.SETTINGS_REVERT, ROW_SETTINGS),
    "settings.language": ActionLocator("window", names.SETTINGS_LANGUAGE, ROW_SETTINGS),
    "settings.theme": ActionLocator("window", names.SETTINGS_THEME, ROW_SETTINGS),
    "settings.notifications": ActionLocator("window", names.SETTINGS_NOTIFICATIONS, ROW_SETTINGS),
    "settings.hotkey": ActionLocator("window", names.SETTINGS_HOTKEY, ROW_SETTINGS),
    "settings.hotkey_clear": ActionLocator("window", names.SETTINGS_HOTKEY_CLEAR, ROW_SETTINGS),
    "settings.folder_add": ActionLocator("window", names.SETTINGS_FOLDER_ADD, ROW_SETTINGS),
    "settings.folder_remove": ActionLocator("window", names.SETTINGS_FOLDER_REMOVE, ROW_SETTINGS),
    "settings.skip_add": ActionLocator("window", names.SETTINGS_SKIP_ADD, ROW_SETTINGS),
    "settings.skip_remove": ActionLocator("window", names.SETTINGS_SKIP_REMOVE, ROW_SETTINGS),
    "settings.startup_check": ActionLocator("window", names.SETTINGS_STARTUP_CHECK, ROW_SETTINGS),
    "settings.watch": ActionLocator("window", names.SETTINGS_WATCH, ROW_SETTINGS),
    "settings.nightly": ActionLocator("window", names.SETTINGS_NIGHTLY, ROW_SETTINGS),
    "settings.nightly_time": ActionLocator("window", names.SETTINGS_NIGHTLY_TIME, ROW_SETTINGS),
    "settings.auto_pause": ActionLocator("window", names.SETTINGS_AUTO_PAUSE, ROW_SETTINGS),
    "settings.ocr_mode": ActionLocator("window", names.SETTINGS_OCR_MODE, ROW_SETTINGS),
    "settings.quality": ActionLocator("window", names.SETTINGS_QUALITY, ROW_SETTINGS),
    "settings.workers": ActionLocator("window", names.SETTINGS_WORKERS, ROW_SETTINGS),
    "it.copy_examples": ActionLocator("window", names.IT_COPY_EXAMPLES, ROW_SETTINGS),
    "it.open_logs": ActionLocator("window", names.IT_OPEN_LOGS, ROW_SETTINGS),
    "it.save_logs": ActionLocator("window", names.IT_SAVE_LOGS, ROW_SETTINGS),
    "it.rebuild_index": ActionLocator("window", names.IT_REBUILD_INDEX, ROW_SETTINGS),
    "it.delete_index": ActionLocator("window", names.IT_DELETE_INDEX, ROW_SETTINGS),
    "agents.banner": ActionLocator("window", names.AGENT_BANNER, ROW_AGENTS),
    "agents.banner_toggle": ActionLocator("window", names.AGENT_BANNER_TOGGLE, ROW_AGENTS),
    "agents.connect": ActionLocator("window", names.AGENTS_CONNECT, ROW_AGENTS),
    "agents.activity": ActionLocator("window", names.AGENTS_ACTIVITY, ROW_AGENTS),
    "agents.card": ActionLocator("window", names.AGENT_CARD, ROW_AGENTS),
    "agents.switch_details": ActionLocator("window", names.AGENT_SWITCH_DETAILS, ROW_AGENTS),
    "agents.switch_text": ActionLocator("window", names.AGENT_SWITCH_TEXT, ROW_AGENTS),
    "agents.revoke": ActionLocator("window", names.AGENT_REVOKE, ROW_AGENTS),
    "archives.dialog": ActionLocator("archives", names.ARCHIVES_DIALOG, ROW_ARCHIVES),
    "archives.extract": ActionLocator("archives", names.ARCHIVES_EXTRACT, ROW_ARCHIVES),
    "archives.stop": ActionLocator("archives", names.ARCHIVES_STOP, ROW_ARCHIVES),
    "archives.done": ActionLocator("archives", names.DONE_LINES_NAME, ROW_ARCHIVES),
    "wizard.window": ActionLocator("wizard", names.FIRST_RUN_WIZARD, ROW_WIZARD),
    "wizard.step_language": ActionLocator("wizard", names.WIZARD_STEP_LANGUAGE, ROW_WIZARD),
    "wizard.step_folders": ActionLocator("wizard", names.WIZARD_STEP_FOLDERS, ROW_WIZARD),
    "wizard.step_start": ActionLocator("wizard", names.WIZARD_STEP_START, ROW_WIZARD),
    "wizard.language_vi": ActionLocator(
        "wizard", names.WIZARD_LANGUAGE_CARD_NAMES["vi"], ROW_WIZARD
    ),
    "wizard.language_en": ActionLocator(
        "wizard", names.WIZARD_LANGUAGE_CARD_NAMES["en"], ROW_WIZARD
    ),
    "wizard.folder_add": ActionLocator("wizard", names.WIZARD_FOLDER_ADD, ROW_WIZARD),
    "tray.open": ActionLocator("tray", names.TRAY_ACTION_NAMES["open"], ROW_TRAY),
    "tray.pause": ActionLocator("tray", names.TRAY_ACTION_NAMES["pause"], ROW_TRAY),
    "tray.update": ActionLocator("tray", names.TRAY_ACTION_NAMES["update"], ROW_TRAY),
    "tray.quit": ActionLocator("tray", names.TRAY_ACTION_NAMES["quit"], ROW_TRAY),
    "tray.quit_stop": ActionLocator("tray", names.TRAY_ACTION_NAMES["quit_stop"], ROW_TRAY),
    "invoices.table": ActionLocator("window", names.INVOICE_TABLE, ROW_INVOICES),
    "invoices.problems_only": ActionLocator("window", names.INVOICE_PROBLEMS_ONLY, ROW_INVOICES),
    "invoices.more_filters": ActionLocator("window", names.INVOICE_MORE_FILTERS, ROW_INVOICES),
    "invoices.reset": ActionLocator("window", names.INVOICE_RESET, ROW_INVOICES),
    "invoices.export": ActionLocator("window", names.INVOICE_EXPORT, ROW_INVOICES),
    "invoices.prev": ActionLocator("window", names.INVOICE_PREV, ROW_INVOICES),
    "invoices.next": ActionLocator("window", names.INVOICE_NEXT, ROW_INVOICES),
    "documents.switch": ActionLocator("window", names.DOCUMENT_SWITCH, ROW_CONTRACTS),
    "documents.switch_invoices": ActionLocator(
        "window", names.DOCUMENT_SWITCH_INVOICES, ROW_CONTRACTS
    ),
    "documents.switch_contracts": ActionLocator(
        "window", names.DOCUMENT_SWITCH_CONTRACTS, ROW_CONTRACTS
    ),
    "contracts.table": ActionLocator("window", names.CONTRACT_TABLE, ROW_CONTRACTS),
    "contracts.party": ActionLocator("window", names.CONTRACT_FILTER_PARTY, ROW_CONTRACTS),
    "contracts.tax_code": ActionLocator("window", names.CONTRACT_FILTER_TAX_CODE, ROW_CONTRACTS),
    "contracts.needs_checking": ActionLocator(
        "window", names.CONTRACT_NEEDS_CHECKING, ROW_CONTRACTS
    ),
    "contracts.more_filters": ActionLocator("window", names.CONTRACT_MORE_FILTERS, ROW_CONTRACTS),
    "contracts.reset": ActionLocator("window", names.CONTRACT_RESET, ROW_CONTRACTS),
    "contracts.export": ActionLocator("window", names.CONTRACT_EXPORT, ROW_CONTRACTS),
    "contracts.prev": ActionLocator("window", names.CONTRACT_PREV, ROW_CONTRACTS),
    "contracts.next": ActionLocator("window", names.CONTRACT_NEXT, ROW_CONTRACTS),
    "contracts.open_file": ActionLocator("window", names.CONTRACT_OPEN_FILE, ROW_CONTRACTS),
    "contracts.show_folder": ActionLocator("window", names.CONTRACT_SHOW_FOLDER, ROW_CONTRACTS),
    "contracts.fields": ActionLocator("window", names.CONTRACT_FIELDS, ROW_CONTRACTS),
    "contracts.confirm": ActionLocator("window", names.CONTRACT_CONFIRM, ROW_CONTRACTS),
    "contracts.correct": ActionLocator("window", names.CONTRACT_CORRECT, ROW_CONTRACTS),
    "contracts.reject": ActionLocator("window", names.CONTRACT_REJECT, ROW_CONTRACTS),
    "contracts.undo": ActionLocator("window", names.CONTRACT_UNDO, ROW_CONTRACTS),
    "contracts.correction": ActionLocator("window", names.CONTRACT_CORRECTION, ROW_CONTRACTS),
    "contracts.passage": ActionLocator("window", names.PASSAGE_PANE, ROW_CONTRACTS),
}


def locate(feature: str) -> Any:
    """The object the map names for ``feature``. The caller knows its type from the entry."""
    entry = FEATURES[feature]
    target: Any = import_module(entry.module)
    for part in entry.attribute.split("."):
        target = getattr(target, part)
    return target
