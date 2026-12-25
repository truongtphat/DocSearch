"""Constants, names and small data types of the screenshot tool (M14-T20 split).

Shared by ``gui_shots.py`` and the modules beside it: screen identifiers, sizes, timeouts, the
exit codes, the file names of a run and the dataclasses that carry them. No Qt object is made here.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from docsearch.gui.views.main_window import TAB_INVOICES, TAB_OVERVIEW, TAB_SEARCH

ENV_QT_PLATFORM = "QT_QPA_PLATFORM"
ENV_QT_SCALE = "QT_SCALE_FACTOR"  # read by Qt when the QApplication is created (M14-T20)
RENDER_PLATFORM = "windows"  # the offscreen platform has no fonts, so grabs would be empty
REPO = Path(__file__).resolve().parents[4]
DEFAULT_OUT = REPO / "reports" / "screens"
DEFAULT_SIZE = (1366, 768)
SCALES = (100, 125, 150)  # the Windows display scales the screenshots cover (M14-T20)
DEFAULT_SCALE = 100
LANGUAGES = ("vi", "en")
TAB_IDS = (TAB_OVERVIEW, TAB_SEARCH, TAB_INVOICES)
# The five sections of the Settings tab, one picture each in the main window (M14-T16).
SETTINGS_SECTIONS = ("general", "folders", "scans", "agents", "it")
SETTINGS_SCREENS = tuple(f"settings-{section}" for section in SETTINGS_SECTIONS)
WIZARD_SCREENS = ("wizard-language", "wizard-folders", "wizard-start")  # one per page (M14-T18)
DIALOG_IDS = (
    *WIZARD_SCREENS,
    "archives",
    "agent-warning",
    "agent-text-warning",
    "agent-connect",
)
PREVIEW_PDF = "search-preview-pdf"
PREVIEW_WORD = "search-preview-word"
ADVANCED_SCREEN = "search-advanced"  # the search tab with the Advanced panel open (M11-T14)
HISTORY_SCREEN = "search-history"  # the ▾ history menu open on the search tab (M14-T26)
INVOICE_DETAIL_SCREEN = "invoices-detail"  # the first flagged invoice selected (M13-T11)
CONTRACTS_SCREEN = "contracts"  # the Contracts list, from the Invoices tab's switch (M15-T23)
CONTRACT_DETAIL_SCREEN = "contracts-detail"  # a field to check chosen, its page marked (M15-T26)
CONTRACT_CORRECTION_SCREEN = "contracts-correction"  # the same field, correction line open
CONTRACT_WORD_SCREEN = "contracts-word"  # a Word contract whose page is shown as text (M15-T26)
CONTRACT_FOLDER = "contracts"  # fictional contracts, read by the field pass (M15-T23)
CONTRACT_SEED = 15
CONTRACT_PER_FAMILY = 1
INVOICE_FOLDER = "invoices"  # fictional PDF invoices, indexed with the corpus (M15-T36)
INVOICE_SEED = 19
INVOICE_PER_FAMILY = 1
INVOICE_LIST_SCREEN = "invoices-mixed"  # the list of XML, PDF and scan invoices (M15-T36)
INVOICE_RECORD_OPEN_SCREEN = "invoices-record-open"  # a PDF invoice selected, no field chosen
INVOICE_RECORD_SCREEN = "invoices-record"  # a PDF invoice with a field to check, its page beside
INVOICE_RECORD_CORRECTION_SCREEN = "invoices-record-correction"  # the same, correction open
TESSDATA_ENV = "TESSDATA_PREFIX"  # when set, the scanned invoice is made (OCR can read it)
OVERVIEW_LOWER_SCREEN = "overview-lower"  # the Overview scrolled to its last cards (M14-T15)
LOG_WINDOW_SCREEN = (
    "log-window"  # the log window, from the Overview's history card, on a synthetic log (M13-T22)
)
LOG_PID = 4242  # the process of the synthetic log lines (M13-T22)
SCREENS = (
    *TAB_IDS,
    OVERVIEW_LOWER_SCREEN,
    LOG_WINDOW_SCREEN,
    INVOICE_DETAIL_SCREEN,
    CONTRACTS_SCREEN,
    CONTRACT_DETAIL_SCREEN,
    CONTRACT_CORRECTION_SCREEN,
    CONTRACT_WORD_SCREEN,
    INVOICE_LIST_SCREEN,
    INVOICE_RECORD_OPEN_SCREEN,
    INVOICE_RECORD_SCREEN,
    INVOICE_RECORD_CORRECTION_SCREEN,
    *SETTINGS_SCREENS,
    *DIALOG_IDS,
    PREVIEW_PDF,
    PREVIEW_WORD,
    ADVANCED_SCREEN,
    HISTORY_SCREEN,
)
DARK_SUFFIX = "-dark"
PDF_SUFFIX = ".pdf"
DOCX_SUFFIX = ".docx"
WORK_PREFIX = "work-"
SAMPLE_ARCHIVE_FOLDER = "archives"
SAMPLE_ARCHIVE_NAME = "sample-archive.zip"
SAMPLE_ARCHIVE_TEXT = b"Fictional sample text for the archive screen.\n"
DOCUMENT_SUFFIXES = frozenset({PDF_SUFFIX, DOCX_SUFFIX, ".xlsx"})
TEXT_PDF_COUNT = 9
DOCX_COUNT = 3
CORPUS_SEED = 4242
EINVOICE_FOLDER = "einvoices"  # synthetic e-invoices, with a PDF twin for some (M13-T11)
EINVOICE_SEED = 13
SCAN_SEED = 77
SCAN_PROFILE = "clean_300"
CORRUPT_NAME = "corrupt_sample.pdf"
CORRUPT_BYTES = b"This plain text file only has a .pdf name, so it cannot be read.\n"
SETTLE_MS = 10_000
TIMER_WAIT_S = 2.0  # longer than the shell status poll (1 s), so the first poll has run
TICK_S = 0.05
ROW_WAIT_S = 30.0  # the first result page of a search is quick; this is a safety bound
PDF_PREVIEW_WAIT_S = 30.0
# Word may start for the first Word preview (original-layout PDF). A whole run takes about 30 s on
# the developer PC with Word installed, so 90 s is a wide bound.
WORD_PREVIEW_WAIT_S = 90.0
MIN_WORD_CHARS = 4
REMOVE_ATTEMPTS = 10
REMOVE_PAUSE_S = 0.3
# Two fictional agent apps seeded for the AI agents screens (M12-T06): one approved, one waiting.
SHOT_APP = "Example Agent"
SHOT_APP_VERSION = "1.2.0"
SHOT_PENDING_APP = "local-helper"
SHOT_PENDING_VERSION = "0.3"
EXIT_OK = 0
EXIT_FAIL = 1
EXIT_USAGE = 2


@dataclass(frozen=True)
class SampleWords:
    """Words to search for: one from a text PDF, one from a DOCX (never printed)."""

    pdf: str
    docx: str


@dataclass(frozen=True)
class ShotSet:
    """Where the pictures go and how they are named (language and dark colour scheme)."""

    out: Path
    lang: str
    dark: bool
    scale: int = DEFAULT_SCALE

    def name(self, screen: str) -> str:
        """File name of one picture of this run."""
        return shot_name(self.lang, screen, dark=self.dark, scale=self.scale)


@dataclass(frozen=True)
class PreviewShot:
    """One preview picture: the query that finds a file of ``suffix`` and the wait allowed."""

    screen: str
    query: str
    suffix: str
    wait_s: float


def shot_name(lang: str, screen: str, *, dark: bool = False, scale: int = DEFAULT_SCALE) -> str:
    """``<lang>-<screen>.png``; ``-dark`` and a scale other than 100 (``-125``, ``-150``) come
    after the screen, in that order, before the extension (M14-T20)."""
    suffix = DARK_SUFFIX if dark else ""
    scale_part = "" if scale == DEFAULT_SCALE else f"-{scale}"
    return f"{lang}-{screen}{suffix}{scale_part}.png"


def expected_names(lang: str, *, dark: bool = False, scale: int = DEFAULT_SCALE) -> tuple[str, ...]:
    """Every file name one run writes, in the order the run writes them."""
    return tuple(shot_name(lang, screen, dark=dark, scale=scale) for screen in SCREENS)


def scale_factor_text(scale: int) -> str:
    """The value of ``QT_SCALE_FACTOR`` for a display scale in percent: 100 gives ``1``."""
    return f"{scale / 100:g}"
