#!/usr/bin/env python3
"""List parity-manifest rows that a newer qpdf release changed on purpose.

Feed it two oracle runs of the vendored corpus (see oracle-survey.sh): one
against the qpdf release the corpus is pinned to (the baseline) and one
against a newer release (the target). A manifest row whose outcome differs
between the two runs is a row upstream itself no longer satisfies, so flpdf
may stop satisfying it while it moves to the newer release. The output is a
JSONL allowance list that verify-parity-manifest.py accepts via --superseded.

Rows that already fail in the baseline are reported on stderr and left out:
the oracle cannot say anything about them.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

from qtest_results import Outcome, ResultError, RunResults, parse_run

_HERE = Path(__file__).resolve().parent


def _load_manifest_module():
    name = "verify_parity_manifest"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(
        name, _HERE / "verify-parity-manifest.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _by_id(run: RunResults) -> dict[str, Outcome]:
    return {result.id: result.outcome for result in run.results}


def candidates(
    baseline: RunResults,
    target: RunResults,
    manifest: list,
    tag: str,
) -> tuple[list[dict[str, str]], list[str]]:
    """Return (allowance rows in manifest order, notes for stderr)."""
    base = _by_id(baseline)
    new = _by_id(target)
    rows: list[dict[str, str]] = []
    notes: list[str] = []
    for entry in manifest:
        before = base.get(entry.id)
        after = new.get(entry.id)
        if before is None or after is None:
            notes.append(f"{entry.id}: missing from an oracle run")
            continue
        if before not in (Outcome.PASS, Outcome.EXPECTED_FAIL):
            notes.append(
                f"{entry.id}: baseline oracle outcome is {before.value!r}; skipped"
            )
            continue
        if after == before:
            continue
        rows.append(
            {
                "id": entry.id,
                "suite": entry.suite,
                "upstream_tag": tag,
                "baseline_outcome": before.value,
                "target_outcome": after.value,
            }
        )
    return rows, notes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline_log", type=Path)
    parser.add_argument("baseline_xml", type=Path)
    parser.add_argument("target_log", type=Path)
    parser.add_argument("target_xml", type=Path)
    parser.add_argument("manifest", type=Path, help="parity JSONL manifest")
    parser.add_argument(
        "--tag", required=True, help="upstream tag of the target run, e.g. v12.3.2"
    )
    parser.add_argument(
        "--output", type=Path, default=None, help="write JSONL here (default stdout)"
    )
    args = parser.parse_args(argv)

    module = _load_manifest_module()
    try:
        baseline = parse_run(args.baseline_log, args.baseline_xml)
        target = parse_run(args.target_log, args.target_xml)
        if not baseline.results or not target.results:
            raise ResultError("no authoritative subtest results")
        manifest = module.load_manifest(args.manifest)
    except (ResultError, OSError, ValueError) as exc:
        print(f"supersede-candidates: {exc}", file=sys.stderr)
        return 1

    rows, notes = candidates(baseline, target, manifest, args.tag)
    for note in notes:
        print(f"supersede-candidates: {note}", file=sys.stderr)
    if not rows:
        # An empty allowance is rejected by verify-parity-manifest.py, so write
        # nothing and tell the caller to omit --superseded instead. Remove an
        # earlier allowance at --output so it cannot keep stale exemptions.
        if args.output:
            args.output.unlink(missing_ok=True)
        print(
            f"supersede-candidates: no rows changed upstream in {args.tag}; "
            "no allowance written, omit --superseded",
            file=sys.stderr,
        )
        return 0
    text = "".join(json.dumps(row) + "\n" for row in rows)
    if args.output:
        args.output.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    print(
        f"supersede-candidates: {len(rows)} rows changed upstream in {args.tag}",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
