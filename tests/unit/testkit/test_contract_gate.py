# PyMuPDF (pymupdf) ships without type hints, so mypy strict reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""Tests of the gate set of the synthetic contracts (M15-T21).

The gate is written only on request (``splits=(Split.GATE,)`` or ``contracts --gate``). The
tests check determinism, that every truth passage is in its PDF page or Word file, that the
values agree with their passages, that no generated tax code passes the check digit, that no
long sentence is shared with the tuning or held-out families, and that the default output has
no gate document. Failure messages name files and families, never document text.
"""

from __future__ import annotations

import json
import random
import re
import xml.etree.ElementTree as ET
import zipfile
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Final

import pymupdf
import pytest

from docsearch.domain.document_fields import DocumentType, RecordSource
from docsearch.text.tax_code import is_valid_tax_code
from docsearch_testkit.__main__ import main
from docsearch_testkit.contract_gate import GATE_CONTRACTS, GATE_LOOK_ALIKES
from docsearch_testkit.contract_gen import ContractFile, ContractSet, generate_contracts
from docsearch_testkit.contract_held_out import HELD_OUT_CONTRACTS
from docsearch_testkit.contract_held_out_look import HELD_OUT_LOOK_ALIKES
from docsearch_testkit.contract_parts import CLAUSES, CLOSING, NATIONAL_HEADER, Family
from docsearch_testkit.contract_tuning import TUNING_CONTRACTS
from docsearch_testkit.contract_tuning_second import SECOND_CONTRACTS
from docsearch_testkit.field_truth import (
    APPENDIX_OF,
    CONTRACT_VALUE,
    DURATION,
    END_DATE,
    PARTY_TAX_CODE,
    PAYMENT_TERMS,
    START_DATE,
    TITLE,
    FieldTruth,
    Split,
    read_fields,
)
from docsearch_testkit.look_alikes import SECOND_LOOK_ALIKES, TUNING_LOOK_ALIKES

PER_FAMILY: Final = 2
SEED: Final = 15
GATE_FAMILY_COUNT: Final = len(GATE_CONTRACTS) + len(GATE_LOOK_ALIKES)
LOOK_ALIKE_NAMES: Final = frozenset(family.name for family in GATE_LOOK_ALIKES)
CONTRACT_NAMES: Final = frozenset(family.name for family in GATE_CONTRACTS)
MIN_WORDS: Final = 8
SENTENCE_END: Final = re.compile(r"(?<=[.;!?])\s+")
VI_LONG_DATE: Final = re.compile(r"ngày (\d{2}) tháng (\d{1,2}) năm (\d{4})")
SHORT_DATE: Final = re.compile(r"(\d{2})/(\d{2})/(\d{4})")
ENGLISH_DATE: Final = re.compile(r"([A-Za-z]+) (\d{1,2}), (\d{4})")
AMOUNT: Final = re.compile(r"\d[\d.,]*\d|\d")
ENGLISH_MONTHS: Final[dict[str, int]] = {
    name: number
    for number, name in enumerate(
        (
            "January",
            "February",
            "March",
            "April",
            "May",
            "June",
            "July",
            "August",
            "September",
            "October",
            "November",
            "December",
        ),
        start=1,
    )
}


@pytest.fixture(scope="module")
def gate_set(tmp_path_factory: pytest.TempPathFactory) -> ContractSet:
    """Two documents per gate family, no scans: shared by most tests of this module."""
    folder = tmp_path_factory.mktemp("gate")
    return generate_contracts(
        folder, per_family=PER_FAMILY, scans_per_family=0, splits=(Split.GATE,)
    )


def _tree(folder: Path) -> dict[str, bytes]:
    return {
        path.relative_to(folder).as_posix(): path.read_bytes()
        for path in sorted(folder.rglob("*"))
        if path.is_file()
    }


def _collapse(text: str) -> str:
    return " ".join(text.split())


def _pdf_pages(path: Path) -> list[str]:
    document = pymupdf.open(str(path))
    try:
        return [page.get_text() for page in document]
    finally:
        document.close()


def _word_text(path: Path) -> str:
    with zipfile.ZipFile(path) as archive:
        root = ET.fromstring(archive.read("word/document.xml"))
    parts: list[str] = []
    for element in root.iter():
        tag = element.tag.rsplit("}", 1)[-1]
        if tag == "t":
            parts.append(element.text or "")
        elif tag in ("br", "p"):
            parts.append("\n")
    return "".join(parts)


def _parse_date(raw: str) -> date | None:
    """Re-read a written date: Vietnamese long form, ``DD/MM/YYYY`` or ``Month D, YYYY``."""
    long_form = VI_LONG_DATE.search(raw)
    if long_form is not None:
        return date(int(long_form[3]), int(long_form[2]), int(long_form[1]))
    short = SHORT_DATE.fullmatch(raw.strip())
    if short is not None:
        return date(int(short[3]), int(short[2]), int(short[1]))
    english = ENGLISH_DATE.search(raw)
    month = ENGLISH_MONTHS.get(english[1]) if english is not None else None
    if english is None or month is None:
        return None
    return date(int(english[3]), month, int(english[2]))


def _parse_amount(raw: str) -> Decimal | None:
    """Re-read the first amount: dots are thousands separators, except in ``USD 1,000.00``."""
    found = AMOUNT.search(raw)
    if found is None:
        return None
    if "USD" in raw:
        return Decimal(found[0].replace(",", ""))
    return Decimal(found[0].replace(".", ""))


def _truths(
    contract_set: ContractSet, source: RecordSource
) -> list[tuple[ContractFile, FieldTruth]]:
    """Each document of ``source`` with its truth, read from its sidecar."""
    return [
        (item, read_fields(contract_set.root / item.path))
        for item in contract_set.files
        if item.source is source
    ]


def _names(truth: FieldTruth) -> set[str]:
    return {field.name for field in truth.fields}


def test_five_families_and_two_look_alikes_in_the_gate() -> None:
    assert len(GATE_CONTRACTS) == 5
    assert len(GATE_LOOK_ALIKES) == 2
    assert all(family.split is Split.GATE for family in (*GATE_CONTRACTS, *GATE_LOOK_ALIKES))


def test_gate_set_is_deterministic_for_a_seed(tmp_path: Path, gate_set: ContractSet) -> None:
    again = generate_contracts(
        tmp_path / "again", per_family=PER_FAMILY, scans_per_family=0, splits=(Split.GATE,)
    )
    first = _tree(gate_set.root)
    assert first == _tree(again.root)
    assert len(gate_set.files) == 2 * PER_FAMILY * GATE_FAMILY_COUNT
    assert {item.split for item in gate_set.files} == {Split.GATE}


def test_default_output_has_no_gate_document(tmp_path: Path) -> None:
    default = generate_contracts(tmp_path / "default", per_family=1, scans_per_family=0)
    assert all(item.split is not Split.GATE for item in default.files)
    assert not (default.root / "gate").exists()
    explicit = generate_contracts(
        tmp_path / "explicit",
        per_family=1,
        scans_per_family=0,
        splits=(Split.TUNING, Split.HELD_OUT),
    )
    assert _tree(default.root) == _tree(explicit.root)


def test_gate_scans_have_no_text_layer_and_the_same_fields(tmp_path: Path) -> None:
    result = generate_contracts(
        tmp_path / "scanned",
        per_family=1,
        scan_profiles=("clean_300",),
        scans_per_family=1,
        splits=(Split.GATE,),
    )
    for item in result.files:
        if item.source is not RecordSource.TEXT:
            continue
        pdf = result.root / item.path
        scan = pdf.parent / "scans" / f"{pdf.stem}__clean_300.pdf"
        assert scan.is_file(), item.path
        assert read_fields(scan).fields == read_fields(pdf).fields, item.path
        assert read_fields(scan).source is RecordSource.SCAN


def test_every_truth_passage_is_in_its_pdf_page(gate_set: ContractSet) -> None:
    checked = 0
    for item, truth in _truths(gate_set, RecordSource.TEXT):
        pages = _pdf_pages(gate_set.root / item.path)
        for field in truth.fields:
            assert 1 <= field.page <= len(pages), item.path
            current = _collapse(pages[field.page - 1])
            following = _collapse(pages[field.page]) if field.page < len(pages) else ""
            assert _collapse(field.raw) in f"{current} {following}", (item.path, field.name)
            checked += 1
    assert checked > 100


def test_every_truth_passage_is_in_its_word_file(gate_set: ContractSet) -> None:
    checked = 0
    for item, truth in _truths(gate_set, RecordSource.WORD):
        text = _collapse(_word_text(gate_set.root / item.path))
        for field in truth.fields:
            assert field.page == 1, item.path
            assert _collapse(field.raw) in text, (item.path, field.name)
            checked += 1
    assert checked > 100


def test_values_agree_with_their_passages(gate_set: ContractSet) -> None:
    dates = 0
    for item, truth in _truths(gate_set, RecordSource.TEXT):
        for field in truth.fields:
            if isinstance(field.value, date):
                assert _parse_date(field.raw) == field.value, (item.path, field.name)
                dates += 1
            if field.name == CONTRACT_VALUE:
                assert _parse_amount(field.raw) == field.value, (item.path, field.name)
    assert dates >= 2 * PER_FAMILY * len(CONTRACT_NAMES)


def test_every_generated_tax_code_fails_the_check_digit(gate_set: ContractSet) -> None:
    seen = 0
    for item, truth in _truths(gate_set, RecordSource.TEXT):
        for field in truth.fields:
            if field.name == PARTY_TAX_CODE:
                assert not is_valid_tax_code(str(field.value)), item.path
                seen += 1
    assert seen > 0


def test_contracts_are_two_to_four_pages_and_typed(gate_set: ContractSet) -> None:
    for item, truth in _truths(gate_set, RecordSource.TEXT):
        if item.family in LOOK_ALIKE_NAMES:
            assert truth.doc_type is None, item.path
            continue
        assert truth.doc_type is DocumentType.CONTRACT, item.path
        assert 2 <= len(_pdf_pages(gate_set.root / item.path)) <= 4, item.path


def test_look_alikes_carry_no_fields(gate_set: ContractSet) -> None:
    look_alikes = [item for item in gate_set.files if item.family in LOOK_ALIKE_NAMES]
    assert {item.family for item in look_alikes} == LOOK_ALIKE_NAMES
    for item in look_alikes:
        truth = read_fields(gate_set.root / item.path)
        assert truth.fields == () and truth.doc_type is None, item.path


def test_families_carry_their_shape(gate_set: ContractSet) -> None:
    by_family: dict[str, list[FieldTruth]] = {}
    for item, truth in _truths(gate_set, RecordSource.TEXT):
        by_family.setdefault(item.family, []).append(truth)
    assert set(by_family) == CONTRACT_NAMES | LOOK_ALIKE_NAMES
    for truth in by_family["gt_agency"]:
        assert any(field.name == TITLE and "\n" in field.raw for field in truth.fields)
    for truth in by_family["gt_distribution"]:
        assert DURATION in _names(truth) and END_DATE not in _names(truth)
        assert all(field.raw.isascii() for field in truth.fields if field.name == PAYMENT_TERMS)
    for truth in by_family["gt_subcontract"]:
        assert START_DATE in _names(truth) and END_DATE in _names(truth)
        assert CONTRACT_VALUE in _names(truth)
    for truth in by_family["gt_partnership"]:
        assert CONTRACT_VALUE not in _names(truth) and END_DATE not in _names(truth)
    for truth in by_family["gt_amendment"]:
        assert APPENDIX_OF in _names(truth)
        # M15-T43: both parties are companies with a tax code (no person without one).
        assert any(f.name == PARTY_TAX_CODE and f.index == 1 for f in truth.fields)


def _segments(text: str) -> set[str]:
    """The sentences of ``text``: lines cut after ``.``, ``;``, ``!`` or ``?``, at least 8 words.

    A line with no final mark (a bare company or person name, a heading) is not a sentence and
    is not compared. Lower case, one space between words.
    """
    found: set[str] = set()
    for line in text.split("\n"):
        for part in SENTENCE_END.split(line.strip()):
            words = part.lower().split()
            if len(words) >= MIN_WORDS and part.endswith((".", ";", "!", "?")):
                found.add(" ".join(words))
    return found


def _family_sentences(families: tuple[Family, ...]) -> dict[str, set[str]]:
    """Sentences of the drafts of each family, for the seed and draft numbers of the set."""
    result: dict[str, set[str]] = {}
    for family in families:
        sentences: set[str] = set()
        for n in range(PER_FAMILY + 1):
            draft = family.build(random.Random(f"{SEED}:{family.name}:{n}"))
            sentences |= _segments("\n".join(draft.paragraphs))
        result[family.name] = sentences
    return result


def test_no_long_sentence_is_shared_with_tuning_or_held_out() -> None:
    others: set[str] = set()
    for sentences in _family_sentences(
        (
            *TUNING_CONTRACTS,
            *SECOND_CONTRACTS,
            *HELD_OUT_CONTRACTS,
            *TUNING_LOOK_ALIKES,
            *SECOND_LOOK_ALIKES,
            *HELD_OUT_LOOK_ALIKES,
        )
    ).values():
        others |= sentences
    exempt = _segments("\n".join((*NATIONAL_HEADER, *CLAUSES, CLOSING)))
    gate = _family_sentences((*GATE_CONTRACTS, *GATE_LOOK_ALIKES))
    shared = sorted(name for name, sentences in gate.items() if (sentences & others) - exempt)
    assert shared == []


def test_cli_writes_only_the_gate_set(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    folder = tmp_path / "set"
    code = main(["contracts", "--out", str(folder), "--gate", "--per-family", "1", "--scans", "0"])
    assert code == 0
    assert f"generated {2 * GATE_FAMILY_COUNT} gate files" in capsys.readouterr().out
    data = json.loads((folder / "contract_set.json").read_text(encoding="utf-8"))
    assert {item["split"] for item in data["files"]} == {"gate"}


def test_empty_split_list_raises_value_error(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="split"):
        generate_contracts(tmp_path / "none", per_family=1, scans_per_family=0, splits=())
