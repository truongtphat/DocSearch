"""Pure logic of the search options of the app (M11-T07, D-080): the badge count, the "Filtered: …"
parts and the controls that are not allowed now. No Qt and no catalog: the view model turns the
catalog keys returned here into texts.

The rules are the ones of ``search/query.py``: "contains" ignores accents, OCR typos work only
with "all words" (choosing OCR typos switches the match to it, D-093), and typos and exact accents
exclude each other. The default match is the exact phrase (D-093), so it is not a changed option.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from docsearch.domain.enums import FileKind
from docsearch.domain.search_spec import DEFAULT_MATCH, Period, SortOrder
from docsearch.search.query import MatchType, SearchMode

KEY_ACCENTS = "advanced.accents"
KEY_OCR_TYPOS = "advanced.ocr_typos"
KEY_DATES = "advanced.dates"
KEY_DATE_FROM = "advanced.date_from_only"
KEY_DATE_TO = "advanced.date_to_only"
KEY_TYPES = "advanced.types"
KEY_FOLDER = "advanced.folder"
TIP_CONTAINS_ACCENTS = "advanced.tip_contains_accents"
TIP_TYPOS_MATCH = "advanced.tip_typos_match"
TIP_TYPOS_ACCENTS = "advanced.tip_typos_accents"
TIP_ACCENTS_TYPOS = "advanced.tip_accents_typos"

Part = tuple[str, dict[str, str]]


@dataclass(frozen=True, slots=True)
class OptionsState:
    """The search options besides the text, the filters of the controls and the sort."""

    match: MatchType = DEFAULT_MATCH
    # EXACT = "accents must match", FUZZY = "include OCR typos"
    mode: SearchMode = SearchMode.NORMAL
    period: Period | None = None
    date_from: date | None = None
    date_to: date | None = None
    kinds: frozenset[FileKind] = frozenset()
    folder: Path | None = None
    sort: SortOrder = SortOrder.RELEVANCE


@dataclass(frozen=True, slots=True)
class Disabled:
    """Controls not allowed now: ``None`` = enabled, else the catalog key of the tooltip."""

    accents: str | None = None
    ocr_typos: str | None = None
    matches: Mapping[MatchType, str] = field(default_factory=dict)  # disabled match → tooltip key


def filtered_parts(state: OptionsState) -> tuple[Part, ...]:
    """One ``(catalog key, params)`` per option that differs from the default, in display order."""
    parts: list[Part] = []
    if state.match is not DEFAULT_MATCH:
        parts.append((f"advanced.match_{state.match.value}", {}))
    parts.extend(_mode_parts(state.mode))
    parts.extend(_date_parts(state))
    if state.kinds:
        names = ", ".join(kind.value.upper() for kind in FileKind if kind in state.kinds)
        parts.append((KEY_TYPES, {"types": names}))
    if state.folder is not None:
        parts.append((KEY_FOLDER, {"folder": str(state.folder)}))
    if state.sort is not SortOrder.RELEVANCE:
        parts.append((f"advanced.sort_{state.sort.value}", {}))
    return tuple(parts)


def changed_count(state: OptionsState) -> int:
    """How many options differ from the defaults (the badge). A date limit counts once."""
    return len(filtered_parts(state))


def disabled(state: OptionsState) -> Disabled:
    """Which controls are not allowed in the current state, with the tooltip key of each."""
    accents: str | None = None
    ocr_typos: str | None = None
    matches: dict[MatchType, str] = {}
    if state.match is MatchType.CONTAINS:
        accents = TIP_CONTAINS_ACCENTS
    if state.mode is SearchMode.EXACT:
        ocr_typos = ocr_typos or TIP_TYPOS_ACCENTS
        matches[MatchType.CONTAINS] = TIP_CONTAINS_ACCENTS
    if state.mode is SearchMode.FUZZY:
        accents = TIP_ACCENTS_TYPOS
        for match in MatchType:
            if match is not MatchType.ALL:
                matches[match] = TIP_TYPOS_MATCH
    return Disabled(accents=accents, ocr_typos=ocr_typos, matches=matches)


def mode_for_match(mode: SearchMode, match: MatchType) -> SearchMode:
    """The mode after choosing ``match``: a mode that the match type forbids gives way to normal."""
    if (mode is SearchMode.FUZZY and match is not MatchType.ALL) or (
        mode is SearchMode.EXACT and match is MatchType.CONTAINS
    ):
        return SearchMode.NORMAL
    return mode


def describe(state: OptionsState, translate: Callable[..., str]) -> str | None:
    """The options that differ from the defaults, as text joined by the separator, or ``None``.

    No "Filtered:" prefix: the Recent list and the tooltips use this text as it is.
    ``translate`` is the catalog's ``t`` (key and ``**params``); this module never reads texts.
    """
    parts = filtered_parts(state)
    if not parts:
        return None
    return translate("advanced.separator").join(translate(key, **params) for key, params in parts)


def filtered_line(state: OptionsState, translate: Callable[..., str]) -> str | None:
    """The "Filtered: ..." text, or ``None`` when every option is the default."""
    described = describe(state, translate)
    if described is None:
        return None
    return translate("advanced.filtered", parts=described)


def _mode_parts(mode: SearchMode) -> tuple[Part, ...]:
    if mode is SearchMode.EXACT:
        return ((KEY_ACCENTS, {}),)
    if mode is SearchMode.FUZZY:
        return ((KEY_OCR_TYPOS, {}),)
    return ()


def _date_parts(state: OptionsState) -> tuple[Part, ...]:
    """A period wins over the dates; the dates are shown as ISO days."""
    if state.period is not None:
        return ((f"advanced.period_{state.period.value.replace('-', '_')}", {}),)
    if state.date_from is not None and state.date_to is not None:
        params = {"start": state.date_from.isoformat(), "end": state.date_to.isoformat()}
        return ((KEY_DATES, params),)
    if state.date_from is not None:
        return ((KEY_DATE_FROM, {"start": state.date_from.isoformat()}),)
    if state.date_to is not None:
        return ((KEY_DATE_TO, {"end": state.date_to.isoformat()}),)
    return ()


def has_filter(state: OptionsState) -> bool:
    """True when any option narrows the files: a type, a folder, dates or a period (M11-T13)."""
    return bool(
        state.kinds
        or state.folder is not None
        or state.date_from is not None
        or state.date_to is not None
        or state.period is not None
    )
