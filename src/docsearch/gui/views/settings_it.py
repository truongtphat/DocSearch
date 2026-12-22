"""The "Dành cho bộ phận IT" section of the settings (M14-T16): for the people who support the app.

The command-line examples (read-only, selectable, with Copy), the log folder
(Open), Save logs for support (the existing dialog), the memory and processor lines, and Rebuild
index / Delete index with their confirmations. The memory and processor figures are read every two
seconds only while this section is shown (M10-T07). No file is read on the UI thread here.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QGuiApplication, QHideEvent, QShowEvent
from PySide6.QtWidgets import QLabel, QMessageBox, QPushButton, QWidget

from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import (
    IT_COPY_EXAMPLES,
    IT_DELETE_INDEX,
    IT_OPEN_LOGS,
    IT_REBUILD_INDEX,
    IT_SAVE_LOGS,
    named,
)
from docsearch.gui.viewmodels.activity_vm import ActivityViewModel, resource_lines
from docsearch.gui.viewmodels.log_vm import LogViewModel
from docsearch.gui.viewmodels.settings_maintenance import describe_estimate
from docsearch.gui.viewmodels.settings_vm import SettingsViewModel
from docsearch.gui.views.settings_sections import (
    SettingsSection,
    ShowMessage,
    button_row,
)
from docsearch.services.maintenance import RebuildEstimate

# Memory and processor figures are read every two seconds while the section is shown (M10-T07).
RESOURCE_REFRESH_MS = 2000
SELECTABLE = (
    Qt.TextInteractionFlag.TextSelectableByMouse | Qt.TextInteractionFlag.TextSelectableByKeyboard
)
COMMAND_EXAMPLES = (
    "docsearch-cli status",
    "docsearch-cli index",
    'docsearch-cli search "..."',
    "docsearch-cli logs --level error",
)


@dataclass(frozen=True, slots=True)
class ItSources:
    """What the IT section shows and calls; each part is optional (no log, no resources)."""

    activity: ActivityViewModel | None = None
    log: LogViewModel | None = None
    on_save_logs: Callable[[], None] | None = None


class ITSection(SettingsSection):
    """Command-line examples, logs, resources and the index maintenance."""

    def __init__(
        self,
        vm: SettingsViewModel,
        catalog: Catalog,
        parent: QWidget | None = None,
        *,
        show: ShowMessage,
        sources: ItSources,
    ) -> None:
        super().__init__(catalog, parent)
        self._vm = vm
        self._show = show
        self._activity = sources.activity
        self._log = sources.log
        self._on_save_logs = sources.on_save_logs
        self._resource_timer = QTimer(self)
        self._resource_timer.setInterval(RESOURCE_REFRESH_MS)
        self._resource_timer.timeout.connect(self._refresh_resources)
        self._build_commands_card()
        self._build_logs_card()
        self._build_resources_card()
        self._build_index_card()
        self.finish_groups()
        self._unsubscribe: Callable[[], None] | None = None
        if self._activity is not None:
            self._unsubscribe = self._activity.subscribe_resources(self._redraw_resources)
        self._show_folder()

    # --- building -----------------------------------------------------------------------
    def _build_commands_card(self) -> None:
        self._commands = QLabel("\n".join(COMMAND_EXAMPLES), self)
        self._commands.setTextInteractionFlags(SELECTABLE)
        self._copy = named(QPushButton(self), IT_COPY_EXAMPLES)
        self._copy.clicked.connect(self._on_copy)
        self.add_group(
            "settings.group_it_commands",
            (self._commands, button_row(self._copy)),
        )

    def _build_logs_card(self) -> None:
        self._folder_title = QLabel(self)
        self._folder = QLabel(self)
        self._folder.setWordWrap(True)
        self._folder.setTextInteractionFlags(SELECTABLE)
        self._open_folder = named(QPushButton(self), IT_OPEN_LOGS)
        self._open_folder.clicked.connect(self._on_open_folder)
        self._save_logs = named(QPushButton(self), IT_SAVE_LOGS)
        self._save_logs.clicked.connect(self._on_save_logs_clicked)
        self._save_logs.setVisible(self._on_save_logs is not None)
        self.add_group(
            "settings.group_it_logs",
            (
                self._folder_title,
                self._folder,
                button_row(self._open_folder),
                button_row(self._save_logs),
            ),
        )

    def _build_resources_card(self) -> None:
        shows = self._activity is not None and self._activity.shows_resources
        self._app_use = QLabel(self)
        self._app_use.setWordWrap(True)
        self._app_use.setVisible(shows)
        self._machine_use = QLabel(self)
        self._machine_use.setWordWrap(True)
        self._machine_use.setVisible(shows)
        self.add_group("settings.group_it_resources", (self._app_use, self._machine_use))

    def _build_index_card(self) -> None:
        self._rebuild = named(QPushButton(self), IT_REBUILD_INDEX)
        self._delete = named(QPushButton(self), IT_DELETE_INDEX)
        self._rebuild.clicked.connect(self._on_rebuild)
        self._delete.clicked.connect(self._on_delete)
        self.add_group("settings.group_it_index", (button_row(self._rebuild, self._delete),))

    # --- texts and values ----------------------------------------------------------------
    def apply_texts(self) -> None:
        """Set every text of the section from the catalog (values are not touched)."""
        self.apply_card_titles()
        self._copy.setText(self._catalog.t("settings.it_copy"))
        self._folder_title.setText(self._catalog.t("settings.log_folder"))
        self._open_folder.setText(self._catalog.t("log.open_folder"))
        self._save_logs.setText(self._catalog.t("log.save"))
        self._rebuild.setText(self._catalog.t("settings.rebuild"))
        self._delete.setText(self._catalog.t("settings.delete"))
        self._redraw_resources()

    def _show_folder(self) -> None:
        """The log folder as text; the row is hidden when the app has no log."""
        folder = None if self._log is None else self._log.folder
        self._folder.setText("" if folder is None else str(folder))
        for widget in (self._folder_title, self._folder, self._open_folder):
            widget.setVisible(self._log is not None)

    # --- showing: the figures are read only while the section is visible ----------------
    def showEvent(self, event: QShowEvent) -> None:  # noqa: N802 - Qt name
        """Start reading the memory and processor figures, now and every two seconds."""
        super().showEvent(event)
        if self._activity is not None:
            self._resource_timer.start()
            self._activity.refresh_resources()

    def hideEvent(self, event: QHideEvent) -> None:  # noqa: N802 - Qt name
        """Stop reading while the section is hidden."""
        self._resource_timer.stop()
        super().hideEvent(event)

    def dispose(self) -> None:
        """Stop the timer and listening to the figures; the settings are closing."""
        self._resource_timer.stop()
        if self._unsubscribe is not None:
            self._unsubscribe()
            self._unsubscribe = None

    def _refresh_resources(self) -> None:
        if self._activity is not None:
            self._activity.refresh_resources()

    def resource_texts(self) -> tuple[str, str]:
        """The two lines of the memory and processor figures as shown."""
        return self._app_use.text(), self._machine_use.text()

    def _redraw_resources(self) -> None:
        if self._activity is None:
            return
        app, machine = resource_lines(self._activity.resources, self._catalog)
        self._app_use.setText(app)
        self._machine_use.setText(machine)

    # --- handlers ------------------------------------------------------------------------
    def _on_copy(self) -> None:
        QGuiApplication.clipboard().setText("\n".join(COMMAND_EXAMPLES))

    def _on_open_folder(self) -> None:
        if self._log is not None:
            self._log.open_log_folder()

    def _on_save_logs_clicked(self) -> None:
        if self._on_save_logs is not None:
            self._on_save_logs()

    def _on_rebuild(self) -> None:
        self._vm.request_estimate(self._confirm_rebuild)

    def _confirm_rebuild(self, estimate: RebuildEstimate | None) -> None:
        text = self._catalog.t(
            "rebuild.confirm_text", estimate=describe_estimate(estimate, self._catalog)
        )
        answer = QMessageBox.question(
            self,
            self._catalog.t("rebuild.confirm_title"),
            text,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self._vm.start_rebuild(self._after_maintenance("rebuild.done", "rebuild.failed"))

    def _on_delete(self) -> None:
        answer = QMessageBox.question(
            self,
            self._catalog.t("delete.confirm_title"),
            self._catalog.t("delete.confirm_text"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self._vm.start_delete(self._after_maintenance("delete.done", "delete.failed"))

    def _after_maintenance(self, done_key: str, failed_key: str) -> Callable[[bool], None]:
        def show_result(ok: bool) -> None:
            self._show(done_key if ok else failed_key)

        return show_result
