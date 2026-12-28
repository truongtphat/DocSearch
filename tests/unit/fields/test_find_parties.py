"""Party finder: roles, names on the role line or the next line, label lines (M15-T05)."""

from __future__ import annotations

import pytest

from docsearch.fields.base import PageText
from docsearch.fields.finders import PartyBlock, find_parties
from docsearch.fields.finders.base import ROLE_JOINED, Line
from docsearch.fields.finders.party_headings import bidder_letter, role_heading


def _parties(text: str) -> tuple[PartyBlock, ...]:
    items = find_parties(PageText(1, text))
    for item in items:
        assert text[item.span.start : item.span.end] == item.raw
    return items


def _pairs(text: str) -> list[tuple[str, str]]:
    return [(item.role, item.name) for item in _parties(text)]


def test_name_on_the_next_line_after_the_role_heading() -> None:
    text = "BÊN BÁN:\nCÔNG TY TNHH THƯƠNG MẠI ABC\nMã số thuế: 0101234567\n"
    assert _pairs(text) == [("BÊN BÁN", "CÔNG TY TNHH THƯƠNG MẠI ABC")]


def test_name_after_the_colon_on_the_role_line() -> None:
    text = "Người lao động: Nguyễn Văn Mẫu.\n"
    assert _pairs(text) == [("Người lao động", "Nguyễn Văn Mẫu")]


def test_trailing_role_text_is_not_part_of_the_name() -> None:
    text = "Bên A: Công ty Demo Một (sau đây gọi là Bên A)\n"
    assert _pairs(text) == [("Bên A", "Công ty Demo Một")]


def test_role_given_only_by_the_parenthesis_after_the_name() -> None:
    text = "Công ty Demo Hai (sau đây gọi là Bên B)\n"
    assert _pairs(text) == [("Bên B", "Công ty Demo Hai")]


def test_capitals_name_wrapped_onto_a_second_line() -> None:
    text = "Bên mua:\nCÔNG TY XYZ VÀ\nDỊCH VỤ KHÁC\nĐịa chỉ: 12 Phố Ví Dụ\n"
    assert _pairs(text) == [("Bên mua", "CÔNG TY XYZ VÀ DỊCH VỤ KHÁC")]


def test_label_line_is_never_a_name() -> None:
    assert _pairs("Bên B:\nĐịa chỉ: 12 Phố Ví Dụ\n") == []
    assert _pairs("Bên B:\nMã số thuế: 0101234567\n") == []


def test_later_mention_in_an_article_is_not_a_new_party() -> None:
    text = (
        "Bên A: Công ty Demo Một\nĐiều 2. Bên A có trách nhiệm giao hàng.\nBên A: Công ty Demo Ba\n"
    )
    assert _pairs(text) == [("Bên A", "Công ty Demo Một")]


def test_span_covers_the_role_line_to_the_last_name_line() -> None:
    text = "Bên A:\nCÔNG TY ABC\nMã số thuế: 0101234567\n"
    (party,) = _parties(text)
    assert party.raw == "Bên A:\nCÔNG TY ABC"
    assert party.page == 1


def test_two_parties_come_in_page_order() -> None:
    text = "Bên A: Công ty Demo Một\nMã số thuế: 0101234567\nBên B: Công ty Demo Hai\n"
    assert _pairs(text) == [("Bên A", "Công ty Demo Một"), ("Bên B", "Công ty Demo Hai")]


def test_name_alone_above_a_label_run_is_a_party_with_layout_doubts() -> None:
    text = "CÔNG TY TNHH ABC\nĐịa chỉ: 12 Phố Ví Dụ\nMã số thuế: 0101234567\nĐiện thoại: 0900\n"
    (party,) = _parties(text)
    assert (party.role, party.name) == ("", "CÔNG TY TNHH ABC")
    assert party.doubts == ("layout_name", "no_role")


def test_role_from_a_goi_la_line_after_the_label_run() -> None:
    text = "Công ty Demo Một\nĐịa chỉ: 12 Phố\nMã số thuế: 0101234567\nGọi tắt là Bên A\n"
    (party,) = _parties(text)
    assert (party.role, party.name, party.doubts) == ("Bên A", "Công ty Demo Một", ("layout_name",))


