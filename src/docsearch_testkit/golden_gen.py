"""Golden list generator for set A, with an independent oracle (M0-T08).

The oracle deliberately does NOT import ``docsearch.text``. Folding (NFD, drop combining
marks, đ/Đ -> d, casefold, collapse spaces) is written again here, so the engine is tested
against something it does not share. Expected locations come from the ground-truth sidecars
(``*.truth.json``), never from extraction. Set A is small, so its pages are loaded once.
"""

from __future__ import annotations

import datetime as dt
import random
import re
import unicodedata
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

from docsearch.accuracy.golden import GoldenQuery, Location, QueryOptions
from docsearch_testkit import corpus
from docsearch_testkit.truth import iter_truth

DEFAULT_PER_CATEGORY = 6
NEGATIVE_COUNT = 5
# Set A repeats its vocabulary across documents, so a "rare" word is one found in at most this
# many pages (the rarest words of a 15-document set appear on about 6 pages).
MAX_WORD_LOCATIONS = 10
_ENGLISH_WORD = re.compile(r"[A-Za-z]+[.,]?")
_NEGATIVE_LETTERS = "bcdfghklmnpqrstvxz"
_DONG = "đ"
_DONG_UPPER = "Đ"
_COVERAGE = frozenset(corpus.COVERAGE_LINES)
_DOTTED_AMOUNT = re.compile(r"(?<![\d.,])[1-9]\d{0,2}(?:\.\d{3})+(?!\d)(?![.,]\d)")
_COMMA_AMOUNT = re.compile(r"(?<![\d.,])[1-9]\d{0,2}(?:,\d{3})+(?!\d)(?![.,]\d)")
_PLAIN_AMOUNT = re.compile(r"(?<![\d.,])[1-9]\d{6,7}(?!\d)(?![.,]\d)")
_NUMERIC_DATE = re.compile(r"(?<!\d)(\d{2})([/.-])(\d{2})\2(\d{4})(?!\d)")
_ISO_DATE = re.compile(r"(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)")
_WORD_DATE = re.compile(r"ngày (\d{2}) tháng (\d{2}) năm (\d{4})")
_INVOICE_NUMBER = re.compile(r"(?<!\d)(0\d{6})(?!\d)")
_CODE = re.compile(r"(?<!\d)(H\S-\d{4}/\d{3}|\d{4} \d{3} \d{3})(?!\d)")
_COMPANY = re.compile(r"Công ty .+")
_PERSON = re.compile(
    r"(?:Đại diện|Khách hàng|Attention|Kính gửi|Người phụ trách kế hoạch): "
    r"([^-\n]+?)(?: - .*)?$"
)


@dataclass(frozen=True)
class _Page:
    """Ground truth of one page: file relative to the set root, 1-based number, exact text."""

    file: str
    number: int
    text: str


@dataclass(frozen=True)
class _Spec:
    """A candidate query before its expected locations are computed."""

    category: str
    query: str
    needles: tuple[str, ...]
    tags: tuple[str, ...]
    form: str = "plain"
    bounded: bool = False
    whole_word: bool = False


def fold(text: str) -> str:
    """Fold text for matching: NFD, drop combining marks, đ/Đ -> d, casefold, one-space words."""
    decomposed = unicodedata.normalize("NFD", text)
    kept = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    folded = kept.replace(_DONG, "d").replace(_DONG_UPPER, "d").casefold()
    return " ".join(folded.split())


def _dehyphen(text: str) -> str:
    return fold(text.replace("-\n", ""))


def _compact(text: str) -> str:
    return re.sub(r"[ -]", "", fold(text))


_FORMS: dict[str, Callable[[str], str]] = {
    "plain": fold,
    "dehyphen": _dehyphen,
    "compact": _compact,
}


def amount_variants(n: int) -> list[str]:
    """Return the ways a money amount is written: plain, comma, dot, dot + đ, dot + VNĐ."""
    grouped = f"{n:,}"
    dotted = grouped.replace(",", ".")
    return [str(n), grouped, dotted, f"{dotted} {_DONG}", f"{dotted} VN{_DONG_UPPER}"]


