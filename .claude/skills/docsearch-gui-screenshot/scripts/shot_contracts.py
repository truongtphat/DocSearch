"""The Contracts pictures (M15-T23, M15-T26): the list, a contract with a field chosen and its page
beside it, the correction line, and a Word contract whose page is shown as text.

Moved out of ``shot_capture.py`` (M15-T26) to keep both modules short. Each capture drives the
window the way a user does: the switch of the Invoices tab, a row of the table, a click on a field,
the E key. The page beside the list is the passage pane; ``settle`` waits for its load. No text of
the documents is printed: a picture that cannot be taken prints ``NO-RESULT`` and its name.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget
from shot_base import (
    CONTRACT_CORRECTION_SCREEN,
    CONTRACT_DETAIL_SCREEN,
    CONTRACT_WORD_SCREEN,
    CONTRACTS_SCREEN,
    ShotSet,
)
from shot_capture import _save_grab, settle

from docsearch.common.errors import DocSearchError
from docsearch.gui.container import GuiContainer
from docsearch.gui.object_names import CONTRACT_FIELDS
from docsearch.gui.views.contract_field_rows import FieldRow
from docsearch.gui.views.contract_table import TO_CHECK_COLUMN
from docsearch.gui.views.contracts_page import ContractsPage
from docsearch.gui.views.documents_page import SHOW_CONTRACTS, DocumentsPage
from docsearch.gui.views.main_window import TAB_INVOICES, MainWindow
from docsearch.services.preview_layout import WordLayout

CHECK_STATE_KEY = "contracts.state_check"  # the state of a field that a person has to check


def pick_index(state_keys: Sequence[str]) -> int | None:
    """The position of the first field whose state is "to check", or None when there is none."""
    return next((index for index, key in enumerate(state_keys) if key == CHECK_STATE_KEY), None)


def _contracts_page(window: MainWindow) -> ContractsPage:
    """The Contracts list, chosen with the switch of the Invoices tab; raises without one."""
    documents = window.findChild(DocumentsPage)
    if documents is None or documents.contracts is None:
        raise DocSearchError("the window has no contracts page")
    window.show_tab(TAB_INVOICES)
    documents.show_list(SHOW_CONTRACTS)
    return documents.contracts


def _capture_contracts(app: QApplication, window: MainWindow, shots: ShotSet) -> bool:
    """The Contracts list from the switch, as ``<lang>-contracts.png``."""
    name = shots.name(CONTRACTS_SCREEN)
    _contracts_page(window)
    settle(app)
    return _save_grab(app, window, shots.out, name)


def _capture_contract_detail(app: QApplication, window: MainWindow, shots: ShotSet) -> bool:
    """A contract with its field to check chosen, its page beside it: ``<lang>-contracts-detail``.

    The row comes from the list's own model (its "To check" column) and the selection goes through
    the table, so the detail loads the way it does for a user. The field is chosen by a click.
    """
    name = shots.name(CONTRACT_DETAIL_SCREEN)
    page = _contracts_page(window)
    settle(app)
    row = _row_to_check(page)
    if row is None or not _open_and_choose(app, page, row):
        print(f"NO-RESULT {name}")
        return False
    settle(app)
    return _save_grab(app, window, shots.out, name)


def _capture_contract_correction(app: QApplication, window: MainWindow, shots: ShotSet) -> bool:
    """The field to check chosen by a click, correction open: ``<lang>-contracts-correction``.

    The line is opened with the E key on the field list, as a user would do it.
    """
    name = shots.name(CONTRACT_CORRECTION_SCREEN)
    page = _contracts_page(window)
    settle(app)
    row = _row_to_check(page)
    if row is None or not _open_and_choose(app, page, row):
        print(f"NO-RESULT {name}")
        return False
    field_list = page.detail.findChild(QWidget, CONTRACT_FIELDS)
    if field_list is None:
        raise DocSearchError("the contract detail has no field list")
    QTest.keyClick(field_list, Qt.Key.Key_E)
    settle(app)
    return _save_grab(app, window, shots.out, name)


def _capture_contract_word(
    app: QApplication, window: MainWindow, gui: GuiContainer, shots: ShotSet
) -> bool:
    """A contract of a Word file whose page is shown as text: ``<lang>-contracts-word``.

    Each row is tried in turn; the first one whose chosen field is shown as text is pictured. A
    Word file that Word lays out shows its page instead, so no row may qualify.
    """
    name = shots.name(CONTRACT_WORD_SCREEN)
    page = _contracts_page(window)
    settle(app)
    with _word_layout_unavailable():
        for row in range(page.table.model().rowCount()):
            if not _open_and_choose(app, page, row):
                continue
            if _shows_text(gui):
                settle(app)
                return _save_grab(app, window, shots.out, name)
    print(f"NO-RESULT {name}")
    return False


@contextmanager
def _word_layout_unavailable() -> Iterator[None]:
    """For the length of the picture, Word cannot lay a file out: the preview and the passage show
    the text of a Word file with a note, as they do on a PC without Word. Nothing is saved."""
    failure = DocSearchError("Word cannot lay the file out (picture of the text fallback)")
    with patch.object(WordLayout, "pdf_for", side_effect=failure):
        yield


def _shows_text(gui: GuiContainer) -> bool:
    """True when the passage pane shows a text unit (a Word file without a layout page)."""
    current = gui.passage.current
    return current is not None and current.image_png is None


def _open_and_choose(app: QApplication, page: ContractsPage, row: int) -> bool:
    """Select ``row`` of the list, then choose its field to check by a click; False when the
    contract has no field to choose."""
    page.table.selectRow(row)
    settle(app)
    rows = page.detail.field_rows()
    if not rows:
        return False
    index = pick_index([field_row.field.state_key for field_row in rows])
    target: FieldRow = rows[0 if index is None else index]
    QTest.mouseClick(target, Qt.MouseButton.LeftButton)
    settle(app)
    return True


def _row_to_check(page: ContractsPage) -> int | None:
    """The first row of the list whose "To check" column is not empty."""
    model = page.table.model()
    for row in range(model.rowCount()):
        if model.data(model.index(row, TO_CHECK_COLUMN)):
            return row
    return None
