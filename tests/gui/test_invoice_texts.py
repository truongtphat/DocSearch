"""The texts of the invoice record view (M15-T34): every field name and reason code has a text.

The names and the codes are read from the code, never typed here: the field names are the
``document_lists`` constants that the invoice reader uses (``names.X`` in ``fields/invoices``), and
the reason codes are the lower-case string constants of the modules that give reasons. A new name or
code therefore fails this test until its text is written in both catalogs.
"""

from __future__ import annotations

import importlib
import pkgutil
import re
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Final

import pytest

from docsearch.domain import document_lists
from docsearch.gui.i18n import Catalog, load_catalog

LANGUAGES: Final = ("en", "vi")
READER_PACKAGE: Final = "docsearch.fields.invoices"
CONTRACT_PACKAGE: Final = "docsearch.fields.contracts"
# The shared reason modules; every module of the invoice reader package is read as well.
SHARED_REASON_MODULES: Final = ("docsearch.fields.certainty", "docsearch.fields.finders.base")
# Lower-case constants of the reader modules that are no reason: a folded word of a total ("cong"),
# the column roles of the party table ("seller", "buyer") and the title word of an invoice.
# Every other lower-case constant of these modules is a reason code and needs a text.
NOT_REASONS: Final = frozenset({"cong", "seller", "buyer", "invoice"})
_CODE_RE: Final = re.compile(r"[a-z_]+")
_NAME_USE_RE: Final = re.compile(r"names\.([A-Z_]+)")


def _catalog(language: str) -> Catalog:
    catalog = load_catalog()
    catalog.set_language(language)
    return catalog


def _missing(catalog: Catalog, key: str) -> bool:
    """True when the catalog has no text for ``key`` (it then gives the key back)."""
    return catalog.t(key) == key


def _reader_field_names() -> tuple[str, ...]:
    """The field names the invoice reader writes: the values of the ``names.X`` it uses."""
    package = importlib.import_module(READER_PACKAGE)
    folder = Path(package.__file__).parent
    used: set[str] = set()
    for source in folder.glob("*.py"):
        used.update(_NAME_USE_RE.findall(source.read_text(encoding="utf-8")))
    values = {str(getattr(document_lists, name)) for name in used}
    return tuple(sorted(values))


def _reader_modules() -> Iterator[ModuleType]:
    """Every module of the two reader packages, found by ``pkgutil``, and the shared ones."""
    for name in SHARED_REASON_MODULES:
        yield importlib.import_module(name)
    for reader in (READER_PACKAGE, CONTRACT_PACKAGE):
        package = importlib.import_module(reader)
        for info in pkgutil.iter_modules(package.__path__):
            yield importlib.import_module(f"{reader}.{info.name}")


def _is_reason_constant(attr: str, value: object) -> bool:
    """True for an upper-case public constant whose value is a lower-case code (not a text key)."""
    is_code = isinstance(value, str) and _CODE_RE.fullmatch(value) is not None
    return attr.isupper() and not attr.startswith("_") and is_code and value not in NOT_REASONS


def _reason_codes() -> tuple[str, ...]:
    """The reason codes the readers can give: the lower-case string constants of their modules."""
    codes: set[str] = set()
    field_names = {value for value in vars(document_lists).values() if isinstance(value, str)}
    for module in _reader_modules():
        for attr, value in vars(module).items():
            if _is_reason_constant(attr, value) and value not in field_names:
                codes.add(str(value))
    return tuple(sorted(codes))


@pytest.fixture(scope="module")
def field_names() -> tuple[str, ...]:
    return _reader_field_names()


@pytest.fixture(scope="module")
def reason_codes() -> tuple[str, ...]:
    return _reason_codes()


def test_the_collected_names_and_codes_are_the_reader_ones(
    field_names: tuple[str, ...], reason_codes: tuple[str, ...]
) -> None:
    """Sanity of the collection itself: a broken collector would pass every text test."""
    assert {"invoice_number", "total", "currency", "amount_in_words"} <= set(field_names)
    assert {
        "confident_words",
        "low_confidence",
        "name_cut",
        "scan_wording",
        "unpaired_party",
    } <= set(reason_codes)
    assert "cong" not in reason_codes


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_invoice_field_name_has_a_text(language: str, field_names: tuple[str, ...]) -> None:
    catalog = _catalog(language)
    missing = [name for name in field_names if _missing(catalog, f"invoices.read_{name}")]
    assert missing == [], f"no {language} text for {missing}"


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_reason_code_of_the_readers_has_a_text(
    language: str, reason_codes: tuple[str, ...]
) -> None:
    catalog = _catalog(language)
    missing = [code for code in reason_codes if _missing(catalog, f"contracts.reason_{code}")]
    assert missing == [], f"no {language} text for {missing}"


@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize(
    "key",
    [
        "invoices.source_xml",
        "invoices.source_pdf",
        "invoices.source_scan",
        "invoices.error_sources",
        "invoices.answered",
        "invoices.answer_no_index",
        "invoices.answer_unknown_record",
    ],
)
def test_the_record_and_source_texts_exist(language: str, key: str) -> None:
    catalog = _catalog(language)
    assert catalog.t(key) != key


def test_the_invoice_answer_texts_do_not_say_contract_in_either_language() -> None:
    for language in LANGUAGES:
        catalog = _catalog(language)
        for key in ("invoices.answer_no_index", "invoices.answer_unknown_record"):
            assert "contract" not in catalog.t(key).lower()
            assert "hợp đồng" not in catalog.t(key).lower()
