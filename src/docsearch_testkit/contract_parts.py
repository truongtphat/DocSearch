"""Shared building blocks of the synthetic contracts (M15-T02).

A family function turns a seeded ``random.Random`` into a ``Draft``: paragraphs and the fields
read from them. ``DraftBuilder.line`` refuses a field whose passage is not in its paragraph, so
the text and the truth cannot drift apart. Dates and amounts are written in the forms used on
real papers; amounts are ``Decimal`` or ``int``, never ``float``. Names and codes are fictional
(``corpus``); every clause is written for this project.
"""

from __future__ import annotations

import random
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal
from typing import Final

from docsearch.domain.document_fields import DocumentType, FieldValue
from docsearch.text.normalize import to_nfc
from docsearch_testkit.field_truth import PARTY_NAME, PARTY_ROLE, PARTY_TAX_CODE, Split
from docsearch_testkit.vi_number_speller import spell

CLAUSES: Final[tuple[str, ...]] = (
    "Bên giao có trách nhiệm giao hàng đúng chủng loại, số lượng, chất lượng và quy cách đã "
    "thỏa thuận, tại địa điểm do hai bên xác định bằng văn bản.",
    "Khi giao, bên giao phải kèm theo chứng từ xuất xưởng, phiếu bảo hành và hướng dẫn sử dụng "
    "bằng tiếng Việt, nếu có.",
    "Bên nhận có quyền kiểm tra ngay khi nhận. Mọi khiếu nại về số lượng hoặc chất lượng phải "
    "được lập thành văn bản trong thời hạn bảy ngày kể từ ngày nhận.",
    "Nếu một bên vi phạm nghĩa vụ, bên còn lại yêu cầu khắc phục trong thời hạn hợp lý; khi "
    "không được khắc phục thì có quyền đơn phương chấm dứt hợp đồng bằng văn bản.",
    "Mọi tranh chấp phát sinh từ hợp đồng được các bên ưu tiên giải quyết bằng thương lượng. "
    "Trường hợp không thương lượng được, vụ việc được đưa ra Tòa án có thẩm quyền.",
    "Thông báo, yêu cầu và văn bản liên quan đến hợp đồng được gửi tới địa chỉ liên lạc ghi "
    "trong hợp đồng hoặc qua thư điện tử đã được xác nhận.",
    "Bên nào gây thiệt hại cho bên kia do lỗi của mình thì bồi thường phần thiệt hại thực tế, "
    "trực tiếp và có chứng cứ xác đáng.",
    "Các bên giữ bí mật thông tin kinh doanh và tài liệu kỹ thuật biết được trong quá trình thực "
    "hiện hợp đồng, trừ trường hợp pháp luật yêu cầu công khai.",
    "Trường hợp bất khả kháng như thiên tai, dịch bệnh hoặc chiến tranh, bên bị ảnh hưởng không "
    "phải chịu trách nhiệm về việc chậm thực hiện, nhưng phải báo cho bên kia sớm nhất có thể.",
    "Nội dung không được quy định trong hợp đồng này áp dụng theo pháp luật dân sự và pháp luật "
    "thương mại hiện hành.",
    "Mọi sửa đổi hoặc bổ sung hợp đồng chỉ có hiệu lực khi được lập thành phụ lục bằng văn bản "
    "và có chữ ký của đại diện hai bên.",
    "Bên nhận bố trí người nhận hàng, ký biên bản giao nhận và đối chiếu số lượng với chứng từ "
    "tại thời điểm giao.",
    "Rủi ro đối với hàng hóa thuộc về bên giao cho đến khi bên nhận ký biên bản giao nhận, trừ "
    "trường hợp các bên có thỏa thuận khác.",
    "Mỗi bên tự chịu chi phí đàm phán và ký kết hợp đồng; chi phí vận chuyển và bốc xếp được "
    "các bên thỏa thuận cụ thể trong phụ lục.",
    "Hợp đồng có hiệu lực kể từ ngày ký và chấm dứt khi các bên hoàn tất nghĩa vụ đã cam kết, "
    "trừ trường hợp hợp đồng được chấm dứt sớm theo thỏa thuận.",
)
CLOSING: Final = "Hợp đồng được lập thành hai bản, mỗi bên giữ một bản và có giá trị như nhau."
CONTRACT: Final = DocumentType.CONTRACT
CONTRACT_YEARS: Final = (2025, 2026)
_USD_UNIT: Final = "đô la Mỹ"


