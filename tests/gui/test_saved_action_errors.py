"""Errors of the saved-search actions the user asked for (M14-T26): one message box per failed
save, rename, delete or rerun; a failed read of the lists opens no box.

The service is the in-memory fake of the saved-search tests; the window is an empty main window.
"""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QMainWindow, QMessageBox
from pytestqt.qtbot import QtBot

from docsearch.common.errors import DocSearchError
from docsearch.domain.search_spec import SearchMode
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.saved_searches_vm import (
    ERROR_MISSING,
    ERROR_SAVED,
    SavedSearchesViewModel,
)
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.views.saved_searches_view import SavedSearchesView
from tests.gui.search_fakes import FakeSearchService, FakeStatusSource, english_catalog, sync_runner
from tests.gui.test_saved_searches_vm import FakeSavedService

pytestmark = pytest.mark.gui


class Shown:
    """Records the message boxes the view opens (title and text of each)."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.boxes: list[tuple[str, str]] = []
        monkeypatch.setattr(QMessageBox, "warning", self._warning)

    def _warning(self, _parent: object, title: str, text: str, *_rest: object) -> None:
        self.boxes.append((title, text))


class Parts:
    """A window with the saved-search view and the view model over the in-memory service."""

    def __init__(self, qtbot: QtBot, catalog: Catalog) -> None:
        self.catalog = catalog
        self.service = FakeSavedService()
        search = SearchViewModel(
            service=FakeSearchService(),
            status=FakeStatusSource(),
            index_exists=lambda: True,
            catalog=catalog,
            runner=sync_runner,
        )
        self.saved = SavedSearchesViewModel(
            service=self.service, search=search, index_exists=lambda: True, runner=sync_runner
        )
        self.window = QMainWindow()
        qtbot.addWidget(self.window)
        self.view = SavedSearchesView(self.window, self.saved, search, catalog)
        self.saved.refresh()


@pytest.fixture
def catalog() -> Catalog:
    return english_catalog()


@pytest.fixture
def shown(monkeypatch: pytest.MonkeyPatch) -> Shown:
    return Shown(monkeypatch)


def test_a_failed_delete_opens_one_message_box_with_its_error(
    qtbot: QtBot, catalog: Catalog, shown: Shown
) -> None:
    parts = Parts(qtbot, catalog)
    search_id = parts.service.save("Keep", "keep query", SearchMode.NORMAL, None)
    parts.saved.refresh()
    parts.service.fail_with = DocSearchError("database busy")

    parts.saved.delete(search_id)
    parts.saved.refresh()

    assert shown.boxes == [(catalog.t("app.title"), catalog.t(ERROR_SAVED))]


def test_a_failed_rename_opens_a_box_with_the_name_error(
    qtbot: QtBot, catalog: Catalog, shown: Shown
) -> None:
    parts = Parts(qtbot, catalog)
    search_id = parts.service.save("Keep", "keep query", SearchMode.NORMAL, None)
    parts.saved.refresh()

    parts.saved.rename(search_id, "   ")

    assert shown.boxes == [(catalog.t("app.title"), catalog.t("error.saved_name"))]


def test_a_rerun_of_a_missing_search_opens_a_box(
    qtbot: QtBot, catalog: Catalog, shown: Shown
) -> None:
    parts = Parts(qtbot, catalog)

    parts.saved.rerun(999)

    assert shown.boxes == [(catalog.t("app.title"), catalog.t(ERROR_MISSING))]


def test_the_same_failure_is_shown_once_not_again_on_later_changes(
    qtbot: QtBot, catalog: Catalog, shown: Shown
) -> None:
    parts = Parts(qtbot, catalog)
    parts.service.fail_with = DocSearchError("database busy")

    parts.saved.delete(1)
    parts.saved.refresh()
    parts.saved.refresh()

    assert len(shown.boxes) == 1


def test_a_failed_read_of_the_lists_opens_no_box(
    qtbot: QtBot, catalog: Catalog, shown: Shown
) -> None:
    parts = Parts(qtbot, catalog)
    parts.service.fail_with = DocSearchError("cannot read")

    parts.saved.refresh()

    assert parts.saved.error == ERROR_SAVED
    assert shown.boxes == []


def test_a_successful_save_opens_no_box(qtbot: QtBot, catalog: Catalog, shown: Shown) -> None:
    parts = Parts(qtbot, catalog)
    parts.service.save("Keep", "keep query", SearchMode.NORMAL, None)

    parts.saved.refresh()

    assert shown.boxes == []
    assert [entry.name for entry in parts.saved.saved] == ["Keep"]
