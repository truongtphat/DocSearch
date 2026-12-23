"""Label lists of the contract reader (M15-T08): non-empty, no repeats, the words that matter."""

from __future__ import annotations

from docsearch.fields.contracts import labels
from docsearch.fields.matching import fold


def test_every_label_list_is_non_empty_and_has_no_blank_entry() -> None:
    lists = [
        labels.NUMBER_LABELS,
        labels.APPENDIX_REFERENCE_LABELS,
        labels.SIGNING_PHRASES,
        labels.NOT_SIGNING_WORDS,
        labels.PERIOD_START_WORDS,
        labels.PERIOD_END_WORDS,
        labels.PERIOD_LINE_WORDS,
        labels.NOT_PERIOD_WORDS,
        labels.VALUE_LABELS,
        labels.NOT_VALUE_WORDS,
        labels.VALUE_LINK_WORDS,
        labels.PAYMENT_HEADING_WORDS,
        labels.BODY_START_WORDS,
    ]
    for entries in lists:
        assert entries
        assert all(entry.strip() == entry and entry for entry in entries)


def test_no_word_repeats_within_a_list_once_folded() -> None:
    lists = [labels.VALUE_LABELS, labels.NOT_VALUE_WORDS, labels.NOT_SIGNING_WORDS]
    for entries in lists:
        folded = [fold(entry) for entry in entries]
        assert len(set(folded)) == len(folded)


def test_value_label_list_names_the_contract_value_and_the_lease_rent() -> None:
    folded = {fold(entry) for entry in labels.VALUE_LABELS}
    assert fold("tổng giá trị hợp đồng") in folded
    assert fold("tiền thuê") in folded
    assert fold("contract value") in folded


def test_deposit_and_salary_are_never_value_words() -> None:
    folded = {fold(entry) for entry in labels.NOT_VALUE_WORDS}
    assert fold("đặt cọc") in folded
    assert fold("lương") in folded


def test_payment_heading_names_payment_or_wage() -> None:
    folded = {fold(entry) for entry in labels.PAYMENT_HEADING_WORDS}
    assert fold("thanh toán") in folded
    assert fold("trả lương") in folded
