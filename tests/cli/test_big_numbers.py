"""IDs and offsets the index cannot take are plain usage errors in both list commands (M15-T09)."""

from __future__ import annotations

import pytest
from typer.testing import CliRunner

from docsearch.cli.app import app
from docsearch.cli.commands.filter_values import MAX_ROW, parse_id
from docsearch.cli.output import ExitCode
from docsearch.services.indexing import open_default_index

TOO_BIG = (str(MAX_ROW + 1), "9" * 5000)


@pytest.fixture(autouse=True)
def empty_index() -> None:
    """An index file without documents: the queries reach the database."""
    open_default_index().close()


@pytest.mark.parametrize("group", ["contracts", "invoices"])
@pytest.mark.parametrize("number", TOO_BIG, ids=["one-too-big", "very-long"])
def test_a_number_the_index_cannot_take_is_a_usage_error(group: str, number: str) -> None:
    for args in (["show", number], ["list", "--offset", number]):
        result = CliRunner().invoke(app, [group, *args])
        assert result.exit_code == ExitCode.USAGE, args[0]
        assert isinstance(result.exception, SystemExit)


@pytest.mark.parametrize("group", ["contracts", "invoices"])
def test_the_largest_number_is_accepted(group: str) -> None:
    listed = CliRunner().invoke(app, [group, "list", "--offset", str(MAX_ROW)])
    assert listed.exit_code == ExitCode.NO_RESULTS


def test_leading_zeros_do_not_change_an_id() -> None:
    assert parse_id("0" * 30 + "7") == 7
    assert parse_id("000") == 0
