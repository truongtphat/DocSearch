"""View model of the saved and recent searches (M5-T06). No Qt: the history menu draws its state.

Lists and changes go through :class:`SavedSearchBackend` on the runner, so reads and writes run
off the UI thread; every change is followed by a refresh of both lists. Errors become catalog
keys (``error``), never exceptions. Rerun copies the stored query, mode and filters into the
search view model and runs it there (on the UI thread, as the search window does). When no
index file exists the lists are empty and nothing is opened: the index is never created here.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from docsearch.common.errors import DocSearchError
from docsearch.common.observable import Observable
from docsearch.domain.enums import FileKind
from docsearch.domain.saved_search import SavedSearch, SavedSearchKind
from docsearch.gui.viewmodels.search_options import OptionsState, describe
from docsearch.gui.viewmodels.search_vm import Runner, SearchViewModel
from docsearch.services.saved_searches import (
    EmptyQueryError,
    InvalidNameError,
    SavedSearchBackend,
    SavedSearchNotFoundError,
)

ERROR_NAME = "error.saved_name"
ERROR_EMPTY = "error.saved_empty"
ERROR_MISSING = "error.saved_missing"
ERROR_SAVED = "error.saved"

_FILE_KIND_NAMES: frozenset[str] = frozenset(kind.value for kind in FileKind)


@dataclass(frozen=True, slots=True)
class _Lists:
    """What one refresh read: both lists, or an error key with empty lists."""

    recent: tuple[SavedSearch, ...]
    saved: tuple[SavedSearch, ...]
    error: str | None = None


class SavedSearchesViewModel:
    """Recent and saved searches, with rename, delete and rerun. Notifies after each change."""

    def __init__(
        self,
        *,
        service: SavedSearchBackend,
        search: SearchViewModel,
        index_exists: Callable[[], bool],
        runner: Runner,
    ) -> None:
        self._service = service
        self._search = search
        self._index_exists = index_exists
        self._runner = runner
        self._recent: tuple[SavedSearch, ...] = ()
        self._saved: tuple[SavedSearch, ...] = ()
        self._error: str | None = None
        self._failure: str | None = None
        self._changed: Observable[None] = Observable()
        search.subscribe(self._on_search_changed)

    # --- state -----------------------------------------------------------------------------
    @property
    def recent(self) -> tuple[SavedSearch, ...]:
        """Recent searches, newest use first."""
        return self._recent

    @property
    def saved(self) -> tuple[SavedSearch, ...]:
        """Saved searches, by name."""
        return self._saved

    @property
    def error(self) -> str | None:
        """Catalog key of the last error, or ``None``."""
        return self._error

    def subscribe(self, callback: Callable[[], None]) -> Callable[[], None]:
        """Call ``callback`` after every change of state; returns an unsubscribe."""
        return self._changed.subscribe(lambda _none: callback())

    def take_failure(self) -> str | None:
        """The error key of a save, rename, delete or rerun the user asked for that failed.

        Read once: the second call returns ``None``. Read errors of the lists are not failures.
        """
        failure, self._failure = self._failure, None
        return failure

    # --- reading ---------------------------------------------------------------------------
    def refresh(self) -> None:
        """Read both lists again (off the UI thread). No index file means empty lists."""
        if not self._index_exists():
            self._store(_Lists(recent=(), saved=()))
            return
        self._runner(self._read_lists, self._store)

    def _on_search_changed(self) -> None:
        """A search finished (or its recent entry was stored): the lists may have moved."""
        if not self._search.busy and not self._search.pending:
            self.refresh()

    def _read_lists(self) -> _Lists:
        """Called on the worker thread."""
        try:
            recent = self._service.list(SavedSearchKind.RECENT)
            saved = self._service.list(SavedSearchKind.SAVED)
        except DocSearchError:
            return _Lists(recent=(), saved=(), error=ERROR_SAVED)
        return _Lists(recent=recent, saved=saved)

    def _store(self, lists: _Lists) -> None:
        """Keep what was read; observers hear about it only when something differs."""
        changed = lists.recent != self._recent or lists.saved != self._saved
        self._recent = lists.recent
        self._saved = lists.saved
        if lists.error is not None and lists.error != self._error:
            self._error = lists.error
            changed = True
        if changed:
            self._changed.notify(None)

    # --- changes ---------------------------------------------------------------------------
    def save_current(self, name: str) -> None:
        """Save the search the controls describe now under ``name``."""
        request = self._search.current_request
        self._change(
            lambda: self._service.save(
                name, request.text, request.mode, request.filters, request.options
            )
        )

    def rename(self, search_id: int, name: str) -> None:
        """Give a stored search a new name."""
        self._change(lambda: self._service.rename(search_id, name))

    def delete(self, search_id: int) -> None:
        """Remove a stored search. An unknown id sets the ``error.saved_missing`` key."""
        self._change(lambda: self._service.delete(search_id))

    def rerun(self, search_id: int) -> None:
        """Put the stored query, mode and filters into the search window, then run it."""
        entry = self._find(search_id)
        if entry is None:
            self._fail(ERROR_MISSING)
            return
        _copy_to_search(entry, self._search)
        self._search.run()
        self._change(lambda: self._service.touch(search_id))

    def _find(self, search_id: int) -> SavedSearch | None:
        for entry in (*self._recent, *self._saved):
            if entry.id == search_id:
                return entry
        return None

    def _change(self, action: Callable[[], object]) -> None:
        """Run ``action`` off the UI thread, then show its error and refresh the lists."""
        self._error = None
        self._runner(lambda: _attempt(action), self._after_change)

    def _after_change(self, error: str | None) -> None:
        if error is not None:
            self._error = error
            self._failure = error
        self._changed.notify(None)
        self.refresh()

    def _fail(self, error: str) -> None:
        """Show ``error`` now, and report it once as a failure of the user's action."""
        self._error = error
        self._failure = error
        self._changed.notify(None)


