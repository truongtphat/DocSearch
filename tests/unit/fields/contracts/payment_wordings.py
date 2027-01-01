"""Wordings of payment terms for the reader tests (M15-T47): data only, no test here."""

from __future__ import annotations

PAYMENT_USUAL: list[tuple[str, tuple[str, ...], str]] = [
    (
        "instalments by share",
        ("Bên A thanh toán 40% giá trị hợp đồng trong vòng 10 ngày kể từ ngày ký.",),
        "Bên A thanh toán 40% giá trị hợp đồng trong vòng 10 ngày kể từ ngày ký.",
    ),
    (
        "full payment by transfer",
        ("Bên B trả đủ tiền hàng trong vòng 20 ngày sau khi nhận hóa đơn hợp lệ.",),
        "Bên B trả đủ tiền hàng trong vòng 20 ngày sau khi nhận hóa đơn hợp lệ.",
    ),
    (
        "rent paid in advance",
        ("Tiền thuê được trả trước ngày 05 hằng tháng bằng chuyển khoản.",),
        "Tiền thuê được trả trước ngày 05 hằng tháng bằng chuyển khoản.",
    ),
    (
        "payment after acceptance",
        ("Bên B thanh toán toàn bộ giá trị hợp đồng sau khi nghiệm thu.",),
        "Bên B thanh toán toàn bộ giá trị hợp đồng sau khi nghiệm thu.",
    ),
    (
        "freight paid in full",
        ("Bên gửi hàng trả đủ cước trong vòng 15 ngày sau khi nhận chứng từ.",),
        "Bên gửi hàng trả đủ cước trong vòng 15 ngày sau khi nhận chứng từ.",
    ),
    (
        "two stages in one sentence",
        ("Bên B thanh toán 50% khi ký hợp đồng và 50% khi bàn giao hàng hóa.",),
        "Bên B thanh toán 50% khi ký hợp đồng và 50% khi bàn giao hàng hóa.",
    ),
    (
        "listed instalments are one passage",
        (
            "Bên A thanh toán thành ba đợt:",
            "- Đợt 1: 30% khi ký hợp đồng;",
            "- Đợt 2: 40% khi giao hàng;",
            "- Đợt 3: 30% sau khi nghiệm thu.",
        ),
        "Bên A thanh toán thành ba đợt: - Đợt 1: 30% khi ký hợp đồng; - Đợt 2: 40% khi giao hàng; "
        "- Đợt 3: 30% sau khi nghiệm thu.",
    ),
    (
        "payment in several lines of one sentence",
        ("Bên mua thanh toán bằng chuyển khoản vào tài khoản của bên bán,", "trong vòng 15 ngày."),
        "Bên mua thanh toán bằng chuyển khoản vào tài khoản của bên bán, trong vòng 15 ngày.",
    ),
    (
        "a term of the payment instalments",
        ("Đợt 1 thanh toán 30% giá trị hợp đồng khi ký.",),
        "Đợt 1 thanh toán 30% giá trị hợp đồng khi ký.",
    ),
    (
        "salary of the month",
        ("Tiền lương được trả vào ngày 05 hằng tháng bằng chuyển khoản.",),
        "Tiền lương được trả vào ngày 05 hằng tháng bằng chuyển khoản.",
    ),
    (
        "loan repayment",
        ("Bên vay trả nợ gốc và lãi theo từng kỳ, đúng ngày đã thỏa thuận.",),
        "Bên vay trả nợ gốc và lãi theo từng kỳ, đúng ngày đã thỏa thuận.",
    ),
    (
        "payment for a number of days after the invoice",
        ("Bên B thanh toán trong vòng 45 ngày kể từ ngày nhận hóa đơn giá trị gia tăng.",),
        "Bên B thanh toán trong vòng 45 ngày kể từ ngày nhận hóa đơn giá trị gia tăng.",
    ),
    # M15-T47 fix 2: a sure sentence says that a payer pays (subject and main verb), or states the
    # payment
    (
        "lost: pays in full within a term",
        ("Bên A thanh toán đủ trong thời hạn 15 ngày kể từ ngày nhận hóa đơn hợp lệ.",),
        "Bên A thanh toán đủ trong thời hạn 15 ngày kể từ ngày nhận hóa đơn hợp lệ.",
    ),
    (
        "lost: pays at the latest",
        ("Bên A thanh toán chậm nhất 15 ngày kể từ ngày xuất hóa đơn.",),
        "Bên A thanh toán chậm nhất 15 ngày kể từ ngày xuất hóa đơn.",
    ),
    (
        "buyer pays the goods in a term",
        ("Bên mua trả đủ tiền hàng trong vòng 20 ngày kể từ ngày nhận hàng.",),
        "Bên mua trả đủ tiền hàng trong vòng 20 ngày kể từ ngày nhận hàng.",
    ),
    (
        "customer pays a service fee",
        ("Khách hàng thanh toán tiền dịch vụ trong vòng 7 ngày kể từ ngày nhận hóa đơn.",),
        "Khách hàng thanh toán tiền dịch vụ trong vòng 7 ngày kể từ ngày nhận hóa đơn.",
    ),
    (
        "employer pays wages",
        ("Người sử dụng lao động trả lương vào ngày 05 hằng tháng.",),
        "Người sử dụng lao động trả lương vào ngày 05 hằng tháng.",
    ),
    (
        "payer will pay a share",
        ("Bên A sẽ thanh toán 50% giá trị hợp đồng khi ký.",),
        "Bên A sẽ thanh toán 50% giá trị hợp đồng khi ký.",
    ),
    (
        "impersonal share",
        ("Thanh toán 100% giá trị hợp đồng sau khi nghiệm thu.",),
        "Thanh toán 100% giá trị hợp đồng sau khi nghiệm thu.",
    ),
    (
        "payment done by transfer",
        ("Việc thanh toán được thực hiện bằng chuyển khoản trong vòng 15 ngày.",),
        "Việc thanh toán được thực hiện bằng chuyển khoản trong vòng 15 ngày.",
    ),
    (
        "time phrase before the payer",
        ("Trong vòng 30 ngày kể từ ngày ký, bên B thanh toán 30% giá trị hợp đồng.",),
        "Trong vòng 30 ngày kể từ ngày ký, bên B thanh toán 30% giá trị hợp đồng.",
    ),
    (
        "company renting pays",
        ("Công ty thuê phải thanh toán tiền thuê trước ngày 05 hằng tháng.",),
        "Công ty thuê phải thanh toán tiền thuê trước ngày 05 hằng tháng.",
    ),
    (
        "round 3: transfer to the other party",
        ("Bên A sẽ chuyển khoản cho bên B trong vòng 10 ngày sau khi nghiệm thu.",),
        "Bên A sẽ chuyển khoản cho bên B trong vòng 10 ngày sau khi nghiệm thu.",
    ),
    (
        "round 3: share by transfer at signing",
        ("Bên A chuyển khoản 50% giá trị hợp đồng khi ký.",),
        "Bên A chuyển khoản 50% giá trị hợp đồng khi ký.",
    ),
    (
        "round 3: pays the other party a share",
        ("Bên A thanh toán cho bên B 30% tổng giá trị hợp đồng trong vòng 7 ngày.",),
        "Bên A thanh toán cho bên B 30% tổng giá trị hợp đồng trong vòng 7 ngày.",
    ),
    (
        "round 3: pays a service fee",
        ("Bên B thanh toán phí dịch vụ trong vòng 10 ngày kể từ ngày nhận hóa đơn.",),
        "Bên B thanh toán phí dịch vụ trong vòng 10 ngày kể từ ngày nhận hóa đơn.",
    ),
    (
        "round 3: pays the rest",
        ("Bên mua thanh toán phần còn lại trong vòng 30 ngày kể từ ngày giao hàng.",),
        "Bên mua thanh toán phần còn lại trong vòng 30 ngày kể từ ngày giao hàng.",
    ),
    (
        "round 3: pays all of the value",
        ("Bên A thanh toán toàn bộ giá trị hợp đồng sau khi nghiệm thu.",),
        "Bên A thanh toán toàn bộ giá trị hợp đồng sau khi nghiệm thu.",
    ),
    (
        "round 3: borrower pays interest",
        ("Bên vay trả lãi hằng tháng vào ngày 05.",),
        "Bên vay trả lãi hằng tháng vào ngày 05.",
    ),
    (
        "round 3: pays the other party in full",
        ("Bên mua thanh toán cho bên bán toàn bộ giá trị hợp đồng trong vòng 30 ngày.",),
        "Bên mua thanh toán cho bên bán toàn bộ giá trị hợp đồng trong vòng 30 ngày.",
    ),
    (
        "round 3: two shares at two events",
        ("Bên A thanh toán 30% sau khi ký hợp đồng, 70% sau khi nghiệm thu.",),
        "Bên A thanh toán 30% sau khi ký hợp đồng, 70% sau khi nghiệm thu.",
    ),
    (
        "round 3: time opens, then the payer",
        ("Chậm nhất 10 ngày sau khi nhận hóa đơn, bên mua thanh toán cho bên bán.",),
        "Chậm nhất 10 ngày sau khi nhận hóa đơn, bên mua thanh toán cho bên bán.",
    ),
]


PAYMENT_BETWEEN: list[tuple[str, tuple[str, ...], str]] = [
    (
        "value before, penalty after",
        (
            "Giá trị hợp đồng: 60.000.000 đồng.",
            "Bên A thanh toán 60% khi nhận hàng.",
            "Bên A phải chịu phạt 0,5% mỗi ngày giao chậm.",
        ),
        "Bên A thanh toán 60% khi nhận hàng.",
    ),
    (
        "deposit before",
        (
            "Bên B đặt cọc 10% giá trị hợp đồng khi ký.",
            "Bên B thanh toán phần còn lại trong vòng 30 ngày.",
            "Bên A giao hàng trong vòng 10 ngày.",
        ),
        "Bên B thanh toán phần còn lại trong vòng 30 ngày.",
    ),
    (
        "unit price and delivery around",
        (
            "Đơn giá: 80.000 đồng mỗi ki-lô-gam.",
            "Bên B thanh toán sau khi nhận đủ hàng.",
            "Hàng được giao tại kho của bên B.",
        ),
        "Bên B thanh toán sau khi nhận đủ hàng.",
    ),
]
