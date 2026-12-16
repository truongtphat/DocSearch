"""Footer label with version, author and the GitHub link (M12-T13, D-092).

No test clicks the link or emits ``linkActivated``: that would hand a URL to the browser.
"""

from __future__ import annotations

from collections.abc import Sequence

import pytest
from pytestqt.qtbot import QtBot

import docsearch
from docsearch.common.about import REPO_URL
from docsearch.gui.i18n import Catalog, load_catalog
from docsearch.gui.indexer_process import IndexerProcess, ProcessHandle
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.viewmodels.shell_vm import ShellViewModel
from docsearch.gui.views.main_window import MainWindow
from docsearch.gui.widgets.about_label import AboutLabel
from docsearch.services.daemon import DaemonState
from docsearch.services.status import StatusService
from tests.gui.search_fakes import FakeSearchService, FakeStatusSource, sync_runner

pytestmark = pytest.mark.gui


def _no_launch(args: Sequence[str]) -> ProcessHandle:
    raise AssertionError(f"the about label must not start the indexer: {args!r}")


def _label(qtbot: QtBot, catalog: Catalog) -> AboutLabel:
    label = AboutLabel(catalog)
    qtbot.addWidget(label)
    return label


def _stub_catalog(line: str, github: str = "GitHub") -> Catalog:
    table = {
        "about.line": line,
        "about.github": github,
        "about.github_tip": "tip",
    }
    return Catalog({"en": {"language.name": "English", **table}}, default="en", fallback="en")


def test_english_text_has_version_author_and_link(qtbot: QtBot) -> None:
    label = _label(qtbot, load_catalog(default="en"))

    assert label.plain_text() == f"DocSearch {docsearch.__version__} · by truongtphat · GitHub"


def test_link_points_to_the_repository_and_opens_externally(qtbot: QtBot) -> None:
    label = _label(qtbot, load_catalog(default="en"))

    assert label.link_url() == REPO_URL == "https://github.com/truongtphat/DocSearch"
    assert label.openExternalLinks() is True
    assert f'href="{REPO_URL}"' in label.text()


def test_vietnamese_text_follows_a_language_switch(qtbot: QtBot) -> None:
    catalog = load_catalog(default="en")
    label = _label(qtbot, catalog)

    catalog.set_language("vi")

    assert label.plain_text() == (
        f"DocSearch {docsearch.__version__} · tác giả truongtphat · GitHub"
    )


def test_catalog_text_is_escaped_and_contains_no_script(qtbot: QtBot) -> None:
    catalog = _stub_catalog("<b>bold</b> {version} {author} ·", github="<i>Git</i>")
    label = _label(qtbot, catalog)

    assert "<b>bold</b>" not in label.text()
    assert "&lt;b&gt;bold&lt;/b&gt;" in label.text()
    assert "&lt;i&gt;Git&lt;/i&gt;" in label.text()
    assert "<script" not in label.text().lower()
    assert label.plain_text().startswith("<b>bold</b> ")
    assert f"{docsearch.__version__} truongtphat" in label.plain_text()


def test_about_label_is_in_the_status_bar_of_the_main_window(qtbot: QtBot) -> None:
    catalog = load_catalog(default="en")
    search = _search_model(catalog)
    indexer = IndexerProcess(
        launcher=_no_launch, state=lambda: DaemonState.STOPPED, stop=lambda: None
    )
    shell = ShellViewModel(status=StatusService(exists=lambda: False), indexer=indexer)
    window = MainWindow(search, shell, catalog)
    qtbot.addWidget(window)

    labels = window.statusBar().findChildren(AboutLabel)

    assert labels == [window.findChild(AboutLabel)]
    assert labels[0].plain_text().startswith(f"DocSearch {docsearch.__version__} · by ")


def _search_model(catalog: Catalog) -> SearchViewModel:
    return SearchViewModel(
        service=FakeSearchService(),
        status=FakeStatusSource(),
        index_exists=lambda: True,
        catalog=catalog,
        runner=sync_runner,
    )


def test_about_label_is_shown_whole_and_the_status_line_gives_way(qtbot: QtBot) -> None:
    catalog = load_catalog(default="vi")
    search = _search_model(catalog)
    indexer = IndexerProcess(
        launcher=_no_launch, state=lambda: DaemonState.STOPPED, stop=lambda: None
    )
    shell = ShellViewModel(status=StatusService(exists=lambda: False), indexer=indexer)
    window = MainWindow(search, shell, catalog)
    qtbot.addWidget(window)
    label = window.findChild(AboutLabel)
    assert label is not None
    status = window._activity_bar.label
    window.show()
    qtbot.waitExposed(window)
    # Room for the footer and the buttons, but not for the whole status sentence too.
    tight = window.statusBar().sizeHint().width() - status.sizeHint().width() // 2
    window.resize(tight, 600)
    qtbot.waitUntil(lambda: window.width() <= tight + 1)

    assert label.width() >= label.sizeHint().width()
    assert status.width() < status.sizeHint().width()
    assert status.toolTip() == status.text()
