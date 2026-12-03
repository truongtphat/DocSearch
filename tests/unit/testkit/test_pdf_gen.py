# PyMuPDF (pymupdf) ships without type hints, so mypy strict reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""Tests for set A: generated text PDFs must extract exactly to their ground truth."""

from __future__ import annotations

import difflib
import random
import re
from pathlib import Path

import pymupdf
import pytest

from docsearch.text.linebreaks import join_hyphenated_lines
from docsearch_testkit.corpus import fake_mst
from docsearch_testkit.pdf_gen import generate_set_a
from docsearch_testkit.truth import iter_truth, normalize_for_compare, truth_path

VIETNAMESE_LETTERS = "àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđĐ"
AMOUNT_PATTERNS = {
    "plain": r"(?<![\d.,])\d{7,}(?![\d.,])",
    "dot": r"\d{1,3}(?:\.\d{3})+(?![\d.,]|\s*(?:đ|VNĐ))",
    "comma": r"\d{1,3}(?:,\d{3})+(?![\d,.])",
    "dot_dong": r"\d{1,3}(?:\.\d{3})+ đ(?!\S)",
    "dot_vnd": r"\d{1,3}(?:\.\d{3})+ VNĐ",
}
DATE_PATTERNS = {
    "slash": r"\b\d{2}/\d{2}/\d{4}\b",
    "dash": r"\b\d{2}-\d{2}-\d{4}\b",
    "dot": r"\b\d{2}\.\d{2}\.\d{4}\b",
    "iso": r"\b\d{4}-\d{2}-\d{2}\b",
    "words": r"ngày \d{2} tháng \d{2} năm \d{4}",
}
MST_WEIGHTS = (31, 29, 23, 19, 17, 13, 7, 5, 3)
FAKE_MST_SAMPLES = 1000


@pytest.fixture(scope="module")
def generated(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A set of 15 documents shared by the module's tests."""
    out_dir = tmp_path_factory.mktemp("set_a")
    generate_set_a(out_dir, count=15)
    return out_dir


def _all_truth_text(root: Path) -> str:
    return "\n".join(unit.text for _, truth in iter_truth(root) for unit in truth.units)


def is_valid_mst(mst: str) -> bool:
    """Apply the official MST checksum: digit 10 must equal ``10 - (sum % 11)``."""
    if len(mst) != 10 or not mst.isdigit():
        return False
    check = 10 - (sum(int(d) * w for d, w in zip(mst[:9], MST_WEIGHTS, strict=True)) % 11)
    return check <= 9 and int(mst[9]) == check


def _page_diff(name: str, number: int, want: str, got: str) -> str:
    diff = difflib.unified_diff(
        want.splitlines(), got.splitlines(), fromfile="truth", tofile="extracted", lineterm=""
    )
    return f"{name} page {number}:\n" + "\n".join(diff)


def test_files_and_truth_exist(generated: Path) -> None:
    pdfs = sorted(generated.rglob("*.pdf"))
    assert len(pdfs) == 15
    for pdf in pdfs:
        assert truth_path(pdf).is_file(), f"missing truth for {pdf.name}"


def test_extracted_text_matches_truth(generated: Path) -> None:
    problems: list[str] = []
    for doc, truth in iter_truth(generated):
        with pymupdf.open(doc) as pdf:
            assert pdf.page_count == len(truth.units), doc.name
            for unit in truth.units:
                drawn = pdf.load_page(unit.number - 1).get_text("text").split("\n")
                got = normalize_for_compare("\n".join(join_hyphenated_lines(drawn)))
                want = normalize_for_compare(unit.text)
                if got != want:
                    problems.append(_page_diff(truth.file, unit.number, want, got))
    assert not problems, f"{len(problems)} page(s) differ:\n" + "\n".join(problems[:3])


def test_deterministic(generated: Path, tmp_path: Path) -> None:
    second = tmp_path / "again"
    generate_set_a(second, count=15)
    first_files = sorted(p.relative_to(generated).as_posix() for p in generated.rglob("*.pdf"))
    second_files = sorted(p.relative_to(second).as_posix() for p in second.rglob("*.pdf"))
    assert first_files == second_files
    for rel in first_files:
        original = truth_path(generated / rel).read_bytes()
        repeated = truth_path(second / rel).read_bytes()
        assert original == repeated, rel


def test_different_seed_changes_content(tmp_path: Path) -> None:
    generate_set_a(tmp_path / "seed_a", count=3, seed=1)
    generate_set_a(tmp_path / "seed_b", count=3, seed=2)
    assert _all_truth_text(tmp_path / "seed_a") != _all_truth_text(tmp_path / "seed_b")


def test_corpus_covers_vietnamese_letters(generated: Path) -> None:
    text = _all_truth_text(generated)
    missing = [ch for ch in VIETNAMESE_LETTERS if ch not in text]
    assert not missing, f"missing letters: {''.join(missing)}"


def test_formats_present(generated: Path) -> None:
    text = _all_truth_text(generated)
    for name, pattern in {**AMOUNT_PATTERNS, **DATE_PATTERNS}.items():
        assert re.search(pattern, text), f"format not found: {name}"


def test_nested_and_unicode_paths(generated: Path) -> None:
    rels = [p.relative_to(generated) for p in generated.rglob("*.pdf")]
    assert any(len(rel.parts) >= 8 for rel in rels), "no file at depth 8 or more"
    assert any(not rel.name.isascii() for rel in rels), "no non-ASCII file name"


def test_fake_mst_fails_checksum() -> None:
    rng = random.Random(42)
    msts = [fake_mst(rng) for _ in range(FAKE_MST_SAMPLES)]
    assert all(len(mst) == 10 and mst.isdigit() for mst in msts)
    valid = [mst for mst in msts if is_valid_mst(mst)]
    assert not valid, f"{len(valid)} generated MST(s) pass the checksum"
