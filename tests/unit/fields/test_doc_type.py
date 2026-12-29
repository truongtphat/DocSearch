"""Is this a contract? Precision and recall on the tuning families, OCR-like noise.

The generated set is the tuning part only (``tuning_documents``). The check prints nothing from
the documents; on failure it names the families that got a document wrong, and nothing else.
The hand-made cases, one per rule, are in ``test_doc_type_rules.py``.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Final

import pytest

from docsearch.domain.document_fields import DocumentType, RecordSource
from docsearch.extractors.pdf_classify import open_pdf
from docsearch.fields.base import DocumentText, PageText
from docsearch.fields.doc_type import is_contract
from docsearch.ocr.base import OcrSettings
from docsearch.ocr.tesseract_engine import TesseractEngine
from docsearch_testkit.contract_gen import SCAN_FOLDER, generate_contracts
from docsearch_testkit.field_truth import FieldTruth, Split, iter_fields
from tests.unit.fields.tuning_support import PAGES_READ, ocr_noise, page_noise, tuning_documents

PRECISION_MIN: Final = 0.98
RECALL_MIN: Final = 0.95
NOISE_RECALL_MIN: Final = 0.90
NOISE_SEEDS: Final = (1, 2, 3)
PER_FAMILY: Final = 4

Pair = tuple[FieldTruth, DocumentText]


@dataclass(frozen=True)
class Score:
    """Counts of right and wrong answers; ``wrong_families`` names the families only."""

    tp: int
    fp: int
    fn: int
    tn: int
    wrong_families: tuple[str, ...]

    @property
    def precision(self) -> float:
        return self.tp / (self.tp + self.fp) if self.tp + self.fp else 1.0

    @property
    def recall(self) -> float:
        return self.tp / (self.tp + self.fn) if self.tp + self.fn else 1.0


def score(pairs: Iterable[Pair], transform: Callable[[DocumentText], DocumentText]) -> Score:
    """Compare ``is_contract`` on each transformed document with its truth."""
    tp = fp = fn = tn = 0
    wrong: set[str] = set()
    for truth, doc in pairs:
        want = truth.doc_type is DocumentType.CONTRACT
        got = is_contract(transform(doc))
        if want and got:
            tp += 1
        elif want:
            fn += 1
            wrong.add(truth.family)
        elif got:
            fp += 1
            wrong.add(truth.family)
        else:
            tn += 1
    return Score(tp, fp, fn, tn, tuple(sorted(wrong)))


def _merge(scores: Iterable[Score]) -> Score:
    items = list(scores)
    families = sorted({name for item in items for name in item.wrong_families})
    return Score(
        tp=sum(item.tp for item in items),
        fp=sum(item.fp for item in items),
        fn=sum(item.fn for item in items),
        tn=sum(item.tn for item in items),
        wrong_families=tuple(families),
    )


def _check(result: Score, precision_min: float, recall_min: float, label: str) -> None:
    families = ", ".join(result.wrong_families) or "none"
    assert result.precision >= precision_min, (
        f"{label}: precision {result.precision:.3f} is below {precision_min}; "
        f"families with wrong answers: {families}"
    )
    assert result.recall >= recall_min, (
        f"{label}: recall {result.recall:.3f} is below {recall_min}; "
        f"families with wrong answers: {families}"
    )


def _with_noise(seed: int, *, page: bool) -> Callable[[DocumentText], DocumentText]:
    """Letter noise on every page; with ``page``, scan-like lines on top of page 1 as well."""

    def transform(doc: DocumentText) -> DocumentText:
        pages = []
        for item in doc.pages:
            text = ocr_noise(item.text, seed)
            if page and item.number == 1:
                text = page_noise(text, seed)
            pages.append(PageText(item.number, text))
        return DocumentText(source=doc.source, pages=tuple(pages))

    return transform


@pytest.fixture(scope="module")
def tuning_pairs(tmp_path_factory: pytest.TempPathFactory) -> list[Pair]:
    root = tmp_path_factory.mktemp("contract_set")
    generate_contracts(root, per_family=PER_FAMILY, scans_per_family=0, splits=(Split.TUNING,))
    return list(tuning_documents(root))


def test_tuning_families_clean_text(tuning_pairs: list[Pair]) -> None:
    result = score(tuning_pairs, lambda doc: doc)
    assert result.tp > 0 and result.tn > 0
    _check(result, PRECISION_MIN, RECALL_MIN, "clean text")


def test_tuning_families_with_letter_noise(tuning_pairs: list[Pair]) -> None:
    results = [score(tuning_pairs, _with_noise(seed, page=False)) for seed in NOISE_SEEDS]
    _check(_merge(results), PRECISION_MIN, NOISE_RECALL_MIN, "letter noise, three seeds")


def test_tuning_families_with_page_and_letter_noise(tuning_pairs: list[Pair]) -> None:
    results = [score(tuning_pairs, _with_noise(seed, page=True)) for seed in NOISE_SEEDS]
    _check(_merge(results), PRECISION_MIN, NOISE_RECALL_MIN, "page and letter noise, three seeds")


@pytest.mark.ocr
def test_two_tuning_scans_read_through_tesseract(tmp_path_factory: pytest.TempPathFactory) -> None:
    root = tmp_path_factory.mktemp("scan_set")
    generate_contracts(root, per_family=1, scans_per_family=1, splits=(Split.TUNING,))
    scans = [
        (doc, truth)
        for doc, truth in iter_fields(root / Split.TUNING.value / SCAN_FOLDER)
        if truth.split is Split.TUNING
    ]
    contract_scan = next(pair for pair in scans if pair[1].doc_type is DocumentType.CONTRACT)
    look_alike_scan = next(pair for pair in scans if pair[1].doc_type is None)
    engine = TesseractEngine()
    settings = OcrSettings()
    for doc, want in ((contract_scan[0], True), (look_alike_scan[0], False)):
        opened = open_pdf(doc)
        try:
            count = min(PAGES_READ, opened.page_count)
        finally:
            opened.close()
        pages = tuple(
            PageText(number=n, text=engine.ocr_page(doc, n, settings).text)
            for n in range(1, count + 1)
        )
        assert is_contract(DocumentText(source=RecordSource.SCAN, pages=pages)) is want


# M15-T40 step 1: a guarantee letter names a contract in its body, but its title is its own kind.
GUARANTEE_PAGE: str = "\n".join(
    [
        "Bảo lãnh thực hiện hợp đồng",
        "Số: 12/2026/BL-DEMO",
        "Hợp đồng thi công giữa các bên đã ký kết",
        "Hôm nay, ngày 05 tháng 3 năm 2026, ngân hàng gồm:",
        "BÊN A:",
        "Công ty TNHH Demo An Bình",
        "Mã số thuế: 1234567890",
        "Điều 1. Nội dung bảo lãnh",
        "Ngân hàng bảo lãnh cho nhà thầu theo hợp đồng nêu trên.",
    ]
)


def test_a_guarantee_letter_is_no_contract_even_with_contract_words() -> None:
    assert not is_contract(DocumentText(RecordSource.TEXT, (PageText(1, GUARANTEE_PAGE),)))


def test_a_guarantee_letter_title_in_scan_capitals_is_no_contract() -> None:
    page = GUARANTEE_PAGE.replace("Bảo lãnh thực hiện hợp đồng", "BAO LANH THUC HIEN HOP DONG")
    scan = DocumentText(RecordSource.SCAN, (PageText(1, page),))
    assert not is_contract(scan)
