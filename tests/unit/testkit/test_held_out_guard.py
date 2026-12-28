"""Guard: product code and rule tests must not use the held-out contracts (M15-T02).

Tuning rules may be written against the tuning families only. The held-out families exist to
measure honest accuracy, so a rule that names them (the module, ``Split.HELD_OUT`` or a
held-out family id in quotes) would make the measurement meaningless. This test reads the
Python source of ``src/docsearch/`` and ``tests/unit/fields/`` as text and fails on such a name.
``tests/accuracy/`` may use the held-out split and is not scanned.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from pathlib import Path

import pytest

from docsearch_testkit.contract_gate import GATE_CONTRACTS, GATE_LOOK_ALIKES
from docsearch_testkit.contract_held_out import HELD_OUT_CONTRACTS
from docsearch_testkit.contract_held_out_look import HELD_OUT_LOOK_ALIKES
from docsearch_testkit.contract_parts import Family
from docsearch_testkit.invoice_content import InvoiceFamily
from docsearch_testkit.invoice_gate import GATE_INVOICES
from docsearch_testkit.invoice_held_out import HELD_OUT_INVOICES
from docsearch_testkit.invoice_layouts_third import MOVED_INVOICES

REPO_ROOT = Path(__file__).resolve().parents[3]
GUARDED_FOLDERS: tuple[Path, ...] = (
    REPO_ROOT / "src" / "docsearch",
    REPO_ROOT / "tests" / "unit" / "fields",
)
ACCURACY_FOLDER = REPO_ROOT / "tests" / "accuracy"
HELD_OUT_IDS: tuple[str, ...] = tuple(
    family.name for family in (*HELD_OUT_CONTRACTS, *HELD_OUT_LOOK_ALIKES, *HELD_OUT_INVOICES)
)
GATE_IDS: tuple[str, ...] = tuple(
    family.name for family in (*GATE_CONTRACTS, *GATE_LOOK_ALIKES, *GATE_INVOICES)
)
FORBIDDEN = re.compile(
    r"contract_held_out\w*|invoice_held_out\w*|Split\.HELD_OUT|"
    r"[\"'](?:" + "|".join(re.escape(name) for name in HELD_OUT_IDS) + r")[\"']"
)
# The gate (M15-T21) is also kept out of the accuracy tests: it is measured through its own
# command. The held-out rule above does not apply to ``tests/accuracy``.
GATE_FORBIDDEN = re.compile(
    r"contract_gate\w*|invoice_gate\w*|Split\.GATE|"
    r"[\"'](?:" + "|".join(re.escape(name) for name in GATE_IDS) + r")[\"']"
)


def _find(folders: Sequence[Path], pattern: re.Pattern[str]) -> list[str]:
    """Return the Python files under ``folders`` whose text matches ``pattern``, sorted."""
    hits: list[str] = []
    for folder in folders:
        if not folder.is_dir():
            continue
        for path in sorted(folder.rglob("*.py")):
            if pattern.search(path.read_text(encoding="utf-8")):
                hits.append(str(path))
    return hits


def find_held_out_mentions(folders: Sequence[Path]) -> list[str]:
    """Return the Python files under ``folders`` that name a held-out split or family.

    A folder that does not exist (``tests/unit/fields`` before it is written) is skipped.
    """
    return _find(folders, FORBIDDEN)


def find_gate_mentions(folders: Sequence[Path]) -> list[str]:
    """Return the Python files under ``folders`` that name a gate module, split or family."""
    return _find(folders, GATE_FORBIDDEN)


def test_product_code_and_rule_tests_do_not_use_held_out_families() -> None:
    assert find_held_out_mentions(GUARDED_FOLDERS) == []


def test_product_code_rule_tests_and_accuracy_tests_do_not_use_the_gate() -> None:
    assert find_gate_mentions((*GUARDED_FOLDERS, ACCURACY_FOLDER)) == []


def test_guard_catches_a_rule_that_uses_a_held_out_family(tmp_path: Path) -> None:
    rule = tmp_path / "rule_test.py"
    rule.write_text(
        'FAMILY = "framework_supply"\ndef test_rule() -> None:\n'
        "    assert FAMILY == 'framework_supply'\n",
        encoding="utf-8",
    )
    assert find_held_out_mentions([tmp_path]) == [str(rule)]


def test_guard_catches_the_split_and_the_module(tmp_path: Path) -> None:
    by_split = tmp_path / "by_split.py"
    by_split.write_text("from x import Split\nSPLIT = Split.HELD_OUT\n", encoding="utf-8")
    by_module = tmp_path / "by_module.py"
    by_module.write_text(
        "from docsearch_testkit.contract_held_out import HELD_OUT_CONTRACTS\n",
        encoding="utf-8",
    )
    hits = find_held_out_mentions([tmp_path])
    assert str(by_split) in hits
    assert str(by_module) in hits


@pytest.mark.parametrize(
    "family",
    HELD_OUT_CONTRACTS + HELD_OUT_LOOK_ALIKES,
    ids=[str(index) for index in range(len(HELD_OUT_CONTRACTS + HELD_OUT_LOOK_ALIKES))],
)
def test_guard_catches_every_new_contract_family(family: Family, tmp_path: Path) -> None:
    # M15-T43: the held-out contract families (and look-alikes) are guarded by their quoted names.
    rule = tmp_path / "uses_new_family.py"
    rule.write_text(f"FAMILY = {family.name!r}\n", encoding="utf-8")
    assert find_held_out_mentions([tmp_path]) == [str(rule)]


def test_guard_catches_the_new_held_out_modules(tmp_path: Path) -> None:
    by_module = tmp_path / "uses_held_out_module.py"
    by_module.write_text(
        "from docsearch_testkit.contract_held_out_more import MORE_CONTRACTS\n", encoding="utf-8"
    )
    assert find_held_out_mentions([tmp_path]) == [str(by_module)]


def test_guard_allows_the_families_moved_to_tuning_in_m15_t43(tmp_path: Path) -> None:
    # The moved modules and their family names are tuning now (M15-T43): no longer guarded.
    moved = tmp_path / "uses_moved_contracts.py"
    moved.write_text(
        "from docsearch_testkit.contract_tuning_loan import loan\n"
        "from docsearch_testkit.contract_tuning_second import SECOND_CONTRACTS\n"
        "FAMILIES = ('freight', 'maintenance_bilingual', 'loan', 'liquidation_minutes')\n",
        encoding="utf-8",
    )
    assert find_held_out_mentions([tmp_path]) == []


def test_guard_allows_tuning_names_and_skips_missing_folders(tmp_path: Path) -> None:
    clean = tmp_path / "clean.py"
    clean.write_text('FAMILY = "sale"\nSPLIT = "tuning"\n', encoding="utf-8")
    assert find_held_out_mentions([tmp_path, tmp_path / "missing"]) == []


def test_gate_guard_catches_the_gate_module_split_and_family(tmp_path: Path) -> None:
    by_module = tmp_path / "uses_gate_module.py"
    by_module.write_text(
        "from docsearch_testkit.contract_gate_look import quotation\n", encoding="utf-8"
    )
    by_split = tmp_path / "uses_gate_split.py"
    by_split.write_text("from x import Split\nSPLIT = Split.GATE\n", encoding="utf-8")
    by_family = tmp_path / "uses_gate_family.py"
    by_family.write_text('FAMILY = "gt_debt_minutes"\n', encoding="utf-8")
    assert set(find_gate_mentions([tmp_path])) == {
        str(by_module),
        str(by_split),
        str(by_family),
    }


def test_gate_guard_allows_other_names_and_held_out_names(tmp_path: Path) -> None:
    clean = tmp_path / "clean.py"
    clean.write_text('FAMILY = "sale"\nSPLIT = "held_out"\n', encoding="utf-8")
    assert find_gate_mentions([tmp_path]) == []


def test_gate_guard_does_not_flag_held_out_split_names(tmp_path: Path) -> None:
    other = tmp_path / "held_out_only.py"
    other.write_text("from x import Split\nSPLIT = Split.HELD_OUT\n", encoding="utf-8")
    assert find_gate_mentions([tmp_path]) == []


def test_guard_catches_the_invoice_held_out_module_and_family(tmp_path: Path) -> None:
    by_module = tmp_path / "uses_invoice_held_out.py"
    by_module.write_text(
        "from docsearch_testkit.invoice_held_out import HELD_OUT_INVOICES\n", encoding="utf-8"
    )
    by_family = tmp_path / "uses_invoice_family.py"
    by_family.write_text(f"FAMILY = {HELD_OUT_INVOICES[0].name!r}\n", encoding="utf-8")
    assert set(find_held_out_mentions([tmp_path])) == {str(by_module), str(by_family)}


@pytest.mark.parametrize(
    "family", HELD_OUT_INVOICES, ids=[str(index) for index in range(len(HELD_OUT_INVOICES))]
)
def test_guard_catches_every_held_out_invoice_family(family: InvoiceFamily, tmp_path: Path) -> None:
    rule = tmp_path / "uses_held_out_family.py"
    rule.write_text(f"FAMILY = {family.name!r}\n", encoding="utf-8")
    assert find_held_out_mentions([tmp_path]) == [str(rule)]


def test_guard_catches_the_second_held_out_module(tmp_path: Path) -> None:
    by_module = tmp_path / "uses_second_part.py"
    by_module.write_text(
        "from docsearch_testkit.invoice_held_out_3 import draw_04\n", encoding="utf-8"
    )
    assert find_held_out_mentions([tmp_path]) == [str(by_module)]


def test_guard_allows_the_families_moved_to_tuning(tmp_path: Path) -> None:
    moved = tmp_path / "uses_moved_family.py"
    moved.write_text(
        "from docsearch_testkit.invoice_layouts_third import MOVED_INVOICES\n"
        f"FAMILY = {MOVED_INVOICES[0].name!r}\n",
        encoding="utf-8",
    )
    assert find_held_out_mentions([tmp_path]) == []


def test_gate_guard_catches_the_invoice_gate_module_and_family(tmp_path: Path) -> None:
    by_module = tmp_path / "uses_invoice_gate.py"
    by_module.write_text(
        "from docsearch_testkit.invoice_gate import GATE_INVOICES\n", encoding="utf-8"
    )
    by_family = tmp_path / "uses_invoice_gate_family.py"
    by_family.write_text(f"FAMILY = {GATE_INVOICES[0].name!r}\n", encoding="utf-8")
    assert set(find_gate_mentions([tmp_path])) == {str(by_module), str(by_family)}
