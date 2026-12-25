"""Object names of the windows and their actions (M14-T19).

Every name the app sets with ``setObjectName`` is written here, once. The feature-map test looks
for each name (``tests/gui/test_feature_map.py``); style sheets use some of them (``#TopBar``). A
name must stay unique in its window: rows and cards that repeat use one row only in the test.
"""

from __future__ import annotations

from typing import Final

from PySide6.QtCore import QObject

# --- existing names (style sheets and tests use them) ---------------------------------------
TOP_BAR: Final = "TopBar"
AGENTS_BADGE: Final = "AgentsBadge"
INVOICE_TABLE: Final = "InvoiceTable"
LOG_TABLE: Final = "LogTable"
DONE_LINES_NAME: Final = "archives-done"

# --- top bar: tabs, language, help ----------------------------------------------------------
TAB_SEARCH_BUTTON: Final = "tab-search"
TAB_INVOICES_BUTTON: Final = "tab-invoices"
TAB_OVERVIEW_BUTTON: Final = "tab-overview"
TAB_SETTINGS_BUTTON: Final = "tab-settings"
LANGUAGE_TOGGLE: Final = "language-toggle"
HELP_BUTTON: Final = "help-button"

# --- search box, options, type chips, folder pane -------------------------------------------
SEARCH_BOX: Final = "search-box"
SEARCH_BUTTON: Final = "search-button"
HISTORY_BUTTON: Final = "history-button"
OPTIONS_CHIP: Final = "options-chip"
ADVANCED_PANEL: Final = "advanced-panel"
ADVANCED_ACCENTS: Final = "advanced-accents"
ADVANCED_TYPOS: Final = "advanced-typos"
ADVANCED_FOLDER: Final = "advanced-folder"
ADVANCED_RESET: Final = "advanced-reset"
ADVANCED_MATCH: Final = "advanced-match"
ADVANCED_SORT: Final = "advanced-sort"
ADVANCED_PERIOD: Final = "advanced-period"
ADVANCED_FROM: Final = "advanced-from"
ADVANCED_TO: Final = "advanced-to"
ADVANCED_PDF: Final = "advanced-pdf"
ADVANCED_WORD: Final = "advanced-word"
TYPE_CHIP_ALL: Final = "type-chip-all"
TYPE_CHIP_PDF: Final = "type-chip-pdf"
TYPE_CHIP_WORD: Final = "type-chip-word"
TYPE_CHIP_EXCEL: Final = "type-chip-excel"
FOLDER_PANE: Final = "folder-pane"
FOLDER_PANE_TOGGLE: Final = "folder-pane-toggle"

# --- results header and the six row actions -------------------------------------------------
RESULTS_MENU: Final = "results-menu"
ACTION_SAVE_SEARCH: Final = "action-save-search"
ACTION_EXPORT_EXCEL: Final = "action-export-excel"
RESULT_OPEN_AT_PAGE: Final = "result-open-at-page"
RESULT_SHOW_IN_FOLDER: Final = "result-show-in-folder"
RESULT_COPY_PATH: Final = "result-copy-path"
RESULT_COPY_TEXT: Final = "result-copy-text"
RESULT_PRINT: Final = "result-print"
RESULT_MAKE_COPY: Final = "result-make-copy"

# --- preview toolbar: navigation and the primary actions ------------------------------------
PREVIEW_PREV_PAGE: Final = "preview-prev-page"
PREVIEW_NEXT_PAGE: Final = "preview-next-page"
PREVIEW_PREV_MATCH: Final = "preview-prev-match"
PREVIEW_NEXT_MATCH: Final = "preview-next-match"
PREVIEW_OPEN_PAGE: Final = "preview-open-page"
PREVIEW_OPEN_FOLDER: Final = "preview-open-folder"
PREVIEW_COPY_TEXT: Final = "preview-copy-text"
PREVIEW_MORE: Final = "preview-more"
# The toolbar buttons in the order the toolbar keeps them (previous page ... more).
PREVIEW_BUTTON_NAMES: Final[tuple[str, ...]] = (
    PREVIEW_PREV_PAGE,
    PREVIEW_NEXT_PAGE,
    PREVIEW_PREV_MATCH,
    PREVIEW_NEXT_MATCH,
    PREVIEW_OPEN_PAGE,
    PREVIEW_OPEN_FOLDER,
    PREVIEW_COPY_TEXT,
    PREVIEW_MORE,
)

