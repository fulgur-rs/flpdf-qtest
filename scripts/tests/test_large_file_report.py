"""Unit tests for scripts/large-file-report.py."""

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_qtest_spec = importlib.util.spec_from_file_location(
    "qtest_results", _HERE.parent / "qtest_results.py"
)
assert _qtest_spec and _qtest_spec.loader
qtest_results = importlib.util.module_from_spec(_qtest_spec)
sys.modules["qtest_results"] = qtest_results
_qtest_spec.loader.exec_module(qtest_results)

_spec = importlib.util.spec_from_file_location(
    "large_file_report", _HERE.parent / "large-file-report.py"
)
assert _spec and _spec.loader
report = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(report)

Outcome = qtest_results.Outcome


def _rows(count: int, failing: int | None = None, suite: str = "large-file"):
    return [
        qtest_results.Result(
            suite=suite,
            category=suite,
            ordinal=n,
            description=f"row {n}",
            outcome=Outcome.FAIL if n == failing else Outcome.PASS,
        )
        for n in range(1, count + 1)
    ]


class JudgeTests(unittest.TestCase):
    def test_all_42_rows_passing_is_ok(self) -> None:
        ok, lines = report.judge(_rows(42) + _rows(3, suite="other"))
        self.assertTrue(ok)
        self.assertEqual(lines[-1], "verdict: OK")

    def test_small_file_only_run_fails(self) -> None:
        ok, lines = report.judge(_rows(21))
        self.assertFalse(ok)
        self.assertIn("large-file rows: 21 (expected 42)", lines)

    def test_a_failing_row_fails(self) -> None:
        ok, lines = report.judge(_rows(42, failing=30))
        self.assertFalse(ok)
        self.assertIn("FAILED large-file 30: row 30", lines)


if __name__ == "__main__":
    unittest.main()
