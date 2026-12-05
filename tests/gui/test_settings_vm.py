"""Settings view model (M5-T08): validation, apply, rebuild and delete order, time estimate.

The indexer, the maintenance service and the save function are fakes that log their calls.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from docsearch.common.errors import ConfigError
from docsearch.config.loader import load_settings, write_settings
from docsearch.config.settings import Settings
from docsearch.domain.enums import OcrMode
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.settings_vm import (
    ERROR_DPI,
    ERROR_SAVE,
    ERROR_WORKERS,
    WORKERS_MAX,
    SettingsViewModel,
    changed_fields,
    describe_estimate,
)
from docsearch.gui.viewmodels.source_folders import FOLDER_NESTED
from docsearch.services.maintenance import MaintenanceError, RebuildEstimate
from tests.gui.search_fakes import english_catalog

pytestmark = pytest.mark.gui


class Log:
    """One list of call names shared by the fakes, so the order can be checked."""

    def __init__(self) -> None:
        self.calls: list[str] = []


class FakeIndexer:
    def __init__(self, log: Log) -> None:
        self._log = log

    def start(self) -> None:
        self._log.calls.append("start")

    def stop(self) -> None:
        self._log.calls.append("stop")


class FakeMaintenance:
    def __init__(
        self,
        log: Log,
        estimate: RebuildEstimate | None = None,
        *,
        fail: bool = False,
        estimate_fails: bool = False,
    ) -> None:
        self._log = log
        self._estimate = RebuildEstimate() if estimate is None else estimate
        self._fail = fail
        self._estimate_fails = estimate_fails
        self.roots_seen: list[tuple[Path, ...]] = []

    def estimate_rebuild(self, roots: tuple[Path, ...]) -> RebuildEstimate:
        self.roots_seen.append(roots)
        if self._estimate_fails:
            raise MaintenanceError("the index cannot be read")
        return self._estimate

    def rebuild_index(self, roots: tuple[Path, ...]) -> None:
        self.roots_seen.append(roots)
        self._log.calls.append("rebuild")
        if self._fail:
            raise MaintenanceError("cannot delete the index files")

    def delete_index(self, roots: tuple[Path, ...]) -> None:
        self.roots_seen.append(roots)
        self._log.calls.append("delete")


class FakeSave:
    def __init__(self, log: Log, fail: bool = False) -> None:
        self.saved: list[Settings] = []
        self._log = log
        self._fail = fail

    def __call__(self, settings: Settings) -> None:
        if self._fail:
            raise ConfigError("cannot write config file")
        self.saved.append(settings)
        self._log.calls.append("save")


def _vm(
    base: Settings | None = None,
    *,
    log: Log | None = None,
    maintenance: FakeMaintenance | None = None,
    save_fails: bool = False,
    catalog: Catalog | None = None,
) -> tuple[SettingsViewModel, Log, FakeSave, FakeMaintenance]:
    shared = Log() if log is None else log
    save = FakeSave(shared, fail=save_fails)
    maint = FakeMaintenance(shared) if maintenance is None else maintenance
    vm = SettingsViewModel(
        base=Settings() if base is None else base,
        save=save,
        indexer=FakeIndexer(shared),
        maintenance=maint,
        catalog=english_catalog() if catalog is None else catalog,
    )
    return vm, shared, save, maint


# --- validation boundaries --------------------------------------------------------------


@pytest.mark.parametrize(("value", "valid"), [(149, False), (150, True), (400, True), (401, False)])
def test_dpi_boundaries(value: int, valid: bool) -> None:
    vm, *_ = _vm()
    vm.set_dpi(value)
    assert (ERROR_DPI not in vm.validate()) is valid


@pytest.mark.parametrize(
    ("value", "valid"),
    [(0, False), (1, True), (WORKERS_MAX, True), (WORKERS_MAX + 1, False)],
)
def test_workers_boundaries(value: int, valid: bool) -> None:
    vm, *_ = _vm()
    vm.set_workers(value)
    assert (ERROR_WORKERS not in vm.validate()) is valid


def test_workers_maximum_is_the_machine_count_within_the_config_limit() -> None:
    assert 1 <= WORKERS_MAX <= 32


def test_nested_folders_from_the_file_are_reported() -> None:
    base = Settings(roots=(Path("D:/Contracts"), Path("D:/Contracts/2024")))
    vm, *_ = _vm(base)
    assert FOLDER_NESTED in vm.validate()


def test_invalid_value_is_not_written() -> None:
    vm, log, save, _ = _vm()
    vm.set_dpi(999)
    outcome = vm.apply()
    assert outcome.error == ERROR_DPI
    assert save.saved == []
    assert log.calls == []


# --- apply ----------------------------------------------------------------------------


def test_apply_writes_exactly_the_changed_keys_and_restarts_for_ocr() -> None:
    base = Settings(workers=2, ocr_dpi=300)
    vm, log, save, _ = _vm(base)
    vm.set_dpi(250)
    outcome = vm.apply()
    assert outcome.error is None
    assert outcome.changed == ("ocr_dpi",)
    assert outcome.restarted is True
    assert len(save.saved) == 1
    assert save.saved[0] == Settings(workers=2, ocr_dpi=250)
    assert log.calls == ["save", "stop", "start"]


def test_apply_without_changes_writes_nothing() -> None:
    vm, log, save, _ = _vm(Settings())
    outcome = vm.apply()
    assert outcome.changed == ()
    assert save.saved == []
    assert log.calls == []


def test_notification_change_is_saved_without_restart() -> None:
    vm, log, save, _ = _vm(Settings())
    vm.set_notifications(False)
    outcome = vm.apply()
    assert outcome.changed == ("notifications",)
    assert outcome.restarted is False
    assert save.saved[0].notifications is False
    assert log.calls == ["save"]


def test_notifications_round_trip_through_the_config_layer(tmp_path: Path) -> None:
    target = tmp_path / "config.toml"
    write_settings(Settings(notifications=False), target)
    assert load_settings(target).notifications is False


def test_startup_check_is_on_by_default_and_saved_when_changed() -> None:
    vm, log, save, _ = _vm(Settings())
    assert vm.startup_check is True
    vm.set_startup_check(False)
    outcome = vm.apply()
    assert outcome.changed == ("startup_check",)
    assert outcome.restarted is False
    assert save.saved[0].startup_check is False
    assert log.calls == ["save"]


def test_startup_check_shows_the_saved_value() -> None:
    vm, _log, _save, _ = _vm(Settings(startup_check=False))
    assert vm.startup_check is False


def test_startup_check_round_trips_through_the_config_layer(tmp_path: Path) -> None:
    target = tmp_path / "config.toml"
    write_settings(Settings(startup_check=False), target)
    assert load_settings(target).startup_check is False
    write_settings(Settings(), target)
    assert load_settings(target).startup_check is True


def test_watch_folders_is_on_by_default_and_saved_when_changed() -> None:
    vm, _log, save, _ = _vm(Settings())
    assert vm.watch_folders is True
    vm.set_watch_folders(False)
    outcome = vm.apply()
    assert outcome.changed == ("watch_folders",)
    assert outcome.restarted is False
    assert save.saved[0].watch_folders is False


def test_language_change_switches_the_catalog() -> None:
    catalog = english_catalog()
    vm, _log, save, _ = _vm(Settings(ui_language="en"), catalog=catalog)
    vm.set_ui_language("vi")
    outcome = vm.apply()
    assert outcome.changed == ("ui_language",)
    assert catalog.language == "vi"
    assert save.saved[0].ui_language == "vi"


def test_ocr_mode_change_is_written_as_the_enum() -> None:
    vm, _log, save, _ = _vm(Settings())
    vm.set_ocr_mode(OcrMode.ON_DEMAND)
    vm.apply()
    assert save.saved[0].ocr_mode is OcrMode.ON_DEMAND


def test_failed_save_reports_the_key_and_does_not_restart() -> None:
    vm, log, _save, _ = _vm(save_fails=True)
    vm.set_workers(1)
    outcome = vm.apply()
    assert outcome.error == ERROR_SAVE
    assert log.calls == []


def test_folders_and_excluded_names_are_edited_and_written(tmp_path: Path) -> None:
    contracts = tmp_path / "Contracts"
    contracts.mkdir()
    vm, _log, save, _ = _vm()
    assert vm.add_root(contracts) is None
    assert vm.add_excluded("  Thumbs  ") is True
    assert vm.add_excluded("Thumbs") is False
    outcome = vm.apply()
    assert outcome.restarted is True
    assert save.saved[0].roots == (contracts,)
    assert save.saved[0].excluded_folders[-1] == "Thumbs"


def test_changed_fields_lists_only_differences() -> None:
    assert changed_fields(Settings(), Settings(workers=1)) == ("workers",)
    assert changed_fields(Settings(), Settings()) == ()


# --- rebuild and delete -----------------------------------------------------------------


def test_rebuild_order_is_stop_rebuild_start() -> None:
    contracts = Path("D:/Contracts")
    vm, log, _save, maint = _vm(Settings(roots=(contracts,)))
    results: list[bool] = []
    vm.start_rebuild(results.append)
    assert log.calls == ["stop", "rebuild", "start"]
    assert results == [True]
    assert maint.roots_seen == [(contracts,)]


def test_rebuild_failure_still_restarts_the_indexer() -> None:
    log = Log()
    vm, _, _, _ = _vm(log=log, maintenance=FakeMaintenance(log, fail=True))
    results: list[bool] = []
    vm.start_rebuild(results.append)
    assert log.calls == ["stop", "rebuild", "start"]
    assert results == [False]


def test_delete_stops_the_indexer_and_does_not_restart_it() -> None:
    vm, log, _save, _ = _vm()
    results: list[bool] = []
    vm.start_delete(results.append)
    assert log.calls == ["stop", "delete"]
    assert results == [True]


def test_estimate_is_passed_to_the_callback() -> None:
    log = Log()
    estimate = RebuildEstimate(files=10, pages=800, hours=14.0)
    vm, _, _, _ = _vm(log=log, maintenance=FakeMaintenance(log, estimate))
    received: list[RebuildEstimate | None] = []
    vm.request_estimate(received.append)
    assert received == [estimate]
    assert log.calls == []  # estimating never stops or changes anything


def test_estimate_without_data_shows_unknown_wording() -> None:
    catalog = english_catalog()
    vm, _, _, _ = _vm(catalog=catalog)
    received: list[RebuildEstimate | None] = []
    vm.request_estimate(received.append)
    text = describe_estimate(received[0], catalog)
    assert text == catalog.t("rebuild.unknown")


def test_unreadable_index_gives_no_estimate() -> None:
    log = Log()
    vm, _, _, _ = _vm(log=log, maintenance=FakeMaintenance(log, estimate_fails=True))
    received: list[RebuildEstimate | None] = []
    vm.request_estimate(received.append)
    assert received == [None]
    assert describe_estimate(None, english_catalog()) == english_catalog().t("rebuild.unknown")


def test_estimate_text_is_in_plain_words() -> None:
    catalog = english_catalog()
    assert describe_estimate(RebuildEstimate(hours=14.0), catalog).startswith("About 14 hours")
    assert describe_estimate(RebuildEstimate(hours=0.2), catalog).startswith("About 12 minutes")


def test_runner_is_used_for_background_work() -> None:
    calls: list[str] = []

    def runner(work: Callable[[], object], done: Callable[[object], None]) -> None:
        calls.append("runner")
        done(work())

    shared = Log()
    vm = SettingsViewModel(
        base=Settings(),
        save=FakeSave(shared),
        indexer=FakeIndexer(shared),
        maintenance=FakeMaintenance(shared),
        catalog=english_catalog(),
        runner=runner,
    )
    vm.start_delete(lambda _ok: None)
    assert calls == ["runner"]
