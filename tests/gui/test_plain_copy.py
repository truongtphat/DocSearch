"""Plain-language copy (M14-T19): no technical word outside the IT and agent-connect texts.

The scan runs over both catalogs. ``{placeholders}`` are removed first: they are parameter names,
never shown to the user (``{daemon}`` is filled with a state word). The allow-list is the only place
where an exception is written; every entry must still contain a technical word in both languages
(``test_the_allow_list_has_no_unused_entry``). The agent warnings are hashed before M14-T19 and must
stay byte-identical (D-086).
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping

from docsearch.domain.agent import AgentRefusal
from docsearch.gui.i18n import discover_languages
from docsearch.services.agent_access import refusal_message

DISCOVERED: Mapping[str, Mapping[str, str]] = discover_languages()
TECHNICAL_WORDS = (
    "index",
    "indexer",
    "indexed",
    "indexing",
    "daemon",
    "queue",
    "worker",
    "cache",
    "database",
    "MCP",
    "chỉ mục",
    "hàng đợi",
)
WORD_PATTERN = re.compile(
    r"(?<!\w)(?:" + "|".join(re.escape(word) for word in TECHNICAL_WORDS) + r")(?!\w)",
    re.IGNORECASE,
)
PLACEHOLDER_PATTERN = re.compile(r"\{[^{}]*\}")
PLACEHOLDER_NAME_PATTERN = re.compile(r"\{(\w+)\}")

ALLOWED_TECHNICAL_KEYS: frozenset[str] = frozenset(
    {
        # IT section (Dành cho bộ phận IT): the search index group title.
        "settings.group_it_index",
        # Rebuild and delete the index: IT actions, their confirmations and results.
        "settings.rebuild",
        "settings.delete",
        "rebuild.confirm_title",
        "rebuild.confirm_text",
        "rebuild.done",
        "rebuild.failed",
        "delete.confirm_title",
        "delete.confirm_text",
        "delete.done",
        "delete.failed",
        # Connect an AI app: the line for any other MCP program (IT instructions).
        "agents.connect_other",
    }
)

# SHA-256 of each agents.warning_* text (UTF-8), taken before M14-T19 edited the catalogs.
WARNING_SHA256: Mapping[tuple[str, str], str] = {
    ("en", "agents.warning_changed"): (
        "671495e4546e49ba07e9fb7512508472bd05150b97b1fa5479db49dafa5fe659"
    ),
    ("en", "agents.warning_cloud"): (
        "2ca9597696f15dc52a552f267032d61616d21ab8b81cc6bb9baff7cc14677197"
    ),
    ("en", "agents.warning_text"): (
        "99c5a8d9870afaab1dfa8cb9748e097b905ed6e2c0c8f2c5eab3d3c210a8a036"
    ),
    ("en", "agents.warning_title"): (
        "67ea5341445b4b5ceeacfbada72378152034884f704fd1faee93d7e8c891be7c"
    ),
    ("vi", "agents.warning_changed"): (
        "3186da293354565ea8d8beb7a4dc24307311a5a92cd6c6dd54d0ed65db7a7a9f"
    ),
    ("vi", "agents.warning_cloud"): (
        "66910d9275af25cc0696c96d224332bae284169d4e9a5a37463b866b29da0283"
    ),
    ("vi", "agents.warning_text"): (
        "1d4e860f28fce22911433a88957f207f30735a8ada1914f0bea0b97d696313b3"
    ),
    ("vi", "agents.warning_title"): (
        "22ccd9105a5725d709afb0284ab25ed922a2c5d71a01687485a05d3d4d04d108"
    ),
}


def _spoken(text: str) -> str:
    """The text a person reads: the placeholders removed."""
    return PLACEHOLDER_PATTERN.sub(" ", text)


def _technical_hits(text: str) -> list[str]:
    return [match.group(0) for match in WORD_PATTERN.finditer(_spoken(text))]


def test_no_technical_words_outside_the_it_texts() -> None:
    offending = [
        (code, key)
        for code, table in DISCOVERED.items()
        for key, text in table.items()
        if key not in ALLOWED_TECHNICAL_KEYS and _technical_hits(text)
    ]

    assert offending == []


def test_the_allow_list_has_no_unused_entry() -> None:
    unused = [
        (code, key)
        for key in sorted(ALLOWED_TECHNICAL_KEYS)
        for code, table in DISCOVERED.items()
        if not (key in table and _technical_hits(table[key]))
    ]

    assert unused == []


def test_the_agent_warnings_are_unchanged() -> None:
    found = {
        (code, key)
        for code, table in DISCOVERED.items()
        for key in table
        if key.startswith("agents.warning_")
    }

    assert found == set(WARNING_SHA256)
    for (code, key), expected in WARNING_SHA256.items():
        digest = hashlib.sha256(DISCOVERED[code][key].encode("utf-8")).hexdigest()
        assert digest == expected, (code, key)


def test_placeholders_match_between_languages() -> None:
    mismatched = [
        key
        for key, english in DISCOVERED["en"].items()
        if {*PLACEHOLDER_NAME_PATTERN.findall(english)}
        != {*PLACEHOLDER_NAME_PATTERN.findall(DISCOVERED["vi"].get(key, ""))}
    ]

    assert mismatched == []


def test_every_refusal_names_the_settings_section_as_the_english_tab() -> None:
    """The refusal texts say where to turn access on; they must use the tab's own English name."""
    section = f"Settings → {DISCOVERED['en']['agents.tab']}"
    for refusal in AgentRefusal:
        message = refusal_message(refusal, "Synthetic App")
        assert section in message, (refusal, section)
