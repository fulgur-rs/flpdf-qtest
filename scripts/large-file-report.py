#!/usr/bin/env python3
"""Judge the large-file rows of a survey run with real large files enabled.

qpdf's ``large-file.test`` runs its 21 checks once on small files, and a
second time on files over 4 GiB when ``QPDF_LARGE_FILE_TEST_PATH`` is set
(``vendor/qpdf-qtest/large-file.test``). The second pass adds rows 22-42 that
the parity manifest does not hold, so such a run is judged on its own terms:
every ``large-file`` row must pass, and there must be exactly 42 of them.

Usage:
    large-file-report.py <harness.log> <qtest-results.xml>
        [--step-summary <path>]

Exit status: 0 when all 42 large-file rows passed, 1 otherwise.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from qtest_results import Outcome, parse_run

SUITE = "large-file"
# qpdf's `$n_tests = $nlarge * 21` with `$nlarge = 2`.
EXPECTED_ROWS = 42


def judge(results) -> tuple[bool, list[str]]:
    rows = [r for r in results if r.category == SUITE]
    failed = [r for r in rows if r.outcome is not Outcome.PASS]
    lines = [f"large-file rows: {len(rows)} (expected {EXPECTED_ROWS})"]
    lines += [f"FAILED {r.category} {r.ordinal}: {r.description}" for r in failed]
    ok = len(rows) == EXPECTED_ROWS and not failed
    lines.append("verdict: OK" if ok else "verdict: FAIL")
    return ok, lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("log", type=Path)
    parser.add_argument("xml", type=Path)
    parser.add_argument("--step-summary", type=Path)
    args = parser.parse_args(argv)
    ok, lines = judge(parse_run(args.log, args.xml).results)
    text = "\n".join(lines) + "\n"
    sys.stdout.write(text)
    if args.step_summary:
        with args.step_summary.open("a", encoding="utf-8") as summary:
            summary.write("## Large-file qtest\n\n```\n" + text + "```\n")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
