"""The "Thư mục theo dõi" card of the Overview (M14-T14): the watched folders and their actions.

Each row shows the display name (or the path), the full path in a tooltip, the file count, the last
full check in local time, and "không truy cập được" when the folder is offline. Mở opens the folder
in Explorer. Xóa is a :class:`ConfirmButton`: the second click stops watching the folder; it deletes
no file. The card's buttons only call :class:`FoldersViewModel`; the texts come from the catalog.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QResizeEvent
from PySide6.QtWidgets import (
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMenu,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from docsearch.domain.status import FolderStatus
from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import (
    FOLDER_ADD,
    FOLDER_CARD,
    FOLDER_EXTRACT_ARCHIVES,
    FOLDER_MORE,
    FOLDER_OPEN,
    FOLDER_REMOVE,
    FOLDER_RESCAN,
    named,
)
from docsearch.gui.viewmodels.folders_vm import FoldersViewModel
from docsearch.gui.viewmodels.settings_outcome import RemovalOutcome
from docsearch.gui.widgets.buttons import ActionButton, ConfirmButton, Variant
from docsearch.gui.widgets.card import Card, format_count
from docsearch.gui.widgets.own_mark import mark_own_glyph

MORE_TEXT = "\u22ef"  # the horizontal ellipsis: the card's menu button
TIME_FORMAT = "%d/%m/%Y %H:%M"


class ElidedLabel(QLabel):
    """A label that shows ``full`` cut in the middle to its width; the tooltip is ``full``."""

    def __init__(self, full: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._full = full
        self.setToolTip(full)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self._fit()

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 - Qt name
        super().resizeEvent(event)
        self._fit()

    def _fit(self) -> None:
        self.setText(
            self.fontMetrics().elidedText(self._full, Qt.TextElideMode.ElideMiddle, self.width())
        )


def _choose_folder(parent: QWidget, catalog: Catalog) -> str:
    """The system folder picker; an empty text when it was cancelled."""
    return QFileDialog.getExistingDirectory(parent, catalog.t("settings.choose_title"))


class FolderCard(Card):
    """The watched folders: one row each, Add and Rescan, and the card's ⋯ menu."""

    def __init__(
        self,
        vm: FoldersViewModel,
        catalog: Catalog,
        *,
        on_archives: Callable[[], None] | None = None,
        choose: Callable[[], str] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent=parent)
        self.setObjectName(FOLDER_CARD)
        self._vm = vm
        self._closed = False
        self._catalog = catalog
        self._on_archives = on_archives
        self._choose = choose
        self._rescan = named(ActionButton("", Variant.SECONDARY, parent=self), FOLDER_RESCAN)
        self._rescan.clicked.connect(lambda _checked=False: self._vm.rescan())
        self._more = named(QToolButton(self), FOLDER_MORE)
        self._more.setText(MORE_TEXT)
        self._menu = QMenu(self._more)
        self._archives = self._menu.addAction("")
        self._archives.setObjectName(FOLDER_EXTRACT_ARCHIVES)
        self._archives.triggered.connect(lambda _checked=False: self._open_archives())
        self._more.setMenu(self._menu)
        self._more.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        mark_own_glyph(self._more)
        self._rows = QWidget(self)
        self._rows_layout = QVBoxLayout(self._rows)
        self._rows_layout.setContentsMargins(0, 0, 0, 0)
        self._message = QLabel(self)
        self._message.setWordWrap(True)
        self._message.setProperty("role", "muted")
        self._add = named(ActionButton("", Variant.PRIMARY, parent=self), FOLDER_ADD)
        self._add.clicked.connect(lambda _checked=False: self._add_folder())
        self._build_body()
        self._unsubscribers = [vm.subscribe(self._render), catalog.subscribe(self._apply_texts)]
        self._apply_texts()

    def _build_body(self) -> None:
        self.body().addWidget(self._rows)
        self.body().addWidget(self._message)
        actions = QHBoxLayout()
        actions.addWidget(self._add)
        actions.addWidget(self._rescan)
        actions.addWidget(self._more)
        actions.addStretch(1)
        self.body().addLayout(actions)
        self.body().addStretch(1)

    def dispose(self) -> None:
        """Stop listening to the view model and the catalog; the page is closing."""
        self._closed = True
        for unsubscribe in self._unsubscribers:
            unsubscribe()

    # --- drawing -------------------------------------------------------------------------------
    def _apply_texts(self) -> None:
        t = self._catalog.t
        self.set_title(t("overview.folders_card"))
        self._rescan.setText(t("overview.folders_rescan"))
        self._archives.setText(t("overview.extract_archives"))
        self._add.setText(t("folders.add"))
        self._render()

    def _render(self) -> None:
        _clear(self._rows_layout)
        if not self._vm.rows:
            self._rows_layout.addWidget(QLabel(self._catalog.t("folders.none"), self._rows))
            return
        for status in self._vm.rows:
            self._rows_layout.addWidget(self._row(status))

    def _row(self, status: FolderStatus) -> QWidget:
        t = self._catalog.t
        row = QWidget(self._rows)
        grid = QGridLayout(row)
        grid.setColumnStretch(0, 1)
        full = str(status.path)
        name = self._vm.name_of(status.path)
        if name is None:
            grid.addWidget(ElidedLabel(full, row), 0, 0)
        else:
            title = QLabel(name, row)
            title.setToolTip(full)
            grid.addWidget(title, 0, 0)
            grid.addWidget(ElidedLabel(full, row), 1, 0)
        grid.addWidget(_muted(self._details(status), row), 2, 0)
        open_button = named(
            ActionButton(t("folders.open"), Variant.SECONDARY, parent=row), FOLDER_OPEN
        )
        open_button.clicked.connect(
            lambda _checked=False, p=status.path: self._vm.open(p, self._show)
        )
        remove = ConfirmButton(
            t("folders.remove"),
            confirm_text=t("folders.remove_confirm"),
            tooltip=t("folders.remove_tip"),
            parent=row,
        )
        remove.setObjectName(FOLDER_REMOVE)
        remove.confirmed.connect(lambda p=status.path: self._remove(p))
        grid.addWidget(open_button, 0, 1, 3, 1)
        grid.addWidget(remove, 0, 2, 3, 1)
        return row

    def _details(self, status: FolderStatus) -> str:
        t = self._catalog.t
        parts = [t("folders.files", count=format_count(status.files))]
        if status.last_checked is None:
            parts.append(t("folders.never_checked"))
        else:
            local = status.last_checked.astimezone().strftime(TIME_FORMAT)
            parts.append(t("folders.last_checked", time=local))
        if not status.online:
            parts.append(t("folders.offline"))
        return " · ".join(parts)

    # --- actions -------------------------------------------------------------------------------
    def _show(self, error: str | None) -> None:
        self._message.setText("" if error is None else self._catalog.t(error))

    def _remove(self, path: Path) -> None:
        """Stop watching ``path``; its documents leave the search results (M14-T24)."""
        self._message.setText(self._catalog.t("folders.removing"))
        self._vm.remove(path, self._show_problem, self._show_removed)

    def _show_problem(self, error: str | None) -> None:
        """A refusal replaces the running text; success keeps it until the result comes."""
        if error is not None:
            self._message.setText(self._catalog.t(error))

    def _show_removed(self, outcome: RemovalOutcome) -> None:
        """The result of a removal; nothing is shown on a page that was closed meanwhile."""
        if self._closed:
            return
        if outcome.failed:
            self._message.setText(self._catalog.t("folders.removal_later"))
        elif not outcome.folders:  # nothing left to do: a removal just before took it along
            if self._message.text() == self._catalog.t("folders.removing"):
                self._message.setText("")
        else:
            count = format_count(outcome.files)
            self._message.setText(self._catalog.t("folders.removed", count=count))

    def _add_folder(self) -> None:
        chosen = self._choose() if self._choose is not None else _choose_folder(self, self._catalog)
        if chosen:
            self._vm.add(Path(chosen), self._show)

    def _open_archives(self) -> None:
        if self._on_archives is not None:
            self._on_archives()


def _muted(text: str, parent: QWidget) -> QLabel:
    label = QLabel(text, parent)
    label.setProperty("role", "muted")
    return label


def _clear(layout: QVBoxLayout) -> None:
    """Remove every widget of ``layout``; they are deleted later, after any signal they emit."""
    while layout.count():
        item = layout.takeAt(0)
        widget = None if item is None else item.widget()
        if widget is not None:
            widget.deleteLater()
