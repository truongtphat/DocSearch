"""Language packs: language-specific rules, one sub-package per document language (D-011).

`LanguageRegistry` holds the packs known to the program. It is built by the composition root
(`builtin_registry()` for the shipped packs) and passed on by constructor injection, so there
is no global state. Adding a language means adding a pack module and listing it in
`builtin_packs()`; no other core code changes.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from docsearch.text.languages.base import (
    LanguagePack,
    LanguagePackError,
    check_pack,
    merge_fold_maps,
)
from docsearch.text.languages.en import PACK as EN_PACK
from docsearch.text.languages.vi import PACK as VI_PACK


class LanguageRegistry:
    """Packs by code. Registering validates the pack; enabling validates the set together."""

    def __init__(self, packs: Iterable[LanguagePack] = ()) -> None:
        self._packs: dict[str, LanguagePack] = {}
        for pack in packs:
            self.register(pack)

    def register(self, pack: LanguagePack) -> None:
        """Add a pack. Raises LanguagePackError for an invalid or duplicate code."""
        check_pack(pack)
        if pack.code in self._packs:
            raise LanguagePackError(f"language pack {pack.code!r} is registered twice")
        self._packs[pack.code] = pack

    def codes(self) -> tuple[str, ...]:
        """Registered codes in registration order."""
        return tuple(self._packs)

    def get(self, code: str) -> LanguagePack:
        """Return the pack for a code. Raises LanguagePackError when it is not registered."""
        try:
            return self._packs[code]
        except KeyError:
            raise LanguagePackError(f"unsupported language {code!r}") from None

    def enabled(self, codes: Sequence[str]) -> tuple[LanguagePack, ...]:
        """Packs for the enabled codes, in the given order, after the startup checks.

        Rejects an empty selection, a repeated code and fold conflicts between the packs.
        """
        if not codes:
            raise LanguagePackError("no language is enabled")
        if len(set(codes)) != len(codes):
            raise LanguagePackError("a language is enabled twice")
        packs = tuple(self.get(code) for code in codes)
        merge_fold_maps(packs)
        return packs


def builtin_packs() -> tuple[LanguagePack, ...]:
    """The packs shipped with DocSearch: Vietnamese and English."""
    return (VI_PACK, EN_PACK)


def builtin_registry() -> LanguageRegistry:
    """A new registry holding the shipped packs."""
    return LanguageRegistry(builtin_packs())
