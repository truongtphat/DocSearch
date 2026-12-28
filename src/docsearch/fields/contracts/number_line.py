"""Number lines of a contract header whose label is more than one word (M15-T44).

"Mã hợp đồng vận tải: 69/2026/VTHD-TV", "Mã số hồ sơ vay: 560/2026/HDV-TC" and "Contract No. /
Mã số hợp đồng: 006/2026/BT-EN" are labels followed by a number. The label finder reads only a
value that follows the label at once, so these lines are read here: the label is a number label
of ``LABEL_TAIL_RE`` (folded), a few words may stand before its colon, and the number follows the
colon. The number is read by ``finders.codes.document_number``. Pure, no I/O.
"""

from __future__ import annotations

import re
from typing import Final

from docsearch.fields.base import PageText
from docsearch.fields.finders.base import Found, page_lines_at
from docsearch.fields.finders.codes import document_number
from docsearch.fields.matching import fold

# A number label of a contract, its words, and the colon before the number (folded text).
LABEL_TAIL_RE: Final = re.compile(
    r"(?:contract\s+no\.?\s*/?\s*)?"
    r"(?:ma\s+(?:so\s+)?(?:hop\s+dong|ho\s+so)|contract\s+no\.?)[^:\n\d]{0,40}:\s*"
)


def label_tail_numbers(page: PageText) -> tuple[Found, ...]:
    """The numbers written after a multi-word number label, in page order."""
    found: list[Found] = []
    for line in page_lines_at(page):
        lead = len(line.text) - len(line.text.lstrip())
        match = LABEL_TAIL_RE.match(fold(line.text), lead)
        if match is None:
            continue
        item = document_number(page, line.start + match.end(), line.end)
        if item is not None:
            found.append(item)
    return tuple(found)
