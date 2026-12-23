"""Speed of the contract reader on a long contract.

The check tool runs this file without other load (``QUIET_FILES`` in ``parallel_check.py``): the
limit is computing time, so that waiting for other programs does not count.
"""

from __future__ import annotations

import time

from tests.unit.fields.contracts.support import read_fields


def test_a_forty_page_contract_is_read_in_under_two_seconds() -> None:
    page = "\n".join(
        [
            "Điều 1. Nội dung",
            "Bên giao có trách nhiệm giao hàng đúng chủng loại và số lượng đã thỏa thuận.",
            "Tổng giá trị hợp đồng là 100.000.000 đồng (Bằng chữ: Một trăm triệu đồng).",
            "Thanh toán: Bên mua thanh toán trong vòng 30 ngày kể từ ngày nhận hàng.",
        ]
        * 10
    )
    pages = [page] * 40
    started = time.process_time()
    read_fields(*pages)
    assert time.process_time() - started < 2.0
