"""The passage of a read field on a page: its token run, the run to mark and its boxes (M15-T24).

The passage is the field's raw text in search form, as words (rule 1). A run is one place where
the passage occurs in a text; runs do not overlap (rule 4). ``choose_run`` picks the run to mark
from the number of runs on the page and in the stored text (rule 3): it gives None whenever the
page cannot say which run is the field's, because a wrong mark is worse than none. ``box_runs``
gives the word boxes of each run (rule 2): a run that ends inside a box has no boxes to mark.

Pure functions, no I/O. Never log the text or the passage.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from docsearch.domain.document_fields import ReadField
from docsearch.domain.preview import WordBox
from docsearch.services.preview_words import box_token_owners
from docsearch.text.normalize import Normalizer
from docsearch.text.snippet import find_spans, split_words

type Run = tuple[int, int]  # token indexes ``[start, end)`` of one run


@dataclass(frozen=True, slots=True)
class Passage:
    """What to mark for one field.

    Attributes:
        tokens: The field's raw text in search form, as words. Empty when it has none.
        wanted: Runs of the stored text that start before the field's span: the 0-based number
            of the field's run. None when the field has no span.
        stored: Runs of the stored search form of the unit (of all units for a Word file).
    """

    tokens: tuple[str, ...]
    wanted: int | None
    stored: int


def passage_tokens(raw: str, normalizer: Normalizer) -> tuple[str, ...]:
    """The words of ``raw`` in search form (rule 1). Punctuation is not a word."""
    return tuple(split_words(normalizer.normalize_for_search(raw)))


def find_runs(tokens: Sequence[str], passage: Sequence[str]) -> list[Run]:
    """Token ranges where ``passage`` occurs in ``tokens``, in order (rule 4).

    The search goes on after the end of each run, so an occurrence that overlaps an earlier one
    is not counted again. An empty passage has no runs.
    """
    wanted = tuple(passage)
    size = len(wanted)
    runs: list[Run] = []
    if size == 0:
        return runs
    index = 0
    while index + size <= len(tokens):
        if tuple(tokens[index : index + size]) == wanted:
            runs.append((index, index + size))
            index += size
        else:
            index += 1
    return runs


def word_spans(search_text: str) -> list[tuple[int, int]]:
    """Character spans of the words of a search form, in text order (one per word)."""
    return find_spans(search_text, set(split_words(search_text)))


def char_runs(search_text: str, passage: Sequence[str]) -> list[tuple[int, int]]:
    """Character spans of the runs of ``passage`` in a search form, from the first word's start
    to the last word's end. The offsets are those of the NFC original text (D-004)."""
    spans = word_spans(search_text)
    tokens = [search_text[start:end] for start, end in spans]
    return [(spans[first][0], spans[last - 1][1]) for first, last in find_runs(tokens, passage)]


def passage_of(field: ReadField, unit_form: str, normalizer: Normalizer) -> Passage:
    """The passage of ``field`` against the stored search form of its unit (rule 3).

    ``unit_form`` is ``""`` when the page is not in the index: then nothing is stored.
    """
    tokens = passage_tokens(field.raw, normalizer)
    starts = [start for start, _ in char_runs(unit_form, tokens)]
    wanted = None if field.span is None else sum(1 for start in starts if start < field.span.start)
    return Passage(tokens, wanted, len(starts))


def document_passage(
    field: ReadField, unit_forms: Sequence[str], normalizer: Normalizer
) -> Passage:
    """The passage of ``field`` over a whole Word document (rule 3 with the totals).

    The runs of the units before the field's unit come first, so ``wanted`` is the number of the
    field's run in the whole document; ``stored`` counts the runs of every unit. ``unit_forms``
    are the search forms of the units in order (unit 1 is index 0).
    """
    tokens = passage_tokens(field.raw, normalizer)
    counts = [len(char_runs(form, tokens)) for form in unit_forms]
    inside = 1 <= field.page <= len(unit_forms)
    local = passage_of(field, unit_forms[field.page - 1] if inside else "", normalizer)
    wanted = None if local.wanted is None else sum(counts[: field.page - 1]) + local.wanted
    return Passage(tokens, wanted, sum(counts))


def choose_run(passage: Passage, seen: int) -> int | None:
    """The 0-based run on the page to mark, or None (rule 3).

    ``seen`` is the number of runs on the page. One run on the page is marked when the stored
    text has at most one run too. Otherwise the page must have as many runs as the stored text,
    and the field's run is marked by its number. Any other case gives None.
    """
    if seen == 1 and passage.stored <= 1:
        return 0
    if passage.wanted is not None and seen == passage.stored and passage.wanted < seen:
        return passage.wanted
    return None


def box_runs(
    boxes: Sequence[WordBox], passage: Passage, normalizer: Normalizer
) -> list[tuple[int, ...] | None]:
    """For each run on the page (in order), the indexes of the boxes it covers.

    A run that starts or ends inside a box gives None: the box would be marked with words that
    are not in the passage, so the run cannot be marked (rule 2). The number of entries is the
    number of runs on the page.
    """
    tokens, owner = box_token_owners(boxes, normalizer)
    first: dict[int, int] = {}
    last: dict[int, int] = {}
    for position, box in enumerate(owner):
        first.setdefault(box, position)
        last[box] = position
    result: list[tuple[int, ...] | None] = []
    for start, end in find_runs(tokens, passage.tokens):
        involved = sorted(set(owner[start:end]))
        whole = all(first[box] >= start and last[box] < end for box in involved)
        result.append(tuple(involved) if whole else None)
    return result
