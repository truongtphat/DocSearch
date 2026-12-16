"""Fuzzy search: candidate trigrams, edit-distance checks, ranking and matching (M3-T10).

All text is invented. A typo is written by hand (``agrexment`` for ``agreement``): one letter
replaced, as an OCR error would leave it.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from docsearch.config.settings import Settings
from docsearch.domain.enums import FileKind, TextSource
from docsearch.domain.models import FuzzyCandidate, FuzzyTerm
from docsearch.index.migrate import open_migrated_index
from docsearch.search.fts import MatchPlan, build_plan
from docsearch.search.fuzzy import (
    best_page_words,
    candidate_grams,
    max_edits,
    nearest,
    page_edits,
    rank_fuzzy,
    trigrams,
)
from docsearch.search.query import MatchType, QueryParser, SearchMode
from docsearch.services.search import SearchService
from docsearch.text import languages
from docsearch.text.finance import FinanceTokenizer
from docsearch.text.normalize import Normalizer
from tests.unit.search._index_seed import add_file, local_ns, make_page, open_index

PACKS = languages.builtin_registry().enabled(("vi", "en"))
CLEAN = "agreement"
TYPO = "agrexment"  # one letter of "agreement" replaced


def _replace(word: str, index: int, letter: str) -> str:
    return word[:index] + letter + word[index + 1 :]


def _parser() -> QueryParser:
    return QueryParser(Normalizer(PACKS), FinanceTokenizer(PACKS))


def _plan(text: str, mode: SearchMode) -> MatchPlan:
    return build_plan(_parser().parse(text, mode=mode, match=MatchType.ALL))


def _term(word: str) -> FuzzyTerm:
    return FuzzyTerm(exact=f'"{word}"', word=word, candidates=(f'"{word[:3]}"',))


# --- rules ---------------------------------------------------------------------------------


def test_trigrams_are_distinct_and_in_order() -> None:
    assert trigrams("hopdong") == ("hop", "opd", "pdo", "don", "ong")
    assert trigrams("abcabc") == ("abc", "bca", "cab")
    assert trigrams("ab") == ()


def test_max_edits_depends_on_the_word_length() -> None:
    assert [max_edits(word) for word in ("hop", "dong", "thuoc", "agreement")] == [0, 1, 1, 2]


def test_candidate_grams_include_the_one_edit_variants_of_short_words() -> None:
    grams = candidate_grams("dong")
    assert {"dor", "org", "don", "ong"} <= set(grams)
    assert candidate_grams("hop") == ()
    assert "agr" in candidate_grams("agreement")


def test_nearest_word_within_the_edit_limit() -> None:
    assert nearest("dong", ["dorg", "hop"]) == ("dorg", 1)
    assert nearest("dong", ["dxrg"]) is None  # two edits in a four-letter word


def test_short_page_words_never_match_a_longer_word() -> None:
    assert nearest("thue", ["thu"]) is None
    assert nearest("thue", ["thuong"]) is None
    assert nearest("thue", ["thua"]) == ("thua", 1)
    assert nearest("thue", ["thye"]) == ("thye", 1)


def test_page_edits_counts_fuzzy_terms_and_free_exact_terms() -> None:
    terms = (_term("dong"), _term("hop"))
    assert page_edits("dorg hop", terms, (False, True)) == 1
    assert page_edits("dorg hop", terms, (True, True)) == 0
    assert page_edits("hop", terms, (False, True)) is None


def test_phrase_term_must_match_exactly() -> None:
    terms = (FuzzyTerm(exact='"hop dong"'),)
    assert page_edits("hop dorg", terms, (False,)) is None


def test_rank_orders_by_edits_then_shared_trigrams_then_page_id() -> None:
    terms = (_term(CLEAN),)
    candidates = [
        FuzzyCandidate(4, "agrexmenx", (False,)),  # two edits
        FuzzyCandidate(3, TYPO, (False,)),  # one edit
        FuzzyCandidate(2, "agrexment", (False,)),  # same as 3, later page id
        FuzzyCandidate(1, "agreement", (True,)),  # exact, edit cost zero
    ]
    assert rank_fuzzy(candidates, terms) == [1, 2, 3, 4]


def test_best_page_word_is_the_one_that_satisfies_the_query_word() -> None:
    assert best_page_words("hop dorg thue nha", ["dong"]) == frozenset({"dorg"})
    assert best_page_words("hop dong", ["hop"]) == frozenset()  # short words are not fuzzy


# --- query plans ---------------------------------------------------------------------------


def test_fuzzy_plan_gives_each_plain_word_its_word_and_candidates() -> None:
    plan = _plan("hop dong", SearchMode.FUZZY)
    assert plan.table == "pages_fts"
    assert [term.word for term in plan.fuzzy] == ["", "dong"]
    assert '"dor"' in plan.fuzzy[1].candidates


def test_phrases_and_short_words_have_no_fuzzy_form() -> None:
    plan = _plan('"hop dong" ab', SearchMode.FUZZY)
    assert [term.candidates for term in plan.fuzzy] == [(), ()]


def test_normal_plan_has_no_fuzzy_terms() -> None:
    assert _plan("hop dong", SearchMode.NORMAL).fuzzy == ()


# --- matching and ranking on an index ------------------------------------------------------


def _index(tmp_path: Path, texts: dict[str, str]) -> Path:
    """An index with one file per entry, each file holding one page with that text."""
    conn = open_index(tmp_path)
    try:
        for index, (name, text) in enumerate(texts.items()):
            add_file(
                conn,
                Path(f"D:\\Tai lieu\\{name}"),
                kind=FileKind.PDF,
                mtime_ns=local_ns(2024, 1, 1 + index),
                pages=[make_page(1, text, source=TextSource.OCR, confidence=0.8)],
            )
    finally:
        conn.close()
    return tmp_path / "index.db"


def _service(db_path: Path) -> SearchService:
    return SearchService(Settings(), connect=lambda: open_migrated_index(db_path), packs=PACKS)


def _names(db_path: Path, text: str, mode: SearchMode) -> list[str]:
    result = _service(db_path).search(text, mode=mode, page_size=50, match=MatchType.ALL)
    return [hit.file_path.name for hit in result.hits]


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return _index(
        tmp_path,
        {
            "exact.pdf": "Ban thoa thuan: agreement lease signed",
            "typo.pdf": f"Ban thoa thuan: {TYPO} lease signed",
            "other.pdf": "Hop dong thue nha, khong lien quan",
        },
    )


def test_fuzzy_finds_a_word_with_an_ocr_typo(db_path: Path) -> None:
    assert _names(db_path, CLEAN, SearchMode.NORMAL) == ["exact.pdf"]
    assert _names(db_path, CLEAN, SearchMode.FUZZY) == ["exact.pdf", "typo.pdf"]


def test_exact_hits_rank_above_fuzzy_only_hits(tmp_path: Path) -> None:
    db = _index(tmp_path, {"typo_first.pdf": TYPO + " lease", "exact_second.pdf": CLEAN + " lease"})
    assert _names(db, CLEAN, SearchMode.FUZZY) == ["exact_second.pdf", "typo_first.pdf"]


def test_fuzzy_tier_ranks_fewer_edits_first(tmp_path: Path) -> None:
    two_edits = _replace(_replace(CLEAN, 3, "x"), 8, "x")
    db = _index(tmp_path, {"two.pdf": two_edits, "one.pdf": TYPO})
    assert _names(db, CLEAN, SearchMode.FUZZY) == ["one.pdf", "two.pdf"]


def test_dong_read_as_dorg_is_found(tmp_path: Path) -> None:
    db = _index(tmp_path, {"dorg.pdf": "hop dorg thue nha"})
    assert _names(db, "dong", SearchMode.NORMAL) == []
    assert _names(db, "dong", SearchMode.FUZZY) == ["dorg.pdf"]


def test_thue_is_found_with_one_wrong_letter(tmp_path: Path) -> None:
    db = _index(tmp_path, {"thua.pdf": "thua nhan", "thye.pdf": "thye"})
    assert _names(db, "thue", SearchMode.FUZZY) == ["thua.pdf", "thye.pdf"]


def test_thue_does_not_match_thuong_or_thu(tmp_path: Path) -> None:
    db = _index(tmp_path, {"thuong.pdf": "thuong mai", "thu.pdf": "thu tien"})
    assert _names(db, "thue", SearchMode.FUZZY) == []


def test_five_letter_word_with_a_dropped_letter_is_found(tmp_path: Path) -> None:
    db = _index(tmp_path, {"thuc.pdf": "thuc hien"})
    assert _names(db, "thuoc", SearchMode.FUZZY) == ["thuc.pdf"]


def test_ten_letter_word_with_two_errors_is_found(tmp_path: Path) -> None:
    word = "chuyenkhoan"
    typo = _replace(_replace(word, 4, "x"), 9, "z")
    db = _index(tmp_path, {"two_errors.pdf": typo})
    assert _names(db, word, SearchMode.FUZZY) == ["two_errors.pdf"]


def test_four_letter_word_with_two_errors_is_not_found(tmp_path: Path) -> None:
    db = _index(tmp_path, {"dxrg.pdf": "dxrg"})
    assert _names(db, "dong", SearchMode.FUZZY) == []


def test_wrong_accents_find_the_same_page(tmp_path: Path) -> None:
    db = _index(tmp_path, {"hop.pdf": "hop dong thuong mai"})
    assert _names(db, "hơp đông", SearchMode.FUZZY) == _names(db, "hợp đồng", SearchMode.FUZZY)
    assert _names(db, "hơp đông", SearchMode.FUZZY) == ["hop.pdf"]


def test_every_word_must_match_exactly_or_fuzzily(db_path: Path) -> None:
    assert _names(db_path, f"{CLEAN} lease", SearchMode.FUZZY) == ["exact.pdf", "typo.pdf"]
    assert _names(db_path, f"{CLEAN} zqxw", SearchMode.FUZZY) == []


def test_unrelated_query_finds_nothing(db_path: Path) -> None:
    assert _names(db_path, "zqxjkwvpl", SearchMode.FUZZY) == []


def test_short_word_behaves_exactly_in_fuzzy_mode(db_path: Path) -> None:
    normal = _service(db_path).search("ab", mode=SearchMode.NORMAL)
    fuzzy = _service(db_path).search("ab", mode=SearchMode.FUZZY, match=MatchType.ALL)
    assert (fuzzy.total, fuzzy.hits) == (normal.total, normal.hits) == (0, ())


def test_fuzzy_hit_highlights_the_page_word_that_stands_in(db_path: Path) -> None:
    result = _service(db_path).search(
        CLEAN, mode=SearchMode.FUZZY, page_size=50, match=MatchType.ALL
    )
    typo_hit = next(hit for hit in result.hits if hit.file_path.name == "typo.pdf")
    highlighted = [typo_hit.snippet[start:end] for start, end in typo_hit.highlights]
    assert TYPO in highlighted


def test_fuzzy_mode_keeps_the_exact_hit_score_above_fuzzy_only(db_path: Path) -> None:
    result = _service(db_path).search(
        CLEAN, mode=SearchMode.FUZZY, page_size=50, match=MatchType.ALL
    )
    scores = {hit.file_path.name: hit.score for hit in result.hits}
    assert scores["exact.pdf"] > scores["typo.pdf"] == 0.0
