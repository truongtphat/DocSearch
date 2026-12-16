"""DOCX test-data generator: hand-built WordprocessingML with exact per-unit ground truth.

Each file is a small ZIP package written with the standard library (no python-docx). The
truth of a file is computed here, from the lines the generator wrote, with its own copy of the
unit rules (sections, header and footer lines in unit 1, notes in the last unit, splitting of
units longer than 4000 characters). It never calls the extractor. Text is fictional
(``corpus``); each file has a ``.truth.json`` sidecar.
"""

from __future__ import annotations

import random
import zipfile
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from xml.sax.saxutils import escape

from docsearch_testkit import corpus
from docsearch_testkit.truth import TruthFile, TruthUnit, write_truth

MAX_UNIT_CHARS = 4000
LONG_SECTION_CHARS = 9_000
ZIP_DATE = (2024, 1, 1, 0, 0, 0)
NS_W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS_MC = "http://schemas.openxmlformats.org/markup-compatibility/2006"
NS_WPS = "http://schemas.microsoft.com/office/word/2010/wordprocessingShape"
NS_V = "urn:schemas-microsoft-com:vml"
NS_DECL = f'xmlns:w="{NS_W}" xmlns:mc="{NS_MC}" xmlns:wps="{NS_WPS}" xmlns:v="{NS_V}"'
XML_HEADER = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
FINAL_SECT = '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/></w:sectPr>'
PARA_SECT = '<w:pPr><w:sectPr><w:pgSz w:w="11906" w:h="16838"/></w:sectPr></w:pPr>'
REL_BASE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS_RELS = "http://schemas.openxmlformats.org/package/2006/relationships"
CT_BASE = "application/vnd.openxmlformats-officedocument.wordprocessingml"
STORY_KINDS = ("header", "footer", "footnotes", "endnotes")
STORY_REL = {kind: f"{REL_BASE}/{kind}" for kind in STORY_KINDS}
STORY_CT = {
    "header": f"{CT_BASE}.header+xml",
    "footer": f"{CT_BASE}.footer+xml",
    "footnotes": f"{CT_BASE}.footnotes+xml",
    "endnotes": f"{CT_BASE}.endnotes+xml",
}
NOTE_MEMBERS = ("word/footnotes.xml", "word/endnotes.xml")
CONTENT_TYPES = (
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" '
    'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="xml" ContentType="application/xml"/>'
    f'<Override PartName="/word/document.xml" ContentType="{CT_BASE}.document.main+xml"/>'
    "{overrides}</Types>"
)
ROOT_RELS = (
    f'<Relationships xmlns="{NS_RELS}">'
    f'<Relationship Id="rId1" Type="{REL_BASE}/officeDocument" Target="word/document.xml"/>'
    "</Relationships>"
)


@dataclass(frozen=True)
class _Built:
    """One generated document before it is written: body XML, truth sections and stories.

    ``sections`` holds the truth lines of each non-empty body section. ``stories`` maps a part
    name (``word/header1.xml``, ``word/footnotes.xml`` ...) to its lines.
    """

    stem: str
    vi_stem: str
    body: str
    sections: tuple[tuple[str, ...], ...]
    stories: dict[str, tuple[str, ...]] = field(default_factory=dict)


class _Body:
    """Collects body XML and the truth lines of each section, in document order."""

    def __init__(self) -> None:
        self._xml: list[str] = []
        self._sections: list[tuple[str, ...]] = []
        self._current: list[str] = []

    def para(self, runs: str, truth: str, *, ends_section: bool = False) -> None:
        """Add one paragraph whose truth line is ``truth``."""
        self.raw(_paragraph(runs, ends_section), [truth], ends_section=ends_section)

    def raw(self, xml: str, truth: Sequence[str], *, ends_section: bool = False) -> None:
        """Add ready XML whose truth lines are ``truth`` (no empty lines allowed)."""
        if any(not line.strip(" ") for line in truth):
            raise ValueError("truth lines must not be empty")
        self._xml.append(xml)
        self._current.extend(truth)
        if ends_section:
            self._close()

    def finish(self) -> tuple[str, tuple[tuple[str, ...], ...]]:
        """Return the body XML and the truth of every section."""
        self._close()
        return "".join(self._xml), tuple(self._sections)

    def _close(self) -> None:
        if self._current:
            self._sections.append(tuple(self._current))
            self._current = []


