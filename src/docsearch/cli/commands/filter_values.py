"""Option values shared by the ``invoices`` and ``contracts`` commands (M13-T09, M15-T09).

``parse_day`` reads a calendar day as ``YYYY-MM-DD`` and ``parse_amount`` a plain decimal; both
raise ``ValueError`` with a plain message, which the command turns into a usage error through
``usage_error`` (exit 2, nothing on stdout). No rule about the queries lives here.
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from typing import NoReturn

import typer

from docsearch.cli.output import ExitCode, print_error
from docsearch.common.errors import EInvoiceInvalidError
from docsearch.invoices.xml_fields import parse_decimal

MAX_ROW = 2**63 - 1  # the largest ID or offset the index can take
_DAY_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
_ID_RE = re.compile(r"[0-9]+")


def usage_error(message: str) -> NoReturn:
    """Print ``message`` to stderr and exit with the usage code (2)."""
    print_error(message)
    raise typer.Exit(code=ExitCode.USAGE)


def is_id(ref: str) -> bool:
    """True when ``ref`` is written as an ID (digits only), not as a path."""
    return _ID_RE.fullmatch(ref) is not None


def parse_id(ref: str) -> int | None:
    """The ID written as ``ref`` (see ``is_id``); None when no row can have it."""
    digits = ref.lstrip("0") or "0"
    if len(digits) > len(str(MAX_ROW)) or int(digits) > MAX_ROW:
        return None
    return int(digits)


def parse_day(text: str | None, option: str) -> date | None:
    """A real calendar day as ``YYYY-MM-DD``; None for None. Raises ``ValueError`` otherwise."""
    if text is None:
        return None
    if _DAY_RE.fullmatch(text) is None:
        raise ValueError(f"{option} must be a date as YYYY-MM-DD")
    try:
        return date.fromisoformat(text)
    except ValueError as exc:
        raise ValueError(f"{option} must be a real date as YYYY-MM-DD") from exc


def parse_amount(text: str | None, option: str) -> Decimal | None:
    """A plain decimal such as ``1000`` or ``1000.50``; None for None. Raises ``ValueError``."""
    if text is None:
        return None
    try:
        return parse_decimal(text, option)
    except EInvoiceInvalidError as exc:
        raise ValueError(f"{option} must be a plain number such as 1000 or 1000.50") from exc