def date_variants(d: dt.date) -> list[str]:
    """Return the ways a date is written: slash, dash, dot, ISO and Vietnamese words."""
    return [
        f"{d:%d/%m/%Y}",
        f"{d:%d-%m-%Y}",
        f"{d:%d.%m.%Y}",
        f"{d:%Y-%m-%d}",
        f"ngày {d:%d} tháng {d:%m} năm {d:%Y}",
    ]


def find_locations(root: Path, phrase: str) -> list[Location]:
    """Return every (file, page) under ``root`` whose folded text contains the folded phrase."""
    return _search(load_pages(root), (phrase,), "plain", bounded=False)


def build_golden(
    set_a_dir: Path, *, seed: int = 7, per_category: int = DEFAULT_PER_CATEGORY
) -> list[GoldenQuery]:
    """Build the golden list for set A: per category, a seeded sample with oracle expectations."""
    pages = load_pages(set_a_dir)
    rng = random.Random(seed)
    queries: list[GoldenQuery] = []
    for builder in _BUILDERS:
        chosen = _pick(builder(pages), per_category, rng)
        for index, spec in enumerate(chosen, start=1):
            queries.append(_to_query(index, spec, pages))
    queries.extend(_negatives(pages, rng))
    return queries


def load_pages(root: Path) -> list[_Page]:
    """Every page of every truth sidecar under ``root``, in sidecar order."""
    return [
        _Page(file=truth.file, number=unit.number, text=unit.text)
        for _, truth in iter_truth(root)
        for unit in truth.units
    ]


def pattern_for(needle: str, bounded: bool, whole_word: bool = False) -> re.Pattern[str]:
    """Plain substring, digit-bounded (money, date, code) or whole-word (names, words)."""
    escaped = re.escape(needle)
    if whole_word:
        return re.compile(rf"(?<!\w){escaped}(?!\w)")
    return re.compile(rf"(?<![0-9]){escaped}(?![0-9])" if bounded else escaped)


def _present(text: str, variant: str) -> bool:
    return pattern_for(variant, bounded=True).search(text) is not None


def _search(
    pages: Sequence[_Page],
    needles: Sequence[str],
    form: str,
    bounded: bool,
    whole_word: bool = False,
) -> list[Location]:
    """The sorted (file, page) locations whose text in ``form`` matches any needle."""
    to_form = _FORMS[form]
    patterns = [pattern_for(to_form(needle), bounded, whole_word) for needle in needles]
    hits = {
        Location(file=page.file, page=page.number)
        for page in pages
        if any(pattern.search(to_form(page.text)) for pattern in patterns)
    }
    return sorted(hits, key=lambda loc: (loc.file, loc.page or 0))


def _to_query(index: int, spec: _Spec, pages: Sequence[_Page]) -> GoldenQuery:
    expect = _search(pages, spec.needles, spec.form, spec.bounded, spec.whole_word)
    return GoldenQuery(
        id=f"gen-{spec.category.replace('_', '-')}-{index:03d}",
        query=spec.query,
        expect=tuple(expect),
        must_not=(),
        options=QueryOptions(),
        tags=frozenset(spec.tags),
        author="generated",
    )


def _pick(specs: Iterable[_Spec], per_category: int, rng: random.Random) -> list[_Spec]:
    unique = sorted({spec.query: spec for spec in specs}.values(), key=lambda s: s.query)
    if len(unique) <= per_category:
        return unique
    return rng.sample(unique, per_category)


def _negatives(pages: Sequence[_Page], rng: random.Random) -> list[GoldenQuery]:
    queries: list[GoldenQuery] = []
    while len(queries) < NEGATIVE_COUNT:
        words = (
            "".join(rng.choice(_NEGATIVE_LETTERS) for _ in range(rng.randint(5, 8)))
            for _ in range(2)
        )
        phrase = " ".join(words)
        if _search(pages, (phrase,), "plain", bounded=False):
            continue
        index = len(queries) + 1
        queries.append(
            GoldenQuery(
                id=f"gen-negative-{index:03d}",
                query=phrase,
                expect=(),
                must_not=(),
                options=QueryOptions(),
                tags=frozenset({"negative"}),
                author="generated",
            )
        )
    return queries


# ---- candidate lines -------------------------------------------------------------------------