def generate_docx_set(out_dir: Path, count: int = 6, seed: int = 1) -> list[Path]:
    """Write ``count`` DOCX files with truth sidecars under ``out_dir``; return sorted paths.

    File ``i`` uses recipe ``i mod 6``, so the first six files cover every feature once.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = [_write_one(out_dir, index, seed) for index in range(count)]
    return sorted(paths)


def _write_one(out_dir: Path, index: int, seed: int) -> Path:
    rng = random.Random(seed * 1000 + index)
    built = _RECIPES[index % len(_RECIPES)](rng)
    stem = built.stem if index % 2 == 0 else built.vi_stem
    name = f"{index:02d}_{stem}.docx"
    path = out_dir / name
    _write_package(path, built)
    truth = TruthFile(file=name, kind="docx", units=_truth_units(built), seed=seed * 1000 + index)
    write_truth(path, truth)
    return path


def _truth_units(built: _Built) -> tuple[TruthUnit, ...]:
    """Apply the unit rules to the generated lines (independent of the extractor)."""
    head = _header_footer_lines(built.stories)
    notes = [line for member in NOTE_MEMBERS for line in built.stories.get(member, ())]
    sections = [list(section) for section in built.sections]
    if sections:
        sections[0] = sections[0] + head
        sections[-1] = sections[-1] + notes
    else:
        sections = [head + notes]
    texts = [part for section in sections for part in _split_lines("\n".join(section))]
    return tuple(TruthUnit(number=n, text=text) for n, text in enumerate(texts, start=1))


def _header_footer_lines(stories: dict[str, tuple[str, ...]]) -> list[str]:
    members = sorted(m for m in stories if _story_kind(m) in ("header", "footer"))
    return [line for member in members for line in stories[member]]


def _split_lines(text: str) -> list[str]:
    """Greedy split at line boundaries so that every part is at most MAX_UNIT_CHARS."""
    parts: list[str] = []
    current: str | None = None
    for line in text.split("\n"):
        if len(line) > MAX_UNIT_CHARS:
            raise ValueError("generated line is longer than one unit")
        if current is None:
            current = line
        elif len(current) + 1 + len(line) <= MAX_UNIT_CHARS:
            current = f"{current}\n{line}"
        else:
            parts.append(current)
            current = line
    parts.append("" if current is None else current)
    return parts


def _write_package(path: Path, built: _Built) -> None:
    parts: dict[str, str] = {
        "[Content_Types].xml": _content_types(built.stories),
        "_rels/.rels": ROOT_RELS,
        "word/document.xml": _root("w:document", f"<w:body>{built.body}{FINAL_SECT}</w:body>"),
        "word/_rels/document.xml.rels": _document_rels(built.stories),
    }
    for member, lines in built.stories.items():
        parts[member] = _story_xml(member, lines)
    with zipfile.ZipFile(path, "w") as archive:
        for name, text in parts.items():
            info = zipfile.ZipInfo(name, date_time=ZIP_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, text.encode("utf-8"))


def write_simple_docx(path: Path, paragraphs: Sequence[str]) -> Path:
    """Write a one-section DOCX with one body paragraph per line (no header, footer or notes).

    Used by the agent corpora (M12-T07). The package is written with the same writer as the
    set A files, so the zip date is fixed and the same lines always give the same bytes.
    """
    body = "".join(_paragraph(_text(line), False) for line in paragraphs)
    _write_package(path, _Built("simple", "Đoạn văn", body, ()))
    return path


def _story_kind(member: str) -> str:
    stem = member.rsplit("/", 1)[-1]
    for kind in STORY_KINDS:
        if stem.startswith(kind):
            return kind
    raise ValueError(f"not a story part: {member}")


def _content_types(stories: dict[str, tuple[str, ...]]) -> str:
    overrides = "".join(
        f'<Override PartName="/{m}" ContentType="{STORY_CT[_story_kind(m)]}"/>' for m in stories
    )
    return XML_HEADER + CONTENT_TYPES.replace("{overrides}", overrides)


def _document_rels(stories: dict[str, tuple[str, ...]]) -> str:
    items = "".join(
        f'<Relationship Id="rId{n}" Type="{STORY_REL[_story_kind(m)]}" Target="{m[5:]}"/>'
        for n, m in enumerate(stories, start=2)
    )
    return XML_HEADER + f'<Relationships xmlns="{NS_RELS}">{items}</Relationships>'


def _story_xml(member: str, lines: tuple[str, ...]) -> str:
    kind = _story_kind(member)
    if kind in ("header", "footer"):
        tag = "w:hdr" if kind == "header" else "w:ftr"
        return _root(tag, "".join(f"<w:p>{_text(line)}</w:p>" for line in lines))
    note = "w:footnote" if kind == "footnotes" else "w:endnote"
    root = "w:footnotes" if kind == "footnotes" else "w:endnotes"
    separators = (
        f'<{note} w:type="separator" w:id="-1"><w:p><w:r><w:separator/></w:r></w:p></{note}>'
        f'<{note} w:type="continuationSeparator" w:id="0"><w:p><w:r>'
        f"<w:continuationSeparator/></w:r></w:p></{note}>"
    )
    notes = "".join(
        f'<{note} w:id="{number}"><w:p>{_text(line)}</w:p></{note}>'
        for number, line in enumerate(lines, start=1)
    )
    return _root(root, separators + notes)


def _root(tag: str, inner: str) -> str:
    return f"{XML_HEADER}<{tag} {NS_DECL}>{inner}</{tag}>"


def _text(text: str) -> str:
    return f'<w:r><w:t xml:space="preserve">{escape(text)}</w:t></w:r>'


def _paragraph(runs: str, ends_section: bool) -> str:
    props = PARA_SECT if ends_section else ""
    return f"<w:p>{props}{runs}</w:p>"


def _table_xml(rows: list[list[str]]) -> tuple[str, list[str]]:
    """A 3-column table; empty cells get an empty paragraph. Returns XML and truth lines."""
    grid = "<w:tblGrid>" + "<w:gridCol/>" * 3 + "</w:tblGrid>"
    xml_rows: list[str] = []
    truth: list[str] = []
    for cells in rows:
        cell_xml = "".join(
            f"<w:tc><w:tcPr/>{_paragraph(_text(c), False) if c else '<w:p/>'}</w:tc>" for c in cells
        )
        xml_rows.append(f"<w:tr>{cell_xml}</w:tr>")
        if any(c.strip(" ") for c in cells):
            truth.append("\t".join(cells))
    return f"<w:tbl><w:tblPr/>{grid}{''.join(xml_rows)}</w:tbl>", truth


def _text_box_xml(lines: Sequence[str]) -> str:
    """A text box in ``mc:AlternateContent``: the same paragraphs in Choice and in Fallback."""
    paras = "".join(f"<w:p>{_text(line)}</w:p>" for line in lines)
    choice = (
        "<w:r><w:drawing><wps:wsp><wps:txbx>"
        f"<w:txbxContent>{paras}</w:txbxContent></wps:txbx></wps:wsp></w:drawing></w:r>"
    )
    fallback = (
        "<w:r><w:pict><v:shape><v:textbox>"
        f"<w:txbxContent>{paras}</w:txbxContent></v:textbox></v:shape></w:pict></w:r>"
    )
    return (
        f'<mc:AlternateContent><mc:Choice Requires="wps">{choice}</mc:Choice>'
        f"<mc:Fallback>{fallback}</mc:Fallback></mc:AlternateContent>"
    )


def _plain(rng: random.Random) -> _Built:
    body = _Body()
    company = corpus.company_name(rng)
    code = corpus.contract_code(rng)
    price = corpus.amount(rng)
    old_price = corpus.amount(rng)
    address = corpus.address(rng)
    body.para(_text(company), company)
    body.para(_text(f"Số hợp đồng: {code}"), f"Số hợp đồng: {code}")
    body.para(_text("Mã số") + "<w:r><w:tab/></w:r>" + _text(company), f"Mã số\t{company}")
    body.para(_text("HĐ") + "<w:r><w:noBreakHyphen/></w:r>" + _text("2024/015"), "HĐ-2024/015")
    deleted = (
        f'<w:del w:id="1" w:author="Biên tập mẫu"><w:r><w:delText xml:space="preserve">'
        f"{escape(old_price)}</w:delText></w:r></w:del>"
    )
    inserted = f'<w:ins w:id="2" w:author="Biên tập mẫu">{_text(price)}</w:ins>'
    body.para(_text("Giá thuê: ") + deleted + inserted, f"Giá thuê: {price}")
    field = (
        '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
        '<w:r><w:instrText xml:space="preserve"> PAGE </w:instrText></w:r>'
        '<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
        f"{_text('1')}"
        '<w:r><w:fldChar w:fldCharType="end"/></w:r>'
    )
    body.para(_text("Trang ") + field, "Trang 1")
    body.raw("<w:p/>", [])  # an empty paragraph: no truth line
    body.para(_text(f"Địa chỉ: {address}"), f"Địa chỉ: {address}")
    xml, sections = body.finish()
    return _Built("plain", "Đoạn văn", xml, sections)


def _table(rng: random.Random) -> _Built:
    body = _Body()
    title = f"BẢNG KÊ {corpus.contract_code(rng)}"
    body.para(_text(title), title)
    item = rng.choice(("Dịch vụ tư vấn", "Cho thuê mặt bằng", "Vận chuyển hàng hóa"))
    first, second = corpus.amount(rng), corpus.amount(rng)
    rows = [
        ["STT", "Tên hàng", "Thành tiền"],
        ["1", item, first],
        ["2", "", second],
        ["", "", ""],
        ["", "Tổng cộng", corpus.amount(rng)],
    ]
    table_xml, truth = _table_xml(rows)
    body.raw(table_xml, truth)
    closing = "Ghi chú: bảng kê đã đối chiếu."
    body.para(_text(closing), closing)
    xml, sections = body.finish()
    return _Built("table", "Bảng kê", xml, sections)


def _textbox(rng: random.Random) -> _Built:
    body = _Body()
    title = "Nội dung chính của văn bản."
    body.para(_text(title), title)
    holder = "Đoạn có hộp văn bản:"
    company = corpus.company_name(rng)
    box = (f"Hộp thông tin: {company}", f"MST: {corpus.spaced_mst(corpus.fake_mst(rng))}")
    holder_xml = _paragraph(_text(holder) + _text_box_xml(box), False)
    body.raw(holder_xml, [holder, *box])
    closing = "Dòng sau hộp văn bản."
    body.para(_text(closing), closing)
    xml, sections = body.finish()
    return _Built("textbox", "Hộp văn bản", xml, sections)


def _headers(rng: random.Random) -> _Built:
    body = _Body()
    company = corpus.company_name(rng)
    body.para(_text(company), company)
    note_ref = '<w:r><w:footnoteReference w:id="1"/></w:r>'
    text = "Nội dung có chú thích cuối trang."
    body.para(_text(text) + note_ref, text)
    end_ref = '<w:r><w:endnoteReference w:id="1"/></w:r>'
    text_two = "Đoạn thứ hai có chú thích cuối văn bản."
    body.para(_text(text_two) + end_ref, text_two)
    xml, sections = body.finish()
    stories = {
        "word/header1.xml": (f"{company} - Báo cáo nội bộ",),
        "word/footer1.xml": ("Trang 1/1 - Tài liệu mẫu",),
        "word/footnotes.xml": (
            f"Chú thích một: {corpus.amount(rng)}",
            f"Chú thích hai: {corpus.date(rng)}",
        ),
        "word/endnotes.xml": (f"Ghi chú cuối: {corpus.contract_code(rng)}",),
    }
    return _Built("headers", "Đầu trang", xml, sections, stories)


def _sections(rng: random.Random) -> _Built:
    body = _Body()
    for number in range(1, 4):
        first = f"Mục {number}, đoạn một: {corpus.date(rng)}."
        second = f"Mục {number}, đoạn hai: {corpus.amount(rng)}."
        body.para(_text(first), first)
        body.para(_text(second), second, ends_section=number < 3)
    xml, sections = body.finish()
    return _Built("sections", "Ba phần", xml, sections)


def _long(rng: random.Random) -> _Built:
    body = _Body()
    heading = "Phụ lục dài"
    body.para(_text(heading), heading)
    total = 0
    while total < LONG_SECTION_CHARS:
        for line in corpus.document_lines("contract", rng, coverage=False):
            body.para(_text(line), line)
            total += len(line) + 1
            if total >= LONG_SECTION_CHARS:
                break
    xml, sections = body.finish()
    return _Built("long", "Phần dài", xml, sections)


_RECIPES: tuple[Callable[[random.Random], _Built], ...] = (
    _plain,
    _table,
    _textbox,
    _headers,
    _sections,
    _long,
)
