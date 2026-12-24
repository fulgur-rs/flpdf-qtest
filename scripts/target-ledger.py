#!/usr/bin/env python3
"""Write the parity ledger for a migration-target qpdf corpus.

flpdf moves its oracle from the pinned qpdf release (vendor/) to a newer one
(vendor-<tag>/, see docs/upstream-migration.md). The newer corpus gets its own
ledger, parity/qtest-<ver>.jsonl, which verify-parity-manifest.py checks like
the pinned one. This script (re)writes that ledger from one flpdf run of the
target corpus (`QTEST_UPSTREAM=<tag> QTEST_VERIFY=0 scripts/run.sh`):

* a row the run passes is ``passing``;
* a row the run does not pass keeps the state and annotations it has in the
  existing target ledger, when that ledger has the same row (same id and
  description) in a non-passing state, so a refresh never drops triage;
* otherwise a non-passing row whose suite and description also exist in the
  pinned ledger as ``represented``, ``excluded`` or ``applicable`` inherits
  that decision (the C ABI rows, for example), taking the nearest ordinal
  when a description repeats;
* any other non-passing row is ``failing`` with an "unclassified" rationale
  and the ``--default-bead`` tracker key, to be triaged by hand.

Rows the existing ledger records as non-passing but the run now passes become
``passing``: the ledger always describes the run it was written from.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

from qtest_results import Outcome, ResultError, RunResults, parse_run

FIELDS = (
    "id",
    "suite",
    "category",
    "ordinal",
    "description",
    "state",
    "rationale",
    "owner",
    "bead",
    "replacement_ref",
)
NON_PASSING = ("failing", "blocked", "applicable", "excluded", "represented")
INHERITED = ("represented", "excluded", "applicable")
UNCLASSIFIED = "unclassified: triage against the {tag} fixture"


def _load(path: Path | None) -> list[dict]:
    if path is None or not path.exists():
        return []
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line
    ]


def build(
    run: RunResults,
    *,
    previous: list[dict],
    pinned: list[dict],
    tag: str,
    owner: str,
    default_bead: str,
) -> list[dict]:
    kept = {
        row["id"]: row
        for row in previous
        if row["state"] in NON_PASSING
    }
    inherited: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in pinned:
        if row["state"] in INHERITED:
            inherited[(row["suite"], row["description"])].append(row)

    rows: list[dict] = []
    for result in run.results:
        row = {
            "id": result.id,
            "suite": result.suite,
            "category": result.category,
            "ordinal": result.ordinal,
            "description": result.description,
            "state": "passing",
            "rationale": None,
            "owner": None,
            "bead": None,
            "replacement_ref": None,
        }
        if result.outcome is not Outcome.PASS:
            earlier = kept.get(result.id)
            candidates = inherited.get((result.suite, result.description))
            if earlier is not None and earlier["description"] == result.description:
                for field in FIELDS[5:]:
                    row[field] = earlier[field]
            elif candidates:
                source = min(
                    candidates, key=lambda r: abs(r["ordinal"] - result.ordinal)
                )
                for field in FIELDS[5:]:
                    row[field] = source[field]
            else:
                row.update(
                    state="failing",
                    rationale=UNCLASSIFIED.format(tag=tag),
                    owner=owner,
                    bead=default_bead,
                )
        rows.append(row)
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("harness_log", type=Path)
    parser.add_argument("results_xml", type=Path)
    parser.add_argument("--tag", required=True, help="target tag, e.g. v12.4.3")
    parser.add_argument(
        "--pinned-ledger",
        type=Path,
        required=True,
        help="ledger of the pinned corpus, e.g. parity/qtest-11.9.0.jsonl",
    )
    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="target ledger to write; its current rows are carried forward",
    )
    parser.add_argument("--owner", default="flpdf")
    parser.add_argument(
        "--allow-dropped-rows",
        action="store_true",
        help="write even if rows of the current ledger are missing from the run",
    )
    parser.add_argument(
        "--default-bead",
        required=True,
        help="tracker key for unclassified failing rows",
    )
    args = parser.parse_args(argv)

    try:
        run = parse_run(args.harness_log, args.results_xml)
    except ResultError as exc:
        print(f"target-ledger.py: {exc}", file=sys.stderr)
        return 2
    if run.invalid_suites:
        print(
            "target-ledger.py: run has invalid suites: "
            + ", ".join(run.invalid_suites),
            file=sys.stderr,
        )
        return 2

    previous = _load(args.output)
    if not run.results:
        print("target-ledger.py: the run has no results", file=sys.stderr)
        return 2
    # An empty or partial survey would silently drop the triage of every row
    # it did not run, and with it the baseline that catches missing tests.
    run_ids = {result.id for result in run.results}
    dropped = [row["id"] for row in previous if row["id"] not in run_ids]
    if dropped and not args.allow_dropped_rows:
        print(
            f"target-ledger.py: the run lacks {len(dropped)} row(s) of "
            f"{args.output} (first: {dropped[0]}); rerun the full corpus, or "
            "pass --allow-dropped-rows if removing them is intended",
            file=sys.stderr,
        )
        return 2

    rows = build(
        run,
        previous=previous,
        pinned=_load(args.pinned_ledger),
        tag=args.tag,
        owner=args.owner,
        default_bead=args.default_bead,
    )
    with args.output.open("w", encoding="utf-8") as out:
        for row in rows:
            out.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")))
            out.write("\n")
    counts: dict[str, int] = defaultdict(int)
    for row in rows:
        counts[row["state"]] += 1
    print(
        f"target-ledger.py: wrote {len(rows)} rows to {args.output}: "
        + ", ".join(f"{state} {n}" for state, n in sorted(counts.items()))
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
