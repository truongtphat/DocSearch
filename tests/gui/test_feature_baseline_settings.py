"""Feature baseline, part 5 (M14-T23): settings round trip and AI agents.

The settings and the agent flow write a real ``config.toml`` and use the real agent service, in a
per-test folder. Features are reached through ``baseline_locators``.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from docsearch.config.loader import load_settings, write_settings
from docsearch.config.settings import Settings
from docsearch.domain.agent import WARNING_VERSION, AgentAccess, AgentClientState
from docsearch.domain.enums import OcrMode
from docsearch.gui.viewmodels.background import run_now
from docsearch.services.maintenance import RebuildEstimate
from tests.gui.baseline_locators import locate
from tests.gui.search_fakes import (
    english_catalog,
)

pytestmark = pytest.mark.gui


pytestmark = pytest.mark.gui


SettingsViewModel = locate("settings_vm")


AgentAccessService = locate("agent_access_service")


AgentsViewModel = locate("agents_vm")


class IndexerRecorder:
    """Records the indexer starts and stops asked for by the settings."""

    def __init__(self) -> None:
        self.calls: list[str] = []

    def start(self) -> None:
        self.calls.append("start")

    def stop(self) -> None:
        self.calls.append("stop")


class MaintenanceRecorder:
    """Index maintenance that does nothing; it is only here to satisfy the view model."""

    def estimate_rebuild(self, roots: tuple[Path, ...]) -> RebuildEstimate:
        return RebuildEstimate()

    def rebuild_index(self, roots: tuple[Path, ...]) -> None:
        raise AssertionError("the settings round trip rebuilds nothing")

    def delete_index(self, roots: tuple[Path, ...]) -> None:
        raise AssertionError("the settings round trip deletes nothing")


def test_settings_roundtrip(tmp_path: Path) -> None:
    config = tmp_path / "config.toml"
    folder = tmp_path / "Contracts"
    folder.mkdir()
    indexer = IndexerRecorder()
    vm = SettingsViewModel(
        base=Settings(ui_language="vi"),
        save=lambda settings: write_settings(settings, config),
        indexer=indexer,
        maintenance=MaintenanceRecorder(),
        catalog=english_catalog(),
        runner=run_now,
    )
    vm.set_ui_language("en")
    vm.set_notifications(False)
    vm.set_startup_check(False)
    vm.set_watch_folders(False)
    vm.set_nightly_enabled(True)
    vm.set_nightly_time("03:15")
    vm.set_auto_pause(True)
    vm.set_auto_pause_cpu(55)
    vm.set_ocr_mode(OcrMode.INDEX_AND_COPY)
    vm.set_dpi(250)
    vm.set_workers(3)
    assert vm.add_root(folder) is None
    assert vm.add_excluded("Archive") is True

    outcome = vm.apply()

    assert outcome.error is None
    assert outcome.restarted is True
    loaded = load_settings(config)
    assert loaded.ui_language == "en"
    assert loaded.notifications is False
    assert loaded.startup_check is False
    assert loaded.watch_folders is False
    assert loaded.nightly_enabled is True
    assert loaded.nightly_time == "03:15"
    assert loaded.auto_pause is True
    assert loaded.auto_pause_cpu_percent == 55
    assert loaded.ocr_mode is OcrMode.INDEX_AND_COPY
    assert loaded.ocr_dpi == 250
    assert loaded.workers == 3
    assert loaded.roots == (folder,)
    assert "Archive" in loaded.excluded_folders

    reopened = SettingsViewModel(
        base=loaded,
        save=lambda settings: write_settings(settings, config),
        indexer=indexer,
        maintenance=MaintenanceRecorder(),
        catalog=english_catalog(),
        runner=run_now,
    )
    assert reopened.ui_language == "en"
    assert reopened.dpi == 250
    assert reopened.workers == 3
    assert reopened.ocr_mode is OcrMode.INDEX_AND_COPY
    assert reopened.nightly_time == "03:15"
    assert reopened.auto_pause_cpu == 55
    assert reopened.roots == (folder,)
    assert reopened.notifications is False


# --- agents --------------------------------------------------------------------------------


NOW = datetime(2026, 12, 18, 9, 0, tzinfo=UTC)


AGENT = "Assistant Alpha"


class SettingsHolder:
    """Keeps the settings in memory: the agent flow reads and writes them through this."""

    def __init__(self) -> None:
        self.value = Settings()

    def load(self) -> Settings:
        return self.value

    def save(self, settings: Settings) -> None:
        self.value = settings


@pytest.fixture
def agent_flow() -> Iterator[tuple[SettingsHolder, Any, Any]]:
    holder = SettingsHolder()
    access = AgentAccessService(load=holder.load, save=holder.save, clock=lambda: NOW)
    yield holder, access, AgentsViewModel(access, runner=run_now)


def test_agents_approve_text_revoke(agent_flow: tuple[SettingsHolder, Any, Any]) -> None:
    holder, access, vm = agent_flow
    vm.refresh()

    vm.start_enable()
    assert vm.current_warning is not None
    assert vm.accept_warning(True) is True
    assert holder.value.agents.enabled is True
    assert holder.value.agents.warning_version == WARNING_VERSION

    access.seen(AGENT, "1.0")
    vm.refresh()
    assert [row.state for row in vm.state.rows] == [AgentClientState.PENDING]
    assert vm.state.pending_count == 1

    vm.start_approve(AGENT, allow_text=True)
    assert vm.consent is not None
    assert len(vm.consent.warnings) == 2, "the text warning comes after the cloud one"
    assert vm.accept_warning(True) is True
    assert vm.consent is not None and len(vm.consent.warnings) == 1
    assert vm.accept_warning(True) is True
    vm.refresh()
    row = vm.state.rows[0]
    assert row.state is AgentClientState.APPROVED
    assert row.access is AgentAccess.TEXT

    access.touch(AGENT)
    vm.refresh()
    assert vm.state.rows[0].last_used is not None

    vm.revoke(AGENT)
    vm.refresh()
    assert vm.state.rows[0].state is AgentClientState.REVOKED


# --- archives ------------------------------------------------------------------------------
