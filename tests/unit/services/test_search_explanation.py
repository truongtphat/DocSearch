"""The search explanation and the match kinds of ``SearchService`` (M14-T07).

The golden check reuses the synthetic index of ``test_search_service``. Results (file, page and
order) must equal the ones the service gave before the explanation existed.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from pathlib import Path

import pytest

from docsearch.config.settings import Settings
from docsearch.domain.models import SearchHit
from docsearch.domain.preview import WordBox
from docsearch.domain.search_explain import MatchKind, SearchExplanation
from docsearch.index.migrate import open_migrated_index
from docsearch.services.preview_words import classify_word, highlight_kinds, wanted_from_query
from docsearch.services.search import SearchService
from docsearch.text import languages
from docsearch.text.normalize import Normalizer
from docsearch.text.query_pieces import typed_words
from tests.unit.services.test_search_service import (
    F_DENSE,
    F_FEE,
    F_HD,
    F_MAU,
    F_NEW,
    F_OLD,
    F_SCAN,
    _seed,
)

PACKS = languages.builtin_registry().enabled(("vi", "en"))
NORMALIZER = Normalizer(PACKS)


@pytest.fixture
def service(tmp_path: Path) -> SearchService:
    db = _seed(tmp_path)
    return SearchService(Settings(), connect=lambda: open_migrated_index(db), packs=PACKS)


def _pairs(hits: Sequence[SearchHit]) -> list[tuple[Path, int]]:
    return [(hit.file_path, hit.unit_number) for hit in hits]


def _box(text: str) -> WordBox:
    return WordBox(text=text, x0=0.0, y0=0.0, x1=1.0, y1=1.0)


def test_search_carries_the_explanation(service: SearchService) -> None:
    result = service.search('"hop dong" 1.500.000')

    assert result.explanation == SearchExplanation(words=("hop dong",), amounts=("1.500.000",))


def test_search_files_carries_the_explanation_with_accents_removed(service: SearchService) -> None:
    result = service.search_files("thanh toán")

    assert result.explanation is not None
    assert result.explanation.words == ("thanh", "toán")
    assert result.explanation.unaccented == ("toan",)


def test_empty_text_explains_nothing(service: SearchService) -> None:
    assert service.explain("").is_empty


def test_browse_has_no_explanation(service: SearchService) -> None:
    assert service.browse_hits("type:pdf").explanation is None


@pytest.mark.parametrize("text", ["hop dong", "thanh toán", "1.500.000", "15/03/2024"])
def test_explain_equals_the_explanation_of_search(service: SearchService, text: str) -> None:
    assert service.explain(text) == service.search(text).explanation
    assert service.explain(text) == service.search_files(text).explanation


def test_golden_results_are_the_same_as_before_the_explanation(service: SearchService) -> None:
    expected: dict[str, list[tuple[Path, int]]] = {
        "hop dong": [(F_DENSE, 1), (F_OLD, 1), (F_NEW, 1), (F_SCAN, 1), (F_MAU, 1), (F_HD, 2)],
        '"hop dong"': [(F_DENSE, 1), (F_OLD, 1), (F_NEW, 1), (F_SCAN, 1), (F_MAU, 1), (F_HD, 2)],
        "1.500.000": [(F_FEE, 1)],
        "hop dong hop dong": [(F_DENSE, 1)],
        "Bên A": [(F_HD, 2)],
    }
    for text, pairs in expected.items():
        assert _pairs(service.search(text).hits) == pairs, text
        files = service.search_files(text).groups
        assert [group.file_path for group in files] == [path for path, _ in pairs], text


def test_exact_spelling_is_exact_and_folded_spelling_is_normalized(service: SearchService) -> None:
    typed = service.search("hợp đồng")
    by_file = {hit.file_path: hit for hit in typed.hits}

    assert by_file[F_HD].highlight_kinds
    assert set(by_file[F_HD].highlight_kinds) == {MatchKind.EXACT}
    assert set(by_file[F_OLD].highlight_kinds) == {MatchKind.NORMALIZED}


def test_highlight_kinds_are_parallel_to_highlights(service: SearchService) -> None:
    for text in ("hop dong", "thanh toán", "1.500.000", "hợp đồng"):
        for hit in service.search(text).hits:
            assert len(hit.highlight_kinds) == len(hit.highlights), text
        for group in service.search_files(text).groups:
            for hit in group.hits:
                assert len(hit.highlight_kinds) == len(hit.highlights), text


def test_classify_word_is_exact_for_the_typed_word_only_up_to_case() -> None:
    typed = typed_words(["Thanh"])

    assert classify_word("Thanh", typed) is MatchKind.EXACT
    assert classify_word("thanh", typed) is MatchKind.EXACT
    assert classify_word("thành", typed_words(["thanh"])) is MatchKind.NORMALIZED


def test_classify_word_ignores_outer_punctuation() -> None:
    assert classify_word("(thành),", typed_words(["thành"])) is MatchKind.EXACT


def test_classify_phrase_partly_folded_is_normalized() -> None:
    typed = typed_words(["hợp đồng"])

    assert classify_word("hợp đồng", typed) is MatchKind.EXACT
    assert classify_word("hop dong", typed) is MatchKind.NORMALIZED


def test_phrase_kind_is_exact_only_when_every_box_is_exact() -> None:
    wanted = wanted_from_query(['"hop dong"'], NORMALIZER)
    exact = highlight_kinds([_box("hop"), _box("dong")], {0, 1}, wanted, NORMALIZER)
    folded = highlight_kinds([_box("hợp"), _box("dong")], {0, 1}, wanted, NORMALIZER)

    assert exact == (MatchKind.EXACT, MatchKind.EXACT)
    assert folded == (MatchKind.NORMALIZED, MatchKind.NORMALIZED)


def test_search_does_not_log_the_query_text(
    service: SearchService, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)

    service.search("zqxvword")
    service.search_files("zqxvword")
    service.explain("zqxvword")

    assert "zqxvword" not in caplog.text