def test_numbering_and_bullets_are_not_part_of_the_name() -> None:
    assert _pairs("1. Công ty Demo\nTrụ sở: 12 Phố\nMã số thuế: 0101234567\n") == [
        ("", "Công ty Demo")
    ]
    assert _pairs("1. Bên bán:\nCÔNG TY ABC\nĐịa chỉ: 12 Phố\n") == [("Bên bán", "CÔNG TY ABC")]
    assert _pairs("- BÊN A\nCÔNG TY X\nĐịa chỉ: 1\nMã số thuế: 2\n") == [("BÊN A", "CÔNG TY X")]


def test_capitals_name_wrapped_above_a_label_run() -> None:
    text = "CÔNG TY XYZ VÀ\nDỊCH VỤ KHÁC\nĐịa chỉ: 12\nMã số thuế: 0101234567\n"
    (party,) = _parties(text)
    assert party.name == "CÔNG TY XYZ VÀ DỊCH VỤ KHÁC"


def test_one_label_alone_or_a_run_without_a_key_label_is_no_party() -> None:
    assert _parties("CÔNG TY ABC\nMã số thuế: 0101234567\n") == ()
    assert _parties("CÔNG TY ABC\nĐiện thoại: 0900\nFax: 0901\n") == ()


def test_signature_block_and_blank_form_lines_are_no_party() -> None:
    assert _parties("Hợp đồng được lập.\nĐẠI DIỆN BÊN A   ĐẠI DIỆN BÊN B\n") == ()
    dots = "Bên A: ..................\nĐịa chỉ: ..........\nMã số thuế: ..........\n"
    assert _parties(dots) == ()


def test_representative_line_is_a_label_never_a_name() -> None:
    assert _pairs("CÔNG TY Q\nĐại diện: Ông X\nChức vụ: Giám đốc\n") == [("", "CÔNG TY Q")]


def test_name_span_points_at_the_name_apart_from_line_breaks() -> None:
    text = "Bên mua:\nCÔNG TY XYZ VÀ\nDỊCH VỤ KHÁC\nĐịa chỉ: 12\n"
    (party,) = _parties(text)
    covered = text[party.name_span.start : party.name_span.end]
    assert " ".join(covered.split()) == party.name
    assert party.name_span.start > party.span.start


def test_same_name_twice_is_one_party() -> None:
    text = "Bên A: Công ty Demo\nMã số thuế: 1\nCông ty DEMO\nĐịa chỉ: 2\nMã số thuế: 3\n"
    assert len(_parties(text)) == 1


def test_representative_and_unknown_labels_are_no_party() -> None:
    text = (
        "CÔNG TY Q\nSố đăng ký: 12\nĐịa chỉ: 1 Phố\n"
        "Người đại diện: Ông X\nĐại diện bên A: Ông X\nChức vụ: Giám đốc\n"
    )
    assert _pairs(text) == [("", "CÔNG TY Q")]


def test_a_sentence_above_a_label_run_is_no_name() -> None:
    text = "Hôm nay, tại văn phòng, chúng tôi gồm có:\nĐịa chỉ: 1 Phố\nĐại diện: Ông X\n"
    assert _parties(text) == ()


def test_role_heading_with_dai_dien_gives_the_role_of_the_name_below() -> None:
    text = "ĐẠI DIỆN BÊN A\nCông ty Sao Mai\nĐịa chỉ: 1 Phố\nĐại diện: Ông X\n"
    assert _pairs(text) == [("BÊN A", "Công ty Sao Mai")]


def test_name_after_a_name_label() -> None:
    text = "Bên A:\nTên đơn vị: Công ty Sao Mai\nĐịa chỉ: 1 Phố\n"
    assert _pairs(text) == [("Bên A", "Công ty Sao Mai")]


def test_duties_of_a_party_are_no_name() -> None:
    assert _parties("Bên A:\n- Giao hàng đúng hạn\nBên B: thanh toán đủ\n") == ()


