"""``docsearch fields``: every action by ID and by path, positions, errors and JSON (M15-T10).

A small synthetic contract (two parties, invented names, tax codes that fail the checksum) is
written into a test index in a test-local app-data folder. Each expectation is read back from the
index, not from the command's own output. The original file is never written.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from docsearch.cli.app import app
from docsearch.cli.commands.contracts_print import field_dict
from docsearch.cli.output import JSON_SCHEMA_VERSION, ExitCode
from docsearch.common.paths import ENV_DATA_DIR, db_path
from docsearch.domain.document_fields import FieldState
from docsearch.index.migrate import open_migrated_index
from docsearch.index.unit_of_work import UnitOfWork
from tests.support.cli_env import ENV_CONFIG
from tests.unit.index.field_support import HASH_A, add_file, full_contract, store

PARTY_TAX_OF_SECOND = "3333333333"
FIELD_KEYS = {
    "name",
    "index",
    "value",
    "read_value",
    "as_written",
    "page",
    "level",
    "state",
}


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


@pytest.fixture
def indexed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[dict[str, Any]]:
    """One synthetic contract in a test index; returns its record ID, file and folder."""
    data_dir = tmp_path / "app-data"
    data_dir.mkdir()
    monkeypatch.setenv(ENV_DATA_DIR, str(data_dir))
    monkeypatch.delenv(ENV_CONFIG, raising=False)
    original = tmp_path / "docs" / "synthetic-contract.pdf"
    original.parent.mkdir()
    original.write_bytes(b"%PDF synthetic\n")
    conn = open_migrated_index(db_path())
    try:
        file_id = add_file(conn, str(original), HASH_A)
        record_id = store(
            conn,
            file_id,
            HASH_A,
            full_contract(
                parties=(
                    ("Công ty Sao Mai", "1111111111"),
                    ("Công ty Hoa Lam", PARTY_TAX_OF_SECOND),
                )
            ),
        )
        yield {"record_id": record_id, "original": original, "conn": conn}
    finally:
        conn.close()


def _invoke(runner: CliRunner, *args: str) -> Any:
    return runner.invoke(app, list(args))


def _state(record_id: int, key: tuple[str, int]) -> FieldState:
    conn: sqlite3.Connection = open_migrated_index(db_path())
    try:
        with UnitOfWork(conn) as uow:
            stored = uow.fields.get(record_id)
        assert stored is not None
        field = stored.record.get(key[0], key[1])
        assert field is not None
        return field.state
    finally:
        conn.close()


def test_confirm_by_id_prints_one_line_and_stores_the_answer(
    runner: CliRunner, indexed: dict[str, Any]
) -> None:
    result = _invoke(runner, "fields", "confirm", str(indexed["record_id"]), "contract_value")
    assert result.exit_code == ExitCode.OK
    assert "contract_value 1" in result.stdout
    assert "(confirmed)" in result.stdout
    assert _state(indexed["record_id"], ("contract_value", 0)) is FieldState.CONFIRMED


def test_reject_by_path_then_undo_by_path(runner: CliRunner, indexed: dict[str, Any]) -> None:
    path = str(indexed["original"])
    rejected = _invoke(runner, "fields", "reject", path, "contract_value")
    assert rejected.exit_code == ExitCode.OK
    assert "(rejected)" in rejected.stdout
    assert _state(indexed["record_id"], ("contract_value", 0)) is FieldState.REJECTED
    undone = _invoke(runner, "fields", "undo", path, "contract_value")
    assert undone.exit_code == ExitCode.OK
    assert "(read)" in undone.stdout
    assert _state(indexed["record_id"], ("contract_value", 0)) is FieldState.READ


def test_correct_the_second_party_with_position_two(
    runner: CliRunner, indexed: dict[str, Any]
) -> None:
    result = _invoke(
        runner,
        "--json",
        "fields",
        "correct",
        str(indexed["record_id"]),
        "party_tax_code",
        "3333 333 333",
        "--position",
        "2",
    )
    assert result.exit_code == ExitCode.OK
    data = json.loads(result.stdout)
    assert data["field"]["index"] == 1
    assert data["field"]["state"] == "corrected"
    assert _state(indexed["record_id"], ("party_tax_code", 1)) is FieldState.CORRECTED


def test_a_value_starting_with_a_minus_sign_is_taken_as_the_value(
    runner: CliRunner, indexed: dict[str, Any]
) -> None:
    result = _invoke(runner, "fields", "correct", str(indexed["record_id"]), "title", "-Bản sao-")
    assert result.exit_code == ExitCode.OK
    assert _state(indexed["record_id"], ("title", 0)) is FieldState.CORRECTED


def test_a_negative_amount_is_a_refused_value_with_exit_two(
    runner: CliRunner, indexed: dict[str, Any]
) -> None:
    result = _invoke(runner, "fields", "correct", str(indexed["record_id"]), "contract_value", "-5")
    assert result.exit_code == ExitCode.USAGE
    assert "error:" in result.stderr
    assert "Traceback" not in result.stderr + result.stdout


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["999999", "contract_value"], "No contract"),
        (["{record}", "no_such_field"], "no field no_such_field"),
        (["{record}", "contract_value", "--position", "3"], "no field contract_value"),
        (["{record}", "contract_value", "--position", "0"], ""),
    ],
)
def test_unknown_contract_or_field_is_exit_two_without_a_traceback(
    runner: CliRunner, indexed: dict[str, Any], args: list[str], message: str
) -> None:
    filled = [str(indexed["record_id"]) if item == "{record}" else item for item in args]
    result = _invoke(runner, "fields", "confirm", *filled)
    assert result.exit_code == ExitCode.USAGE
    assert "Traceback" not in result.stderr + result.stdout
    if message:
        assert message in result.stderr


def test_an_unknown_field_lists_the_field_names_of_the_contract(
    runner: CliRunner, indexed: dict[str, Any]
) -> None:
    result = _invoke(runner, "fields", "confirm", str(indexed["record_id"]), "no_such_field")
    assert result.exit_code == ExitCode.USAGE
    assert "party_name" in result.stderr
    assert "contract_value" in result.stderr


def test_undo_without_an_answer_is_exit_two(runner: CliRunner, indexed: dict[str, Any]) -> None:
    result = _invoke(runner, "fields", "undo", str(indexed["record_id"]), "title")
    assert result.exit_code == ExitCode.USAGE
    assert "nothing to undo" in result.stderr


def test_a_bad_value_is_exit_two_and_stores_nothing(
    runner: CliRunner, indexed: dict[str, Any]
) -> None:
    result = _invoke(
        runner, "fields", "correct", str(indexed["record_id"]), "contract_value", "lots"
    )
    assert result.exit_code == ExitCode.USAGE
    assert "lots" not in result.stderr
    assert _state(indexed["record_id"], ("contract_value", 0)) is FieldState.READ


def test_json_is_the_documented_contract_field_object(
    runner: CliRunner, indexed: dict[str, Any]
) -> None:
    result = _invoke(runner, "--json", "fields", "confirm", str(indexed["record_id"]), "title")
    assert result.exit_code == ExitCode.OK
    data = json.loads(result.stdout)
    assert set(data) == {"schema_version", "id", "file", "field"}
    assert data["schema_version"] == JSON_SCHEMA_VERSION
    assert data["id"] == indexed["record_id"]
    assert data["file"] == str(indexed["original"])
    assert set(data["field"]) == FIELD_KEYS
    assert data["field"] == field_dict(_field_after(indexed, ("title", 0)))


def _field_after(indexed: dict[str, Any], key: tuple[str, int]) -> Any:
    with UnitOfWork(indexed["conn"]) as uow:
        stored = uow.fields.get(indexed["record_id"])
    assert stored is not None
    field = stored.record.get(key[0], key[1])
    assert field is not None
    return field
