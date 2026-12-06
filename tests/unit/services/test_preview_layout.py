"""Page mapping of the Word original-layout preview (M8-T14): ``layout_page_for`` and the
``WordLayout`` cache wrapper. Fictional text only; the normaliser is the one the packs ship.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from docsearch.platform.office_convert import ConversionError
from docsearch.services.preview_cache import PreviewCache
from docsearch.services.preview_layout import Wanted, WordLayout, layout_page_for
from docsearch.text import languages
from docsearch.text.normalize import Normalizer
from docsearch.text.snippet import split_terms

NORMALIZER = Normalizer(languages.builtin_registry().enabled(("vi", "en")))


def _forms(*texts: str) -> list[str]:
    return [NORMALIZER.normalize_for_search(text) for text in texts]


def _wanted(*terms: str) -> Wanted:
    words = [NORMALIZER.normalize_for_search(term) for term in terms]
    single, sequences = split_terms(words)
    return Wanted(single, sequences)


def test_first_match_on_the_first_layout_page() -> None:
    units = _forms("Hợp đồng thuê nhà", "không có từ cần tìm")
    pages = _forms("Hợp đồng số một", "trang hai")
    assert layout_page_for(units, 1, pages, _wanted("hop")) == 1


def test_second_occurrence_maps_to_the_layout_page_that_holds_it() -> None:
    # Unit 1 has the word once, unit 2 has it once more: that is the second occurrence overall.
    units = _forms("hop dong mot", "hop dong hai")
    pages = _forms("hop dong mot", "khong co", "hop dong hai")
    assert layout_page_for(units, 2, pages, _wanted("hop")) == 3
    assert layout_page_for(units, 2, _forms("hop", "hop dong hai"), _wanted("hop")) == 2


def test_first_match_of_a_later_unit_is_the_occurrence_that_is_counted() -> None:
    units = _forms("hop", "hop dong hop")
    pages = _forms("hop", "khong co", "hop", "hop")
    # Unit 2 starts with its own first match, the second occurrence overall: layout page 3.
    assert layout_page_for(units, 2, pages, _wanted("hop")) == 3


def test_unit_without_a_match_gives_page_one() -> None:
    units = _forms("hop dong", "khong co gi")
    pages = _forms("hop dong", "khong co gi")
    assert layout_page_for(units, 2, pages, _wanted("hop")) == 1


def test_match_not_found_in_the_layout_gives_page_one() -> None:
    units = _forms("hop dong", "hop dong nua")
    pages = _forms("hop dong")
    assert layout_page_for(units, 2, pages, _wanted("hop")) == 1


def test_unit_number_outside_the_units_gives_page_one() -> None:
    units = _forms("hop dong")
    assert layout_page_for(units, 5, _forms("hop dong"), _wanted("hop")) == 1


def test_phrase_match_is_found_and_counted_as_one_occurrence() -> None:
    units = _forms("mot hai ba", "hop dong so 7")
    pages = _forms("nam sau", "mot hai ba", "hop dong so 7")
    # The phrase "hop dong" occurs once, on the second unit; that is on layout page 3.
    assert layout_page_for(units, 2, pages, _wanted('"hop dong"')) == 3


def test_vietnamese_without_accents_matches_accented_layout_text() -> None:
    units = _forms("hop dong thue nha")
    pages = _forms("Hợp đồng thuê nhà", "trang khác")
    assert layout_page_for(units, 1, pages, _wanted("thue")) == 1
    assert layout_page_for(units, 1, pages, _wanted("hợp")) == 1


def test_layout_pages_are_read_only_until_the_match_is_found() -> None:
    units = _forms("hop dong")
    read: list[int] = []

    def pages() -> list[str]:
        for number in range(1, 6):
            read.append(number)
            yield NORMALIZER.normalize_for_search("hop dong" if number == 2 else "khac")

    assert layout_page_for(units, 1, pages(), _wanted("hop")) == 2
    assert read == [1, 2]


class _FakeMaker:
    """A PDF maker that writes nothing and counts its calls."""

    def __init__(self, *, available: bool = True, error: Exception | None = None) -> None:
        self.available = available
        self.error = error
        self.calls = 0

    def is_available(self) -> bool:
        return self.available

    def convert_to_pdf(self, source: Path, target: Path) -> None:
        self.calls += 1
        if self.error is not None:
            raise self.error
        target.write_bytes(b"%PDF-1.4 fake")


def _layout(tmp_path: Path, maker: _FakeMaker) -> WordLayout:
    return WordLayout(PreviewCache(tmp_path / "cache"), maker)


def test_pdf_for_converts_once_and_then_uses_the_cache(tmp_path: Path) -> None:
    source = tmp_path / "source.docx"
    source.write_bytes(b"synthetic")
    maker = _FakeMaker()
    layout = _layout(tmp_path, maker)
    assert layout.cached(source) is None
    first = layout.pdf_for(source)
    second = layout.pdf_for(source)
    assert first == second
    assert first.read_bytes() == b"%PDF-1.4 fake"
    assert maker.calls == 1
    assert layout.cached(source) == first


def test_pdf_for_without_word_is_a_conversion_error(tmp_path: Path) -> None:
    source = tmp_path / "source.docx"
    source.write_bytes(b"synthetic")
    maker = _FakeMaker(available=False)
    with pytest.raises(ConversionError):
        _layout(tmp_path, maker).pdf_for(source)
    assert maker.calls == 0
