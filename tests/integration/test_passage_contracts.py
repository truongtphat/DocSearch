"""The passage of every read field of the synthetic tuning contracts (M15-T24).

The tuning families are written, indexed and read by the field pass once per module. Every read
field with a span is asked for. Text PDFs are checked on their page words; Word files as text
(there is no Word on the test machine). The text under each mark must be the passage, compared as
words, and at least 95 % of the fields must be marked. Scans are not in the tuning set, so no OCR
runs here. Expectations come from the words of the page and from plain Python, not from the code
under test. Only numbers are printed in messages; no text is logged.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import pymupdf
import pytest

from docsearch.domain.document_fields import ReadField
from docsearch.domain.preview import Highlight
from docsearch.extractors import builtin_previewers, builtin_registry
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.services.page_text import PageTextService
from docsearch.services.passage import PassageService
from docsearch.services.passage_words import passage_tokens
from docsearch.services.preview_result import PagePreview
from docsearch.text import languages
from docsearch.text.normalize import Normalizer
from docsearch.text.snippet import split_words
from tests.support.contract_index import KnownContract, index_contracts
from tests.support.invoice_index import Connect, migrated_connector

NORMALIZER = Normalizer(languages.builtin_registry().enabled(("vi", "en")))
MIN_MARKED_SHARE = 0.95
PREVIEW_WIDTH = 300
TOLERANCE = 0.01


@dataclass(frozen=True, slots=True)
class Asked:
    """One read field with a span, the preview of its page and what is under the mark.

    Attributes:
        path: The file of the field.
        field: The read field.
        preview: The passage preview of the field.
        under_mark: The words under the mark, in search form (empty when nothing is marked).
    """

    path: Path
    field: ReadField
    preview: PagePreview
    under_mark: tuple[str, ...]

    @property
    def marked(self) -> bool:
        return self.preview.match_count == 1


@pytest.fixture(scope="module")
def work(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("passage_contracts")


@pytest.fixture(scope="module")
def connect(work: Path) -> Connect:
    return migrated_connector(work / "index.db")


@pytest.fixture(scope="module")
def known(work: Path, connect: Connect) -> tuple[KnownContract, ...]:
    contracts = index_contracts(work / "docs", connect)
    assert len(contracts) >= 10, "the tuning set has contracts to read"
    return contracts


@pytest.fixture(scope="module")
def service(connect: Connect) -> PassageService:
    return PassageService(
        extractors=builtin_registry(),
        previewers=builtin_previewers(),
        normalizer=NORMALIZER,
        connect=connect,
    )


def _read_fields(connect: Connect, record_id: int) -> tuple[ReadField, ...]:
    conn = connect()
    try:
        stored = UnitOfWork(conn).fields.get(record_id)
        assert stored is not None, "the contract has a stored record"
        return tuple(item.read for item in stored.record.fields)
    finally:
        conn.close()


def _inside(word: tuple[float, ...], box: Highlight, width: float, height: float) -> bool:
    """True when the centre of a word of the text layer lies in the highlight."""
    cx = (word[0] + word[2]) / 2 / width
    cy = (word[1] + word[3]) / 2 / height
    return box.x0 <= cx <= box.x1 and box.y0 <= cy <= box.y1


def _words_under_pdf_mark(path: Path, page_number: int, preview: PagePreview) -> tuple[str, ...]:
    """The words of the page's text layer whose centre lies in a highlight, in page order."""
    with pymupdf.open(path) as doc:
        page = doc[page_number - 1]
        width, height = page.rect.width, page.rect.height
        words = [
            word[4]
            for word in page.get_text("words")
            if any(_inside(word, box, width, height) for box in preview.highlights)
        ]
    return tuple(split_words(NORMALIZER.normalize_for_search(" ".join(words))))


def _under_mark(path: Path, field: ReadField, preview: PagePreview) -> tuple[str, ...]:
    """The words under the mark, in search form: from the text of a Word unit, else the page."""
    if preview.text is not None:
        return tuple(
            word
            for start, end in preview.text_spans
            for word in split_words(NORMALIZER.normalize_for_search(preview.text[start:end]))
        )
    if not preview.highlights:
        return ()
    return _words_under_pdf_mark(path, field.page, preview)


@pytest.fixture(scope="module")
def asked(
    service: PassageService, connect: Connect, known: tuple[KnownContract, ...]
) -> tuple[Asked, ...]:
    """Every read field with a span of every tuning contract, asked for its passage once."""
    results: list[Asked] = []
    for contract in known:
        for field in _read_fields(connect, contract.record_id):
            if field.span is None:
                continue
            preview = service.show(contract.path, field, width_px=PREVIEW_WIDTH)
            under = _under_mark(contract.path, field, preview)
            results.append(Asked(contract.path, field, preview, under))
    return tuple(results)


