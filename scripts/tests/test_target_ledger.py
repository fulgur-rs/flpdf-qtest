"""Unit tests for scripts/target-ledger.py.

Run with: python3 -m unittest scripts/tests/test_target_ledger.py
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

_HERE = Path(__file__).resolve().parent

_helpers_spec = importlib.util.spec_from_file_location(
    "test_verify_parity_manifest", _HERE / "test_verify_parity_manifest.py"
)
assert _helpers_spec and _helpers_spec.loader
helpers = importlib.util.module_from_spec(_helpers_spec)
sys.modules["test_verify_parity_manifest"] = helpers
_helpers_spec.loader.exec_module(helpers)

_spec = importlib.util.spec_from_file_location(
    "target_ledger", _HERE.parent / "target-ledger.py"
)
assert _spec and _spec.loader
target_ledger = importlib.util.module_from_spec(_spec)
sys.modules["target_ledger"] = target_ledger
_spec.loader.exec_module(target_ledger)

Outcome = helpers.Outcome
_result = helpers._result
_run = helpers._run
_entry = helpers._entry
_manifest_text = helpers._manifest_text
_paired_artifacts = helpers._paired_artifacts
verify_manifest = helpers.verify_manifest


def _build(results, *, previous=(), pinned=()):
    return target_ledger.build(
        _run(results),
        previous=list(previous),
        pinned=list(pinned),
        tag="v12.4.3",
        owner="flpdf",
        default_bead="FLPDF-61",
    )


class BuildTest(unittest.TestCase):
    def test_a_passing_row_is_passing_whatever_it_was_before(self) -> None:
        previous = [
            _entry(
                state="failing",
                rationale="Phase 2f",
                owner="flpdf",
                bead="FLPDF-66",
            )
        ]
        rows = _build(
            [_result("arg-parsing", 1, "required argument", Outcome.PASS)],
            previous=previous,
        )

        self.assertEqual(rows, [_entry()])

    def test_an_unknown_failure_is_unclassified_failing(self) -> None:
        rows = _build([_result("global", 1, "new row", Outcome.FAIL)])

        self.assertEqual(rows[0]["state"], "failing")
        self.assertEqual(
            rows[0]["rationale"],
            "unclassified: triage against the v12.4.3 fixture",
        )
        self.assertEqual(rows[0]["owner"], "flpdf")
        self.assertEqual(rows[0]["bead"], "FLPDF-61")

    def test_triage_of_the_same_row_is_carried_forward(self) -> None:
        previous = [
            _entry(
                state="failing",
                rationale="Phase 2f: row added after 11.9.0",
                owner="flpdf",
                bead="FLPDF-66",
            )
        ]
        rows = _build(
            [_result("arg-parsing", 1, "required argument", Outcome.FAIL)],
            previous=previous,
        )

        self.assertEqual(rows[0]["rationale"], "Phase 2f: row added after 11.9.0")
        self.assertEqual(rows[0]["bead"], "FLPDF-66")

    def test_triage_is_not_carried_onto_a_different_description(self) -> None:
        previous = [
            _entry(
                state="failing",
                rationale="Phase 2f",
                owner="flpdf",
                bead="FLPDF-66",
            )
        ]
        rows = _build(
            [_result("arg-parsing", 1, "renumbered row", Outcome.FAIL)],
            previous=previous,
        )

        self.assertTrue(rows[0]["rationale"].startswith("unclassified"))

    def test_pinned_decisions_are_inherited_by_nearest_ordinal(self) -> None:
        pinned = [
            _entry(
                id="c-api 3",
                suite="c-api",
                category="c-api",
                ordinal=3,
                description="check",
                state="represented",
                rationale="near",
                replacement_ref="rust-test:a:b:near",
            ),
            _entry(
                id="c-api 9",
                suite="c-api",
                category="c-api",
                ordinal=9,
                description="check",
                state="excluded",
                rationale="far",
                replacement_ref="bead:flpdf-x",
            ),
            _entry(
                id="c-api 4",
                suite="c-api",
                category="c-api",
                ordinal=4,
                description="check",
                state="passing",
            ),
        ]
        rows = _build(
            [_result("c-api", 4, "check", Outcome.FAIL)], pinned=pinned
        )

        self.assertEqual(rows[0]["state"], "represented")
        self.assertEqual(rows[0]["rationale"], "near")
        self.assertEqual(rows[0]["replacement_ref"], "rust-test:a:b:near")

    def test_pinned_failing_rows_are_not_inherited(self) -> None:
        pinned = [
            _entry(
                state="failing",
                rationale="11.9.0 gap",
                owner="someone",
                bead="flpdf-x",
            )
        ]
        rows = _build(
            [_result("arg-parsing", 1, "required argument", Outcome.FAIL)],
            pinned=pinned,
        )

        self.assertTrue(rows[0]["rationale"].startswith("unclassified"))

    def test_an_expected_failure_is_not_passing(self) -> None:
        rows = _build(
            [_result("xref-errors", 7, "extra text", Outcome.EXPECTED_FAIL)]
        )

        self.assertEqual(rows[0]["state"], "failing")


class MainTest(unittest.TestCase):
    def test_writes_a_ledger_the_verifier_accepts_and_refreshes_it(self) -> None:
        results = [
            _result("arg-parsing", 1, "required argument", Outcome.PASS),
            _result("global", 1, "new row", Outcome.FAIL),
        ]
        log, xml = _paired_artifacts(results)
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "qtest-12.4.3.jsonl"
            pinned = Path(tmp) / "qtest-11.9.0.jsonl"
            pinned.write_text(_manifest_text([_entry()]), encoding="utf-8")
            argv = [
                str(log),
                str(xml),
                "--tag",
                "v12.4.3",
                "--pinned-ledger",
                str(pinned),
                "--output",
                str(output),
                "--default-bead",
                "FLPDF-61",
            ]
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(target_ledger.main(argv), 0)
            first = output.read_text(encoding="utf-8")

            validation = verify_manifest.validate_manifest(
                _run(results), verify_manifest.load_manifest(output)
            )
            self.assertEqual(validation.errors, ())

            rows = [json.loads(line) for line in first.splitlines()]
            rows[1]["rationale"] = "Phase 2f: row added after 11.9.0"
            rows[1]["bead"] = "FLPDF-66"
            output.write_text(_manifest_text(rows), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(target_ledger.main(argv), 0)
            refreshed = [
                json.loads(line)
                for line in output.read_text(encoding="utf-8").splitlines()
            ]

        self.assertEqual(refreshed, rows)

    def _argv(self, tmp: str, results, *extra: str) -> tuple[list[str], Path]:
        log, xml = _paired_artifacts(results)
        output = Path(tmp) / "qtest-12.4.3.jsonl"
        pinned = Path(tmp) / "qtest-11.9.0.jsonl"
        pinned.write_text(_manifest_text([_entry()]), encoding="utf-8")
        argv = [
            str(log),
            str(xml),
            "--tag",
            "v12.4.3",
            "--pinned-ledger",
            str(pinned),
            "--output",
            str(output),
            "--default-bead",
            "FLPDF-61",
            *extra,
        ]
        return argv, output

    def test_a_partial_run_does_not_drop_ledger_rows(self) -> None:
        full = [
            _result("arg-parsing", 1, "required argument", Outcome.PASS),
            _result("global", 1, "new row", Outcome.FAIL),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            argv, output = self._argv(tmp, full)
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(target_ledger.main(argv), 0)
            before = output.read_text(encoding="utf-8")

            argv, _ = self._argv(tmp, full[:1])
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                self.assertEqual(target_ledger.main(argv), 2)
            self.assertIn("lacks 1 row(s)", stderr.getvalue())
            self.assertEqual(output.read_text(encoding="utf-8"), before)

            argv, _ = self._argv(tmp, full[:1], "--allow-dropped-rows")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(target_ledger.main(argv), 0)
            self.assertEqual(
                len(output.read_text(encoding="utf-8").splitlines()), 1
            )

    def test_an_empty_run_is_an_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            argv, output = self._argv(tmp, [], "--allow-dropped-rows")
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                self.assertEqual(target_ledger.main(argv), 2)
            self.assertIn("no results", stderr.getvalue())
            self.assertFalse(output.exists())

    def test_an_unreadable_run_is_an_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "missing"
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                code = target_ledger.main(
                    [
                        str(missing),
                        str(missing),
                        "--tag",
                        "v12.4.3",
                        "--pinned-ledger",
                        str(missing),
                        "--output",
                        str(Path(tmp) / "out.jsonl"),
                        "--default-bead",
                        "FLPDF-61",
                    ]
                )

        self.assertEqual(code, 2)
        self.assertIn("target-ledger.py:", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
