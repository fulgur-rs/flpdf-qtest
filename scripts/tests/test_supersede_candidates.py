"""Unit tests for scripts/supersede-candidates.py and the --superseded
allowance in scripts/verify-parity-manifest.py.

Run with: python3 -m unittest scripts/tests/test_supersede_candidates.py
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

# Reuse the paired-artifact builders of the manifest verifier's tests; loading
# that module also registers qtest_results and verify_parity_manifest.
_helpers_spec = importlib.util.spec_from_file_location(
    "test_verify_parity_manifest", _HERE / "test_verify_parity_manifest.py"
)
assert _helpers_spec and _helpers_spec.loader
helpers = importlib.util.module_from_spec(_helpers_spec)
sys.modules["test_verify_parity_manifest"] = helpers
_helpers_spec.loader.exec_module(helpers)

_CANDIDATES_PATH = _HERE.parent / "supersede-candidates.py"
_candidates_spec = importlib.util.spec_from_file_location(
    "supersede_candidates", _CANDIDATES_PATH
)
assert _candidates_spec and _candidates_spec.loader
supersede = importlib.util.module_from_spec(_candidates_spec)
sys.modules["supersede_candidates"] = supersede
_candidates_spec.loader.exec_module(supersede)

verify_manifest = helpers.verify_manifest
Outcome = helpers.Outcome
_result = helpers._result
_run = helpers._run
_entry = helpers._entry
_manifest_entry = helpers._manifest_entry
_manifest_text = helpers._manifest_text
_paired_artifacts = helpers._paired_artifacts
_tmp = helpers._tmp


def _two_rows(first: Outcome, second: Outcome):
    return [
        _result("arg-parsing", 1, "required argument", first),
        _result("arg-parsing", 2, "second", second),
    ]


def _two_entries():
    return [
        _entry(),
        _entry(id="arg-parsing 2", ordinal=2, description="second"),
    ]


def _allowance(*ids: str, tag: str = "v12.3.2") -> str:
    return "".join(
        json.dumps(
            {
                "id": identity,
                "suite": "arg-parsing",
                "upstream_tag": tag,
                "baseline_outcome": "pass",
                "target_outcome": "fail",
            }
        )
        + "\n"
        for identity in ids
    )


class CandidatesTests(unittest.TestCase):
    def test_lists_only_rows_whose_outcome_changed(self) -> None:
        baseline = _run(_two_rows(Outcome.PASS, Outcome.PASS))
        target = _run(_two_rows(Outcome.PASS, Outcome.FAIL))
        manifest = [_manifest_entry(**entry) for entry in _two_entries()]

        rows, notes = supersede.candidates(baseline, target, manifest, "v12.3.2")

        self.assertEqual(
            rows,
            [
                {
                    "id": "arg-parsing 2",
                    "suite": "arg-parsing",
                    "upstream_tag": "v12.3.2",
                    "baseline_outcome": "pass",
                    "target_outcome": "fail",
                }
            ],
        )
        self.assertEqual(notes, [])

    def test_skips_rows_the_baseline_oracle_already_fails(self) -> None:
        baseline = _run(_two_rows(Outcome.FAIL, Outcome.PASS))
        target = _run(_two_rows(Outcome.PASS, Outcome.PASS))
        manifest = [_manifest_entry(**entry) for entry in _two_entries()]

        rows, notes = supersede.candidates(baseline, target, manifest, "v12.3.2")

        self.assertEqual(rows, [])
        self.assertEqual(
            notes, ["arg-parsing 1: baseline oracle outcome is 'fail'; skipped"]
        )

    def test_reports_rows_missing_from_an_oracle_run(self) -> None:
        baseline = _run(_two_rows(Outcome.PASS, Outcome.PASS))
        target = _run(_two_rows(Outcome.PASS, Outcome.PASS)[:1])
        manifest = [_manifest_entry(**entry) for entry in _two_entries()]

        rows, notes = supersede.candidates(baseline, target, manifest, "v12.3.2")

        self.assertEqual(rows, [])
        self.assertEqual(notes, ["arg-parsing 2: missing from an oracle run"])

    def test_cli_writes_jsonl_accepted_by_the_manifest_verifier(self) -> None:
        base_log, base_xml = _paired_artifacts(
            _two_rows(Outcome.PASS, Outcome.PASS)
        )
        new_log, new_xml = _paired_artifacts(_two_rows(Outcome.PASS, Outcome.FAIL))
        manifest = _tmp(_manifest_text(_two_entries()))
        output = _tmp("")
        stderr = io.StringIO()

        with contextlib.redirect_stderr(stderr):
            rc = supersede.main(
                [
                    str(base_log),
                    str(base_xml),
                    str(new_log),
                    str(new_xml),
                    str(manifest),
                    "--tag",
                    "v12.3.2",
                    "--output",
                    str(output),
                ]
            )

        self.assertEqual(rc, 0)
        self.assertIn("1 rows changed upstream in v12.3.2", stderr.getvalue())
        allowance = verify_manifest.load_superseded(output)
        self.assertEqual(allowance.tag, "v12.3.2")
        self.assertEqual(allowance.ids, frozenset({"arg-parsing 2"}))

    def test_cli_without_output_writes_stdout(self) -> None:
        log, xml = _paired_artifacts(_two_rows(Outcome.PASS, Outcome.PASS))
        new_log, new_xml = _paired_artifacts(_two_rows(Outcome.FAIL, Outcome.PASS))
        manifest = _tmp(_manifest_text(_two_entries()))
        stdout = io.StringIO()

        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(
            io.StringIO()
        ):
            rc = supersede.main(
                [
                    str(log),
                    str(xml),
                    str(new_log),
                    str(new_xml),
                    str(manifest),
                    "--tag",
                    "v12.4.3",
                ]
            )

        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(stdout.getvalue())["id"], "arg-parsing 1")

    def test_cli_writes_no_allowance_when_nothing_changed(self) -> None:
        log, xml = _paired_artifacts(_two_rows(Outcome.PASS, Outcome.PASS))
        new_log, new_xml = _paired_artifacts(_two_rows(Outcome.PASS, Outcome.PASS))
        manifest = _tmp(_manifest_text(_two_entries()))
        output = Path(tempfile.mkdtemp()) / "superseded-v12.3.2.jsonl"
        output.write_text("stale allowance\n", encoding="utf-8")
        stdout = io.StringIO()
        stderr = io.StringIO()

        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            rc = supersede.main(
                [
                    str(log),
                    str(xml),
                    str(new_log),
                    str(new_xml),
                    str(manifest),
                    "--tag",
                    "v12.3.2",
                    "--output",
                    str(output),
                ]
            )

        self.assertEqual(rc, 0)
        self.assertFalse(output.exists())
        self.assertEqual(stdout.getvalue(), "")
        self.assertIn("omit --superseded", stderr.getvalue())

    def test_cli_reports_unreadable_input_without_traceback(self) -> None:
        log, xml = _paired_artifacts(_two_rows(Outcome.PASS, Outcome.PASS))
        stderr = io.StringIO()

        with contextlib.redirect_stderr(stderr):
            rc = supersede.main(
                [
                    str(log),
                    str(xml),
                    str(log),
                    str(xml),
                    "/nonexistent/manifest.jsonl",
                    "--tag",
                    "v12.3.2",
                ]
            )

        self.assertEqual(rc, 1)
        self.assertIn("supersede-candidates:", stderr.getvalue())
        self.assertNotIn("Traceback", stderr.getvalue())


class SupersededAllowanceTests(unittest.TestCase):
    def _validate(self, outcomes, allowance_text):
        run = _run(_two_rows(*outcomes))
        superseded = verify_manifest.load_superseded(_tmp(allowance_text))
        return verify_manifest.validate_manifest(run, _two_entries(), superseded)

    def test_listed_passing_row_may_fail(self) -> None:
        validation = self._validate(
            (Outcome.PASS, Outcome.FAIL), _allowance("arg-parsing 2")
        )

        self.assertEqual(validation.errors, ())
        self.assertEqual(validation.superseded, ("arg-parsing 2",))
        self.assertEqual(validation.superseded_tag, "v12.3.2")

    def test_unlisted_passing_row_failing_is_still_an_error(self) -> None:
        validation = self._validate(
            (Outcome.FAIL, Outcome.PASS), _allowance("arg-parsing 2")
        )

        self.assertEqual(
            validation.errors,
            ("arg-parsing 1: passing entry has stale outcome 'fail'",),
        )
        self.assertEqual(validation.superseded, ())

    def test_listed_row_that_still_passes_is_not_counted(self) -> None:
        validation = self._validate(
            (Outcome.PASS, Outcome.PASS), _allowance("arg-parsing 2")
        )

        self.assertEqual(validation.errors, ())
        self.assertEqual(validation.superseded, ())

    def test_unknown_allowance_id_is_an_error(self) -> None:
        validation = self._validate(
            (Outcome.PASS, Outcome.PASS), _allowance("arg-parsing 9")
        )

        self.assertEqual(
            validation.errors,
            ("superseded allowance names unknown manifest id 'arg-parsing 9'",),
        )

    def test_loader_rejects_malformed_lists(self) -> None:
        bad = {
            "blank line": _allowance("arg-parsing 1") + "\n",
            "invalid JSON": "{\n",
            "fields must be": json.dumps({"id": "arg-parsing 1"}) + "\n",
            "every field must be a string": json.dumps(
                {
                    "id": "arg-parsing 1",
                    "suite": "arg-parsing",
                    "upstream_tag": "v12.3.2",
                    "baseline_outcome": "pass",
                    "target_outcome": 1,
                }
            )
            + "\n",
            "duplicate id": _allowance("arg-parsing 1", "arg-parsing 1"),
            "duplicate JSON key": '{"id": "a", "id": "b"}\n',
            "mixes upstream tags": _allowance("arg-parsing 1")
            + _allowance("arg-parsing 2", tag="v12.4.3"),
            "allowance list is empty": "",
        }
        for message, text in bad.items():
            with self.subTest(message=message):
                with self.assertRaisesRegex(ValueError, message):
                    verify_manifest.load_superseded(_tmp(text))

    def test_summary_and_metrics_report_the_allowance(self) -> None:
        run = _run(_two_rows(Outcome.PASS, Outcome.FAIL))
        superseded = verify_manifest.load_superseded(
            _tmp(_allowance("arg-parsing 2"))
        )
        validation = verify_manifest.validate_manifest(
            run, _two_entries(), superseded
        )

        summary = verify_manifest.render_summary(run, validation)
        headline = verify_manifest.render_summary(
            run, validation, include_details=False
        )
        record = verify_manifest.build_metrics(
            run, validation, commit="c", timestamp="t"
        )

        self.assertIn("## Superseded by v12.3.2", summary)
        self.assertIn("- arg-parsing 2", summary)
        self.assertNotIn("- arg-parsing 2", headline)
        self.assertIn("**Verdict: OK**", summary)
        self.assertEqual(record["superseded_tag"], "v12.3.2")
        self.assertEqual(record["superseded_failing"], 1)

    def test_metrics_without_allowance_keep_their_schema(self) -> None:
        run = _run(_two_rows(Outcome.PASS, Outcome.PASS))
        validation = verify_manifest.validate_manifest(run, _two_entries())

        record = verify_manifest.build_metrics(
            run, validation, commit="c", timestamp="t"
        )

        self.assertNotIn("superseded_tag", record)
        self.assertNotIn("superseded_failing", record)

    def test_cli_flag_turns_a_superseded_failure_green(self) -> None:
        log, xml = _paired_artifacts(_two_rows(Outcome.PASS, Outcome.FAIL))
        manifest = _tmp(_manifest_text(_two_entries()))
        allowance = _tmp(_allowance("arg-parsing 2"))

        with contextlib.redirect_stdout(io.StringIO()):
            without = verify_manifest.main([str(log), str(xml), str(manifest)])
            with_flag = verify_manifest.main(
                [str(log), str(xml), str(manifest), "--superseded", str(allowance)]
            )

        self.assertEqual(without, 1)
        self.assertEqual(with_flag, 0)

    def test_cli_rejects_a_malformed_allowance_file(self) -> None:
        log, xml = _paired_artifacts(_two_rows(Outcome.PASS, Outcome.PASS))
        manifest = _tmp(_manifest_text(_two_entries()))
        stderr = io.StringIO()

        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(
            stderr
        ):
            rc = verify_manifest.main(
                [str(log), str(xml), str(manifest), "--superseded", str(_tmp(""))]
            )

        self.assertEqual(rc, 1)
        self.assertIn("allowance list is empty", stderr.getvalue())


class CommittedAllowanceTests(unittest.TestCase):
    """The committed parity/superseded-*.jsonl files stay loadable and only
    name rows that exist in the 11.9.0 manifest."""

    def test_committed_allowances_match_the_manifest(self) -> None:
        parity = _HERE.parent.parent / "parity"
        manifest_ids = {
            entry.id
            for entry in verify_manifest.load_manifest(parity / "qtest-11.9.0.jsonl")
        }
        files = sorted(parity.glob("superseded-*.jsonl"))
        self.assertTrue(files)
        for path in files:
            with self.subTest(path=path.name):
                allowance = verify_manifest.load_superseded(path)
                self.assertEqual(path.name, f"superseded-{allowance.tag}.jsonl")
                self.assertLessEqual(allowance.ids, manifest_ids)


if __name__ == "__main__":
    unittest.main()