# --- banner and footer ----------------------------------------------------------------------
INCOMPLETE_BANNER: Final = "incomplete-banner"
BANNER_DISMISS: Final = "banner-dismiss"
STATUS_SENTENCE: Final = "status-sentence"
FOOTER_PAUSE: Final = "footer-pause"
FOOTER_MENU: Final = "footer-menu"
FOOTER_UPDATE_NOW: Final = "footer-update-now"
ABOUT_LINK: Final = "about-link"

# --- overview: cards, history, problems, night summary --------------------------------------
OVERVIEW_OPEN_SETTINGS: Final = "overview-open-settings"
OVERVIEW_VIEW_LOG: Final = "overview-view-log"
HISTORY_CARD: Final = "history-card"
FOLDER_CARD: Final = "folder-card"
FOLDER_ADD: Final = "folder-add"
FOLDER_RESCAN: Final = "folder-rescan"
FOLDER_MORE: Final = "folder-more"
FOLDER_EXTRACT_ARCHIVES: Final = "folder-extract-archives"
FOLDER_OPEN: Final = "folder-open"
FOLDER_REMOVE: Final = "folder-remove"
OCR_CARD: Final = "ocr-card"
OCR_PAUSE: Final = "ocr-pause"
ATTENTION_CARD: Final = "attention-card"
PROBLEM_RETRY_ALL: Final = "problem-retry-all"
PROBLEM_RETRY: Final = "problem-retry"
PROBLEM_OPEN_FOLDER: Final = "problem-open-folder"
NIGHT_SUMMARY: Final = "night-summary"

# --- settings tab: sections, Save and Revert, controls --------------------------------------
SETTINGS_SAVE: Final = "settings-save"
SETTINGS_REVERT: Final = "settings-revert"
SETTINGS_SECTION_NAMES: Final[dict[str, str]] = {
    "general": "settings-section-general",
    "folders": "settings-section-folders",
    "scans": "settings-section-scans",
    "agents": "settings-section-agents",
    "it": "settings-section-it",
}
SETTINGS_LANGUAGE: Final = "settings-language"
SETTINGS_THEME: Final = "settings-theme"
SETTINGS_NOTIFICATIONS: Final = "settings-notifications"
SETTINGS_HOTKEY: Final = "settings-hotkey"
SETTINGS_HOTKEY_CLEAR: Final = "settings-hotkey-clear"
SETTINGS_FOLDER_ADD: Final = "settings-folder-add"
SETTINGS_FOLDER_REMOVE: Final = "settings-folder-remove"
SETTINGS_SKIP_ADD: Final = "settings-skip-add"
SETTINGS_SKIP_REMOVE: Final = "settings-skip-remove"
SETTINGS_STARTUP_CHECK: Final = "settings-startup-check"
SETTINGS_WATCH: Final = "settings-watch"
SETTINGS_NIGHTLY: Final = "settings-nightly"
SETTINGS_NIGHTLY_TIME: Final = "settings-nightly-time"
SETTINGS_AUTO_PAUSE: Final = "settings-auto-pause"
SETTINGS_OCR_MODE: Final = "settings-ocr-mode"
SETTINGS_QUALITY: Final = "settings-quality"
SETTINGS_WORKERS: Final = "settings-workers"
IT_COPY_EXAMPLES: Final = "it-copy-examples"
IT_OPEN_LOGS: Final = "it-open-logs"
IT_SAVE_LOGS: Final = "it-save-logs"
IT_REBUILD_INDEX: Final = "it-rebuild-index"
IT_DELETE_INDEX: Final = "it-delete-index"

# --- AI apps: banner, connect, activity, one card per app -----------------------------------
AGENT_BANNER: Final = "agent-banner"
AGENT_BANNER_TOGGLE: Final = "agent-banner-toggle"
AGENTS_CONNECT: Final = "agents-connect"
AGENTS_ACTIVITY: Final = "agents-activity"
AGENT_CARD: Final = "agent-card"
AGENT_SWITCH_DETAILS: Final = "agent-switch-details"
AGENT_SWITCH_TEXT: Final = "agent-switch-text"
AGENT_REVOKE: Final = "agent-revoke"

