"""Fuzzy search on set A scans with injected OCR typos (M3-T10).

The scanned documents of the ``clean_300`` and ``office_scan`` profiles are indexed as OCR text.
Each long word of the OCR text has one wrong letter (see ``_fuzzy_scans.fake_ocr``), so the true
word finds nothing in normal search and must be found by fuzzy search on its own page. Tesseract is
not used, so the tests run everywhere. Diacritic mistakes in a query must give the same hits as the
right diacritics, because search folds accents in every mode.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Iterator
from pathlib import Path

import pytest

from docsearch.config.settings import Settings
from docsearch.domain.models import SearchHit
from docsearch.index.migrate import open_migrated_index
from docsearch.search.engine import MAX_PAGE_SIZE
from docsearch.search.query import MatchType, SearchMode
from docsearch.services.search import SearchService
from docsearch.text import languages
from tests.accuracy._fuzzy_scans import (
    MIN_WORD,
    ScanPage,
    generate_corpus,
    index_pages,
    scan_pages,
    typo_candidates,
    typo_word,
)

PACKS = languages.builtin_registry().enabled(("vi", "en"))
DOCUMENTS = 4
SEED = 4321
WORDS_PER_PAGE = 4
MIN_RECALL = 0.95
MAX_NORMAL_RECALL = 0.05
TONE_SWAPS = {
    "ơ": "ờ",
    "ờ": "ở",
    "ở": "ơ",
    "ô": "ồ",
    "ồ": "ổ",
    "ổ": "ô",
    "ư": "ừ",
    "ừ": "ử",
    "ử": "ư",
}
UNRELATED = "zqxjkwvpl"


@pytest.fixture(scope="module")
def corpus(tmp_path_factory: pytest.TempPathFactory) -> Iterator[tuple[Path, tuple[ScanPage, ...]]]:
    base = tmp_path_factory.mktemp("fuzzy_scans")
    _, scans = generate_corpus(base, documents=DOCUMENTS, seed=SEED)
    pages = tuple(scan_pages(scans))
    db_path = base / "index.db"
    index_pages(db_path, list(pages))
    yield db_path, pages


def _search(db_path: Path, text: str, mode: SearchMode) -> tuple[int, list[SearchHit]]:
    service = SearchService(Settings(), connect=lambda: open_migrated_index(db_path), packs=PACKS)
    # All words: the words of a query are searched one by one, as the fuzzy tests were written
    result = service.search(text, mode=mode, page_size=MAX_PAGE_SIZE, match=MatchType.ALL)
    assert len(result.hits) == result.total, "every hit must fit on one result page"
    return result.total, list(result.hits)


def _located(hits: list[SearchHit]) -> set[tuple[Path, int]]:
    return {(Path(hit.file_path), hit.unit_number) for hit in hits}


def _sampled_words(pages: tuple[ScanPage, ...]) -> list[tuple[ScanPage, str]]:
    return [(page, word) for page in pages for word in typo_candidates(page.truth)[:WORDS_PER_PAGE]]


def test_fuzzy_recall_on_scanned_typo_words_is_at_least_95_percent(
    corpus: tuple[Path, tuple[ScanPage, ...]],
) -> None:
    db_path, pages = corpus
    sampled = _sampled_words(pages)
    assert len(sampled) >= 4 * DOCUMENTS
    missed = []
    for page, word in sampled:
        _, hits = _search(db_path, word, SearchMode.FUZZY)
        if (Path(page.file), page.number) not in _located(hits):
            missed.append(word)
    recall = 1 - len(missed) / len(sampled)
    print(f"\nset A fuzzy recall: {len(sampled) - len(missed)}/{len(sampled)} = {recall:.3f}")
    assert recall >= MIN_RECALL, missed


def test_normal_search_finds_almost_none_of_the_typo_words(
    corpus: tuple[Path, tuple[ScanPage, ...]],
) -> None:
    db_path, pages = corpus
    sampled = _sampled_words(pages)
    found = sum(1 for _, word in sampled if _search(db_path, word, SearchMode.NORMAL)[0] > 0)
    print(f"\nset A normal recall on the same words: {found}/{len(sampled)}")
    assert found / len(sampled) <= MAX_NORMAL_RECALL


def test_fuzzy_hit_highlights_the_typo_word_on_the_page(
    corpus: tuple[Path, tuple[ScanPage, ...]],
) -> None:
    db_path, pages = corpus
    page, word = _sampled_words(pages)[0]
    _, hits = _search(db_path, word, SearchMode.FUZZY)
    hit = next(item for item in hits if Path(item.file_path) == Path(page.file))
    highlighted = [hit.snippet[start:end] for start, end in hit.highlights]
    assert typo_word(word) in highlighted


def _tone_word(text: str) -> str | None:
    """The first short word of ``text`` with a tone mark that ``TONE_SWAPS`` can change."""
    for token in text.split():
        clean = "".join(ch for ch in token if ch.isalpha())
        if len(clean) < MIN_WORD and any(ch in TONE_SWAPS for ch in clean):
            return clean
    return None


def _dropped_diacritics(word: str) -> str:
    decomposed = unicodedata.normalize("NFD", word)
    plain = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return plain.replace("đ", "d").replace("Đ", "D")


def _wrong_tones(word: str) -> str:
    return "".join(TONE_SWAPS.get(ch, ch) for ch in word)


def test_wrong_or_dropped_diacritics_find_the_same_hits(
    corpus: tuple[Path, tuple[ScanPage, ...]],
) -> None:
    db_path, pages = corpus
    page, word = next(
        (item, found) for item in pages if (found := _tone_word(item.truth)) is not None
    )
    right_total, right_hits = _search(db_path, word, SearchMode.FUZZY)
    assert (Path(page.file), page.number) in _located(right_hits)
    for variant in (_wrong_tones(word), _dropped_diacritics(word)):
        assert variant != word
        total, hits = _search(db_path, variant, SearchMode.FUZZY)
        assert total == right_total, variant
        assert _located(hits) == _located(right_hits), variant


def test_exact_hits_come_first_in_fuzzy_mode(corpus: tuple[Path, tuple[ScanPage, ...]]) -> None:
    db_path, pages = corpus
    word = next(
        clean
        for page in pages
        for clean in ("".join(ch for ch in token if ch.isalpha()) for token in page.truth.split())
        if 3 <= len(clean) < MIN_WORD
    )
    normal_total, normal_hits = _search(db_path, word, SearchMode.NORMAL)
    fuzzy_total, fuzzy_hits = _search(db_path, word, SearchMode.FUZZY)
    assert normal_total > 0
    assert fuzzy_total >= normal_total
    assert _located(fuzzy_hits[:normal_total]) == _located(normal_hits)


def test_unrelated_query_finds_nothing_in_the_scans(
    corpus: tuple[Path, tuple[ScanPage, ...]],
) -> None:
    db_path, _ = corpus
    total, hits = _search(db_path, UNRELATED, SearchMode.FUZZY)
    assert (total, hits) == (0, [])
