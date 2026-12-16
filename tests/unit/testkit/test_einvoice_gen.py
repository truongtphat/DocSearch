"""Tests of the synthetic e-invoice set (M13-T02): determinism, truth, rules, bad files, CLI.

The XML is read back with the standard library only (``einvoice_probe``) and every rule is
recomputed there. The product reader (M13-T03) and checks (M13-T04) are not used.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from decimal import Decimal, InvalidOperation
from pathlib import Path

import pytest

from docsearch.domain.invoice import InvoiceKind
from docsearch_testkit.__main__ import main
from docsearch_testkit.einvoice_gen import EInvoiceSet, generate_einvoices
from docsearch_testkit.einvoice_truth import invoice_from_json, invoice_to_json, read_truth
from tests.unit.testkit.einvoice_probe import (
    _depth,
    _failing_rules,
    _local,
    _text_of_first,
    read_invoice,
)

SEED_A = 13
COUNT = 3
MAX_DEPTH = 64
FIVE_MB = 5 * 1024 * 1024


SEED_A = 13


COUNT = 3


MAX_DEPTH = 64


FIVE_MB = 5 * 1024 * 1024


def _tree(folder: Path) -> dict[str, bytes]:
    return {
        path.relative_to(folder).as_posix(): path.read_bytes()
        for path in sorted(folder.rglob("*"))
        if path.is_file()
    }


def _generate(folder: Path, seed: int = SEED_A, count: int = COUNT) -> EInvoiceSet:
    return generate_einvoices(folder, seed=seed, count=count)


def _truth_files(result: EInvoiceSet, *groups: str) -> list[Path]:
    return [result.root / item.path for item in result.files if item.group in groups]


def test_deterministic(tmp_path: Path) -> None:
    first = _generate(tmp_path / "a")
    second = _generate(tmp_path / "b")
    assert _tree(first.root) == _tree(second.root)
    assert any(name.endswith(".pdf") for name in _tree(first.root))
    other = _generate(tmp_path / "c", seed=SEED_A + 1)
    assert _tree(other.root) != _tree(first.root)


def test_every_xml_parses_back_to_truth(tmp_path: Path) -> None:
    result = _generate(tmp_path)
    checked = 0
    for path in _truth_files(result, "good", "broken", "bulk"):
        truth = read_truth(path.parent / f"{path.name}.truth.json")
        assert truth.invoice is not None
        assert read_invoice(path) == truth.invoice, path.name
        assert invoice_from_json(invoice_to_json(truth.invoice)) == truth.invoice
        checked += 1
    assert checked == 12 + 10 + COUNT


def test_good_invoices_are_consistent(tmp_path: Path) -> None:
    result = _generate(tmp_path)
    for path in _truth_files(result, "good", "bulk"):
        truth = read_truth(path.parent / f"{path.name}.truth.json")
        assert truth.expected_flags == ()
        assert truth.invoice is not None
        assert _failing_rules(truth.invoice) == set(), path.name


def test_each_broken_case_breaks_exactly_its_rule(tmp_path: Path) -> None:
    result = _generate(tmp_path)
    rules = set()
    for path in _truth_files(result, "broken"):
        truth = read_truth(path.parent / f"{path.name}.truth.json")
        assert truth.invoice is not None
        assert len(truth.expected_flags) == 1, path.name
        assert _failing_rules(truth.invoice) == set(truth.expected_flags), path.name
        rules.update(truth.expected_flags)
    assert rules == {
        "tax_code",
        "line_amount",
        "rate_sum",
        "total",
        "vat_rate",
        "date",
        "words",
        "currency",
    }


def test_bad_files_have_their_property(tmp_path: Path) -> None:
    result = _generate(tmp_path)
    folder = result.root / "bad"
    data = {path.name: path.read_bytes() for path in folder.glob("*.xml")}
    assert len(data) == 10
    assert b"<!DOCTYPE" in data["bad_01_doctype.xml"]
    assert b"<!DOCTYPE" in data["bad_02_billion_laughs.xml"]
    assert b'SYSTEM "file:///' in data["bad_03_external_entity.xml"]
    assert _depth(ET.fromstring(data["bad_04_deep_nesting.xml"])) > MAX_DEPTH
    assert len(data["bad_05_huge.xml"]) > FIVE_MB
    with pytest.raises(ET.ParseError):
        ET.fromstring(data["bad_06_truncated.xml"])
    with pytest.raises(UnicodeDecodeError):
        data["bad_07_wrong_encoding.xml"].decode("utf-8")
    assert ET.fromstring(data["bad_08_not_invoice.xml"]).tag == "Catalog"
    assert not any(
        _local(n.tag) == "SHDon" for n in ET.fromstring(data["bad_09_missing_shdon.xml"]).iter()
    )
    bad_quantity = _text_of_first(ET.fromstring(data["bad_10_bad_number.xml"]), "SLuong")
    assert bad_quantity == "abc"
    with pytest.raises(InvalidOperation):
        Decimal(bad_quantity)
    for name in data:
        assert read_truth(folder / f"{name}.truth.json").invoice is None


def test_no_valid_tax_code_written_outside_out_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    monkeypatch.chdir(cwd)
    out = tmp_path / "out"
    _generate(out)
    written = [p for p in tmp_path.rglob("*") if p.is_file()]
    assert written
    assert all(out in p.parents for p in written)
    assert list(cwd.iterdir()) == []


def test_cli_einvoices(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out = tmp_path / "cli"
    assert main(["einvoices", "--out", str(out), "--count", str(COUNT)]) == 0
    expected = f"generated {12 + 10 + 10 + COUNT} files ({12 + COUNT} good, 10 broken, 10 bad)"
    assert capsys.readouterr().out.strip() == expected
    assert (out / "einvoice_set.json").is_file()


def test_cli_refuses_negative_count(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["einvoices", "--out", str(tmp_path / "neg"), "--count", "-1"]) == 2
    assert "count must not be negative" in capsys.readouterr().err


def test_invoice_kinds_and_branch_seller_are_written(tmp_path: Path) -> None:
    result = _generate(tmp_path)
    by_name = {item.path: item for item in result.files}
    assert by_name["good/good_06_adjustment.xml"].group == "good"
    adjustment = read_invoice(result.root / "good" / "good_06_adjustment.xml")
    assert adjustment.kind is InvoiceKind.ADJUSTMENT
    assert adjustment.related_invoice is not None
    branch = read_invoice(result.root / "good" / "good_12_branch_seller.xml")
    assert branch.seller.tax_code is not None and branch.seller.tax_code.endswith("-001")
    usd = read_invoice(result.root / "good" / "good_05_usd.xml")
    assert usd.exchange_rate == Decimal(25000)
    assert usd.currency == "USD"


def test_discount_reduces_its_rate_base_before_vat(tmp_path: Path) -> None:
    result = _generate(tmp_path)
    inv = read_invoice(result.root / "good" / "good_04_discount.xml")
    goods = sum(
        (item.amount or Decimal(0) for item in inv.lines if not item.is_discount_line), Decimal(0)
    )
    assert inv.discount_total == Decimal(200000)
    assert inv.subtotal == goods - Decimal(200000)
    assert inv.total == inv.subtotal + inv.vat_total
    assert inv.rate_summaries[0].vat_amount == inv.subtotal * Decimal("0.10")