def test_person_after_ong_ba_is_the_name() -> None:
    text = "Bên A:\nÔng (Bà): Nguyễn Văn Mẫu\nĐịa chỉ: 1 Phố\nBên B: Ông/Bà: Trần Thị Mẫu\n"
    assert _pairs(text) == [("Bên A", "Nguyễn Văn Mẫu"), ("Bên B", "Trần Thị Mẫu")]


def test_table_layout_with_the_colon_on_the_value_line() -> None:
    text = (
        "Bên bán\n: CÔNG TY SAO MAI\nĐịa chỉ\n: 1 Phố\n"
        "Bên mua\n: CÔNG TY HOA LAM\nĐịa chỉ\n: 2 Phố\n"
    )
    assert _pairs(text) == [("Bên bán", "CÔNG TY SAO MAI"), ("Bên mua", "CÔNG TY HOA LAM")]


# The name ends before its representative (M15-T38). A doubt is on the name only: the role has none.
NAME_END_ROWS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "Bên A: Công ty TNHH Demo Một, do bà Trần Thị Mẫu, Giám đốc, đại diện.",
        "Công ty TNHH Demo Một",
        (),
    ),
    (
        "Bên A: Công ty TNHH Demo Một, do Nguyễn Văn Mẫu làm đại diện",
        "Công ty TNHH Demo Một",
        (),
    ),
    (
        "Bên A: Công ty TNHH Demo Một, do\nbà Trần Thị Mẫu, Giám đốc, đại diện.",
        "Công ty TNHH Demo Một",
        (),
    ),
    (
        "Bên A: Công ty TNHH Demo Một do ông Nguyễn Văn Mẫu làm đại diện",
        "Công ty TNHH Demo Một",
        ("name_cut",),
    ),
    ("Bên A: Demo One Co., Ltd, represented by Mr. Demo", "Demo One Co., Ltd", ()),
    (
        "Bên A: CÔNG TY DEMO MỘT, DO BÀ TRẦN THỊ MẪU\nGIÁM ĐỐC ĐẠI DIỆN",
        "CÔNG TY DEMO MỘT",
        (),
    ),
    (
        "Bên A: Công ty Sản xuất, Thương mại Demo",
        "Công ty Sản xuất, Thương mại Demo",
        ("name_cut",),
    ),
    ("Bên A: Công ty TNHH Demo Một, Hà Nội", "Công ty TNHH Demo Một, Hà Nội", ("name_cut",)),
    ("Bên A: Công ty Đo Đạc Demo", "Công ty Đo Đạc Demo", ()),
    (
        "Bên A: Công ty TNHH Thương mại - Dịch vụ Demo",
        "Công ty TNHH Thương mại - Dịch vụ Demo",
        (),
    ),
)


@pytest.mark.parametrize(("text", "name", "name_doubts"), NAME_END_ROWS)
def test_party_name_ends_before_its_representative(
    text: str, name: str, name_doubts: tuple[str, ...]
) -> None:
    (party,) = _parties(text)
    assert (party.role, party.name, party.name_doubts) == ("Bên A", name, name_doubts)
    assert party.doubts == ()


def test_a_representative_word_wrapped_onto_the_next_line_is_no_name() -> None:
    text = (
        'Công ty Demo Hoa Sen, do ông Nguyễn Văn Mẫu, Giám đốc, đại\ndiện (sau đây gọi là "Bên B")'
    )
    assert "diện" not in [party.name for party in _parties(text)]


# Fix round 1 (M15-T38): a bracket counts like a comma; a dash before the cut is not in the name;
# a comma or slash between two joined lines gives the doubt name_cut.
FIX_ROUND_ROWS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("Bên A: Công ty Demo Một (do bà Trần Thị Mẫu đại diện)", "Công ty Demo Một", ()),
    ("Party A: Demo One JSC (represented by Ms. Demo)", "Demo One JSC", ()),
    ("Bên A: Công ty Demo Một - do bà Trần Thị Mẫu đại diện", "Công ty Demo Một", ("name_cut",)),
    (
        "Bên A: Công ty Demo Một \u2013 do bà Trần Thị Mẫu đại diện",
        "Công ty Demo Một",
        ("name_cut",),
    ),
    ("Bên B: CÔNG TY DEMO MỘT,\nHÀ NỘI", "CÔNG TY DEMO MỘT HÀ NỘI", ("name_cut",)),
    ("Bên B: CÔNG TY DEMO CO.,\nLTD TRADING", "CÔNG TY DEMO CO LTD TRADING", ()),
    ("Bên B: CÔNG TY DEMO MỘT\nHÀ NỘI", "CÔNG TY DEMO MỘT HÀ NỘI", ()),
)