@dataclass(frozen=True, slots=True)
class DraftField:
    """A field read from a paragraph: its name, value, passage and place.

    Attributes:
        name: A name of ``field_truth.FIELD_KINDS``.
        value: The typed value.
        raw: The passage exactly as written in the paragraph.
        index: 0-based position of a repeated field.
        paragraph: 0-based index of the paragraph that holds ``raw``.
    """

    name: str
    value: FieldValue
    raw: str
    index: int = 0
    paragraph: int = 0


@dataclass(frozen=True, slots=True)
class Draft:
    """One document before it is written: paragraphs, and the fields found in them."""

    family: str
    split: Split
    doc_type: DocumentType | None
    paragraphs: tuple[str, ...]
    fields: tuple[DraftField, ...]


@dataclass(frozen=True, slots=True)
class Family:
    """A family of documents: its name, its split and the function that drafts one document."""

    name: str
    split: Split
    build: Callable[[random.Random], Draft]


class DraftBuilder:
    """Collects paragraphs and their fields together, so that the text and the truth agree."""

    def __init__(self, family: str, split: Split, doc_type: DocumentType | None) -> None:
        self._family = family
        self._split = split
        self._doc_type = doc_type
        self._paragraphs: list[str] = []
        self._fields: list[DraftField] = []

    def line(self, text: str, *pieces: DraftField) -> None:
        """Add one paragraph and the fields whose passages it holds (``\\n`` is a hard break)."""
        clean = to_nfc(text)
        if any(not part.strip() for part in clean.split("\n")):
            raise ValueError("a paragraph must not have an empty line")
        for piece in pieces:
            if piece.raw not in clean:
                raise ValueError(f"passage of field {piece.name!r} is not in its paragraph")
        index = len(self._paragraphs)
        self._paragraphs.append(clean)
        self._fields.extend(replace(piece, paragraph=index) for piece in pieces)

    def build(self) -> Draft:
        """Return the finished draft; a draft has at least one paragraph."""
        if not self._paragraphs:
            raise ValueError("a draft needs at least one paragraph")
        return Draft(
            family=self._family,
            split=self._split,
            doc_type=self._doc_type,
            paragraphs=tuple(self._paragraphs),
            fields=tuple(self._fields),
        )


def collapse(text: str) -> str:
    """Whitespace collapsed to single spaces: the form used to compare passages."""
    return " ".join(text.split())


def text_field(name: str, raw: str, index: int = 0) -> DraftField:
    """A text field whose value is the passage with its whitespace collapsed."""
    passage = to_nfc(raw)
    return DraftField(name=name, value=collapse(passage), raw=passage, index=index)


def value_field(name: str, value: FieldValue, raw: str, index: int = 0) -> DraftField:
    """A field with a value that is not the passage itself (dates, amounts, currency codes)."""
    return DraftField(name=name, value=value, raw=to_nfc(raw), index=index)


@dataclass(frozen=True, slots=True)
class WrittenDate:
    """A date and the text it is written as: ``ngày 05 tháng 3 năm 2026`` or ``05/03/2026``."""

    value: date
    text: str


def random_date(rng: random.Random, years: Sequence[int]) -> date:
    """A seeded date in one of ``years``; the day is 1 to 28 so that every month has it."""
    return date(rng.choice(years), rng.randint(1, 12), rng.randint(1, 28))


def written_date(value: date, *, long_form: bool) -> WrittenDate:
    """Write ``value`` as ``ngày DD tháng M năm YYYY`` (long) or ``DD/MM/YYYY`` (short)."""
    if long_form:
        return WrittenDate(value, f"ngày {value.day:02d} tháng {value.month} năm {value.year}")
    return WrittenDate(value, f"{value.day:02d}/{value.month:02d}/{value.year}")


def date_field(name: str, written: WrittenDate, index: int = 0) -> DraftField:
    """A date field: the value is the date, the passage is the written form."""
    return value_field(name, written.value, written.text, index)


def year_end(start: date) -> date:
    """The day before the same day one year later (the last day of a one-year term)."""
    return start.replace(year=start.year + 1) - timedelta(days=1)


