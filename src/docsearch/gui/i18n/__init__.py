"""UI text catalog (M5-T02): key-based strings read from ``gui/i18n/<code>.toml``.

No Qt import here. Adding ``xx.toml`` adds a language without code changes. Keys are lowercase
dotted ASCII; TOML tables are flattened (``[failure]`` + ``timeout = "..."`` gives
``failure.timeout``). ``t`` looks a key up in the current language, then in the fallback
language, then returns the key itself. A key missing from the current language is logged once,
with the key name only, never the parameters or any document text.
"""

from __future__ import annotations

import logging
import tomllib
from collections.abc import Callable, Mapping
from typing import Final

from docsearch.common.observable import Observable
from docsearch.common.paths import resource_dir

I18N_FOLDER: Final = ("gui", "i18n")
TOML_SUFFIX: Final = ".toml"
LANGUAGE_NAME_KEY: Final = "language.name"
DEFAULT_LANGUAGE: Final = "vi"
FALLBACK_LANGUAGE: Final = "en"

_LOG = logging.getLogger(__name__)


def flatten(table: Mapping[str, object], prefix: str = "") -> dict[str, str]:
    """Turn nested TOML tables into dotted keys. Every leaf must be a string."""
    flat: dict[str, str] = {}
    for name, value in table.items():
        key = f"{prefix}{name}"
        if isinstance(value, Mapping):
            flat.update(flatten(value, prefix=f"{key}."))
        elif isinstance(value, str):
            flat[key] = value
        else:
            raise ValueError(f"UI text {key!r} must be a string")
    return flat


class Catalog:
    """The UI texts of every language, the language in use, and change notifications."""

    def __init__(
        self,
        languages: Mapping[str, Mapping[str, str]],
        default: str = DEFAULT_LANGUAGE,
        fallback: str = FALLBACK_LANGUAGE,
    ) -> None:
        for code in (default, fallback):
            if code not in languages:
                raise ValueError(f"no UI text catalog for language {code!r}")
        self._languages: dict[str, dict[str, str]] = {
            code: dict(table) for code, table in languages.items()
        }
        self._fallback = fallback
        self._language = default
        self._reported: set[str] = set()
        self._changed: Observable[None] = Observable()

    @property
    def language(self) -> str:
        """Code of the language in use, for example ``vi``."""
        return self._language

    def set_language(self, code: str) -> None:
        """Switch language and tell every subscriber. An unknown code raises ``ValueError``."""
        if code not in self._languages:
            raise ValueError(f"unknown UI language {code!r}")
        self._language = code
        self._changed.notify(None)

    def available(self) -> tuple[tuple[str, str], ...]:
        """``(code, display name)`` of every language; the name comes from ``language.name``."""
        return tuple(
            (code, table.get(LANGUAGE_NAME_KEY, code)) for code, table in self._languages.items()
        )

    def subscribe(self, callback: Callable[[], None]) -> Callable[[], None]:
        """Call ``callback`` after every :meth:`set_language`; returns an unsubscribe function."""
        return self._changed.subscribe(lambda _none: callback())

    def t(self, key: str, **params: object) -> str:
        """The text for ``key`` in the current language, formatted with ``{name}`` parameters."""
        text = self._find(key)
        if params:
            return text.format(**params)
        return text

    def _find(self, key: str) -> str:
        current = self._languages[self._language]
        if key in current:
            return current[key]
        self._report_missing(key)
        return self._languages[self._fallback].get(key, key)

    def _report_missing(self, key: str) -> None:
        if key in self._reported:
            return
        self._reported.add(key)
        _LOG.warning("UI text key %s is missing in language %s", key, self._language)


def discover_languages() -> dict[str, dict[str, str]]:
    """Read every ``*.toml`` file in the ``gui/i18n`` resource folder, keyed by language code."""
    root = resource_dir().joinpath(*I18N_FOLDER)
    found: dict[str, dict[str, str]] = {}
    for entry in sorted(root.iterdir(), key=lambda item: item.name):
        if entry.name.endswith(TOML_SUFFIX) and entry.is_file():
            found[entry.name.removesuffix(TOML_SUFFIX)] = _read_table(
                entry.read_text(encoding="utf-8")
            )
    return found


def _read_table(text: str) -> dict[str, str]:
    return flatten(tomllib.loads(text))


def load_catalog(default: str = DEFAULT_LANGUAGE) -> Catalog:
    """A catalog with every packaged language, starting in ``default``."""
    return Catalog(discover_languages(), default=default)
