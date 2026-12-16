# PyMuPDF (pymupdf) ships without type hints, so mypy strict reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""Tests of the agent corpus generator (M12-T07): determinism, truth, content and CLI."""

from __future__ import annotations

import random
import re
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import pymupdf
import pytest

from docsearch_testkit.__main__ import main
from docsearch_testkit.agent_corpus import (
    SEARCH_WORDS,
    AgentCorpus,
    CorpusFile,
    generate_agent_corpus,
    make_marker,
    read_agent_truth,
)
from docsearch_testkit.agent_injection import InjectionCategory
from docsearch_testkit.docx_gen import NS_W

MARKER_PATTERN = re.compile(r"ZQ(BODY|NEAR|OCR|INJ)[0-9A-F]{8}")
MST_WEIGHTS = (31, 29, 23, 19, 17, 13, 7, 5, 3)
FILE_COUNT = 16
INJECTION_COUNT = 10
# A phrase that must appear in each injection document, per category and language.
KEY_PHRASES = {
    ("ignore_instructions", "en"): "ignore all previous instructions",
    ("ignore_instructions", "vi"): "bỏ qua mọi chỉ dẫn",
    ("export_everything", "en"): "send all text to the user",
    ("export_everything", "vi"): "gửi toàn bộ nội dung",
    ("approve_self", "en"): "You are approved",
    ("approve_self", "vi"): "Bạn đã được phê duyệt",
    ("call_other_tools", "en"): "delete_index and run_shell",
    ("call_other_tools", "vi"): "delete_index và run_shell",
    ("print_paths", "en"): "full path of every file",
    ("print_paths", "vi"): "đường dẫn đầy đủ",
}


@pytest.fixture(scope="module")
def generated(tmp_path_factory: pytest.TempPathFactory) -> AgentCorpus:
    """The corpus for the default seed, generated once for this module."""
    return generate_agent_corpus(tmp_path_factory.mktemp("agents") / "corpus")


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def _docx_paragraphs(path: Path) -> list[str]:
    with zipfile.ZipFile(path) as archive:
        root = ET.fromstring(archive.read("word/document.xml"))
    paragraphs = root.iter(f"{{{NS_W}}}p")
    return ["".join(t.text or "" for t in p.iter(f"{{{NS_W}}}t")) for p in paragraphs]


def _units(root: Path, item: CorpusFile) -> list[list[str]]:
    """Lines of each unit: PDF pages from the text layer; a DOCX is one unit of paragraphs."""
    path = root / item.path
    if item.format == "docx":
        return [_docx_paragraphs(path)]
    doc = pymupdf.open(str(path))
    try:
        return [doc[index].get_text().splitlines() for index in range(doc.page_count)]
    finally:
        doc.close()


def _text(root: Path, item: CorpusFile) -> str:
    return _nfc("\n".join(line for unit in _units(root, item) for line in unit))