@pytest.mark.parametrize(("text", "name", "name_doubts"), FIX_ROUND_ROWS)
def test_bracket_dash_and_joined_marks_end_the_name_with_its_doubt(
    text: str, name: str, name_doubts: tuple[str, ...]
) -> None:
    (party,) = _parties(text)
    assert (party.name, party.name_doubts) == (name, name_doubts)
    assert party.doubts == ()


def test_a_dash_before_the_cut_is_not_part_of_the_name() -> None:
    text = "Bên A: Công ty Demo Một - do bà Trần Thị Mẫu đại diện"
    (party,) = _parties(text)
    span = text[party.name_span.start : party.name_span.end]
    assert (party.name, span) == ("Công ty Demo Một", "Công ty Demo Một")


# M15-T39 step 3: bidder and investor headings, "Nhà thầu (Bên bán): ..." and similar.
BIDDER_ROWS: tuple[tuple[str, list[tuple[str, str]]], ...] = (
    ("Nhà thầu (Bên bán): CÔNG TY DEMO MỘT\n", [("Bên bán", "CÔNG TY DEMO MỘT")]),
    ("Chủ đầu tư (Bên mua): BỆNH VIỆN DEMO\n", [("Bên mua", "BỆNH VIỆN DEMO")]),
    ("Chủ đầu tư (Bên A): BỆNH VIỆN DEMO\n", [("Chủ đầu tư", "BỆNH VIỆN DEMO")]),
    (
        "Chủ đầu tư (sau đây gọi là Bên A):\nTên chủ đầu tư: BỆNH VIỆN DEMO\n",
        [("Chủ đầu tư", "BỆNH VIỆN DEMO")],
    ),
    ("Nhà thầu (Bên bán) có trách nhiệm giao hàng.\n", []),
    ("Nhà thầu: CÔNG TY DEMO MỘT\n", []),
)


@pytest.mark.parametrize(("text", "expected"), BIDDER_ROWS)
def test_bidder_and_investor_headings_give_the_descriptive_role(
    text: str, expected: list[tuple[str, str]]
) -> None:
    assert _pairs(text) == expected


def test_bracket_letter_and_representative_letter_are_one_party() -> None:
    text = "Chủ đầu tư (Bên A): BỆNH VIỆN DEMO\nĐại diện bên A:\nBS Nguyễn Văn Mẫu\n"
    assert _pairs(text) == [("Chủ đầu tư", "BỆNH VIỆN DEMO")]


# M15-T39 step 4: a name line that continues an address or bank line above it is no party.
WRAPPED_ROWS: tuple[tuple[str, bool], ...] = (
    ("Địa chỉ: 12 Phố Ví Dụ, Thành phố Hồ Chí\nMinh, Việt Nam.\n", False),
    ("Tài khoản: 000111 Tại Ngân hàng Demo \u2013\nchi nhánh Cà Mau.\n", False),
    ("Địa chỉ: 12 Phố Ví Dụ, Tỉnh\nBà Mẫu - Ví Dụ\n", False),
    ("Địa chỉ: 12 Phố Ví Dụ\nCông ty TNHH Demo Hai\n", True),
    ("Địa chỉ: 12 Phố Ví Dụ\nHTX DEMO HAI\n", True),
    ("Địa chỉ: 12 Phố Ví Dụ.\nÔng Nguyễn Văn Mẫu\n", True),
)


@pytest.mark.parametrize(("above_and_name", "is_party"), WRAPPED_ROWS)
def test_a_wrapped_line_above_a_label_run_is_no_party_name(
    above_and_name: str, is_party: bool
) -> None:
    text = above_and_name + "Điện thoại: 000 000 0000\nMã số thuế: 0101234567\n"
    parties = _parties(text)
    assert len(parties) == (1 if is_party else 0)


