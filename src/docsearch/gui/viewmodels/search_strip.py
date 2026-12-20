"""The "Searching for" strip under the search box (M14-T08). No Qt: the header shows the text.

It names the same words as the CLI line (``searching_for_line`` in the command line): the typed
words, their accent-less forms, the amounts, dates and codes, and how many OCR look-alikes are
searched. The texts come from the catalog (``strip.*``); the words are the user's own query text,
so they are never logged.
"""

from __future__ import annotations

from collections.abc import Callable

from docsearch.domain.search_explain import SearchExplanation

Translate = Callable[..., str]


def strip_text(explanation: SearchExplanation | None, translate: Translate) -> str | None:
    """The strip's text, or ``None`` (hide the strip) when there is nothing to say."""
    if explanation is None or explanation.is_empty:
        return None
    segments = _segments(explanation, translate)
    if not segments:
        return None
    joiner = translate("strip.joiner")
    return translate("strip.searching_for", parts=joiner.join(segments))


def _segments(explanation: SearchExplanation, translate: Translate) -> list[str]:
    segments: list[str] = []
    head = _words_text(explanation, translate)
    if head:
        segments.append(head)
    if explanation.amounts:
        segments.append(translate("strip.amounts", values=", ".join(explanation.amounts)))
    if explanation.dates:
        segments.append(translate("strip.dates", values=", ".join(explanation.dates)))
    if explanation.codes:
        segments.append(translate("strip.codes", values=", ".join(explanation.codes)))
    if explanation.ocr_variants:
        segments.append(translate("strip.ocr", count=len(explanation.ocr_variants)))
    return segments


def _words_text(explanation: SearchExplanation, translate: Translate) -> str:
    """The typed words, each phrase in quotes, then the accent-less forms in brackets."""
    head = " ".join(_quoted(word) for word in explanation.words)
    if explanation.unaccented:
        unaccented = translate("strip.unaccented", words=", ".join(explanation.unaccented))
        head = f"{head} {unaccented}".strip()
    return head


def _quoted(word: str) -> str:
    return f'"{word}"' if " " in word else word
