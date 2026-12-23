"""``docsearch contracts`` with copies (M15-T22): the Copies column and note, ``show``'s copy
paths, the JSON keys ``copies`` and ``copy_files``, and the text of a contract without copies.

The synthetic contract set is indexed once per module into a module-local app-data folder. The
copies are taken from the sidecar truth (a Word file and a PDF of each contract).
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from decimal import Decimal
from pathlib import Path

import pytest
from typer.testing import CliRunner

from docsearch.cli.app import app
from docsearch.cli.commands.contracts_print import (
    COPIES_LINE,
    print_detail_text,
    print_list_text,
)
from docsearch.cli.output import ExitCode
from docsearch.common.paths import ENV_DATA_DIR
from docsearch.domain.contract_query import ContractDetail, ContractPage, ContractRow
from docsearch.domain.document_fields import DocumentRecord, DocumentType, RecordSource
from docsearch.domain.document_lists import DocumentSummary, DocumentTotals, StoredDocument
from docsearch.services.indexing import open_default_index
from tests.support.cli_env import ENV_CONFIG
from tests.support.contract_index import (
    KnownContract,
    index_contracts,
    truth_copy_counts,
    truth_copy_groups,
)


@pytest.fixture(scope="module", autouse=True)
def isolated_data_dir(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    """The app-data folder of this module: it holds the indexed set."""
    data_dir = tmp_path_factory.mktemp("cli_contract_copies") / "app-data"
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv(ENV_DATA_DIR, str(data_dir))
        patch.delenv(ENV_CONFIG, raising=False)
        yield data_dir


@pytest.fixture(scope="module")
def known(
    isolated_data_dir: Path, tmp_path_factory: pytest.TempPathFactory
) -> tuple[KnownContract, ...]:
    return index_contracts(tmp_path_factory.mktemp("cli_copies_docs") / "docs", open_default_index)


@pytest.fixture(scope="module")
def first_pair(known: tuple[KnownContract, ...]) -> tuple[KnownContract, KnownContract]:
    group = truth_copy_groups(known)[0]
    assert len(group) == 2, "a Word file and a PDF of one contract"
    return group[0], group[1]


def test_text_list_has_a_copies_column_and_the_note(
    runner: CliRunner, known: tuple[KnownContract, ...]
) -> None:
    result = runner.invoke(app, ["contracts", "list", "--limit", "1000"])

    assert result.exit_code == ExitCode.OK
    assert result.stdout.splitlines()[0].split()[-1] == "Copies"
    assert COPIES_LINE in result.stdout.splitlines()
    assert known, "the set has contracts"


def test_json_list_gives_the_copies_each_contract_has(
    runner: CliRunner, known: tuple[KnownContract, ...]
) -> None:
    result = runner.invoke(app, ["--json", "contracts", "list", "--limit", "1000"])

    payload = json.loads(result.stdout)
    copies = {row["id"]: row["copies"] for row in payload["contracts"]}
    assert copies == truth_copy_counts(known)


def test_show_text_names_the_other_file(
    runner: CliRunner, first_pair: tuple[KnownContract, KnownContract]
) -> None:
    first, second = first_pair

    result = runner.invoke(app, ["contracts", "show", str(first.record_id)])

    lines = result.stdout.splitlines()
    assert result.exit_code == ExitCode.OK
    assert "Copies:" in lines
    assert lines[lines.index("Copies:") + 1] == f"  {second.path}"


def test_show_json_gives_the_copy_count_and_the_other_paths(
    runner: CliRunner, first_pair: tuple[KnownContract, KnownContract]
) -> None:
    first, second = first_pair

    result = runner.invoke(app, ["--json", "contracts", "show", str(first.record_id)])

    detail = json.loads(result.stdout)
    assert detail["copies"] == 1
    assert detail["copy_files"] == [str(second.path)]


def _row(copies: int, value: Decimal | None = Decimal("1200000")) -> ContractRow:
    summary = DocumentSummary(
        id=7,
        file_id=3,
        doc_type=DocumentType.CONTRACT,
        title="Synthetic title",
        number="SYN-1",
        main_date=None,
        end_date=None,
        currency="VND" if value is not None else None,
        value=value,
        value_settled=value is not None,
        check_count=0,
        copies=copies,
    )
    return ContractRow(summary, Path("synthetic.pdf"), ("Synthetic Party",), None)


def test_list_text_shows_a_dash_and_no_note_without_copies(
    capsys: pytest.CaptureFixture[str],
) -> None:
    page = ContractPage((_row(0),), 1, 0)
    totals = (DocumentTotals("VND", 1, Decimal("1200000"), 0, 0),)

    print_list_text(page, totals)

    out = capsys.readouterr().out
    lines = out.splitlines()
    assert lines[0].split()[-1] == "Copies"
    assert lines[2].split()[-1] == "-"  # line 1 is the rule under the header
    assert COPIES_LINE not in out


def test_list_text_shows_the_count_and_the_note_for_copies(
    capsys: pytest.CaptureFixture[str],
) -> None:
    page = ContractPage((_row(2),), 1, 0)

    print_list_text(page, ())

    out = capsys.readouterr().out
    assert out.splitlines()[2].split()[-1] == "2"  # line 1 is the rule under the header
    assert COPIES_LINE in out


def test_totals_with_copies_give_the_note_even_on_a_page_without_them(
    capsys: pytest.CaptureFixture[str],
) -> None:
    page = ContractPage((_row(0),), 2, 0)
    totals = (DocumentTotals("VND", 1, Decimal("1200000"), 0, 1),)

    print_list_text(page, totals)

    assert COPIES_LINE in capsys.readouterr().out


def test_show_text_without_copies_says_none(capsys: pytest.CaptureFixture[str]) -> None:
    row = _row(0)
    record = DocumentRecord(DocumentType.CONTRACT, RecordSource.TEXT, 1, ())
    detail = ContractDetail(
        stored=StoredDocument(id=7, file_id=3, content_hash="h", record=record),
        row=row,
    )

    print_detail_text(detail)

    assert "Copies: -" in capsys.readouterr().out.splitlines()
