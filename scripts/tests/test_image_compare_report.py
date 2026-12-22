"""Unit tests for scripts/image-compare-report.py."""

from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

_HERE = Path(__file__).resolve().parent
_QTEST_RESULTS_PATH = _HERE.parent / "qtest_results.py"
_REPORT_PATH = _HERE.parent / "image-compare-report.py"

_qtest_spec = importlib.util.spec_from_file_location(
    "qtest_results", _QTEST_RESULTS_PATH
)
assert _qtest_spec and _qtest_spec.loader
qtest_results = importlib.util.module_from_spec(_qtest_spec)
sys.modules["qtest_results"] = qtest_results
_qtest_spec.loader.exec_module(qtest_results)

_report_spec = importlib.util.spec_from_file_location(
    "image_compare_report", _REPORT_PATH
)
assert _report_spec and _report_spec.loader
image_compare_report = importlib.util.module_from_spec(_report_spec)
sys.modules["image_compare_report"] = image_compare_report
_report_spec.loader.exec_module(image_compare_report)

Outcome = qtest_results.Outcome


def _result(suite: str, ordinal: int, description: str, outcome: Outcome):
    return qtest_results.Result(
        suite=suite,
        category=suite,
        ordinal=ordinal,
        description=description,
        outcome=outcome,
    )


def _run(*results, invalid_suites=()):
    summary = qtest_results.Summary(
        total=len(results), passes=0, failures=0,
        unexpected_passes=0, expected_failures=0,
    )
    return qtest_results.RunResults(
        results=tuple(results), summary=summary, invalid_suites=tuple(invalid_suites)
    )


class ImageCompareReportTest(unittest.TestCase):
    def _report(self, run):
        with mock.patch.object(image_compare_report, "parse_run", return_value=run):
            return image_compare_report.build_report(
                Path("log"), Path("xml"), frozenset({"object-stream", "cp"})
            )

    def test_all_image_rows_passing_is_ok(self) -> None:
        report, ok = self._report(
            _run(
                _result("split-pages", 1, "split pages", Outcome.PASS),
                _result("split-pages", 2, "convert original file to image", Outcome.PASS),
                _result("split-pages", 3, "get cached new file image", Outcome.PASS),
                _result("split-pages", 4, "compare images", Outcome.PASS),
            )
        )
        self.assertTrue(ok)
        self.assertIn("- Image rows: **3** in **1** calls", report)
        self.assertIn("| split-pages | 1 | 0 | 0 |", report)
        self.assertIn("**Verdict: OK**", report)

    def test_a_failed_image_row_fails_and_is_listed(self) -> None:
        report, ok = self._report(
            _run(
                _result("object-stream", 5, "get cached original file image", Outcome.PASS),
                _result("object-stream", 6, "convert new file to image", Outcome.PASS),
                _result("object-stream", 7, "compare images", Outcome.FAIL),
                _result("object-stream", 8, "check output", Outcome.FAIL),
            )
        )
        self.assertFalse(ok)
        self.assertIn("- Judged calls: **1**, failed rows: **1**", report)
        self.assertIn("**1**", report.split("Other failed rows")[1].splitlines()[0])
        self.assertIn("`object-stream 7` (object-stream): compare images", report)
        self.assertIn("**Verdict: FAIL**", report)

    def test_no_image_rows_fails(self) -> None:
        report, ok = self._report(_run(_result("x", 1, "check output", Outcome.PASS)))
        self.assertFalse(ok)
        self.assertIn("No image comparison was judged", report)

    def test_unrenderable_original_is_listed_but_not_judged(self) -> None:
        report, ok = self._report(
            _run(
                _result("cp", 1, "convert original file to image", Outcome.FAIL),
                _result("cp", 2, "get cached new file image", Outcome.PASS),
                _result("cp", 3, "compare images", Outcome.FAIL),
                _result("cp", 4, "get cached original file image", Outcome.PASS),
                _result("cp", 5, "convert new file to image", Outcome.PASS),
                _result("cp", 6, "compare images", Outcome.PASS),
            )
        )
        self.assertTrue(ok)
        self.assertIn("(ghostscript cannot render the original input): **1**", report)
        self.assertIn("| cp | 1 | 0 | 1 |", report)
        self.assertIn("- `cp 1` (cp)", report)

    def test_an_aborted_suite_fails_the_verdict(self) -> None:
        report, ok = self._report(
            _run(
                _result("cp", 1, "get cached original file image", Outcome.PASS),
                _result("cp", 2, "get cached new file image", Outcome.PASS),
                _result("cp", 3, "compare images", Outcome.PASS),
                invalid_suites=("object-stream", "completion"),
            )
        )
        self.assertFalse(ok)
        self.assertIn("## Aborted suites with image comparisons", report)
        self.assertIn("- `object-stream`", report)
        self.assertNotIn("completion", report)
        self.assertIn("**Verdict: FAIL**", report)

    def test_aborted_suite_without_image_calls_is_ignored(self) -> None:
        report, ok = self._report(
            _run(
                _result("cp", 1, "get cached original file image", Outcome.PASS),
                _result("cp", 2, "get cached new file image", Outcome.PASS),
                _result("cp", 3, "compare images", Outcome.PASS),
                invalid_suites=("completion",),
            )
        )
        self.assertTrue(ok)

    def test_vendored_image_suites_are_discovered(self) -> None:
        suites = image_compare_report.suites_with_images()
        self.assertIn("object-stream", suites)
        self.assertIn("content-preservation", suites)
        self.assertNotIn("completion", suites)

    def test_failed_cache_copy_of_the_original_stays_judged(self) -> None:
        report, ok = self._report(
            _run(
                _result("cp", 1, "get cached original file image", Outcome.FAIL),
                _result("cp", 2, "get cached new file image", Outcome.PASS),
                _result("cp", 3, "compare images", Outcome.FAIL),
            )
        )
        self.assertFalse(ok)
        self.assertIn("- Judged calls: **1**, failed rows: **2**", report)
        self.assertIn("(ghostscript cannot render the original input): **0**", report)

    def test_only_unrenderable_calls_fail(self) -> None:
        report, ok = self._report(
            _run(_result("cp", 1, "convert original file to image", Outcome.FAIL))
        )
        self.assertFalse(ok)
        self.assertIn("**Verdict: FAIL**", report)

    def test_main_writes_summaries_and_sets_status(self) -> None:
        run = _run(_result("s", 1, "compare images", Outcome.PASS))
        with tempfile.TemporaryDirectory() as tmp:
            summary = Path(tmp) / "summary.md"
            step = Path(tmp) / "step.md"
            step.write_text("earlier\n", encoding="utf-8")
            with mock.patch.object(
                image_compare_report, "parse_run", return_value=run
            ), mock.patch.object(
                image_compare_report, "suites_with_images", return_value=frozenset()
            ), mock.patch("sys.stdout"):
                status = image_compare_report.main(
                    ["log", "xml", "--summary", str(summary), "--step-summary", str(step)]
                )
            self.assertEqual(status, 0)
            self.assertIn("**Verdict: OK**", summary.read_text(encoding="utf-8"))
            self.assertTrue(step.read_text(encoding="utf-8").startswith("earlier\n"))


if __name__ == "__main__":
    unittest.main()
