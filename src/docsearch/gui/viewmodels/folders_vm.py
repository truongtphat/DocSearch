"""The watched folders of the Overview (M14-T14): the rows and the folder actions. No Qt.

Add and Remove go through a fresh :class:`SettingsViewModel` (the container's factory): the
folder is added or removed there, then ``apply`` saves and restarts the indexer, so the overlap
rules and the save are the ones of the Settings tab. Nothing is copied from the page.

The rows are read on the runner (a worker thread in the app): reading a folder can hang on a
network drive. The rows are read when the page is shown, after a folder action, and when the last
pass changed (``last_run``); not every second.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from docsearch.common.errors import DocSearchError
from docsearch.common.observable import Observable
from docsearch.config.settings import Settings
from docsearch.domain.models import RunSummary
from docsearch.domain.status import FolderStatus
from docsearch.gui.viewmodels.background import Runner, guarded, run_now
from docsearch.gui.viewmodels.settings_vm import SettingsViewModel
from docsearch.gui.viewmodels.shell_vm import ShellState
from docsearch.services.opening import FileMovedError

ERROR_ACTION = "error.action"
ERROR_MOVED = "error.moved"


class FolderReader(Protocol):
    """The part of ``StatusService`` the folder rows use."""

    def folders(self, roots: Sequence[Path]) -> tuple[FolderStatus, ...]:
        """One row per folder, in the order of ``roots``."""
        ...


class FolderOpener(Protocol):
    """The part of ``OpenService`` the folder actions use."""

    def open_folder(self, path: Path) -> None:
        """Open the folder in Explorer; raises ``FileMovedError`` when it is gone."""
        ...


class ScanNow(Protocol):
    """The shell's "Update now" (a pass covers all folders)."""

    def update_now(self) -> None:
        """Start a pass now."""
        ...


class ShellSource(Protocol):
    """The part of ``ShellViewModel`` the rows follow: its state and its change events."""

    def subscribe(self, callback: Callable[[ShellState], None]) -> Callable[[], None]:
        """Call ``callback`` after every shell read; returns an unsubscribe function."""
        ...


@dataclass(frozen=True, slots=True)
class FolderSnapshot:
    """One read: the rows, and the display names of the folders (``folder_names``)."""

    rows: tuple[FolderStatus, ...]
    names: dict[str, str]


@dataclass(frozen=True, slots=True)
class FolderChange:
    """The outcome of an add or a remove: the catalog key of a refusal (``None`` when done)."""

    error: str | None
    saved: bool = False


def _ignore(_result: object) -> None:
    """Result nothing waits for."""


def _open_error(opener: FolderOpener, path: Path) -> str | None:
    """Open ``path``; the catalog key of the failure, or ``None`` when it opened."""
    try:
        opener.open_folder(path)
    except FileMovedError:
        return ERROR_MOVED
    except (DocSearchError, OSError):
        return ERROR_ACTION
    return None


class FoldersViewModel:
    """The rows of the watched folders and the actions on them."""

    def __init__(
        self,
        *,
        reader: FolderReader,
        opener: FolderOpener,
        scan: ScanNow,
        settings: Callable[[], SettingsViewModel],
        load: Callable[[], Settings],
        shell: ShellSource,
        runner: Runner = run_now,
    ) -> None:
        self._reader = reader
        self._opener = opener
        self._scan = scan
        self._settings = settings
        self._load = load
        self._runner = runner
        self._rows: tuple[FolderStatus, ...] = ()
        self._names: dict[str, str] = {}
        self._last_run: RunSummary | None = None
        self._changed: Observable[None] = Observable()
        # The shell lives as long as the app, so the subscription is never removed.
        shell.subscribe(self._on_shell)

    @property
    def rows(self) -> tuple[FolderStatus, ...]:
        """The rows as of the last read."""
        return self._rows

    def name_of(self, path: Path) -> str | None:
        """The display name the Settings tab gave ``path``, or ``None`` when it has none."""
        return self._names.get(str(path))

    def subscribe(self, callback: Callable[[], None]) -> Callable[[], None]:
        """Call ``callback`` when the rows were read again; returns an unsubscribe function."""
        return self._changed.subscribe(lambda _none: callback())

    def refresh(self) -> None:
        """Read the rows on the runner; a failed read keeps the rows shown."""
        self._runner(lambda: guarded(self._read), self._apply)

    def add(self, path: Path, done: Callable[[str | None], None] = _ignore) -> None:
        """Add ``path`` to the folders searched; ``done`` gets the refusal key or ``None``."""
        self._change(lambda vm: vm.add_root(path), done)

    def remove(self, path: Path, done: Callable[[str | None], None] = _ignore) -> None:
        """Stop watching ``path``; it deletes no file. ``done`` gets the error key or ``None``."""

        def edit(vm: SettingsViewModel) -> str | None:
            vm.remove_root(path)
            return None

        self._change(edit, done)

    def open(self, path: Path, done: Callable[[str | None], None] = _ignore) -> None:
        """Open ``path`` in Explorer; ``done`` gets the error key or ``None``."""
        self._runner(lambda: _open_error(self._opener, path), done)

    def rescan(self) -> None:
        """Start a pass over all folders (the shell's Update now)."""
        self._scan.update_now()

    def _read(self) -> FolderSnapshot:
        """Runs on the worker: the config as it is now, then the rows of its folders."""
        settings = self._load()
        rows = self._reader.folders(settings.roots)
        return FolderSnapshot(rows=rows, names=dict(settings.folder_names))

    def _apply(self, snapshot: FolderSnapshot | None) -> None:
        if snapshot is None:
            return
        self._rows = snapshot.rows
        self._names = snapshot.names
        self._changed.notify(None)

    def _on_shell(self, state: ShellState) -> None:
        if state.status.last_run != self._last_run:
            self._last_run = state.status.last_run
            self.refresh()

    # --- folder changes through the Settings path -----------------------------------------
    def _change(
        self,
        edit: Callable[[SettingsViewModel], str | None],
        done: Callable[[str | None], None],
    ) -> None:
        """Edit and apply at once on the calling (UI) thread, as the Settings tab does.

        ``apply`` may change the language and hands the indexer restart to a runner; both belong
        to the UI thread. Two quick changes also cannot overwrite each other this way.
        """
        result = guarded(lambda: self._edit_and_apply(edit))
        if result is None:
            done(ERROR_ACTION)
            return
        if result.saved:
            self.refresh()
        done(result.error)

    def _edit_and_apply(self, edit: Callable[[SettingsViewModel], str | None]) -> FolderChange:
        vm = self._settings()
        problem = edit(vm)
        if problem is not None:
            return FolderChange(error=problem)
        outcome = vm.apply()
        return FolderChange(
            error=outcome.error,
            saved=outcome.error is None and bool(outcome.changed),
        )
