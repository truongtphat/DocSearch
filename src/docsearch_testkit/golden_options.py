"""Golden list for the search options of M11 (M11-T09): match types, date filters and browses.

Set A is generated first (``generate_set_a``), then its modified times are spread over several
years with ``spread_mtimes`` so date filters have something to split. ``build_option_golden``
writes queries for every match type (``any``, ``phrase``, ``prefix``, ``contains``), for words
with a ``date:`` range, and for browses (filters and no words). Expectations come from the
truth sidecars through ``golden_gen`` (the same pages, folding and matching helpers as the
default list), never from extraction. Seeded and deterministic; no document text is printed.
"""

from __future__ import annotations

import datetime as dt
import itertools
import os
import random
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from docsearch.accuracy.golden import GoldenQuery, Location, QueryOptions
from docsearch.domain.search_spec import MatchType
from docsearch_testkit.golden_gen import (
    Page,
    body_lines,
    fold,
    load_pages,
    phrase_lines,
    search_pages,
)
from docsearch_testkit.truth import iter_truth

GENERATED_AUTHOR = "generated"
GROUP_SIZE = 4
MIN_WORD_LETTERS = 6
MIN_CONTAINS_LETTERS = 7
MIN_WORD_FILES = 2
MAX_WORD_LOCATIONS = 10
PREFIX_LETTERS = 4
CONTAINS_LETTERS = 4
PHRASE_SIZES = (2, 3)
# A date range covers about 1/RANGE_DIVISOR of the whole span of the set's dates.
RANGE_DIVISOR = 3
PDF_SUFFIX = ".pdf"
NOON = dt.time(12, 0)
_WORD = re.compile(r"[^\W\d_]{6,}")
_PHRASE_EDGES = " .,:;()"


@dataclass(frozen=True)
class _Word:
    """A word of at least six letters that occurs in a few files: its whole-word locations."""

    text: str
    locations: tuple[Location, ...]

    @property
    def files(self) -> frozenset[str]:
        return frozenset(loc.file for loc in self.locations)


@dataclass(frozen=True)
class _Draft:
    """A query before its id is numbered within its kind."""

    kind: str
    query: str
    options: QueryOptions
    expect: tuple[Location, ...]
    must_not: tuple[Location, ...]
    tags: tuple[str, ...]


@dataclass(frozen=True)
class _Corpus:
    """What the builders draw from: the pages, the file days and the candidate words."""

    pages: Sequence[Page]
    days: Mapping[str, dt.date]
    words: tuple[_Word, ...]
    width: int

    def window(self, day: dt.date, rng: random.Random) -> tuple[dt.date, dt.date]:
        """A date range of about a third of the set's span that contains ``day``."""
        start = day - dt.timedelta(days=rng.randrange(self.width))
        return start, start + dt.timedelta(days=self.width - 1)

    def inside(self, file: str, start: dt.date, end: dt.date) -> bool:
        return start <= self.days[file] <= end


def spread_mtimes(root: Path, *, start: dt.date, step_days: int) -> dict[str, dt.date]:
    """Set the modified time of each generated document under ``root``.

    Documents are sorted by relative path; document ``i`` gets ``start + i * step_days`` at
    12:00 local time. Returns ``{relative path: day}``. Only files under ``root`` are changed.
    """
    files = sorted(truth.file for _, truth in iter_truth(root))
    days: dict[str, dt.date] = {}
    for index, relative in enumerate(files):
        day = start + dt.timedelta(days=index * step_days)
        stamp = dt.datetime.combine(day, NOON).timestamp()
        os.utime(root / relative, (stamp, stamp))
        days[relative] = day
    return days