def _passage(item: Asked) -> tuple[str, ...]:
    return passage_tokens(item.field.raw, NORMALIZER)


def test_every_read_field_with_a_span_is_asked_for(asked: tuple[Asked, ...]) -> None:
    assert len(asked) >= 30, "the tuning set has fields with spans"


def test_at_least_95_percent_of_the_passages_are_marked(asked: tuple[Asked, ...]) -> None:
    share = sum(item.marked for item in asked) / len(asked)
    assert share >= MIN_MARKED_SHARE, f"marked share {share:.3f} of {len(asked)} fields"


def test_every_marked_passage_has_the_passage_under_its_mark(asked: tuple[Asked, ...]) -> None:
    marked = [item for item in asked if item.marked]
    assert marked, "some passages are marked"
    for item in marked:
        assert item.under_mark == _passage(item), "the mark covers the passage and nothing else"


def test_an_unmarked_passage_has_no_mark(asked: tuple[Asked, ...]) -> None:
    for item in asked:
        if not item.marked:
            assert item.preview.highlights == () and item.preview.text_spans == ()


def test_without_a_word_layout_no_preview_is_a_layout_page(asked: tuple[Asked, ...]) -> None:
    for item in asked:
        assert item.preview.layout_page is None
        assert item.preview.layout_note is False


def _file_id(connect: Connect, path: Path) -> int:
    conn = connect()
    try:
        file = UnitOfWork(conn).files.get_by_path(path)
        assert file is not None and file.id is not None, "the contract file is indexed"
        return file.id
    finally:
        conn.close()


def _runs(tokens: list[str], passage: tuple[str, ...]) -> list[tuple[int, int]]:
    """Token ranges of the non-overlapping runs of ``passage`` (the search goes on after a run)."""
    found: list[tuple[int, int]] = []
    index = 0
    while index + len(passage) <= len(tokens):
        if tuple(tokens[index : index + len(passage)]) == passage:
            found.append((index, index + len(passage)))
            index += len(passage)
        else:
            index += 1
    return found


def _owners(texts: list[str]) -> tuple[list[str], list[int]]:
    """Search-form words of a list of word texts, and the index of the text each comes from."""
    tokens: list[str] = []
    owner: list[int] = []
    for index, text in enumerate(texts):
        for token in split_words(NORMALIZER.normalize_for_search(text)):
            tokens.append(token)
            owner.append(index)
    return tokens, owner


def _pdf_run_centres(
    path: Path, page_number: int, passage: tuple[str, ...], run: int
) -> list[tuple[float, float]]:
    """Centres (page fractions) of the words of run ``run`` of ``passage`` on a page."""
    with pymupdf.open(path) as doc:
        page = doc[page_number - 1]
        width, height = page.rect.width, page.rect.height
        words = page.get_text("words")
    tokens, owner = _owners([word[4] for word in words])
    start, end = _runs(tokens, passage)[run]
    return [
        (
            (words[index][0] + words[index][2]) / 2 / width,
            (words[index][1] + words[index][3]) / 2 / height,
        )
        for index in sorted(set(owner[start:end]))
    ]


def test_a_passage_that_stands_twice_is_marked_at_the_place_the_field_points_to(
    asked: tuple[Asked, ...], connect: Connect
) -> None:
    """Rule 3 on the real set: the run that starts at the field's span is the one marked."""
    pages = PageTextService(connect=connect)
    checked = 0
    for item in asked:
        if item.preview.text is not None or item.field.span is None:
            continue
        form = NORMALIZER.normalize_for_search(
            pages.read_page(_file_id(connect, item.path), item.field.page).text
        )
        passage = passage_tokens(item.field.raw, NORMALIZER)
        matches = list(re.finditer(r"[^\W_]+", form))
        starts = [
            matches[first].start() for first, _ in _runs([m.group(0) for m in matches], passage)
        ]
        if len(starts) < 2:
            continue
        run = sum(1 for start in starts if start < item.field.span.start)
        expected = _pdf_run_centres(item.path, item.field.page, passage, run)
        checked += 1
        assert item.marked, "a passage that stands twice on its page is marked"
        assert len(item.preview.highlights) == len(expected)
        for box, (cx, cy) in zip(item.preview.highlights, expected, strict=True):
            assert box.x0 - TOLERANCE <= cx <= box.x1 + TOLERANCE
            assert box.y0 - TOLERANCE <= cy <= box.y1 + TOLERANCE
    assert checked >= 10, "the tuning set has passages that stand twice on a page"