# M15-T39 fix round 1: a bracket holds a role, else the line is no heading (signatures).
SIGNATURE_ROWS: tuple[str, ...] = (
    "Khách hàng (ký, ghi rõ họ tên):\nNGUYỄN VĂN MẪU\n",
    "NHÀ THẦU (Ký tên, đóng dấu)\nNGUYỄN VĂN MẪU\n",
)


@pytest.mark.parametrize("text", SIGNATURE_ROWS)
def test_a_signature_bracket_gives_no_party(text: str) -> None:
    assert _pairs(text) == []


LONG_FORM_ROWS: tuple[tuple[str, list[tuple[str, str]]], ...] = (
    (
        "Chủ đầu tư (sau đây gọi là Bên mua): BỆNH VIỆN DEMO\n",
        [("Bên mua", "BỆNH VIỆN DEMO")],
    ),
    (
        'Chủ đầu tư (sau đây gọi là "Bên A"): BỆNH VIỆN DEMO\n',
        [("Chủ đầu tư", "BỆNH VIỆN DEMO")],
    ),
    (
        "Chủ đầu tư (sau đây gọi tắt là Bên A): BỆNH VIỆN DEMO\n",
        [("Chủ đầu tư", "BỆNH VIỆN DEMO")],
    ),
)


@pytest.mark.parametrize(("text", "expected"), LONG_FORM_ROWS)
def test_long_form_bracket_gives_the_descriptive_role(
    text: str, expected: list[tuple[str, str]]
) -> None:
    assert _pairs(text) == expected


@pytest.mark.parametrize(
    "second",
    [
        "Đại diện bên A:\nBS Nguyễn Văn Mẫu\n",
        "BÊN A:\nNGUYỄN VĂN MẪU\n",
        "BÊN A\nNGUYỄN VĂN MẪU\n",
    ],
)
def test_long_form_letter_and_a_later_letter_are_one_party(second: str) -> None:
    text = "Chủ đầu tư (sau đây gọi là Bên A): BỆNH VIỆN DEMO\n" + second
    assert _pairs(text) == [("Chủ đầu tư", "BỆNH VIỆN DEMO")]


@pytest.mark.parametrize(
    ("heading", "letter"),
    [
        ("Chủ đầu tư (sau đây gọi là Bên A):", "a"),
        ('Chủ đầu tư (sau đây gọi là "Bên A"):', "a"),
        ("Chủ đầu tư (sau đây gọi tắt là Bên A):", "a"),
        ("Chủ đầu tư (Bên A):", "a"),
        ("Chủ đầu tư (sau đây gọi là Bên mua):", ""),
        ("Khách hàng (ký, ghi rõ họ tên):", ""),
    ],
)
def test_bidder_letter_of_the_long_and_short_forms(heading: str, letter: str) -> None:
    assert bidder_letter(heading) == letter


@pytest.mark.parametrize(
    ("heading", "role"),
    [
        ("Bên A (Bên mua): CÔNG TY DEMO MỘT\n", "Bên mua"),
        ("Bên A (Bên mua)\nCÔNG TY DEMO MỘT\n", "Bên mua"),
        ("Chủ đầu tư (Bên A)\nCÔNG TY DEMO MỘT\n", "Chủ đầu tư"),
    ],
)
@pytest.mark.parametrize("signature", ["BÊN A", "ĐẠI DIỆN BÊN A"])
def test_a_bare_signature_heading_is_no_new_party(heading: str, role: str, signature: str) -> None:
    # The heading line has no colon: the letter ends at the line end, not at the block end.
    text = heading + "Mã số thuế: 0101234567\n" + signature + "\nNGUYỄN VĂN MẪU\n"
    assert _pairs(text) == [(role, "CÔNG TY DEMO MỘT")]


# M15-T40 step 5: a role heading written as one word, with a colon, gives the role with a doubt.
def test_joined_role_heading_gives_the_role_only_with_a_colon() -> None:
    heading = role_heading(Line(0, "Bênbán  : CÔNG TY DEMO MỘT"))
    assert heading is not None
    assert (heading.role, heading.start) == ("Bên bán", 0)
    assert heading.doubts == (ROLE_JOINED,)
    assert role_heading(Line(0, "Bênmua: CÔNG TY DEMO HAI")) is not None
    assert role_heading(Line(0, "Bênmua CÔNG TY DEMO HAI")) is None  # no colon
    assert role_heading(Line(0, "Bênxyz: CÔNG TY DEMO BA")) is None  # not a closed role
    assert role_heading(Line(0, "Bênh vực: CÔNG TY DEMO BỐN")) is None  # no heading