def body_lines(pages: Sequence[_Page]) -> list[str]:
    """Body lines of every page (no header, no footer), without the fixed coverage block."""
    lines: list[str] = []
    for page in pages:
        lines.extend(line for line in page.text.split("\n")[1:-1] if line not in _COVERAGE)
    return lines


def phrase_lines(pages: Sequence[_Page]) -> list[str]:
    """Body lines that do not end a hyphen-split word, so their phrases are whole words."""
    return [line for line in body_lines(pages) if not line.rstrip().endswith("-")]


def _windows(lines: Iterable[str]) -> list[str]:
    phrases: set[str] = set()
    for line in lines:
        words = line.split()
        for start in range(len(words) - 2):
            phrases.add(" ".join(words[start : start + 3]).strip(" .,:;()"))
    return sorted(phrases)


def _has_accent(text: str) -> bool:
    return unicodedata.normalize("NFD", text) != text or _DONG in text or _DONG_UPPER in text


def _accented_phrases(pages: Sequence[_Page]) -> list[str]:
    return [phrase for phrase in _windows(phrase_lines(pages)) if _has_accent(phrase)]


# ---- categories --------------------------------------------------------------------------------


def _accents(pages: Sequence[_Page]) -> list[_Spec]:
    return [_Spec("accents", p, (p,), ("accents", "phrase")) for p in _accented_phrases(pages)]


def _no_accents(pages: Sequence[_Page]) -> list[_Spec]:
    return [
        _Spec("no_accents", fold(p), (p,), ("no_accents", "phrase"))
        for p in _accented_phrases(pages)
    ]


def _d_letter(pages: Sequence[_Page]) -> list[_Spec]:
    phrases = [p for p in _accented_phrases(pages) if _DONG in p or _DONG_UPPER in p]
    specs = []
    for phrase in phrases:
        query = phrase.replace(_DONG, "d").replace(_DONG_UPPER, "D")
        specs.append(_Spec("d_letter", query, (phrase,), ("d_letter", "phrase"), whole_word=True))
    return specs


def _case(pages: Sequence[_Page]) -> list[_Spec]:
    return [_Spec("case", p.upper(), (p,), ("case", "phrase")) for p in _accented_phrases(pages)]


def _is_english_line(line: str) -> bool:
    """True when the first four words are plain Latin words (no digits, no colon)."""
    words = line.split()
    return len(words) >= 4 and all(_ENGLISH_WORD.fullmatch(w) for w in words[:4])


def _english(pages: Sequence[_Page]) -> list[_Spec]:
    phrases = {
        " ".join(line.split()[:4]).rstrip(" .,:;")
        for line in phrase_lines(pages)
        if _is_english_line(line)
    }
    return [_Spec("english", p, (p,), ("english", "phrase")) for p in sorted(phrases)]


def _words(pages: Sequence[_Page]) -> list[_Spec]:
    candidates = sorted(
        {w for line in body_lines(pages) for w in re.findall(r"[^\W\d_]{6,}", line)}
    )
    specs = []
    for word in candidates:
        if 1 <= len(_search(pages, (word,), "plain", bounded=False)) <= MAX_WORD_LOCATIONS:
            specs.append(_Spec("word", word, (word,), ("word",)))
    return specs


def _companies(pages: Sequence[_Page]) -> list[_Spec]:
    names: set[str] = set()
    for line in body_lines(pages):
        match = _COMPANY.search(line)
        if match:
            names.add(match.group(0))
        if line.strip() in corpus.EN_COMPANIES:
            names.add(line.strip())
    return [_Spec("company_name", name, (name,), ("company_name",)) for name in sorted(names)]


def _persons(pages: Sequence[_Page]) -> list[_Spec]:
    names: set[str] = set()
    for line in body_lines(pages):
        match = _PERSON.search(line)
        if match:
            names.add(match.group(1).strip())
    return [
        _Spec("person_name", name, (name,), ("person_name",), whole_word=True)
        for name in sorted(names)
    ]