def random_vnd(rng: random.Random, low: int, high: int) -> int:
    """A seeded amount in dong between ``low`` and ``high``, a multiple of 1 000."""
    return rng.randint(low // 1000, high // 1000) * 1000


def vnd_text(value: int, unit: str) -> str:
    """``1.250.000.000 đồng``: dots as thousands separators; ``unit`` is ``đồng`` or ``VNĐ``."""
    return f"{value:,}".replace(",", ".") + f" {unit}"


def usd_text(value: Decimal) -> str:
    """``USD 12,500.00``: comma thousands separators and two decimals."""
    return f"USD {value:,.2f}"


def _capitalised(text: str) -> str:
    return text[:1].upper() + text[1:]


def words_vnd(value: int) -> str:
    """The amount in words, e.g. ``Một tỷ hai trăm năm mươi triệu đồng``."""
    return _capitalised(spell(value)) + " đồng"


def words_usd(value: int) -> str:
    """The amount in words in US dollars, e.g. ``Mười hai nghìn đô la Mỹ``."""
    return _capitalised(spell(value)) + " " + _USD_UNIT


def split_in_two(name: str) -> str:
    """A capital name over two lines: the words split in the middle with a hard break."""
    words = name.upper().split(" ")
    cut = len(words) // 2
    return " ".join(words[:cut]) + "\n" + " ".join(words[cut:])


def pick_clauses(rng: random.Random, count: int) -> tuple[str, ...]:
    """``count`` distinct clauses from the pool, in a seeded order."""
    return tuple(rng.sample(CLAUSES, count))


def contract_number(rng: random.Random, year: int, code: str) -> str:
    """A contract number such as ``15/2026/HĐMB-SM``; ``code`` is the family's suffix."""
    return f"{rng.randint(1, 99):02d}/{year}/{code}"


def add_clauses(builder: DraftBuilder, rng: random.Random, count: int) -> None:
    """Add ``count`` seeded clauses as paragraphs, then the closing paragraph of the contract."""
    for clause in pick_clauses(rng, count):
        builder.line(clause)
    builder.line(CLOSING)


NATIONAL_HEADER: Final[tuple[str, ...]] = (
    "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM",
    "Độc lập - Tự do - Hạnh phúc",
)


def add_national_header(builder: DraftBuilder) -> None:
    """Add the two national header lines that many Vietnamese papers start with."""
    for line in NATIONAL_HEADER:
        builder.line(line)


def add_article(builder: DraftBuilder, number: int, title: str) -> None:
    """Add a numbered article heading (``Điều 3. Title``); headings never carry a colon."""
    builder.line(f"Điều {number}. {title}")


def party_block(
    builder: DraftBuilder,
    role: str,
    name: str,
    tax: str,
    address: str,
    *,
    index: int,
    tax_first: bool = False,
    representative: str | None = None,
    truth_role: str | None = None,
) -> None:
    """A party written as a block: role heading, name, then tax code and address on own lines.

    The name is its own paragraph below the heading; the tax code and the address are separate
    paragraphs, in the order ``tax_first`` says. A ``\\n`` in ``name`` is a hard break.
    ``truth_role`` is the passage the role field records when it differs from the heading
    (the party letter in brackets is left out, e.g. ``BÊN BÁN`` for ``BÊN BÁN (Bên A)``).
    """
    passage = role if truth_role is None else truth_role
    builder.line(f"{role}:", text_field(PARTY_ROLE, passage, index))
    builder.line(name, text_field(PARTY_NAME, name, index))
    tax_line = f"Mã số thuế: {tax}"
    address_line = f"Địa chỉ: {address}"
    if tax_first:
        builder.line(tax_line, text_field(PARTY_TAX_CODE, tax, index))
        builder.line(address_line)
    else:
        builder.line(address_line)
        builder.line(tax_line, text_field(PARTY_TAX_CODE, tax, index))
    if representative is not None:
        builder.line(f"Đại diện: {representative}. Chức vụ: Giám đốc.")


def signature_block(builder: DraftBuilder, roles: Sequence[str], note: str) -> None:
    """Signature lines at the end of a contract: one paragraph per party, a line to sign on.

    ``roles`` are the headings over the signatures, e.g. ``ĐẠI DIỆN BÊN A``; ``note`` is the
    text under each heading (``(Ký và ghi rõ họ tên)`` or its English form).
    """
    for role in roles:
        builder.line(f"{role}\n{note}")
