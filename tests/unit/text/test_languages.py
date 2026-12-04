"""Tests for language packs: registry, startup validation and fold-map conflicts (M2-T03)."""

from __future__ import annotations

from types import MappingProxyType

import pytest

from docsearch.common.errors import DocSearchError
from docsearch.text.languages import LanguageRegistry, builtin_packs, builtin_registry
from docsearch.text.languages.base import (
    DateOrder,
    FinanceRules,
    LanguagePackError,
    StaticLanguagePack,
    check_pack,
    merge_fold_maps,
)
from docsearch.text.normalize import Normalizer


def _pack(
    code: str, fold: dict[str, str] | None = None, tesseract: str = "xxx"
) -> StaticLanguagePack:
    return StaticLanguagePack(
        code=code,
        tesseract_code=tesseract,
        fold_map=MappingProxyType(fold or {}),
        finance=FinanceRules(decimal_sep=".", thousands_sep=",", date_order=DateOrder.DMY),
    )


def test_builtin_registry_holds_vi_and_en() -> None:
    registry = builtin_registry()
    assert registry.codes() == ("vi", "en")


def test_vi_pack_has_vietnamese_fold_and_tesseract_code() -> None:
    vi = builtin_registry().get("vi")
    assert vi.tesseract_code == "vie"
    assert dict(vi.fold_map) == {"đ": "d", "Đ": "d"}
    assert [converter.encoding for converter in vi.legacy_converters] == ["vni", "tcvn3"]
    assert vi.word_segmentation is False


def test_en_pack_has_no_fold_and_english_tesseract_code() -> None:
    en = builtin_registry().get("en")
    assert en.tesseract_code == "eng"
    assert len(en.fold_map) == 0
    assert en.legacy_converters == ()


def test_enabled_keeps_requested_order() -> None:
    registry = builtin_registry()
    packs = registry.enabled(("en", "vi"))
    assert [pack.code for pack in packs] == ["en", "vi"]


def test_unknown_code_is_rejected_with_language_error() -> None:
    with pytest.raises(LanguagePackError, match="unsupported language 'xx'"):
        builtin_registry().get("xx")


def test_enabled_rejects_empty_selection() -> None:
    with pytest.raises(LanguagePackError, match="no language is enabled"):
        builtin_registry().enabled(())


def test_enabled_rejects_repeated_code() -> None:
    with pytest.raises(LanguagePackError, match="enabled twice"):
        builtin_registry().enabled(("vi", "vi"))


def test_duplicate_registration_is_rejected() -> None:
    registry = LanguageRegistry(builtin_packs())
    with pytest.raises(LanguagePackError, match="registered twice"):
        registry.register(_pack("vi", tesseract="vie"))


def test_language_error_is_a_docsearch_error() -> None:
    assert issubclass(LanguagePackError, DocSearchError)


def test_fake_third_pack_works_without_core_changes() -> None:
    fake = _pack("xx", {"ø": "o", "Ø": "o"}, tesseract="xxx")
    registry = LanguageRegistry([*builtin_packs(), fake])
    packs = registry.enabled(("vi", "en", "xx"))
    normalizer = Normalizer(packs)
    assert normalizer.normalize_for_search("Ørsted Đồng") == "orsted dong"
    assert registry.codes() == ("vi", "en", "xx")


def test_non_one_to_one_fold_is_rejected_on_register() -> None:
    registry = LanguageRegistry()
    with pytest.raises(LanguagePackError, match="one character to one character"):
        registry.register(_pack("xx", {"ß": "ss"}))


def test_fold_to_empty_string_is_rejected() -> None:
    with pytest.raises(LanguagePackError, match="one character to one character"):
        check_pack(_pack("xx", {"a": ""}))


def test_multi_character_source_is_rejected() -> None:
    with pytest.raises(LanguagePackError, match="2 -> 1 characters"):
        check_pack(_pack("xx", {"ab": "a"}))


def test_normalizer_rejects_non_one_to_one_fold() -> None:
    with pytest.raises(LanguagePackError):
        Normalizer([_pack("xx", {"ß": "ss"})])


def test_conflicting_folds_between_enabled_packs_are_rejected() -> None:
    first = _pack("aa", {"ø": "o"})
    second = _pack("bb", {"ø": "0"})
    with pytest.raises(LanguagePackError, match="fold conflict"):
        merge_fold_maps([first, second])


def test_same_fold_in_two_packs_is_not_a_conflict() -> None:
    first = _pack("aa", {"ø": "o"})
    second = _pack("bb", {"ø": "o"})
    assert merge_fold_maps([first, second]) == {"ø": "o"}


def test_conflict_is_detected_by_enabled_selection() -> None:
    registry = LanguageRegistry([_pack("aa", {"ø": "o"}), _pack("bb", {"ø": "0"})])
    with pytest.raises(LanguagePackError, match="fold conflict"):
        registry.enabled(("aa", "bb"))


def test_empty_code_is_rejected() -> None:
    with pytest.raises(LanguagePackError, match="empty code"):
        check_pack(_pack(""))


def test_empty_tesseract_code_is_rejected() -> None:
    with pytest.raises(LanguagePackError, match="tesseract"):
        check_pack(_pack("xx", tesseract=""))


def test_english_only_selection_does_not_fold_vietnamese_d() -> None:
    normalizer = Normalizer(builtin_registry().enabled(("en",)))
    assert normalizer.normalize_for_search("đ") == "đ"