def _money(pages: Sequence[_Page]) -> list[_Spec]:
    specs: dict[int, _Spec] = {}
    for page in pages:
        for value in _amounts_in(page.text):
            if value in specs:
                continue
            choices = (str(value), f"{value:,}", f"{value:,}".replace(",", "."))
            query = next((c for c in choices if not _present(page.text, c)), choices[0])
            specs[value] = _Spec(
                "money", query, tuple(amount_variants(value)), ("money",), bounded=True
            )
    return list(specs.values())


def _date(pages: Sequence[_Page]) -> list[_Spec]:
    specs: dict[dt.date, _Spec] = {}
    for page in pages:
        for day in _dates_in(page.text):
            if day in specs:
                continue
            variants = date_variants(day)
            query = next((v for v in variants if not _present(page.text, v)), variants[0])
            specs[day] = _Spec("date", query, tuple(variants), ("date",), bounded=True)
    return list(specs.values())


def _numbers(pages: Sequence[_Page]) -> list[_Spec]:
    values = sorted({m.group(1) for page in pages for m in _INVOICE_NUMBER.finditer(page.text)})
    return [_Spec("number", v, (v,), ("number",), bounded=True) for v in values]


def _codes(pages: Sequence[_Page]) -> list[_Spec]:
    codes = sorted({m.group(1) for page in pages for m in _CODE.finditer(page.text)})
    return [
        _Spec("code", re.sub(r"[ -]", "", c), (c,), ("code",), form="compact", bounded=True)
        for c in codes
    ]


def _line_breaks(pages: Sequence[_Page]) -> list[_Spec]:
    """Phrases whose word is split across two lines in the drawn page.

    The truth holds each split word joined, so the phrases come from ``corpus.HYPHEN_PAIRS``
    (word before the split + the joined word) and are kept only when a page's truth has them.
    """
    phrases: set[str] = set()
    for first, second in corpus.HYPHEN_PAIRS:
        words = first.split()
        word = words[-1][:-1] + second.split()[0]
        phrase = f"{words[-2]} {word}" if len(words) >= 2 else word
        if any(phrase in page.text for page in pages):
            phrases.add(phrase)
    return [_Spec("line_break", p, (p,), ("line_break",), form="dehyphen") for p in sorted(phrases)]


def _tables(pages: Sequence[_Page]) -> list[_Spec]:
    phrases: set[str] = set()
    for line in body_lines(pages):
        if not re.search(r"\s{2,}", line):
            continue
        for segment in re.split(r"\s{2,}", line.strip()):
            if len(segment.split()) >= 2:
                phrases.add(segment)
    return [_Spec("table", p, (p,), ("table",)) for p in sorted(phrases)]


def _header_footer(pages: Sequence[_Page]) -> list[_Spec]:
    specs: list[_Spec] = []
    for page in pages:
        lines = page.text.split("\n")
        specs.append(_Spec("header_footer", lines[0], (lines[0],), ("header_footer",)))
        specs.append(
            _Spec("header_footer", lines[-1], (lines[-1],), ("header_footer",), bounded=True)
        )
    return specs


def _amounts_in(text: str) -> list[int]:
    values: list[int] = []
    for pattern in (_DOTTED_AMOUNT, _COMMA_AMOUNT, _PLAIN_AMOUNT):
        values.extend(int(re.sub(r"\D", "", m.group(0))) for m in pattern.finditer(text))
    return values


def _dates_in(text: str) -> list[dt.date]:
    triples = [(m.group(1), m.group(3), m.group(4)) for m in _NUMERIC_DATE.finditer(text)]
    triples += [(m.group(3), m.group(2), m.group(1)) for m in _ISO_DATE.finditer(text)]
    triples += [(m.group(1), m.group(2), m.group(3)) for m in _WORD_DATE.finditer(text)]
    dates: list[dt.date] = []
    for day, month, year in triples:
        try:
            dates.append(dt.date(int(year), int(month), int(day)))
        except ValueError:
            continue
    return dates


# Public names of the helpers that the options generator (``golden_options``) reuses.
Page = _Page
search_pages = _search


_BUILDERS: tuple[Callable[[Sequence[_Page]], list[_Spec]], ...] = (
    _accents,
    _no_accents,
    _d_letter,
    _case,
    _words,
    _companies,
    _persons,
    _english,
    _money,
    _date,
    _numbers,
    _codes,
    _line_breaks,
    _tables,
    _header_footer,
)
