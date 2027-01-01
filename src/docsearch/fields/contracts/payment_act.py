"""The act of paying in a payment sentence (M15-T47): is the sentence about paying the price of
this contract?

A sentence is an act of paying when a payer is its subject and a payment verb ("thanh toán",
"trả", "tạm ứng", "chuyển khoản") is its main verb, with only "sẽ", "phải", "có trách nhiệm" or
"có nghĩa vụ" between them; a time phrase may open the sentence before the payer. An impersonal
form states the payment itself: "Thanh toán 100% ...", "Việc thanh toán được thực hiện ...",
"Tiền thuê được trả ...", "Đợt 1: ...".

After the verb the sentence is read in steps. Some openings are skipped, one after another: a
whole ("toàn bộ", "tổng", "đủ", "hết", "phần còn lại", "một lần"), a share ("100%", "50"), and the
other party ("cho bên B", "cho bên bán" - only a known party). What comes next must be the end, a
punctuation mark, a time, a way, a part or a known price ("giá trị", "tiền hàng", "tiền thuê",
"cước", "phí dịch vụ"). A wage is paid by an employer and a principal or interest by a borrower,
and only so. Any other object or payee is not an act of paying the price, and the sentence is to
check: "cho nhà thầu phụ", "cho bên thứ ba", "chi phí đi lại", "tiền bồi thường", "tiền phí gửi xe"
and a return of premises are refused. "Hàng" counts as a time only before a period word ("hằng
tháng"). Pure, no I/O.
"""

from __future__ import annotations

import re
from typing import Final

_PAYER: Final = (
    r"(?:(?:trong (?:vong|thoi han)|sau khi|ke tu|khi|tu ngay|cham nhat)[^,]{1,100},\s*)?"
    r"(?P<payer>ben (?:[a-d]|mua(?: bao hiem)?|thue|vay|muon|gui hang|nhan hang)\b"
    r"|khach hang\b|cong ty(?: (?:thue|mua|vay|gui hang))?\b"
    r"|nguoi (?:su dung lao dong|mua|thue|vay)\b)"
    r"\s+(?:(?:se|phai|co trach nhiem|co nghia vu)\s+)*"
    r"(?:thanh toan|tra|tam ung|chuyen khoan)\b(?P<rest>.*)"
)
_PAYER_ACT_RE: Final = re.compile(rf"^{_PAYER}")
_IMPERSONAL_RES: Final[tuple[re.Pattern[str], ...]] = (
    re.compile(r"^(?P<payer>(?:tien|luong)(?: \w+)?) duoc tra\b(?P<rest>.*)"),
    re.compile(r"^viec thanh toan\b(?P<rest>.*)"),
    re.compile(r"^thanh toan\b(?P<rest>.*)"),
    re.compile(
        r"^(?:dot|ky|lan) (?:\d|mot|hai|ba|bon|nam|sau|tiep)\b(?: thanh toan\b)?(?P<rest>.*)"
    ),
)
# Openings that may come after the verb and are skipped, one after another: a whole, a rest, a
# share ("100%", "50"), the other party ("cho bên B", "cho bên bán"; only a known party).
_OPENING_RE: Final = re.compile(
    r"(?:(?:toan bo|tong|du|het|phan con lai|mot lan)\b|\d[\d.,]*\s*%|\d[\d.,]*\b"
    r"|cho ben (?:(?:[a-d]|ban|mua|thue|cho thue|vay|cho vay|thi cong|cung cap|van chuyen)\b)"
    r"|cho (?:khach hang|nguoi ban|nha cung cap)\b)\s*"
)
# What may come after the openings: the end, a punctuation mark, a time, a way, a part, a price.
_MARKER_RE: Final = re.compile(
    r"(?:$|[,:;(]"
    r"|(?:trong|sau|truoc|vao|ke tu|khi|cham nhat|dung|theo|bang|qua|tai|tu|den|moi|ngay"
    r"|dot|lan|phan|tung|dinh ky|duoc (?:thuc hien|tien hanh))\b"
    r"|hang (?=(?:thang|quy|nam|tuan|ky)\b)"
    r"|(?:thanh|lam) (?:\w+ )?(?:dot|ky|lan)\b"
    r"|(?:gia tri|tien hang|tien thue|tien mua|tien cong|tien dich vu|cuoc|phi dich vu"
    r"|phi bao hiem)\b)"
)
_WAGE_RE: Final = re.compile(r"luong\b")
_LOAN_RE: Final = re.compile(r"(?:no goc|lai)\b")


def _price_ok(payer: str, rest: str) -> bool:
    """True when the part of a sentence after the verb is allowed for this payer: the openings
    are skipped one by one, and what comes next must be a marker. A wage is paid by an employer,
    a principal or interest by a borrower, and only there; anything else is not allowed."""
    pos = rest.strip()
    while True:
        if _WAGE_RE.match(pos) is not None:
            return "nguoi su dung lao dong" in payer or "luong" in payer.split()
        if _LOAN_RE.match(pos) is not None:
            return "vay" in payer.split()
        if _MARKER_RE.match(pos) is not None:
            return True
        opening = _OPENING_RE.match(pos)
        if opening is None or opening.end() == 0:
            return False
        pos = pos[opening.end() :]


def is_sure_act(clause: str) -> bool:
    """True when a folded clause (no list mark, no closing stop) is an act of paying the price of
    the contract: a payer paying, or an impersonal form of paying, and what follows is allowed."""
    match = _PAYER_ACT_RE.match(clause)
    if match is not None:
        return _price_ok(match.group("payer"), match.group("rest").strip())
    for pattern in _IMPERSONAL_RES:
        found = pattern.match(clause)
        if found is not None:
            return _price_ok(found.groupdict().get("payer") or "", found.group("rest").strip())
    return False
