"""Counts in plain words: "1 file", "1 page", "2 files" in both languages (M14-T21).

The texts come from the real catalog. Counts 0, 1 and 2 are checked on the result summary, the
page count of a file, the footer line, the not-fully-read note, and the keys that choose them.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

import pytest
from PySide6.QtWidgets import QLabel
from pytestqt.qtbot import QtBot

from docsearch.domain.enums import FileKind, FileState, TextSource
from docsearch.domain.models import CorpusCounts, FileGroup, SearchHit
from docsearch.domain.status import OcrProgress, StatusReport
from docsearch.gui.i18n import Catalog, flatten, load_catalog
from docsearch.gui.i18n.plural import count_key, pair_key, unit_name_key
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.views.search_messages import results_message
from docsearch.gui.views.window_footer import redraw_searched
from docsearch.gui.widgets.card_paint import summary_text
from tests.gui.search_fakes import FakeSearchService, FakeStatusSource, sync_runner

pytestmark = pytest.mark.gui

FICTIONAL_FILE = Path("Contracts/sample-1.pdf")
_I18N_DIR = Path(__file__).resolve().parents[2] / "src" / "docsearch" / "gui" / "i18n"


def _catalog(language: str) -> Catalog:
    catalog = load_catalog()
    catalog.set_language(language)
    return catalog


def _group(hits: int) -> FileGroup:
    """A file with ``hits`` matching pages, the best one the last."""
    path = FICTIONAL_FILE
    units = tuple(range(1, hits + 1))
    found = tuple(
        SearchHit(
            file_path=path,
            kind=FileKind.PDF,
            unit_label="page",
            unit_number=unit,
            snippet="sample text",
            highlights=((0, 6),),
            source=TextSource.TEXT,
            ocr_confidence=None,
            score=1.0,
        )
        for unit in units
    )
    return FileGroup(
        file_path=path,
        kind=FileKind.PDF,
        needs_ocr=False,
        hit_count=hits,
        units=units,
        best=found[-1],
        hits=found,
        score=1.0,
    )


def _incomplete_search(catalog: Catalog, pending: int) -> SearchViewModel:
    """A search page whose index has ``pending`` files still waiting for OCR."""
    report = StatusReport(
        indexed=True,
        files_by_state={FileState.OCR_PENDING: pending},
        ocr=OcrProgress(total=10, done=3, paused=False),
    )
    search = SearchViewModel(
        service=FakeSearchService(),
        status=FakeStatusSource(report),
        index_exists=lambda: True,
        catalog=catalog,
        runner=sync_runner,
        counts_enabled=True,
    )
    search.refresh_summary()
    return search


# --- the keys that choose the text -------------------------------------------------------------


@pytest.mark.parametrize(
    ("count", "key"),
    [(0, "row.found_units"), (1, "row.found_units_one"), (2, "row.found_units")],
)
def test_i18n_count_key_is_the_singular_only_for_one(count: int, key: str) -> None:
    assert count_key("row.found_units", count) == key


@pytest.mark.parametrize(
    ("first", "second", "key"),
    [
        (0, 0, "status.searched"),
        (1, 1, "status.searched_both_one"),
        (1, 2, "status.searched_first_one"),
        (2, 1, "status.searched_second_one"),
        (2, 2, "status.searched"),
    ],
)
def test_i18n_pair_key_names_the_count_that_is_one(first: int, second: int, key: str) -> None:
    assert pair_key("status.searched", first, second) == key


def test_i18n_unit_name_is_singular_for_one_and_plural_otherwise() -> None:
    assert unit_name_key("page", 1) == "unit.page"
    assert unit_name_key("page", 2) == "unit_plural.page"
    assert unit_name_key("page", 0) == "unit_plural.page"


SINGULAR_KEYS = {
    "row.found_units_one": "row.found_units",
    "results.summary_one": "results.summary",
    "results.browse_summary_one": "results.browse_summary",
    "banner.still_reading_one": "banner.still_reading",
    "status.searched_first_one": "status.searched",
    "status.searched_second_one": "status.searched",
    "status.searched_both_one": "status.searched",
    "search.found_files_first_one": "search.found_files",
    "search.found_files_second_one": "search.found_files",
    "search.found_files_both_one": "search.found_files",
}


def _table(language: str) -> dict[str, str]:
    """The flattened catalog file of one language, read as the catalog reads it."""
    return flatten(tomllib.loads(_I18N_DIR.joinpath(f"{language}.toml").read_text("utf-8")))


@pytest.mark.parametrize("language", ["en", "vi"])
def test_i18n_every_singular_key_exists_and_keeps_the_placeholders(language: str) -> None:
    table = _table(language)
    for singular, base in SINGULAR_KEYS.items():
        assert singular in table, singular
        assert _placeholders(table[singular]) == _placeholders(table[base]), singular


def test_i18n_vietnamese_singular_keys_hold_the_plural_text() -> None:
    table = _table("vi")
    for singular, base in SINGULAR_KEYS.items():
        assert table[singular] == table[base], singular


def _placeholders(text: str) -> set[str]:
    return set(re.findall(r"\{(\w+)\}", text))


# --- the texts, counts 0, 1 and 2 ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("language", "hits", "expected"),
    [
        ("en", 1, "Found 1 page"),
        ("en", 2, "Found 2 pages"),
        ("vi", 1, "Tìm thấy 1 trang"),
        ("vi", 2, "Tìm thấy 2 trang"),
    ],
)
def test_i18n_result_row_counts_the_pages_of_a_file(
    language: str, hits: int, expected: str
) -> None:
    assert summary_text(_catalog(language), _group(hits)) == expected


@pytest.mark.parametrize(
    ("language", "files", "pages", "expected"),
    [
        ("en", 0, 0, "0 files searched, 0 pages"),
        ("en", 1, 1, "1 file searched, 1 page"),
        ("en", 1, 2, "1 file searched, 2 pages"),
        ("en", 2, 1, "2 files searched, 1 page"),
        ("en", 2, 2, "2 files searched, 2 pages"),
        ("vi", 0, 0, "Đã tìm trong 0 tệp, 0 trang"),
        ("vi", 1, 1, "Đã tìm trong 1 tệp, 1 trang"),
        ("vi", 1, 2, "Đã tìm trong 1 tệp, 2 trang"),
        ("vi", 2, 1, "Đã tìm trong 2 tệp, 1 trang"),
        ("vi", 2, 2, "Đã tìm trong 2 tệp, 2 trang"),
    ],
)
def test_i18n_footer_counts_files_and_pages(
    qtbot: QtBot, language: str, files: int, pages: int, expected: str
) -> None:
    label = QLabel()
    qtbot.addWidget(label)

    redraw_searched(label, _catalog(language), CorpusCounts(files=files, pages=pages))

    assert label.text() == expected


@pytest.mark.parametrize(
    ("language", "pending", "expected"),
    [
        ("en", 0, "0 files are not fully read yet, so some text may be missing from the results."),
        ("en", 1, "1 file is not fully read yet, so some text may be missing from the results."),
        ("en", 2, "2 files are not fully read yet, so some text may be missing from the results."),
        (
            "vi",
            1,
            "Còn 1 tệp chưa đọc xong, nên kết quả có thể thiếu một phần chữ.",
        ),
        (
            "vi",
            2,
            "Còn 2 tệp chưa đọc xong, nên kết quả có thể thiếu một phần chữ.",
        ),
    ],
)
def test_i18n_not_fully_read_note_counts_the_files(
    language: str, pending: int, expected: str
) -> None:
    search = _incomplete_search(_catalog(language), pending)

    assert search.incomplete_banner == expected


@pytest.mark.parametrize(
    ("language", "hits", "expected_start"),
    [
        ("en", 1, "Found 1 result in "),
        ("en", 2, "Found 2 results in "),
        ("vi", 1, "Tìm thấy 1 kết quả trong "),
        ("vi", 2, "Tìm thấy 2 kết quả trong "),
    ],
)
def test_i18n_results_summary_counts_the_results(
    language: str, hits: int, expected_start: str
) -> None:
    catalog = _catalog(language)
    search = SearchViewModel(
        service=FakeSearchService(total=hits),
        status=FakeStatusSource(),
        index_exists=lambda: True,
        catalog=catalog,
        runner=sync_runner,
        counts_enabled=True,
    )
    search.set_query("sample")
    search.run()

    assert results_message(search, catalog).startswith(expected_start)
