"""Usability targets (M5-T12): the facilitator script is deterministic and its targets are real.

The script generates synthetic set A (fictional names, checksum-failing tax codes) into a
temporary folder and prints the five tasks. The tests read the same truth sidecars back and
check every target against them.
"""

from __future__ import annotations

import ast
import importlib.util
import re
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

from docsearch_testkit.truth import iter_truth

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "usability_targets.py"
SEED = 1
EXPECTED_LINES = 5


def _load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("usability_targets", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses looks the module up while it is executed
    spec.loader.exec_module(module)
    return module


TARGETS = _load_script()


def _run_script(work: Path) -> subprocess.CompletedProcess[bytes]:
    command = [
        sys.executable,
        str(SCRIPT),
        "--seed",
        str(SEED),
        "--work",
        str(work),
        "--python",
        sys.executable,
    ]
    return subprocess.run(command, cwd=ROOT, check=False, capture_output=True)


@pytest.fixture(scope="module")
def generated(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, bytes]:
    work = tmp_path_factory.mktemp("usability")
    completed = _run_script(work)
    assert completed.returncode == 0, completed.stderr.decode("utf-8", "replace")
    return work, completed.stdout


def _pattern(value: str) -> re.Pattern[str]:
    return re.compile(r"(?<!\w)" + re.escape(value) + r"(?!\w)")


def test_script_prints_five_task_lines(generated: tuple[Path, bytes]) -> None:
    _, stdout = generated
    lines = stdout.decode("utf-8").splitlines()
    assert len(lines) == EXPECTED_LINES
    assert [line.split(" ", 1)[0] for line in lines] == ["1", "2", "3", "4", "5"]


def test_same_seed_gives_same_targets_on_a_fresh_generation(
    generated: tuple[Path, bytes], tmp_path: Path
) -> None:
    _, first = generated
    second = _run_script(tmp_path / "again")
    assert second.returncode == 0
    assert second.stdout == first


def test_every_target_exists_in_the_generated_truth(generated: tuple[Path, bytes]) -> None:
    work, _ = generated
    set_dir = work / f"seed-{SEED}-n60"
    pages = {
        (truth.file, unit.number): unit.text
        for _, truth in iter_truth(set_dir)
        for unit in truth.units
    }
    targets = TARGETS.select_targets(TARGETS.load_units(set_dir))
    assert len(targets) == EXPECTED_LINES
    for target in targets:
        text = pages[(target.file, target.page)]
        assert _pattern(target.query).search(text), f"task {target.task} query not on its page"


def test_single_page_queries_are_unambiguous(generated: tuple[Path, bytes]) -> None:
    work, _ = generated
    units = TARGETS.load_units(work / f"seed-{SEED}-n60")
    targets = TARGETS.select_targets(units)
    for target in targets:
        if target.task == 2:
            continue
        hits = [unit for unit in units if _pattern(target.query).search(unit.text)]
        assert len(hits) == 1, f"task {target.task} query occurs on {len(hits)} pages"


def test_each_task_uses_a_different_file(generated: tuple[Path, bytes]) -> None:
    work, _ = generated
    targets = TARGETS.select_targets(TARGETS.load_units(work / f"seed-{SEED}-n60"))
    files = [target.file for target in targets]
    assert len(set(files)) == EXPECTED_LINES


def test_selection_fails_when_the_set_has_no_invoice() -> None:
    units = [TARGETS.Unit(file="a.pdf", number=1, text="Bên B: Công ty Thử Nghiệm")]
    with pytest.raises(LookupError):
        TARGETS.select_targets(units)


def test_script_uses_only_the_standard_library() -> None:
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            imported.add(node.module.split(".")[0])
    assert imported <= set(sys.stdlib_module_names)


def test_output_has_no_email_or_personal_path(generated: tuple[Path, bytes]) -> None:
    _, stdout = generated
    text = stdout.decode("utf-8")
    assert not re.search(r"@", text)
    assert not re.search(r"[A-Za-z]:\\Users\\", text)
