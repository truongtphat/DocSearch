"""The contract reader on the wide families (M15-T20): one draft of each family, read as one page.

The drafts come from ``docsearch_testkit`` and are read as written, with no PDF and no wrapping, so
this test is fast. Every truth field must be read with its value; a field read as ``sure`` must
have the truth value. The look-alikes of the wide set must not be claimed.
"""

from __future__ import annotations

import random

import pytest

from docsearch.accuracy.field_eval import same_value
from docsearch.domain.document_fields import FieldLevel, RecordSource
from docsearch.fields.base import DocumentText, PageText
from docsearch.fields.contracts import ContractReader
from docsearch_testkit.contract_gen import WIDE_CONTRACTS, WIDE_LOOK_ALIKES
from docsearch_testkit.contract_parts import Draft, Family

SEED = 15


def _document(draft: Draft) -> DocumentText:
    text = "\n".join(draft.paragraphs)
    return DocumentText(source=RecordSource.TEXT, pages=(PageText(number=1, text=text),))


def _draft(family: Family) -> Draft:
    return family.build(random.Random(f"{SEED}:{family.name}:0"))


@pytest.mark.parametrize("family", WIDE_CONTRACTS, ids=lambda item: item.name)
def test_wide_contract_is_recognised_and_every_field_read(family: Family) -> None:
    draft = _draft(family)
    doc = _document(draft)
    reader = ContractReader()
    assert reader.recognise(doc), f"{family.name} is not recognised"
    read = {(item.name, item.index): item for item in reader.read(doc)}
    missed = [
        (item.name, item.index)
        for item in draft.fields
        if (item.name, item.index) not in read
        or not same_value(item.name, item.value, read[(item.name, item.index)].value)
    ]
    assert missed == [], f"{family.name} fields not read as written"


@pytest.mark.parametrize("family", WIDE_CONTRACTS, ids=lambda item: item.name)
def test_wide_contract_sure_fields_are_right(family: Family) -> None:
    draft = _draft(family)
    truth = {(item.name, item.index): item.value for item in draft.fields}
    wrong = [
        (item.name, item.index)
        for item in ContractReader().read(_document(draft))
        if item.level is FieldLevel.SURE
        and not (
            (item.name, item.index) in truth
            and same_value(item.name, truth[(item.name, item.index)], item.value)
        )
    ]
    assert wrong == [], f"{family.name} has a wrong sure value"


@pytest.mark.parametrize("family", WIDE_LOOK_ALIKES, ids=lambda item: item.name)
def test_wide_look_alike_is_not_claimed(family: Family) -> None:
    assert ContractReader().recognise(_document(_draft(family))) is False, family.name
