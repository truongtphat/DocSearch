"""Language pack protocol and startup validation (architecture §8, D-011, D-004).

A pack holds everything language-specific about *document* text. Core code never checks
the language code itself. Pure types and checks, no I/O.
"""

from __future__ import annotations

import enum
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

from docsearch.common.errors import DocSearchError


class LanguagePackError(DocSearchError):
    """A language pack breaks a startup rule: bad code, bad fold map, bad finance rules or a
    fold conflict."""


class DateOrder(enum.StrEnum):
    """Order of day, month and year. DMY/MDY decide ambiguous `a/b/yyyy`; YMD is ISO-like."""

    DMY = "dmy"
    MDY = "mdy"
    YMD = "ymd"


@dataclass(frozen=True)
class FinanceRules:
    """Locale rules that the finance tokenizer (`text/finance.py`, D-024) reads from a pack.

    `decimal_sep` and `thousands_sep` are single characters and must differ. `date_order`
    picks the reading of a date that is valid both ways. `currency_words` may follow an
    amount, and `code_labels` introduce a tax or document number ("MST", "Invoice No").
    `date_words` are the day, month and year words of a date written out ("ngày 2 tháng 10
    năm 2024"), each word before its number; empty when the language has none.
    """

    decimal_sep: str
    thousands_sep: str
    date_order: DateOrder
    currency_words: tuple[str, ...] = ()
    code_labels: tuple[str, ...] = ()
    date_words: tuple[str, ...] = ()


class LegacyConverter(Protocol):
    """Converts text typed in a legacy font encoding (VNI, TCVN3) to Unicode (M4-T04)."""

    @property
    def encoding(self) -> str: ...

    def convert(self, text: str) -> str: ...


class LanguagePack(Protocol):
    """Language-specific rules for one document language.

    Read-only properties, so that frozen dataclasses satisfy the protocol.
    """

    @property
    def code(self) -> str: ...  # BCP-47-ish: "vi", "en"

    @property
    def tesseract_code(self) -> str: ...  # "vie", "eng"

    @property
    def fold_map(self) -> Mapping[str, str]: ...  # extra 1-char -> 1-char folds, e.g. đ -> d

    @property
    def finance(self) -> FinanceRules: ...  # separators, date order, currency words, labels

    @property
    def legacy_converters(self) -> Sequence[LegacyConverter]: ...

    @property
    def word_segmentation(self) -> bool: ...  # True for languages without spaces (trigrams)


@dataclass(frozen=True)
class StaticLanguagePack:
    """A pack described by plain data. Built-in packs use it; tests can too."""

    code: str
    tesseract_code: str
    fold_map: Mapping[str, str]
    finance: FinanceRules
    legacy_converters: tuple[LegacyConverter, ...] = ()
    word_segmentation: bool = False


def check_pack(pack: LanguagePack) -> None:
    """Reject a pack with an empty code, an empty tesseract code, a bad fold map or bad
    finance rules."""
    if not pack.code or not pack.code.strip():
        raise LanguagePackError("language pack has an empty code")
    if not pack.tesseract_code:
        raise LanguagePackError(f"pack {pack.code!r} has an empty tesseract code")
    check_fold_map(pack.code, pack.fold_map)
    check_finance_rules(pack.code, pack.finance)


_SEPARATOR_CHARS = frozenset(".,'")


def check_finance_rules(code: str, rules: FinanceRules) -> None:
    """Separators are single distinct characters; labels and currency words are not empty."""
    for sep in (rules.decimal_sep, rules.thousands_sep):
        if len(sep) != 1 or sep not in _SEPARATOR_CHARS:
            raise LanguagePackError(f"pack {code!r}: separator {sep!r} must be . , or '")
    if rules.decimal_sep == rules.thousands_sep:
        raise LanguagePackError(f"pack {code!r}: decimal and thousands separators are equal")
    for word in (*rules.currency_words, *rules.code_labels, *rules.date_words):
        if not word.strip():
            raise LanguagePackError(f"pack {code!r}: finance rules contain an empty word")
    if rules.date_words and len(rules.date_words) != 3:
        raise LanguagePackError(f"pack {code!r}: date words are day, month and year words")


def check_fold_map(code: str, fold_map: Mapping[str, str]) -> None:
    """Every fold must map one character to one character (keeps offsets, D-004)."""
    for source, target in fold_map.items():
        if len(source) != 1 or len(target) != 1:
            raise LanguagePackError(
                f"pack {code!r}: fold must map one character to one character, "
                f"got {len(source)} -> {len(target)} characters"
            )


def merge_fold_maps(packs: Iterable[LanguagePack]) -> dict[str, str]:
    """Union of the enabled packs' fold maps. Two packs may not fold a character differently."""
    merged: dict[str, str] = {}
    owners: dict[str, str] = {}
    for pack in packs:
        check_fold_map(pack.code, pack.fold_map)
        for source, target in pack.fold_map.items():
            if source in merged and merged[source] != target:
                raise LanguagePackError(
                    f"fold conflict: packs {owners[source]!r} and {pack.code!r} "
                    "fold the same character differently"
                )
            merged[source] = target
            owners[source] = pack.code
    return merged
