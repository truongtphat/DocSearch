"""Language pack protocol and startup validation (architecture §8, D-011, D-004).

A pack holds everything language-specific about *document* text. Core code never checks
the language code itself. Pure types and checks, no I/O.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

from docsearch.common.errors import DocSearchError


class LanguagePackError(DocSearchError):
    """A language pack breaks a startup rule: bad code, bad fold map or a fold conflict."""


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
    def legacy_converters(self) -> Sequence[LegacyConverter]: ...

    @property
    def word_segmentation(self) -> bool: ...  # True for languages without spaces (trigrams)


@dataclass(frozen=True)
class StaticLanguagePack:
    """A pack described by plain data. Built-in packs use it; tests can too."""

    code: str
    tesseract_code: str
    fold_map: Mapping[str, str]
    legacy_converters: tuple[LegacyConverter, ...] = ()
    word_segmentation: bool = False


def check_pack(pack: LanguagePack) -> None:
    """Reject a pack with an empty code, an empty tesseract code or a bad fold map."""
    if not pack.code or not pack.code.strip():
        raise LanguagePackError("language pack has an empty code")
    if not pack.tesseract_code:
        raise LanguagePackError(f"pack {pack.code!r} has an empty tesseract code")
    check_fold_map(pack.code, pack.fold_map)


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
