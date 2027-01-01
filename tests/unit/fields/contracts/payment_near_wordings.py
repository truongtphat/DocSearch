"""Near misses of payment terms for the reader tests (M15-T47): data only, no test here."""

from __future__ import annotations

PAYMENT_NEAR_MISSES: list[tuple[str, tuple[str, ...]]] = [
    ("deposit alone", ("Bên B đặt cọc 10% giá trị hợp đồng khi ký.",)),
    ("late interest", ("Quá hạn thanh toán, bên B chịu lãi chậm trả 0,05% mỗi ngày.",)),
    ("penalty with a payment word", ("Chậm thanh toán thì bên B bị phạt 0,5% mỗi ngày.",)),
    ("unit price", ("Đơn giá thanh toán là 50.000 đồng cho mỗi ki-lô-gam.",)),
    ("the total of the payment", ("Tổng thanh toán: 110.000.000 đồng.",)),
    (
        "a bank account of the payment",
        ("Số tài khoản thanh toán: 000-111-222 tại Ngân hàng Demo.",),
    ),
    ("a delivery sentence", ("Bên A giao hàng trong vòng 10 ngày kể từ ngày ký.",)),
    ("the VAT line", ("Thuế giá trị gia tăng (10%): 5.000.000 đồng.",)),
    ("goods returned in a payment term", ("Bên B được trả lại hàng lỗi trong vòng 7 ngày.",)),
    (
        "late payment, then a consequence",
        ("Bên B chậm thanh toán quá 30 ngày thì bên A có quyền chấm dứt hợp đồng.",),
    ),
    ("documents of a payment, given", ("Hồ sơ thanh toán gồm hóa đơn và biên bản nghiệm thu.",)),
    ("currency of the payment, given", ("Đồng tiền thanh toán là đồng Việt Nam.",)),
    (
        "currency of the payment",
        ("Thanh toán được thực hiện bằng đồng Việt Nam theo tỷ giá ngân hàng.",),
    ),
    # M15-T47 review: a sentence is a payment only when it says when, how or in which parts
    (
        "returned goods",
        ("Bên A được hoàn trả hàng hóa bị lỗi trong vòng 10 ngày kể từ ngày nhận.",),
    ),
    (
        "consequence of a late payment",
        ("Nếu bên B không thanh toán trong vòng 30 ngày thì bên A được chấm dứt hợp đồng.",),
    ),
    ("documents of a payment", ("Hồ sơ thanh toán gồm bảng kê chi tiết và giấy đề nghị.",)),
    ("currency of a payment", ("Đồng tiền thanh toán là đô la Mỹ.",)),
    (
        "late payment and its interest",
        ("Bên B chậm thanh toán quá 30 ngày thì phải trả lãi suất 0,05% mỗi ngày.",),
    ),
    ("amount without when or how", ("Tiền thanh toán được tính theo giá trị đơn hàng đã giao.",)),
    # M15-T47 fix 2: a payer must be the subject; any other sentence with a payment word and a when
    # or
    # how is check at most; a side cost (utilities, bank fees, tax) is no payment term.
    (
        "given: seller invoices after payment",
        ("Bên bán xuất hóa đơn trong vòng 7 ngày sau khi bên mua thanh toán.",),
    ),
    (
        "given: seller delivers after payment",
        ("Bên bán giao hàng trong vòng 5 ngày sau khi nhận thanh toán.",),
    ),
    (
        "given: buyer late, supply stopped",
        ("Bên mua chậm thanh toán trong vòng 30 ngày sẽ bị tạm ngừng giao hàng.",),
    ),
    (
        "given: buyer does not pay, end",
        (
            "Trường hợp bên mua không thanh toán trong vòng 30 ngày, bên bán có quyền chấm dứt "
            "hợp đồng.",
        ),
    ),
    (
        "given: seller sends a request",
        ("Bên bán gửi đề nghị thanh toán trước ngày 25 hằng tháng.",),
    ),
    ("given: invoice sent on a day", ("Hóa đơn thanh toán được gửi vào ngày 05 hằng tháng.",)),
    ("given: payment papers kept", ("Chứng từ thanh toán được lưu trong vòng 10 năm.",)),
    (
        "given: side cost utilities",
        ("Bên B thanh toán tiền điện, nước hằng tháng theo chỉ số thực tế.",),
    ),
    (
        "own: seller invoices after receipt of payment",
        ("Bên bán xuất hóa đơn trong vòng 10 ngày sau khi nhận tiền thanh toán.",),
    ),
    (
        "own: buyer must send a request",
        ("Bên mua có trách nhiệm gửi giấy đề nghị thanh toán trong vòng 5 ngày.",),
    ),
    (
        "own: seller gives papers for a payment",
        ("Bên bán cung cấp chứng từ để bên mua thanh toán trong vòng 3 ngày.",),
    ),
    (
        "own: procedure of payment",
        ("Thủ tục thanh toán được thực hiện tại phòng kế toán trong vòng 3 ngày.",),
    ),
    (
        "own: bank transfer fee",
        ("Bên B thanh toán phí chuyển tiền ngân hàng hằng tháng theo thực tế.",),
    ),
    (
        "own: late payment charged interest",
        ("Việc chậm thanh toán sẽ bị tính lãi 0,05% mỗi ngày.",),
    ),
    (
        "own: seller takes payment by transfer",
        ("Bên bán nhận thanh toán bằng chuyển khoản trong vòng 5 ngày.",),
    ),
    (
        "round 3 given: pays compensation",
        ("Bên A thanh toán tiền bồi thường trong vòng 10 ngày.",),
    ),
    (
        "round 3 given: gives back the premises",
        ("Bên B trả lại mặt bằng trong vòng 10 ngày.",),
    ),
    (
        "round 3 given: pays staff wages",
        ("Bên B thanh toán lương cho nhân viên của mình vào ngày 05 hằng tháng.",),
    ),
    (
        "round 3 own: pays a penalty",
        ("Bên A thanh toán tiền phạt trong vòng 10 ngày.",),
    ),
    (
        "round 3 own: pays a subcontractor",
        ("Bên A thanh toán cho nhà thầu phụ 30% giá trị hợp đồng khi ký.",),
    ),
    (
        "round 3 own: pays loan interest to a bank",
        ("Bên B thanh toán lãi vay cho ngân hàng hằng tháng.",),
    ),
    (
        "round 3 own: pays insurance money",
        ("Bên A trả tiền bảo hiểm trong vòng 30 ngày kể từ ngày ký.",),
    ),
    (
        "round 3 own: pays a supplier",
        ("Bên A trả nợ cho nhà cung cấp trong vòng 15 ngày.",),
    ),
    (
        "round 3 given: pays a trip cost to the other party",
        ("Bên A thanh toán cho bên B chi phí đi lại trong vòng 10 ngày.",),
    ),
    (
        "round 3 given: pays a parking fee in full",
        ("Bên A thanh toán đủ tiền phí gửi xe trong vòng 5 ngày.",),
    ),
    (
        "round 3 given: pays a third party",
        ("Bên A thanh toán cho bên thứ ba trong vòng 10 ngày.",),
    ),
    (
        "round 3 given: buyer returns goods",
        ("Bên mua trả hàng trong vòng 7 ngày sau khi nhận.",),
    ),
    (
        "round 3 own: in full, but compensation",
        ("Bên A thanh toán đủ tiền bồi thường trong vòng 10 ngày.",),
    ),
    (
        "round 3 own: in full, a subcontractor cost",
        ("Bên A thanh toán toàn bộ chi phí nhà thầu phụ trong vòng 10 ngày.",),
    ),
    (
        "round 3 own: a share to a subcontractor",
        ("Bên A thanh toán 50% cho nhà thầu phụ sau khi nghiệm thu.",),
    ),
    (
        "round 3 own: a share to a third party",
        ("Bên B thanh toán cho bên thứ ba 30% giá trị hợp đồng khi ký.",),
    ),
    (
        "round 3 own: in full, wages of staff",
        ("Bên A thanh toán đủ lương cho nhân viên trong vòng 5 ngày.",),
    ),
    (
        "round 3 own: a deposit to a party",
        ("Bên A thanh toán cho bên B tiền đặt cọc khi ký.",),
    ),
    (
        "round 3 own: interest to a bank",
        ("Bên vay thanh toán cho ngân hàng lãi vay hằng tháng vào ngày 05.",),
    ),
]
