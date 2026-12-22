"""Context menu, double-click and the export action of the result list (M5-T05).

The main window hands its list to :class:`ResultActionsView`, which keeps the menu wiring out of
the window. A double-click or Enter on a row opens it at its page. The context menu holds the
actions of :class:`docsearch.gui.actions.ResultActions`. The export action ("Export to Excel")
asks for a file name and then writes the shown results; the search page shows it as a button.
Action outcomes are shown here: an error in a message box, a success in the status bar. The texts
come from the catalog.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QModelIndex, QObject, QPoint, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QFileDialog,
    QListView,
    QMainWindow,
    QMenu,
    QMessageBox,
)

from docsearch.gui.actions import ActionsViewModel, ResultActions
from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import ACTION_EXPORT_EXCEL
from docsearch.gui.widgets.result_list import ResultListModel

EXPORT_FILE_NAME = "docsearch-results.xlsx"
XLSX_SUFFIX = ".xlsx"
NOTICE_MS = 5000


class ResultActionsView(QObject):
    """Wires the result actions to the list, the context menu, export and the feedback."""

    def __init__(
        self,
        window: QMainWindow,
        view: QListView,
        model: ResultListModel,
        actions: ActionsViewModel,
        catalog: Catalog,
    ) -> None:
        super().__init__(window)
        self._window = window
        self._view = view
        self._model = model
        self._actions = actions
        self._catalog = catalog
        self._ui = ResultActions(actions, catalog, self, named=True)
        self._menu = self._build_menu(view)
        self._export = QAction(self._catalog.t("action.export"), self)
        self._export.setObjectName(ACTION_EXPORT_EXCEL)
        self._export.triggered.connect(lambda _checked=False: self._export_results())
        view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        view.customContextMenuRequested.connect(self._show_menu)
        view.activated.connect(self._open_row)
        catalog.subscribe(self._retext_export)
        self._unsubscribe = actions.subscribe(self._show_feedback)

    @property
    def export_action(self) -> QAction:
        """The "Export to Excel" action; the search page shows it as a button."""
        return self._export

    def dispose(self) -> None:
        """Stop listening to the action view model (the window is closing)."""
        self._unsubscribe()

    # --- building --------------------------------------------------------------------------
    def _build_menu(self, view: QListView) -> QMenu:
        menu = QMenu(view)
        ui = self._ui
        for action in (ui.open_page, ui.show_folder):
            menu.addAction(action)
        menu.addSeparator()
        for action in (ui.copy_path, ui.copy_text):
            menu.addAction(action)
        menu.addSeparator()
        for action in (ui.print_file, ui.searchable_copy):
            menu.addAction(action)
        return menu

    def _retext_export(self) -> None:
        self._export.setText(self._catalog.t("action.export"))

    # --- user input ------------------------------------------------------------------------
    def _show_menu(self, pos: QPoint) -> None:
        """Show the actions for the row under the mouse; nothing on an empty spot."""
        index = self._view.indexAt(pos)
        hit = self._model.hit_at(index.row()) if index.isValid() else None
        if hit is None:
            return
        self._ui.choose(hit)
        self._menu.exec(self._view.viewport().mapToGlobal(pos))

    def _open_row(self, index: QModelIndex) -> None:
        hit = self._model.hit_at(index.row())
        if hit is not None:
            self._actions.open_at_page(hit)

    def _export_results(self) -> None:
        """Ask for a file name, then export the shown results to it."""
        chosen, _selected_filter = QFileDialog.getSaveFileName(
            self._window,
            self._catalog.t("export.dialog_title"),
            EXPORT_FILE_NAME,
            self._catalog.t("export.filter"),
        )
        if not chosen:
            return
        target = Path(chosen)
        if target.suffix.lower() != XLSX_SUFFIX:
            target = target.with_name(target.name + XLSX_SUFFIX)
        # The file dialog has already asked before replacing an existing file.
        self._actions.export(target, overwrite=True)

    # --- feedback --------------------------------------------------------------------------
    def _show_feedback(self) -> None:
        """An error is shown in a message box; a success in the status bar."""
        error = self._actions.error
        if error is not None:
            QMessageBox.warning(self._window, self._catalog.t("app.title"), self._catalog.t(error))
            return
        notice = self._actions.notice
        if notice is not None:
            text = self._catalog.t(notice.key, count=notice.count)
            self._window.statusBar().showMessage(text, NOTICE_MS)
