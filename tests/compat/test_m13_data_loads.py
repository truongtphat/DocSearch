"""Config and index written by the M13 build still load (M14-T23, plan rule 4).

The config fixture is the file the M13 writer produces (``make_fixtures.py``). The index is built
here by the current code, which has the M13 schema: the test pins ``PRAGMA user_version`` to the
M13 value, so a later migration that changed the layout would fail it. No key is renamed or
dropped, and the index opens with its migrations and answers a search without a re-index.
"""

from __future__ import annotations

import dataclasses
import sqlite3
import tomllib
from pathlib import Path

import pytest

from docsearch.common.paths import ENV_DATA_DIR, db_path
from docsearch.config.loader import load_settings, write_settings
from docsearch.config.settings import Settings
from docsearch.index.migrate import open_migrated_index
from docsearch.search.query import SearchMode
from docsearch.services.search import SearchService
from docsearch_testkit.golden_gen import build_golden
from tests.compat.make_fixtures import CONFIG_FIXTURE, FICTIONAL_ROOT
from tests.gui.parity_support import World, index_set

# The schema version after this build opened the index: M13 shipped 0011_invoices.sql, M14 added
# 0012_agent_activity.sql, M15 added 0013_document_fields.sql, 0014_contract_copies.sql and
# 0015_invoice_records.sql, 0016_invoice_record_flags.sql and 0017_record_check_index.sql.
CURRENT_SCHEMA_VERSION = 17
# Settings fields that are not config-file keys: ``archives`` (not settable in the file yet,
# M9-T06) and ``data_dir`` (written only when it is set). The folder pane's settings (M14-T09)
# are written only when set too: the names table, the pane state and the card widths. The
# shortcut (M14-T12) is a key the M13 build did not write, so the M13 file has none.
NOT_FILE_KEYS = frozenset(
    {"archives", "data_dir", "folder_names", "folder_pane_open", "cards_sizes", "hotkey"}
)


@pytest.fixture(scope="module")
def m13_index(tmp_path_factory: pytest.TempPathFactory) -> World:
    """Set A indexed by the current code; the schema is the one the M13 build wrote."""
    return index_set(tmp_path_factory.mktemp("compat_index"))


def _file_keys(path: Path) -> set[str]:
    return set(tomllib.loads(path.read_text(encoding="utf-8")))


def _settings_keys() -> set[str]:
    return {field.name for field in dataclasses.fields(Settings)} - NOT_FILE_KEYS


def test_config_key_set_equals_the_settings_fields() -> None:
    assert _file_keys(CONFIG_FIXTURE) == _settings_keys()


def test_m13_config_loads_with_the_current_loader() -> None:
    settings = load_settings(CONFIG_FIXTURE)

    assert settings.roots == (FICTIONAL_ROOT,)
    assert settings.ui_language == "en"
    assert settings.nightly_enabled is True
    assert settings.nightly_time == "02:30"
    assert settings.auto_pause is True
    assert settings.auto_pause_cpu_percent == 60
    assert "Archive" in settings.excluded_folders
    assert settings.log_keep_days == 90


def test_config_rewritten_by_the_current_writer_keeps_every_key(tmp_path: Path) -> None:
    rewritten = tmp_path / "config.toml"
    write_settings(load_settings(CONFIG_FIXTURE), rewritten)

    assert _file_keys(rewritten) == _file_keys(CONFIG_FIXTURE)
    assert load_settings(rewritten) == load_settings(CONFIG_FIXTURE)


def test_m13_index_opens_with_its_migrations_and_no_reindex(m13_index: World) -> None:
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv(ENV_DATA_DIR, str(m13_index.data_dir))
        database = db_path()
        for _ in range(2):  # the second open finds nothing to migrate
            conn = open_migrated_index(database)
            conn.close()
        raw = sqlite3.connect(database)
        try:
            version = raw.execute("PRAGMA user_version").fetchone()[0]
        finally:
            raw.close()

    assert version == CURRENT_SCHEMA_VERSION


def test_one_search_runs_on_the_m13_config_and_index(
    m13_index: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(ENV_DATA_DIR, str(m13_index.data_dir))
    queries = sorted(build_golden(m13_index.root), key=lambda query: query.id)
    service = SearchService(load_settings(CONFIG_FIXTURE))

    totals = [
        service.search(query.query, mode=SearchMode.NORMAL, page_size=10).total
        for query in queries[:5]
    ]
    assert max(totals) > 0
