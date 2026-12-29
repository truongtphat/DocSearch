"""Run times of the test files: estimate, report and store."""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import check_times as ct  # noqa: E402 - the script lives in ../scripts, not in a package


def test_an_unknown_file_is_estimated_from_its_size() -> None:
    assert ct.weigh([("a", 10), ("b", 30)], {"a": 100}) == [("a", 101), ("b", 301)]
    assert ct.weigh([("a", 10)], {}) == [("a", 11)]


def test_file_times_add_up_the_tests_of_a_file() -> None:
    report = (
        '<testsuites><testsuite><testcase file="tests\\a.py" time="0.5"/>'
        '<testcase file="tests/a.py" time="1.25"/></testsuite></testsuites>'
    )
    assert ct.file_times(report) == {"tests/a.py": 1750}


def test_times_survive_a_round_trip_and_a_broken_store_is_empty(tmp_path: Path) -> None:
    store = tmp_path / "cache" / "times.json"
    assert ct.read_times(store, "used") == {}
    ct.save_times(store, {"tests": {"a": 1}}, {"tests": {"a": 2}})
    assert ct.read_times(store, "used") == {"tests": {"a": 1}}
    assert ct.read_times(store, "measured") == {"tests": {"a": 2}}
    store.write_text("{", encoding="utf-8")
    assert ct.read_times(store, "measured") == {}
