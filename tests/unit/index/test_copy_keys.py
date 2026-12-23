"""The copy key of a contract record (M15-T22, D-117): equal for copies, different for anything
else, and no key when one of the four values is missing.

All names, numbers and tax codes are invented. The fold is the search form the index uses.
"""

from __future__ import annotations

import string
from collections.abc import Callable
from decimal import Decimal

import pytest

from docsearch.domain.document_fields import DocumentRecord, DocumentType, RecordSource
from docsearch.index.copy_keys import copy_key
from docsearch.index.field_rows import ListColumns, PartyRow
from docsearch.text.languages import builtin_packs
from docsearch.text.normalize import Normalizer

FOLD: Callable[[str], str] = Normalizer(builtin_packs()).normalize_for_search
SAO_MAI = "Công ty Sao Mai"
HOA_LAN = "Công ty Hoa Lan"
NUMBER = "Hợp đồng 01/2026"
VALUE_MINOR = 15_000_000_000
KEY_LENGTH = 64


def _record(doc_type: DocumentType = DocumentType.CONTRACT) -> DocumentRecord:
    return DocumentRecord(doc_type, RecordSource.TEXT, 1, ())


def _columns(
    number: str | None = NUMBER,
    value_minor: int | None = VALUE_MINOR,
    currency: str | None = "VND",
) -> ListColumns:
    return ListColumns(
        title=None,
        number=number,
        main_date=None,
        end_date=None,
        currency=currency,
        value=None if value_minor is None else Decimal(value_minor) / 100,
        value_minor=value_minor,
        value_settled=value_minor is not None and currency is not None,
        check_count=0,
    )


def _parties(*rows: tuple[str | None, str | None]) -> tuple[PartyRow, ...]:
    """Parties as ``party_rows`` gives them: folded name keys, tax keys as written."""
    return tuple(
        PartyRow(
            position,
            None if name is None else FOLD(name.strip()),
            tax,
        )
        for position, (name, tax) in enumerate(rows)
    )


PARTIES = _parties((SAO_MAI, "1111111111"), (HOA_LAN, "3333333333"))


def _key(
    *,
    columns: ListColumns | None = None,
    parties: tuple[PartyRow, ...] = PARTIES,
    record: DocumentRecord | None = None,
) -> str | None:
    return copy_key(
        _record() if record is None else record,
        _columns() if columns is None else columns,
        parties,
        FOLD,
    )


def test_the_same_contract_in_another_form_has_the_same_key() -> None:
    base = _key()
    reordered = _key(parties=_parties((HOA_LAN, "3333333333"), (SAO_MAI, "1111111111")))
    upper = _key(parties=_parties((SAO_MAI.upper(), None), (HOA_LAN.upper(), None)))
    spaced = _key(columns=_columns(number="HOP   DONG 01/2026"))
    unaccented = _key(columns=_columns(number="hop dong 01/2026"))

    assert base is not None
    assert reordered == base
    assert upper == base
    assert spaced == base
    assert unaccented == base


def test_tax_codes_titles_and_dates_are_not_part_of_the_key() -> None:
    other_tax = _key(parties=_parties((SAO_MAI, "9999999999"), (HOA_LAN, None)))

    assert other_tax == _key()


ONE_LETTER_NAME = _parties((SAO_MAI, None), ("Công ty Sao Maj", None))
DIFFERENT_KEYS: dict[str, str | None] = {
    "number": _key(columns=_columns(number="Hợp đồng 02/2026")),
    "value": _key(columns=_columns(value_minor=VALUE_MINOR + 1)),
    "currency": _key(columns=_columns(currency="USD")),
    "one-letter-name": _key(parties=ONE_LETTER_NAME),
    "third-party": _key(
        parties=_parties((SAO_MAI, None), (HOA_LAN, None), ("Công ty Thu Hà", None))
    ),
    "other-name": _key(parties=_parties((SAO_MAI, None), ("Công ty Hoa Lan Mới", None))),
}


@pytest.mark.parametrize("name", list(DIFFERENT_KEYS))
def test_each_single_difference_gives_another_key(name: str) -> None:
    other = DIFFERENT_KEYS[name]

    assert other is not None
    assert other != _key()


def test_names_that_differ_by_one_letter_are_not_copies() -> None:
    one_letter = _key(parties=ONE_LETTER_NAME)

    assert one_letter is not None
    assert one_letter != _key()


@pytest.mark.parametrize(
    "columns",
    [
        _columns(number=None),
        _columns(number="   "),
        _columns(value_minor=None),
        _columns(currency=None),
    ],
    ids=["no-number", "blank-number", "no-minor-units", "no-currency"],
)
def test_a_missing_value_has_no_key(columns: ListColumns) -> None:
    assert _key(columns=columns) is None


@pytest.mark.parametrize(
    "parties",
    [
        _parties((SAO_MAI, "1111111111")),
        _parties((SAO_MAI, "1111111111"), (SAO_MAI, None)),
        _parties((None, "1111111111"), (None, "3333333333")),
        (),
    ],
    ids=["one-party", "same-name-twice", "tax-codes-only", "no-parties"],
)
def test_fewer_than_two_different_names_have_no_key(parties: tuple[PartyRow, ...]) -> None:
    assert _key(parties=parties) is None


def test_only_contracts_have_a_key() -> None:
    assert _key(record=_record(DocumentType.INVOICE)) is None


def test_the_key_is_a_digest_with_no_readable_text() -> None:
    key = _key()

    assert key is not None
    assert len(key) == KEY_LENGTH
    assert set(key) <= set(string.hexdigits.lower())
    assert "01/2026" not in key
