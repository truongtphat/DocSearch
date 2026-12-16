"""Invoice check protocol, registry and runner (M13-T04). Nothing is corrected here.

A check reads one parsed ``EInvoice`` and yields one ``InvoiceFlag`` per failing item. The
registry keeps the checks in registration order; adding a check means registering it, never
editing this module. Flags carry numbers, positions and short codes only, never document text.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from typing import Final, Protocol

from docsearch.common.errors import DocSearchError
from docsearch.domain.invoice import EInvoice, InvoiceFlag

_CODE_RE: Final = re.compile(r"[a-z][a-z0-9_]*")


class InvoiceCheckError(DocSearchError):
    """A check is invalid for the registry, or a check returned a flag of another check."""


@dataclass(frozen=True, slots=True)
class CheckContext:
    """What the checks may depend on besides the invoice. ``today`` is injected, never read."""

    today: date


class InvoiceCheck(Protocol):
    """One rule. ``code`` is unique and lower snake case; it is also the flag code."""

    code: str

    def check(self, invoice: EInvoice, ctx: CheckContext) -> Iterable[InvoiceFlag]:
        """Yield one flag per failing item; yield nothing when the invoice passes."""
        ...


def flag(code: str, *values: tuple[str, str]) -> InvoiceFlag:
    """A flag of check ``code`` with its message key and the numbers that fill the message."""
    return InvoiceFlag(code=code, message_key=f"invoice.flag.{code}", values=tuple(values))


def check_is_valid(check: object) -> None:
    """Raise ``InvoiceCheckError`` when ``check`` lacks a valid code or a ``check`` method."""
    code = getattr(check, "code", None)
    if not isinstance(code, str) or _CODE_RE.fullmatch(code) is None:
        raise InvoiceCheckError("check code must be lower snake case")
    if not callable(getattr(check, "check", None)):
        raise InvoiceCheckError("check has no callable check method")


def run_checks(
    checks: Iterable[InvoiceCheck], invoice: EInvoice, ctx: CheckContext
) -> tuple[InvoiceFlag, ...]:
    """Run the checks in order and collect their flags in that order."""
    flags: list[InvoiceFlag] = []
    for check in checks:
        for item in check.check(invoice, ctx):
            if item.code != check.code:
                raise InvoiceCheckError("a check returned a flag of another code")
            flags.append(item)
    return tuple(flags)


class InvoiceCheckRegistry:
    """Checks in registration order. Codes are unique; a duplicate is refused."""

    def __init__(self, checks: Iterable[InvoiceCheck] = ()) -> None:
        self._checks: list[InvoiceCheck] = []
        for check in checks:
            self.register(check)

    def register(self, check: InvoiceCheck) -> None:
        """Add a check. Raises ``InvoiceCheckError`` for a bad or duplicate code."""
        check_is_valid(check)
        if any(existing.code == check.code for existing in self._checks):
            raise InvoiceCheckError("duplicate check code")
        self._checks.append(check)

    def codes(self) -> tuple[str, ...]:
        """The codes of the registered checks, in registration order."""
        return tuple(check.code for check in self._checks)

    def run(self, invoice: EInvoice, ctx: CheckContext) -> tuple[InvoiceFlag, ...]:
        """All flags of the invoice, in registration order."""
        return run_checks(self._checks, invoice, ctx)
