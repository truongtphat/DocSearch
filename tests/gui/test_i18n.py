"""UI text catalog (M5-T02): key coverage, fallback, language switch, formatting."""

from __future__ import annotations

import logging
from collections.abc import Mapping

import pytest
from pytestqt.qtbot import QtBot

from docsearch.domain.enums import FailureReason, FileState
from docsearch.domain.status import OcrProgress, StatusReport
from docsearch.gui.i18n import Catalog, discover_languages, load_catalog
from docsearch.gui.indexer_process import IndexerProcess
from docsearch.gui.viewmodels.shell_vm import ShellState, ShellViewModel
from docsearch.gui.views.shell_window import ShellWindow, format_status_line
from docsearch.services.daemon import DaemonState

DISCOVERED = discover_languages()
LOGGER_NAME = "docsearch.gui.i18n"
JARGON = ("ocr", "dpi", "hash")


class _NoStatus:
    """Stands in for StatusService: reports an empty index, so the no-index line is shown."""

    def snapshot(self) -> StatusReport:
        return StatusReport(indexed=False)


def _small_catalog() -> Catalog:
    return Catalog(
        {
            "vi": {"language.name": "Tiếng Việt", "greet": "Xin chào {name}", "a": "Vi a"},
            "en": {"language.name": "English", "greet": "Hello {name}", "a": "En a", "b": "En b"},
        },
        default="vi",
        fallback="en",
    )


@pytest.mark.parametrize("code", sorted(DISCOVERED))
def test_catalogs_have_same_keys_as_en(code: str) -> None:
    assert set(DISCOVERED[code]) == set(DISCOVERED["en"])


def test_catalogs_are_discovered() -> None:
    assert {"vi", "en"} <= set(DISCOVERED)


def test_every_failure_reason_and_bucket_has_text() -> None:
    for code, table in DISCOVERED.items():
        for reason in FailureReason:
            assert table.get(f"failure.{reason.value}", "").strip(), (code, reason)
        for state in FileState:
            assert table.get(f"bucket.{state.value}", "").strip(), (code, state)


def test_user_facing_failure_and_bucket_text_has_no_jargon() -> None:
    for code, table in DISCOVERED.items():
        for key, text in table.items():
            if not key.startswith(("failure.", "bucket.")):
                continue
            words = text.lower().split()
            assert not any(word.strip(".,()") in JARGON for word in words), (code, key)


def test_fallback_to_english_and_logged_once(caplog: pytest.LogCaptureFixture) -> None:
    catalog = _small_catalog()
    with caplog.at_level(logging.WARNING, logger=LOGGER_NAME):
        assert catalog.t("b") == "En b"
        assert catalog.t("b") == "En b"
        assert catalog.t("nowhere") == "nowhere"
        assert catalog.t("nowhere") == "nowhere"
    messages = [record.getMessage() for record in caplog.records if record.name == LOGGER_NAME]
    assert len(messages) == 2
    assert "b" in messages[0]
    assert "nowhere" in messages[1]


def test_log_never_contains_parameters(caplog: pytest.LogCaptureFixture) -> None:
    catalog = _small_catalog()
    with caplog.at_level(logging.WARNING, logger=LOGGER_NAME):
        catalog.t("b", note="SENSITIVE-VALUE")
    assert caplog.records
    assert all("SENSITIVE-VALUE" not in record.getMessage() for record in caplog.records)


def test_set_language_notifies() -> None:
    catalog = _small_catalog()
    calls: list[str] = []
    catalog.subscribe(lambda: calls.append(catalog.language))

    catalog.set_language("en")

    assert calls == ["en"]
    assert catalog.language == "en"
    assert catalog.t("a") == "En a"


def test_unknown_language_raises() -> None:
    catalog = _small_catalog()
    with pytest.raises(ValueError, match="xx"):
        catalog.set_language("xx")
    assert catalog.language == "vi"


def test_missing_default_or_fallback_is_rejected() -> None:
    languages: Mapping[str, Mapping[str, str]] = {"en": {"a": "A"}}
    with pytest.raises(ValueError, match="vi"):
        Catalog(languages, default="vi", fallback="en")


def test_available_uses_language_name() -> None:
    assert _small_catalog().available() == (("vi", "Tiếng Việt"), ("en", "English"))


def test_params_format() -> None:
    assert _small_catalog().t("greet", name="An") == "Xin chào An"


def test_load_catalog_starts_in_vietnamese() -> None:
    catalog = load_catalog()
    assert catalog.language == "vi"
    assert catalog.t("status.daemon.stopped") == "đã dừng"
    assert dict(catalog.available()) == {"vi": "Tiếng Việt", "en": "English"}


def test_texts_are_single_line_with_balanced_braces() -> None:
    for table in DISCOVERED.values():
        for text in table.values():
            assert "\r" not in text
            assert text.count("{") == text.count("}")


@pytest.mark.gui
def test_language_switch_changes_the_window_texts(qtbot: QtBot) -> None:
    catalog = load_catalog()
    indexer = IndexerProcess(
        launcher=lambda args: None,
        state=lambda: DaemonState.STOPPED,
        stop=lambda: None,
    )
    # _NoStatus is a duck-typed stand-in for StatusService (only snapshot is used).
    shell = ShellViewModel(status=_NoStatus(), indexer=indexer)  # type: ignore[arg-type]
    window = ShellWindow(shell, catalog)
    qtbot.addWidget(window)
    shell.refresh()

    assert window.windowTitle() == "DocSearch"
    assert window.status_text().startswith("Chưa đọc tệp nào")

    catalog.set_language("en")

    assert window.status_text().startswith("No files read yet")
    assert window.windowTitle() == "DocSearch"
    assert dict(catalog.available())["en"] == "English"

    catalog.set_language("vi")
    assert window.status_text().startswith("Chưa đọc tệp nào")


def test_status_line_formats_counts_in_both_languages() -> None:
    catalog = load_catalog()
    report = StatusReport(
        indexed=True,
        files_by_state={FileState.COMPLETE: 1, FileState.PENDING: 2},
        ocr=OcrProgress(total=4, done=1),
    )
    state = ShellState(status=report, daemon=DaemonState.RUNNING)
    assert format_status_line(state, catalog) == (
        "Tệp đã xong: 1 trên 3 | Trang còn chờ đọc: 3 | Trình đọc tệp: đang chạy"
    )
    catalog.set_language("en")
    assert format_status_line(state, catalog) == (
        "Files complete: 1 of 3 | Pages left to read: 3 | File reader: running"
    )
