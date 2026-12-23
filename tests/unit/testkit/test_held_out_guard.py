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

from docsearch_testkit.contract_held_out import HELD_OUT_CONTRACTS
from docsearch_testkit.look_alikes import HELD_OUT_LOOK_ALIKES

REPO_ROOT = Path(__file__).resolve().parents[3]
GUARDED_FOLDERS: tuple[Path, ...] = (
    REPO_ROOT / "src" / "docsearch",
    REPO_ROOT / "tests" / "unit" / "fields",
)
HELD_OUT_IDS: tuple[str, ...] = tuple(
    family.name for family in (*HELD_OUT_CONTRACTS, *HELD_OUT_LOOK_ALIKES)
)
FORBIDDEN = re.compile(
    r"contract_held_out\w*|Split\.HELD_OUT|"
    r"[\"'](?:" + "|".join(re.escape(name) for name in HELD_OUT_IDS) + r")[\"']"
)


def find_held_out_mentions(folders: Sequence[Path]) -> list[str]:
    """Return the Python files under ``folders`` that name a held-out split or family.

    A folder that does not exist (``tests/unit/fields`` before it is written) is skipped.
    """
    hits: list[str] = []
    for folder in folders:
        if not folder.is_dir():
            continue
        for path in sorted(folder.rglob("*.py")):
            if FORBIDDEN.search(path.read_text(encoding="utf-8")):
                hits.append(str(path))
    return hits


def test_product_code_and_rule_tests_do_not_use_held_out_families() -> None:
    assert find_held_out_mentions(GUARDED_FOLDERS) == []


def test_guard_catches_a_rule_that_uses_a_held_out_family(tmp_path: Path) -> None:
    rule = tmp_path / "rule_test.py"
    rule.write_text(
        "FAMILY = \"loan\"\ndef test_rule() -> None:\n    assert FAMILY == 'loan'\n",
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


def test_guard_catches_the_split_module_of_the_loan_family(tmp_path: Path) -> None:
    split_module = tmp_path / "uses_loan_module.py"
    split_module.write_text(
        "from docsearch_testkit.contract_held_out_loan import loan\n", encoding="utf-8"
    )
    assert find_held_out_mentions([tmp_path]) == [str(split_module)]


def test_guard_allows_tuning_names_and_skips_missing_folders(tmp_path: Path) -> None:
    clean = tmp_path / "clean.py"
    clean.write_text('FAMILY = "sale"\nSPLIT = "tuning"\n', encoding="utf-8")
    assert find_held_out_mentions([tmp_path, tmp_path / "missing"]) == []