def test_joined_role_heading_block_carries_the_doubt() -> None:
    block = _parties("Bênbán  : CÔNG TY DEMO MỘT\nMã số thuế: 1234567890\n")[0]
    assert (block.role, block.name) == ("Bên bán", "CÔNG TY DEMO MỘT")
    assert ROLE_JOINED in block.doubts


# M15-T41: a party line whose representative bracket wraps onto the next line.
TWO_LINE_TAX = "Mã số thuế: 1234567890"  # fictional, fails the check digit on purpose
TWO_LINE_HEAD = "Công ty TNHH Demo Một, do ông Nguyễn Văn Mẫu, Giám đốc, đại diện"
TWO_LINE_ROWS: tuple[tuple[str, str], ...] = (
    (TWO_LINE_HEAD, '(sau đây gọi là "Bên B")'),
    (
        "Công ty TNHH Demo Một, do ông Nguyễn Văn Mẫu, Giám đốc, đại",
        'diện (sau đây gọi là "Bên B")',
    ),
    (
        "Công ty TNHH Demo Một, do ông Nguyễn Văn Mẫu, Giám đốc, đại diện (sau đây",
        'gọi là "Bên B")',
    ),
    (
        'Công ty TNHH Demo Một, do ông Nguyễn Văn Mẫu, Giám đốc, đại diện (sau đây gọi là "Bên',
        'B")',
    ),
)


@pytest.mark.parametrize(("first", "second"), TWO_LINE_ROWS)
def test_party_line_wrapped_before_its_role_gives_the_party_once(first: str, second: str) -> None:
    text = "\n".join([first, second, TWO_LINE_TAX])
    (party,) = _parties(text)
    assert (party.role, party.name) == ("Bên B", "Công ty TNHH Demo Một")
    assert party.raw == first + "\n" + second


def test_party_line_with_its_role_on_one_line_is_one_party() -> None:
    text = "\n".join([TWO_LINE_HEAD + ' (sau đây gọi là "Bên B")', TWO_LINE_TAX])
    assert _pairs(text) == [("Bên B", "Công ty TNHH Demo Một")]


@pytest.mark.parametrize(
    "text",
    [
        'Công ty TNHH Demo Một giao hàng tại kho,\n(sau đây gọi là "Bên B")\n' + TWO_LINE_TAX,
        TWO_LINE_HEAD
        + "\nHợp đồng này có hiệu lực.\n"
        + '(sau đây gọi là "Bên B")\n'
        + TWO_LINE_TAX,
        TWO_LINE_HEAD + "\nĐịa chỉ: 12 Phố Ví Dụ\n" + '(sau đây gọi là "Bên B")\n' + TWO_LINE_TAX,
    ],
)
def test_wrapped_role_without_a_representative_or_with_a_label_line_is_no_party(text: str) -> None:
    assert _parties(text) == ()


@pytest.mark.parametrize("name", ["CÔNG TY DEMO HAI", TWO_LINE_HEAD])
def test_a_role_whose_bracket_is_never_closed_is_read_from_its_own_line(name: str) -> None:
    text = f"{name} (sau đây gọi là Bên A\nvà các bên liên quan\n"
    assert [party.role for party in _parties(text)] == ["Bên A"]


def test_a_complete_role_does_not_take_the_role_of_the_next_line() -> None:
    text = f"{TWO_LINE_HEAD} (gọi là Bên A)\n(sau đây gọi là Bên B)\n"
    assert _pairs(text) == [("Bên A", "Công ty TNHH Demo Một")]


def test_a_wrapped_role_has_one_space_for_a_windows_line_break() -> None:
    text = f'{TWO_LINE_HEAD} (sau đây gọi là "Bên\r\nB")\r\n{TWO_LINE_TAX}'
    assert _pairs(text) == [("Bên B", "Công ty TNHH Demo Một")]