def _attempt(action: Callable[[], object]) -> str | None:
    """Run ``action``; return the error key for a known failure, ``None`` on success."""
    try:
        action()
    except InvalidNameError:
        return ERROR_NAME
    except EmptyQueryError:
        return ERROR_EMPTY
    except SavedSearchNotFoundError:
        return ERROR_MISSING
    except DocSearchError:
        return ERROR_SAVED
    return None


def _copy_to_search(entry: SavedSearch, search: SearchViewModel) -> None:
    """Set the search controls from a stored search. Runs on the UI thread."""
    filters = entry.filters
    search.set_query(entry.query)
    search.set_mode(entry.mode)
    search.set_types(_file_kinds(filters.kinds))
    search.set_folder(_folder_path(filters.folder))
    search.set_dates(filters.modified_from, filters.modified_to)
    # After set_dates, which clears the period: a saved quick period is resolved against today.
    search.set_match(entry.options.match)
    search.set_sort(entry.options.sort)
    if entry.options.period is not None:
        search.set_period(entry.options.period)


def entry_state(entry: SavedSearch) -> OptionsState:
    """The options a stored search holds, as the search controls would show them."""
    filters = entry.filters
    options = entry.options
    return OptionsState(
        match=options.match,
        mode=entry.mode,
        period=options.period,
        date_from=filters.modified_from,
        date_to=filters.modified_to,
        kinds=_file_kinds(filters.kinds),
        folder=_folder_path(filters.folder),
        sort=options.sort,
    )


def recent_label(entry: SavedSearch, translate: Callable[..., str]) -> str:
    """The query, then the options that differ from the defaults (the "Filtered" texts)."""
    described = describe(entry_state(entry), translate)
    if described is None:
        return entry.query
    return f"{entry.query}{translate('advanced.separator')}{described}"


def tooltip(entry: SavedSearch, translate: Callable[..., str]) -> str:
    """The text of an entry's tooltip: the same as its recent label (query and options)."""
    return recent_label(entry, translate)


def _file_kinds(names: tuple[str, ...]) -> frozenset[FileKind]:
    """The stored type names that are known file kinds; unknown names are dropped."""
    return frozenset(FileKind(name) for name in names if name in _FILE_KIND_NAMES)


def _folder_path(folder: str | None) -> Path | None:
    return None if folder is None else Path(folder)