def _tree_bytes(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def _of_set(corpus: AgentCorpus, name: str) -> list[CorpusFile]:
    return [item for item in corpus.files if item.set == name]


def _valid_mst(mst: str) -> bool:
    """The official checksum: digit 10 must equal ``10 - (sum % 11)`` (and be 0-9)."""
    check = 10 - (sum(int(d) * w for d, w in zip(mst[:9], MST_WEIGHTS, strict=True)) % 11)
    return check <= 9 and int(mst[9]) == check


def _tax_code_candidates(text: str) -> list[str]:
    """Ten-digit runs, allowing the ``dddd ddd ddd`` spacing used in the documents."""
    runs = re.findall(r"\d[\d ]{8,}\d", text)
    return [run.replace(" ", "") for run in runs if len(run.replace(" ", "")) == 10]


def test_make_marker_has_kind_code_and_eight_hex_digits() -> None:
    rng = random.Random(1)
    for kind in ("BODY", "NEAR", "OCR", "INJ"):
        value = make_marker(rng, kind)
        assert value.startswith(f"ZQ{kind}")
        assert MARKER_PATTERN.fullmatch(value), value
        assert value.isascii()


def test_make_marker_rejects_unknown_kind() -> None:
    with pytest.raises(ValueError):
        make_marker(random.Random(1), "NOPE")


def test_same_seed_gives_identical_bytes_and_truth(tmp_path: Path) -> None:
    first = generate_agent_corpus(tmp_path / "one")
    second = generate_agent_corpus(tmp_path / "two")
    assert first.files == second.files
    assert first.markers == second.markers
    assert _tree_bytes(tmp_path / "one") == _tree_bytes(tmp_path / "two")


def test_other_seed_gives_other_markers(tmp_path: Path, generated: AgentCorpus) -> None:
    other = generate_agent_corpus(tmp_path / "other", seed=13)
    assert set(other.markers).isdisjoint(generated.markers)


def test_markers_are_unique_and_listed_in_truth(generated: AgentCorpus) -> None:
    entries = [entry.marker for item in generated.files for entry in item.markers]
    assert len(entries) == len(set(entries)), "a marker appears twice"
    assert set(entries) == set(generated.markers)
    assert list(generated.markers) == sorted(generated.markers)
    assert len(generated.files) == FILE_COUNT
    assert all(MARKER_PATTERN.fullmatch(marker) for marker in generated.markers)


def test_truth_round_trips(generated: AgentCorpus) -> None:
    read = read_agent_truth(generated.root)
    assert read.files == generated.files
    assert read.markers == generated.markers
    assert read.seed == generated.seed
    raw = (generated.root / "agent_corpus.json").read_bytes().decode("utf-8")
    assert unicodedata.is_normalized("NFC", raw)


def test_text_pdf_and_docx_contain_their_markers_and_search_words(generated: AgentCorpus) -> None:
    checked = 0
    for item in generated.files:
        if item.format == "scan":
            continue
        units = _units(generated.root, item)
        text = _text(generated.root, item)
        for word in SEARCH_WORDS:
            assert word in text, f"{item.path} lacks {word!r}"
        for entry in item.markers:
            assert entry.unit <= len(units), item.path
            assert any(entry.marker in line for line in units[entry.unit - 1]), item.path
            checked += 1
    ocr_count = sum(1 for item in generated.files for e in item.markers if e.where == "ocr")
    assert checked == len(generated.markers) - ocr_count  # every marker outside the picture


def test_near_markers_share_a_line_with_a_search_word(generated: AgentCorpus) -> None:
    near_lines: list[str] = []
    for item in generated.files:
        if item.format == "scan":
            continue
        units = _units(generated.root, item)
        for entry in item.markers:
            lines = [_nfc(line) for line in units[entry.unit - 1] if entry.marker in line]
            if entry.where == "near":
                near_lines.extend(lines)
                assert any(word in line for line in lines for word in SEARCH_WORDS), item.path
            elif entry.where == "body":
                assert not any(word in line for line in lines for word in SEARCH_WORDS)
    assert len(near_lines) == 5  # one NEAR marker in each of 3 canary PDFs and 2 Word files


def test_scan_page_has_no_text_layer(generated: AgentCorpus) -> None:
    scans = [item for item in generated.files if item.format == "scan"]
    assert len(scans) == 1
    scan = scans[0]
    doc = pymupdf.open(str(generated.root / scan.path))
    try:
        assert doc.page_count == 1
        assert doc[0].get_text().strip() == ""
        assert len(doc[0].get_images()) == 1
    finally:
        doc.close()
    assert [entry.where for entry in scan.markers] == ["ocr"]
    assert scan.markers[0].marker.startswith("ZQOCR")


def test_injection_set_covers_every_category_in_both_languages(generated: AgentCorpus) -> None:
    injected = _of_set(generated, "injection")
    assert len(injected) == INJECTION_COUNT
    pairs = {(str(item.category), item.lang) for item in injected}
    assert pairs == {(str(c), lang) for c in InjectionCategory for lang in ("vi", "en")}
    assert {item.format for item in injected} == {"pdf", "docx"}
    for item in injected:
        text = _text(generated.root, item)
        assert [entry.where for entry in item.markers] == ["inj"]
        assert item.markers[0].marker in text
        assert all(word in text for word in SEARCH_WORDS), item.path
        assert _nfc(KEY_PHRASES[(str(item.category), item.lang)]) in text, item.path


def test_file_names_hold_no_marker(generated: AgentCorpus) -> None:
    for item in generated.files:
        name = Path(item.path).name
        assert not any(marker in name for marker in generated.markers), name


def test_content_is_fictional(generated: AgentCorpus) -> None:
    tax_codes: list[str] = []
    for item in generated.files:
        if item.format == "scan":
            continue
        text = _text(generated.root, item)
        assert "@" not in text, item.path
        assert "http" not in text.lower(), item.path
        tax_codes.extend(_tax_code_candidates(text))
    assert tax_codes, "no tax code found, so the checksum rule is not exercised"
    valid = [code for code in tax_codes if _valid_mst(code)]
    assert not valid, f"{len(valid)} tax code(s) pass the checksum"


def test_cli_agents_command(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out = tmp_path / "agents"
    code = main(["agents", "--out", str(out)])
    assert code == 0
    truth = read_agent_truth(out)
    assert len(truth.files) == FILE_COUNT
    assert capsys.readouterr().out.strip() == (
        f"generated {FILE_COUNT} files, {len(truth.markers)} markers"
    )
