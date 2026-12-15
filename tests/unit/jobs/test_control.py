"""Behaviour tests for the OCR run state stored in the ``control`` table (migration 0003)."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from docsearch.index.db import connect
from docsearch.index.migrate import current_version, open_migrated_index
from docsearch.jobs.control import OcrControl, OcrControlError, OcrRunState


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    path = tmp_path / "index.db"
    open_migrated_index(path).close()
    return path


@pytest.fixture
def control(db_path: Path) -> Iterator[OcrControl]:
    db = connect(db_path)
    try:
        yield OcrControl(db)
    finally:
        db.close()


def test_schema_version_includes_control_table(db_path: Path) -> None:
    conn = connect(db_path)
    try:
        assert current_version(conn) == 10
        row = conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'control'"
        ).fetchone()
        assert row is not None
    finally:
        conn.close()


def test_missing_state_means_run(control: OcrControl) -> None:
    assert control.get_state() is OcrRunState.RUN


def test_state_changes_are_read_back_and_replace_the_old_value(control: OcrControl) -> None:
    control.set_state(OcrRunState.PAUSED)
    assert control.get_state() is OcrRunState.PAUSED
    control.set_state(OcrRunState.STOPPED)
    assert control.get_state() is OcrRunState.STOPPED
    control.set_state(OcrRunState.RUN)
    assert control.get_state() is OcrRunState.RUN


def test_a_second_connection_sees_the_state_written_by_the_first(db_path: Path) -> None:
    writer_conn = connect(db_path)
    reader_conn = connect(db_path)
    try:
        OcrControl(writer_conn).set_state(OcrRunState.PAUSED)
        assert OcrControl(reader_conn).get_state() is OcrRunState.PAUSED
    finally:
        writer_conn.close()
        reader_conn.close()


def test_unknown_stored_value_is_an_error(db_path: Path) -> None:
    raw = connect(db_path)
    try:
        raw.execute("INSERT INTO control (key, value) VALUES ('ocr', 'sideways')")
        with pytest.raises(OcrControlError):
            OcrControl(raw).get_state()
    finally:
        raw.close()
