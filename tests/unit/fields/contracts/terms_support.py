"""Helpers of the wider term rules tests (M15-T47): a fictional sale contract around given lines.

``contract_with`` joins the sale header and parties with the lines of a body; ``article`` gives
an article with its lines and a closing article, so that the end of its passage is certain;
``field_of`` reads the contract and picks one field. Test data only, see ``support``.
"""

from __future__ import annotations

from docsearch.domain.document_fields import FieldLevel, ReadField
from tests.unit.fields.contracts.support import (
    SALE_HEADER,
    SALE_PARTIES,
    TITLE_SALE,
    by_name,
    read_fields,
)

SURE: FieldLevel = FieldLevel.SURE
CHECK: FieldLevel = FieldLevel.CHECK
NEXT_ARTICLE = "Điều 9. Điều khoản chung"


def contract_with(*body: str) -> str:
    return "\n".join([*SALE_HEADER, *SALE_PARTIES, *body])


def article(heading: str, *lines: str) -> tuple[str, ...]:
    """An article with its lines, closed by the next article (so its end is certain)."""
    return (heading, *lines, NEXT_ARTICLE)


def field_of(name: str, *body: str) -> ReadField | None:
    return by_name(read_fields(contract_with(*body)), name)


def is_no_value_or_check(field: ReadField | None) -> bool:
    return field is None or field.level is CHECK


def contract_titled(title: str, *body: str) -> str:
    """The sale contract with its title line replaced: the title names the kind of contract."""
    header = [title if line == TITLE_SALE else line for line in SALE_HEADER]
    return "\n".join([*header, *SALE_PARTIES, *body])


def field_titled(title: str, name: str, *body: str) -> ReadField | None:
    return by_name(read_fields(contract_titled(title, *body)), name)
