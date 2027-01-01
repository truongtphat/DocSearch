"""Wordings of payment terms for the reader tests (M15-T47): data only, no test here."""

from __future__ import annotations

from datetime import date

PERIOD_USUAL: list[tuple[str, str, date | None, date]] = [
    (
        "from and to with day and month",
        "Thời hạn hợp đồng: từ ngày 01/04/2026 đến ngày 31/03/2027.",
        date(2026, 4, 1),
        date(2027, 3, 31),
    ),
    (
        "without the word day",
        "Thời hạn: từ 01/04/2026 đến 31/03/2027.",
        date(2026, 4, 1),
        date(2027, 3, 31),
    ),
    (
        "words written out",
        "Hợp đồng có hiệu lực từ ngày 01 tháng 4 năm 2026 đến hết ngày 31 tháng 3 năm 2027.",
        date(2026, 4, 1),
        date(2027, 3, 31),
    ),
    (
        "english from and to",
        "Term of the agreement: from 01/02/2026 to 31/01/2027.",
        date(2026, 2, 1),
        date(2027, 1, 31),
    ),
    (
        "this contract is in force",
        "Hợp đồng này có hiệu lực từ ngày 01/06/2026 đến ngày 31/05/2027.",
        date(2026, 6, 1),
        date(2027, 5, 31),
    ),
    (
        "term of the contract, without day",
        "Thời hạn hợp đồng: từ 01/06/2026 đến 31/05/2027.",
        date(2026, 6, 1),
        date(2027, 5, 31),
    ),
    (
        "time of performance",
        "Thời gian thực hiện: từ ngày 02/06/2026 đến ngày 01/06/2027.",
        date(2026, 6, 2),
        date(2027, 6, 1),
    ),
    (
        "validity of the contract",
        "Hiệu lực hợp đồng: từ ngày 03/06/2026 đến ngày 02/06/2027.",
        date(2026, 6, 3),
        date(2027, 6, 2),
    ),
    (
        "kỳ hạn label",
        "Kỳ hạn: từ ngày 10/06/2026 đến ngày 09/06/2027.",
        date(2026, 6, 10),
        date(2027, 6, 9),
    ),
    (
        "english runs from and to",
        "The term of this agreement runs from 01/07/2026 to 30/06/2027.",
        date(2026, 7, 1),
        date(2027, 6, 30),
    ),
    (
        "kể từ with kết thúc",
        "Hiệu lực: kể từ ngày 15/07/2026 kết thúc ngày 14/07/2027.",
        date(2026, 7, 15),
        date(2027, 7, 14),
    ),
    (
        "validity from a date to a date",
        "Hợp đồng có hiệu lực từ 20/09/2025 đến 31/12/2026.",
        date(2025, 9, 20),
        date(2026, 12, 31),
    ),
    (
        "from a day to the end day of the term",
        "Hiệu lực: từ ngày 15/01/2026 đến hết ngày 14/01/2027.",
        date(2026, 1, 15),
        date(2027, 1, 14),
    ),
    (
        "english effective period",
        "Effective period: from 03/04/2026 to 02/04/2027.",
        date(2026, 4, 3),
        date(2027, 4, 2),
    ),
    (
        "the day of the term written with a dash",
        "Thời hạn: từ ngày 02-03-2026 đến ngày 01-03-2027.",
        date(2026, 3, 2),
        date(2027, 3, 1),
    ),
    (
        "labelled start and end lines",
        "Ngày bắt đầu: 04/06/2026.\nNgày kết thúc: 03/06/2027.",
        date(2026, 6, 4),
        date(2027, 6, 3),
    ),
]

PERIOD_NEAR_MISSES: list[tuple[str, str]] = [
    ("law date", "Căn cứ Luật Thương mại số 36/2005 có hiệu lực từ ngày 01/01/2006."),
    ("authorisation date", "Giấy ủy quyền số 05/GUQ-VP có hiệu lực từ ngày 10/09/2024."),
    ("another contract", "Hợp đồng số 14/2025 có hiệu lực từ ngày 28/09/2025."),
    ("warranty dates", "Thời hạn bảo hành: từ ngày 01/02/2027 đến ngày 01/02/2028."),
    ("insurance dates", "Thời hạn bảo hiểm: từ ngày 01/02/2026 đến ngày 01/02/2027."),
    ("payment dates", "Bên B thanh toán từ ngày 01/02/2026 đến ngày 31/03/2026."),
    # M15-T47 review: a date is a period only after a known term of this contract
    ("guarantee term", "Thời hạn bảo lãnh: từ ngày 01/02/2026 đến ngày 01/05/2026."),
    ("training time", "Thời gian đào tạo: từ ngày 01/09/2026 đến ngày 30/09/2026."),
    ("holiday time", "Thời gian nghỉ Tết: từ ngày 15/02/2026 đến ngày 23/02/2026."),
    ("test run time", "Thời gian chạy thử: từ 01/02/2026 đến 15/02/2026."),
    ("quotation validity", "Thời hạn báo giá có hiệu lực đến ngày 15/02/2026."),
    ("old employment contract", "Hợp đồng lao động cũ kết thúc ngày 15/02/2026."),
    ("principle agreement", "Hợp đồng nguyên tắc ký trước đây có hiệu lực từ ngày 15/02/2024."),
    ("freight start in a sale contract", "Ngày bắt đầu vận chuyển: 04/06/2026."),
    ("deposit term", "Thời hạn đặt cọc: từ ngày 01/03/2026 đến ngày 01/04/2026."),
    ("registration term", "Thời hạn đăng ký: từ ngày 05/04/2026 đến ngày 05/04/2027."),
    ("internship time", "Thời gian học việc: từ ngày 01/06/2026 đến ngày 31/08/2026."),
    ("maintenance time", "Thời gian bảo dưỡng: từ 10/07/2026 đến 10/08/2026."),
    ("commitment term", "Thời hạn cam kết: từ ngày 01/01/2026 đến ngày 31/12/2026."),
    ("principle contract validity", "Hợp đồng nguyên tắc có hiệu lực từ ngày 02/02/2025."),
]