def build_option_golden(
    root: Path, days: Mapping[str, dt.date], *, seed: int = 11
) -> list[GoldenQuery]:
    """Golden queries for the M11 options, over the set under ``root`` with ``days``."""
    pages = load_pages(root)
    rng = random.Random(seed)
    corpus = _Corpus(
        pages=pages,
        days=days,
        words=_candidate_words(pages),
        width=max(1, (max(days.values()) - min(days.values())).days // RANGE_DIVISOR),
    )
    drafts = [
        *_any_drafts(corpus, rng),
        *_phrase_drafts(corpus, rng),
        *_prefix_drafts(corpus, rng),
        *_contains_drafts(corpus, rng),
        *_date_drafts(corpus, rng),
        *_browse_drafts(corpus, rng),
    ]
    return _numbered(drafts)


def _candidate_words(pages: Sequence[Page]) -> tuple[_Word, ...]:
    """Words of the body text that occur in at least two files and at most a few pages."""
    texts = sorted({word for line in body_lines(pages) for word in _WORD.findall(line)})
    words: list[_Word] = []
    for text in texts:
        found = search_pages(pages, (text,), "plain", bounded=False, whole_word=True)
        if len({loc.file for loc in found}) >= MIN_WORD_FILES and len(found) <= MAX_WORD_LOCATIONS:
            words.append(_Word(text=text, locations=tuple(found)))
    return tuple(words)


def _sample[T](items: Sequence[T], rng: random.Random) -> list[T]:
    """Up to ``GROUP_SIZE`` distinct items, chosen by the seeded generator."""
    return rng.sample(list(items), min(GROUP_SIZE, len(items)))


def _sorted(locations: Iterable[Location]) -> tuple[Location, ...]:
    return tuple(sorted(set(locations), key=lambda loc: (loc.file, loc.page or 0)))


def _any_drafts(corpus: _Corpus, rng: random.Random) -> list[_Draft]:
    """Two whole words from different files; expect every page with either word."""
    pairs = [
        (first, second)
        for first, second in itertools.combinations(corpus.words, 2)
        if first.files != second.files
    ]
    drafts: list[_Draft] = []
    for first, second in _sample(pairs, rng):
        drafts.append(
            _Draft(
                kind="any",
                query=f"{first.text} {second.text}",
                options=QueryOptions(match=MatchType.ANY),
                expect=_sorted((*first.locations, *second.locations)),
                must_not=(),
                tags=("word",),
            )
        )
    return drafts


def _phrase_windows(lines: Iterable[str]) -> list[str]:
    """Every two or three word window of the lines, sorted and without duplicates."""
    phrases: set[str] = set()
    for line in lines:
        words = line.split()
        for size in PHRASE_SIZES:
            for start in range(len(words) - size + 1):
                phrases.add(" ".join(words[start : start + size]).strip(_PHRASE_EDGES))
    return sorted(phrases)


def _phrase_drafts(corpus: _Corpus, rng: random.Random) -> list[_Draft]:
    """A two or three word window of a body line; expect the pages that contain it."""
    windows = _phrase_windows(phrase_lines(corpus.pages))
    return [
        _Draft(
            kind="phrase",
            query=phrase,
            options=QueryOptions(match=MatchType.PHRASE),
            expect=tuple(search_pages(corpus.pages, (phrase,), "plain", bounded=False)),
            must_not=(),
            tags=("phrase",),
        )
        for phrase in _sample(windows, rng)
    ]


def _prefix_drafts(corpus: _Corpus, rng: random.Random) -> list[_Draft]:
    """The first letters of a long word; expect the pages with a word that starts with them."""
    candidates = [w for w in corpus.words if len(w.text) >= MIN_WORD_LETTERS]
    return [
        _Draft(
            kind="prefix",
            query=word.text[:PREFIX_LETTERS],
            options=QueryOptions(match=MatchType.PREFIX),
            expect=_prefix_pages(corpus.pages, word.text[:PREFIX_LETTERS]),
            must_not=(),
            tags=("word",),
        )
        for word in _sample(candidates, rng)
    ]


def _prefix_pages(pages: Sequence[Page], letters: str) -> tuple[Location, ...]:
    """Pages with a word whose folded start is ``letters`` (folded, whole-word start)."""
    pattern = re.compile(rf"(?<!\w){re.escape(fold(letters))}\w*")
    return _sorted(
        Location(file=page.file, page=page.number)
        for page in pages
        if pattern.search(fold(page.text))
    )


def _contains_drafts(corpus: _Corpus, rng: random.Random) -> list[_Draft]:
    """Letters from the middle of a long word; expect the pages with them inside any word."""
    candidates = [w for w in corpus.words if len(w.text) >= MIN_CONTAINS_LETTERS]
    drafts: list[_Draft] = []
    for word in _sample(candidates, rng):
        start = (len(word.text) - CONTAINS_LETTERS) // 2
        letters = word.text[start : start + CONTAINS_LETTERS]
        drafts.append(
            _Draft(
                kind="contains",
                query=letters,
                options=QueryOptions(match=MatchType.CONTAINS),
                expect=tuple(search_pages(corpus.pages, (letters,), "plain", bounded=False)),
                must_not=(),
                tags=("word",),
            )
        )
    return drafts


def _date_drafts(corpus: _Corpus, rng: random.Random) -> list[_Draft]:
    """A whole word and a date range; expect its pages in the range, list the others as must_not."""
    drafts: list[_Draft] = []
    for word in _sample(corpus.words, rng):
        anchor = rng.choice(word.locations)
        start, end = corpus.window(corpus.days[anchor.file], rng)
        inside = [loc for loc in word.locations if corpus.inside(loc.file, start, end)]
        outside = [loc for loc in word.locations if not corpus.inside(loc.file, start, end)]
        drafts.append(
            _Draft(
                kind="date",
                query=f"{word.text} date:{_range_text(start, end)}",
                options=QueryOptions(),
                expect=_sorted(inside),
                must_not=_sorted(outside),
                tags=("date", "word"),
            )
        )
    return drafts


def _range_text(start: dt.date, end: dt.date) -> str:
    return f"{start:%Y-%m-%d}..{end:%Y-%m-%d}"


def _browse_drafts(corpus: _Corpus, rng: random.Random) -> list[_Draft]:
    """Filters and no words: a PDF type with a date range, and a month, list whole files."""
    files = sorted(corpus.days)
    pdfs = [f for f in files if f.endswith(PDF_SUFFIX)]
    drafts: list[_Draft] = []
    for _ in range(GROUP_SIZE // 2):
        start, end = corpus.window(corpus.days[rng.choice(files)], rng)
        drafts.append(
            _browse_draft(
                f"type:pdf date:{_range_text(start, end)}",
                expect=[f for f in pdfs if corpus.inside(f, start, end)],
                must_not=[f for f in pdfs if not corpus.inside(f, start, end)],
            )
        )
    for _ in range(GROUP_SIZE // 2):
        month = _month_of(corpus.days[rng.choice(files)])
        drafts.append(
            _browse_draft(
                f"date:{month}",
                expect=[f for f in files if _month_of(corpus.days[f]) == month],
                must_not=[f for f in files if _month_of(corpus.days[f]) != month],
            )
        )
    return drafts


def _month_of(day: dt.date) -> str:
    return f"{day:%Y-%m}"


def _browse_draft(query: str, *, expect: Sequence[str], must_not: Sequence[str]) -> _Draft:
    return _Draft(
        kind="browse",
        query=query,
        options=QueryOptions(),
        expect=_sorted(Location(file=f) for f in expect),
        must_not=_sorted(Location(file=f) for f in must_not),
        tags=("date",),
    )


def _numbered(drafts: Iterable[_Draft]) -> list[GoldenQuery]:
    """Give each draft its id ``opt-<kind>-NNN``, numbered within its kind from 001."""
    counts: dict[str, int] = {}
    queries: list[GoldenQuery] = []
    for draft in drafts:
        counts[draft.kind] = counts.get(draft.kind, 0) + 1
        queries.append(
            GoldenQuery(
                id=f"opt-{draft.kind}-{counts[draft.kind]:03d}",
                query=draft.query,
                expect=draft.expect,
                must_not=draft.must_not,
                options=draft.options,
                tags=frozenset(draft.tags),
                author=GENERATED_AUTHOR,
            )
        )
    return queries
