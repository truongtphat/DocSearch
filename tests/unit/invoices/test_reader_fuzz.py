"""Random byte damage to a good e-invoice only ever gives a result or a typed error (M13-T03)."""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from docsearch.common.errors import EInvoiceInvalidError, XmlUnsafeError
from docsearch.invoices.xml_reader import ReadResult, read_einvoice_bytes
from docsearch_testkit.einvoice_gen import generate_einvoices

Damage = tuple[str, int, int]
_DAMAGE = st.lists(
    st.tuples(
        st.sampled_from(["flip", "delete", "insert"]),
        st.integers(min_value=0, max_value=10**9),
        st.integers(min_value=0, max_value=255),
    ),
    min_size=1,
    max_size=6,
)


@pytest.fixture(scope="module")
def good_bytes(tmp_path_factory: pytest.TempPathFactory) -> bytes:
    root = generate_einvoices(tmp_path_factory.mktemp("fuzz_set"), seed=13).root
    return (root / "good" / "good_01_single_rate.xml").read_bytes()


def _apply(data: bytes, damage: list[Damage]) -> bytes:
    """Apply each damage step at a position taken modulo the current length."""
    result = bytearray(data)
    for kind, position, value in damage:
        if not result:
            break
        index = position % len(result)
        if kind == "flip":
            result[index] ^= value or 1
        elif kind == "delete":
            del result[index]
        else:
            result.insert(index, value)
    return bytes(result)


@settings(max_examples=200, deadline=None)
@given(damage=_DAMAGE)
def test_random_damage_only_gives_a_result_or_a_typed_error(
    good_bytes: bytes, damage: list[Damage]
) -> None:
    damaged = _apply(good_bytes, damage)
    try:
        result = read_einvoice_bytes(damaged)
    except (XmlUnsafeError, EInvoiceInvalidError) as exc:
        assert exc.message
        return
    assert isinstance(result, ReadResult)


@settings(max_examples=200, deadline=None)
@given(data=st.binary(max_size=400))
def test_arbitrary_bytes_only_give_a_result_or_a_typed_error(data: bytes) -> None:
    try:
        result = read_einvoice_bytes(data)
    except (XmlUnsafeError, EInvoiceInvalidError):
        return
    assert isinstance(result, ReadResult)


def test_damage_helper_changes_the_bytes_it_is_given(good_bytes: bytes) -> None:
    assert _apply(good_bytes, [("flip", 0, 1)]) != good_bytes
    assert _apply(good_bytes, [("delete", 5, 0)]) == good_bytes[:5] + good_bytes[6:]
    assert _apply(good_bytes, [("insert", 0, 65)]) == b"A" + good_bytes


def test_truncated_invoice_is_refused_as_not_well_formed(good_bytes: bytes) -> None:
    with pytest.raises(EInvoiceInvalidError) as info:
        read_einvoice_bytes(good_bytes[:20])
    assert info.value.message == "not_well_formed"
