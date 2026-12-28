"""The closing signature block of the realistic tuning contracts (M15-T46).

A line to sign on under each party's heading; a company signs with its representative and a seal
note, a person signs for himself or herself with no seal. The names are printed when asked.
"""

from __future__ import annotations

from typing import Final

from docsearch_testkit.contract_parts import DraftBuilder
from docsearch_testkit.contract_real_parts import Party

SIGN_NOTE: Final = "(Ký, ghi rõ họ tên và đóng dấu nếu có)"
PERSON_NOTE: Final = "(Ký, ghi rõ họ tên)"


def sign_off(b: DraftBuilder, first: Party, second: Party, *, names: bool = False) -> None:
    """The closing signature block: one heading per party, then a line to sign on.

    With ``names`` the signer's name sits under the line: the representative of a company, or
    the person himself or herself (who signs without a seal).
    """
    for party in (first, second):
        b.line(_signature(party, names=names))


def _signature(party: Party, *, names: bool) -> str:
    signer: str | None
    if party.person:
        heading, note, signer = (
            f"BÊN {party.letter} ({party.role.upper()})",
            PERSON_NOTE,
            party.name,
        )
    else:
        heading = f"ĐẠI DIỆN BÊN {party.letter}"
        note, signer = SIGN_NOTE, party.representative
    lines = [heading, note]
    if names and signer is not None:
        lines.append(signer)
    return "\n".join(lines)
