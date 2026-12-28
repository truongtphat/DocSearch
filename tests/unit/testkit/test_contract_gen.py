# PyMuPDF (pymupdf) ships without type hints, so mypy strict reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""Tests of the synthetic contract set (M15-T02): determinism, families, text against truth.

Amounts and dates are re-read from the raw passage by the small parsers below, which do not
use the generator's formatting. Text comes from PyMuPDF (PDF) and the product Word extractor.
"""

from __future__ import annotations

import random
import re
from datetime import date
from decimal import Decimal
from pathlib import Path

import pymupdf
import pytest

from docsearch.domain.document_fields import DocumentType, RecordSource
from docsearch.text.tax_code import is_valid_tax_code
from docsearch_testkit.__main__ import main
from docsearch_testkit.contract_gen import (
    ALL_FAMILIES,
    WIDE_CONTRACTS,
    WIDE_LOOK_ALIKES,
    ContractSet,
    generate_contracts,
)
from docsearch_testkit.contract_held_out import HELD_OUT_CONTRACTS
from docsearch_testkit.contract_held_out_look import HELD_OUT_LOOK_ALIKES
from docsearch_testkit.contract_real_families import (
    REAL_FAMILIES,
    REAL_LOOK_ALIKES,
)
from docsearch_testkit.contract_tuning import TUNING_CONTRACTS
from docsearch_testkit.contract_tuning_second import SECOND_CONTRACTS
from docsearch_testkit.field_truth import (
    CONTRACT_VALUE,
    CURRENCY,
    DURATION,
    END_DATE,
    PARTY_NAME,
    PARTY_TAX_CODE,
    PAYMENT_TERMS,
    Split,
    fields_path,
    read_fields,
)
from docsearch_testkit.look_alikes import (
    GUARANTEE_LOOK_ALIKES,
    SECOND_LOOK_ALIKES,
    TUNING_LOOK_ALIKES,
)
from tests.unit.testkit.contract_probe import (
    AMOUNT_RE,
    CURRENCY_OF,
    DATE_RE,
    LAW_TEXT,
    _collapse,
    _contracts,
    _contracts_all,
    _docx_text,
    _named,
    _parse_amount,
    _parse_date,
    _pdf_pages,
    _pdf_text,
    _truth_of,
)

PER_FAMILY = 2
SEED = 15


@pytest.fixture(scope="module")
def contract_set(tmp_path_factory: pytest.TempPathFactory) -> ContractSet:
    """Two documents per family, no scans: shared by most tests of this module."""
    folder = tmp_path_factory.mktemp("contracts")
    return generate_contracts(folder, per_family=PER_FAMILY, scans_per_family=0)


def _tree(folder: Path) -> dict[str, bytes]:
    return {
        path.relative_to(folder).as_posix(): path.read_bytes()
        for path in sorted(folder.rglob("*"))
        if path.is_file()
    }


def test_same_seed_gives_identical_bytes_for_every_file(
    tmp_path: Path, contract_set: ContractSet
) -> None:
    again = generate_contracts(tmp_path / "again", per_family=PER_FAMILY, scans_per_family=0)
    first = _tree(contract_set.root)
    assert first == _tree(again.root)
    assert any(name.endswith(".docx") for name in first)
    assert any(name.endswith(".pdf") for name in first)


def test_another_seed_gives_other_bytes(tmp_path: Path, contract_set: ContractSet) -> None:
    other = generate_contracts(
        tmp_path / "other", seed=SEED + 1, per_family=PER_FAMILY, scans_per_family=0
    )
    first, second = _tree(contract_set.root), _tree(other.root)
    assert first["tuning/sale_00.pdf"] != second["tuning/sale_00.pdf"]
    assert first["tuning/sale_00.docx"] != second["tuning/sale_00.docx"]


def test_families_and_split(contract_set: ContractSet) -> None:
    # M15-T43: the second group (freight, bilingual maintenance, loan and two look-alikes) moved
    # from held out to tuning; six new held-out contracts and two new look-alikes replace them.
    assert len(TUNING_CONTRACTS) == 5
    assert len(SECOND_CONTRACTS) == 3
    assert len(HELD_OUT_CONTRACTS) >= 6
    assert len(TUNING_LOOK_ALIKES) == 4
    assert len(SECOND_LOOK_ALIKES) == 2
    assert len(HELD_OUT_LOOK_ALIKES) == 2
    tuning = {item.family for item in contract_set.files if item.split is Split.TUNING}
    held = {item.family for item in contract_set.files if item.split is Split.HELD_OUT}
    moved = (*SECOND_CONTRACTS, *SECOND_LOOK_ALIKES)
    assert {family.name for family in (*TUNING_CONTRACTS, *moved)} <= tuning
    assert {family.name for family in (*HELD_OUT_CONTRACTS, *HELD_OUT_LOOK_ALIKES)} <= held
    assert not {family.name for family in moved} & held


def test_counts_by_split_and_source(contract_set: ContractSet) -> None:
    tuning_documents = (
        len(TUNING_CONTRACTS)
        + len(SECOND_CONTRACTS)
        + len(TUNING_LOOK_ALIKES)
        + len(SECOND_LOOK_ALIKES)
        + len(WIDE_CONTRACTS)
        + len(WIDE_LOOK_ALIKES)
        + len(GUARANTEE_LOOK_ALIKES)
        + len(REAL_FAMILIES)
    )
    held_documents = len(HELD_OUT_CONTRACTS) + len(HELD_OUT_LOOK_ALIKES)
    assert contract_set.count(Split.TUNING, RecordSource.TEXT) == tuning_documents * PER_FAMILY
    assert contract_set.count(Split.HELD_OUT, RecordSource.TEXT) == held_documents * PER_FAMILY
    assert contract_set.count(Split.TUNING, RecordSource.WORD) == tuning_documents * PER_FAMILY
    assert contract_set.count(Split.TUNING, RecordSource.SCAN) == 0


def test_every_document_has_a_fields_sidecar(contract_set: ContractSet) -> None:
    for item in contract_set.files:
        assert fields_path(contract_set.root / item.path).is_file(), item.path
    assert (contract_set.root / "contract_set.json").is_file()


def test_text_matches_truth_in_every_pdf(contract_set: ContractSet) -> None:
    checked = 0
    for item in contract_set.files:
        if item.source is not RecordSource.TEXT:
            continue
        pages = _pdf_pages(contract_set.root / item.path)
        for field in _truth_of(contract_set.root, item):
            assert 1 <= field.page <= len(pages), item.path
            current = _collapse(pages[field.page - 1])
            following = _collapse(pages[field.page]) if field.page < len(pages) else ""
            joined = f"{current} {following}"
            assert _collapse(field.raw) in joined, (item.path, field.name)
            checked += 1
    assert checked > 100


def test_text_matches_truth_in_every_word_file(contract_set: ContractSet) -> None:
    checked = 0
    for item in contract_set.files:
        if item.source is not RecordSource.WORD:
            continue
        text = _docx_text(contract_set.root / item.path)
        for field in _truth_of(contract_set.root, item):
            assert field.page == 1
            assert _collapse(field.raw) in text, (item.path, field.name)
            checked += 1
    assert checked > 50


def test_value_agrees_with_raw(contract_set: ContractSet) -> None:
    for item in _contracts_all(contract_set):
        for field in _truth_of(contract_set.root, item):
            if isinstance(field.value, date):
                assert _parse_date(field.raw) == field.value, (item.path, field.name)
            if field.name == CONTRACT_VALUE:
                assert _parse_amount(field.raw) == field.value, item.path
            if field.name == CURRENCY:
                assert CURRENCY_OF[field.raw] == field.value, item.path


def test_every_tax_code_fails_the_check_digit(contract_set: ContractSet) -> None:
    seen = 0
    for item in _contracts_all(contract_set):
        for field in _truth_of(contract_set.root, item):
            if field.name == PARTY_TAX_CODE:
                assert not is_valid_tax_code(str(field.value)), item.path
                seen += 1
    assert seen > 0


def test_traps_are_present_by_their_effect(contract_set: ContractSet) -> None:
    root = contract_set.root
    labour = _contracts(contract_set, "labour")
    assert labour
    for item in labour:
        fields = _truth_of(root, item)
        assert _named(fields, CONTRACT_VALUE) is None, "labour has no contract value"
        assert _named(fields, PARTY_NAME, 1) is not None
        assert _named(fields, PARTY_TAX_CODE, 1) is None, "a worker with no tax code"
    for item in _contracts(contract_set, "freight"):
        fields = _truth_of(root, item)
        assert _named(fields, DURATION) is not None
        assert _named(fields, END_DATE) is None, "duration instead of an end date"
        assert LAW_TEXT in _pdf_text(root, item), "law number that looks like a contract"
    for item in _contracts(contract_set, "service"):
        code = _named(_truth_of(root, item), PARTY_TAX_CODE)
        assert code is not None and str(code.value).endswith("-001"), "branch tax code"
    for item in _contracts(contract_set, "sale"):
        buyer = _named(_truth_of(root, item), PARTY_NAME, 1)
        assert buyer is not None and "\n" in buyer.raw, "name over two lines"
    for family in ("lease", "loan"):
        for item in _contracts(contract_set, family):
            amounts = len(AMOUNT_RE.findall(_pdf_text(root, item)))
            assert amounts > 1, f"{family}: amounts other than the contract value"


def test_other_dates_are_in_the_text(contract_set: ContractSet) -> None:
    root = contract_set.root
    for family in ("freight", "loan"):
        for item in _contracts(contract_set, family):
            fields = _truth_of(root, item)
            date_fields = sum(1 for field in fields if isinstance(field.value, date))
            dates_in_text = len(DATE_RE.findall(_pdf_text(root, item)))
            assert dates_in_text > date_fields, f"{family}: a date that is not a field"


def test_payment_terms_are_collapsed_passages(contract_set: ContractSet) -> None:
    for item in _contracts_all(contract_set):
        for field in _truth_of(contract_set.root, item):
            if field.name == PAYMENT_TERMS:
                assert field.value == _collapse(field.raw)


def test_contracts_are_two_to_four_pages(contract_set: ContractSet) -> None:
    for item in _contracts_all(contract_set):
        if item.source is RecordSource.TEXT:
            pages = len(_pdf_pages(contract_set.root / item.path))
            assert 2 <= pages <= 4, item.path


def test_look_alikes_are_not_contracts(contract_set: ContractSet) -> None:
    root = contract_set.root
    look_alikes = [item for item in contract_set.files if item.doc_type is None]
    assert {item.family for item in look_alikes} == {
        family.name
        for family in (
            *TUNING_LOOK_ALIKES,
            *SECOND_LOOK_ALIKES,
            *HELD_OUT_LOOK_ALIKES,
            *WIDE_LOOK_ALIKES,
            *GUARANTEE_LOOK_ALIKES,
            *REAL_LOOK_ALIKES,
        )
    }
    for item in look_alikes:
        assert _truth_of(root, item) == ()
        if item.source is RecordSource.TEXT:
            text = _pdf_text(root, item)
            assert "hợp đồng" in text, item.path
            assert re.search(r"\d{2}/\d{4}/", text), "a contract number in the text"


def test_scan_has_no_text_layer_and_the_same_fields(tmp_path: Path) -> None:
    result = generate_contracts(
        tmp_path / "scan",
        per_family=1,
        scan_profiles=("clean_300",),
        scans_per_family=1,
    )
    scan = result.root / "tuning" / "scans" / "sale_00__clean_300.pdf"
    pdf = result.root / "tuning" / "sale_00.pdf"
    doc = pymupdf.open(str(scan))
    try:
        layers = [page.get_text().strip() for page in doc]
        assert len(layers) == len(_pdf_pages(pdf))
    finally:
        doc.close()
    assert "".join(layers) == ""
    scan_truth = read_fields(scan)
    pdf_truth = read_fields(pdf)
    assert scan_truth.source is RecordSource.SCAN
    assert scan_truth.fields == pdf_truth.fields
    assert scan_truth.doc_type is DocumentType.CONTRACT
    again = generate_contracts(
        tmp_path / "scan_again",
        per_family=1,
        scan_profiles=("clean_300",),
        scans_per_family=1,
    )
    again_scan = again.root / "tuning" / "scans" / "sale_00__clean_300.pdf"
    assert again_scan.read_bytes() == scan.read_bytes()
    assert not Path(str(scan) + ".truth.json").exists()


def test_bad_arguments_raise_value_error(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="per family"):
        generate_contracts(tmp_path / "a", per_family=-1)
    with pytest.raises(ValueError, match="scans per family"):
        generate_contracts(tmp_path / "b", per_family=1, scans_per_family=-1)
    with pytest.raises(ValueError, match="unknown scan profile"):
        generate_contracts(
            tmp_path / "c", per_family=1, scan_profiles=("no_such_profile",), scans_per_family=1
        )


def test_cli_writes_the_set_and_prints_the_count(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main(["contracts", "--out", str(tmp_path / "set"), "--per-family", "1", "--scans", "1"])
    assert code == 0
    # Tuning: 20 contract families (the five first, the three of M15-T43's second group and the
    # twelve wide ones) and 10 look-alike families; held out: 6 contract and 2 look-alike
    # families. Each family gives a PDF, a Word file and one scan: 38 families, 114 files.
    assert (
        "generated 177 files (114 tuning, 18 held out, 45 look-alikes)" in capsys.readouterr().out
    )


def test_cli_negative_count_exits_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["contracts", "--out", str(tmp_path / "set"), "--per-family", "-1"])
    assert code == 2
    assert "error:" in capsys.readouterr().err


def test_test_parsers_read_the_written_forms() -> None:
    assert _parse_date("ngày 05 tháng 3 năm 2026") == date(2026, 3, 5)
    assert _parse_date("05/03/2026") == date(2026, 3, 5)
    assert _parse_date("19 January 2025") == date(2025, 1, 19)
    assert _parse_amount("1.250.000.000 đồng") == Decimal("1250000000")
    assert _parse_amount("USD 12,500.00") == Decimal("12500.00")


# M15-T40 step 1: the guarantee letter is a look-alike, the last family of the set.
def test_guarantee_letter_is_a_look_alike_before_the_new_held_out_families() -> None:
    # The new held-out families (M15-T43) come after the guarantee letter; the realistic
    # tuning families (M15-T46) come last, after the held-out ones.
    assert (
        ALL_FAMILIES[-len(REAL_FAMILIES) - len(HELD_OUT_CONTRACTS) - len(HELD_OUT_LOOK_ALIKES) - 1]
        is (GUARANTEE_LOOK_ALIKES[0])
    )
    assert ALL_FAMILIES[-len(REAL_FAMILIES) - 1] is HELD_OUT_LOOK_ALIKES[-1]
    assert ALL_FAMILIES[-1] is REAL_LOOK_ALIKES[-1]
    family = GUARANTEE_LOOK_ALIKES[0]
    assert (family.name, family.split) == ("guarantee_letter", Split.TUNING)
    draft = family.build(random.Random("15:guarantee_letter:0"))
    text = "\n".join(draft.paragraphs)
    assert draft.doc_type is None
    assert draft.fields == ()
    assert "BẢO LÃNH" in text
    assert "sau đây gọi là Nhà thầu" in text
    assert "Bảo lãnh này có hiệu lực trong 150 ngày kể từ ngày" in text