# --- first-run wizard, archives dialog, tray menu -------------------------------------------
FIRST_RUN_WIZARD: Final = "first-run-wizard"
WIZARD_STEP_LANGUAGE: Final = "wizard-step-language"
WIZARD_STEP_FOLDERS: Final = "wizard-step-folders"
WIZARD_STEP_START: Final = "wizard-step-start"
WIZARD_FOLDER_ADD: Final = "wizard-folder-add"
WIZARD_LANGUAGE_CARD_NAMES: Final[dict[str, str]] = {
    "vi": "wizard-language-vi",
    "en": "wizard-language-en",
}
ARCHIVES_DIALOG: Final = "archives-dialog"
ARCHIVES_EXTRACT: Final = "archives-extract"
ARCHIVES_STOP: Final = "archives-stop"
TRAY_ACTION_NAMES: Final[dict[str, str]] = {
    "open": "tray-open",
    "pause": "tray-pause",
    "update": "tray-update",
    "quit": "tray-quit",
    "quit_stop": "tray-quit-stop",
}

# --- invoices tab and the log window --------------------------------------------------------
INVOICE_EXPORT: Final = "invoice-export"
INVOICE_PROBLEMS_ONLY: Final = "invoice-problems-only"
INVOICE_MORE_FILTERS: Final = "invoice-more-filters"
INVOICE_RESET: Final = "invoice-reset"
INVOICE_PREV: Final = "invoice-prev"
INVOICE_NEXT: Final = "invoice-next"
# The filters of the list (M15-T36): the check box beside the problems, the three source boxes.
INVOICE_NEEDS_CHECKING: Final = "invoice-needs-checking"
INVOICE_SOURCE_XML: Final = "invoice-source-xml"
INVOICE_SOURCE_PDF: Final = "invoice-source-pdf"
INVOICE_SOURCE_SCAN: Final = "invoice-source-scan"
# The detail of a PDF or scan record (M15-T36): its header, its fields and its answers.
INVOICE_OPEN_FILE: Final = "invoice-open-file"
INVOICE_SHOW_FOLDER: Final = "invoice-show-folder"
INVOICE_RECORD_FIELDS: Final = "invoice-record-fields"
INVOICE_RECORD_CONFIRM: Final = "invoice-record-confirm"
INVOICE_RECORD_CORRECT: Final = "invoice-record-correct"
INVOICE_RECORD_REJECT: Final = "invoice-record-reject"
INVOICE_RECORD_UNDO: Final = "invoice-record-undo"
INVOICE_RECORD_CORRECTION: Final = "invoice-record-correction"
INVOICE_PASSAGE_PANE: Final = "invoice-passage-pane"

# --- the Invoices tab's switch to the Contracts screen (M15-T23) ----------------------------
DOCUMENT_SWITCH: Final = "document-switch"
DOCUMENT_SWITCH_INVOICES: Final = "document-switch-invoices"
DOCUMENT_SWITCH_CONTRACTS: Final = "document-switch-contracts"
CONTRACT_TABLE: Final = "ContractTable"
CONTRACT_EXPORT: Final = "contract-export"
CONTRACT_FILTER_PARTY: Final = "contract-filter-party"
CONTRACT_FILTER_TAX_CODE: Final = "contract-filter-tax-code"
CONTRACT_NEEDS_CHECKING: Final = "contract-needs-checking"
CONTRACT_MORE_FILTERS: Final = "contract-more-filters"
CONTRACT_RESET: Final = "contract-reset"
CONTRACT_PREV: Final = "contract-prev"
CONTRACT_NEXT: Final = "contract-next"
CONTRACT_OPEN_FILE: Final = "contract-open-file"
CONTRACT_SHOW_FOLDER: Final = "contract-show-folder"
CONTRACT_FIELDS: Final = "contract-fields"
CONTRACT_CONFIRM: Final = "contract-confirm"
CONTRACT_CORRECT: Final = "contract-correct"
CONTRACT_REJECT: Final = "contract-reject"
CONTRACT_UNDO: Final = "contract-undo"
CONTRACT_CORRECTION: Final = "contract-correction"
PASSAGE_PANE: Final = "passage-pane"
LOG_WINDOW: Final = "log-window"
LOG_COPY: Final = "log-copy"
LOG_OPEN_FOLDER: Final = "log-open-folder"
LOG_SAVE: Final = "log-save"


def named[Widget: QObject](widget: Widget, name: str) -> Widget:
    """Set the object name of ``widget`` and return it, so a constructor can be wrapped."""
    widget.setObjectName(name)
    return widget
