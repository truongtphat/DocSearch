"""DPAPI wrapper tests (M6-T07).

The fake-call tests run everywhere. The ``windows``-marked tests make the real Crypt32 calls
on the current user's account and use only synthetic bytes; no key material is written anywhere.
"""

from __future__ import annotations

import pytest

from docsearch.common.errors import DocSearchError
from docsearch.platform.dpapi import Dpapi, DpapiError, protect, unprotect

SAMPLE = "Hợp đồng số 12 — synthetic text only".encode()


class FakeCrypt:
    """Reverses the data with a marker so protect/unprotect round-trip without Windows."""

    def __init__(self, *, fail: bool = False) -> None:
        self.calls: list[bool] = []
        self._fail = fail

    def __call__(self, encrypt: bool, data: bytes) -> bytes:
        self.calls.append(encrypt)
        if self._fail:
            raise DpapiError("DPAPI unprotect failed (Windows error 13)")
        return b"FAKE" + data[::-1] if encrypt else data[4:][::-1]


def test_fake_call_round_trips_and_sees_the_right_direction() -> None:
    fake = FakeCrypt()
    dpapi = Dpapi(fake)

    blob = dpapi.protect(SAMPLE)

    assert blob != SAMPLE
    assert dpapi.unprotect(blob) == SAMPLE
    assert fake.calls == [True, False]


def test_errors_from_the_call_are_raised_unchanged() -> None:
    dpapi = Dpapi(FakeCrypt(fail=True))

    with pytest.raises(DpapiError, match="Windows error 13"):
        dpapi.unprotect(b"not a blob")


def test_dpapi_error_is_a_docsearch_error() -> None:
    assert issubclass(DpapiError, DocSearchError)


@pytest.mark.windows
def test_round_trip_restores_the_bytes_and_hides_them() -> None:
    blob = protect(SAMPLE)

    assert SAMPLE not in blob
    assert unprotect(blob) == SAMPLE


@pytest.mark.windows
def test_round_trip_of_empty_and_one_mebibyte_input() -> None:
    chunk = bytes(range(256)) * (1024 * 4)

    assert unprotect(protect(b"")) == b""
    assert unprotect(protect(chunk)) == chunk


@pytest.mark.windows
def test_tampered_blob_is_rejected() -> None:
    blob = bytearray(protect(SAMPLE))
    middle = len(blob) // 2
    blob[middle] ^= 0xFF

    with pytest.raises(DpapiError, match="unprotect failed"):
        unprotect(bytes(blob))


@pytest.mark.windows
def test_bytes_that_are_not_a_blob_are_rejected() -> None:
    with pytest.raises(DpapiError, match="unprotect failed"):
        unprotect(b"synthetic bytes that are not a DPAPI blob at all")
