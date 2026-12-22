#!/usr/bin/env python3
"""Report the image-comparison rows of a survey run with compare_pdfs enabled.

qpdf's qtest helper ``compare_pdfs`` (vendor/qpdf-qtest/qpdf_test_helpers.pm)
only runs when ``QPDF_TEST_COMPARE_IMAGES=1``. It renders the input and the
output PDF with ghostscript and compares the TIFFs with tiffcmp, adding three
rows per call. Those rows shift the ordinals of every later row in their
suite, so a run with images enabled cannot be checked against the parity
manifest. This script judges such a run on its own terms instead:

* every image row (the five descriptions ``compare_pdfs`` can emit) must pass,
  except a call whose *original* input ghostscript cannot render: that row
  and the rest of its call say nothing about flpdf (the same input fails
  under qpdf too), so they are listed but not judged;
* other rows are counted and reported, but not judged here, because the
  ordinary survey already gates them against the manifest.

Usage:
    image-compare-report.py <harness.log> <qtest-results.xml>
        [--summary <path>] [--step-summary <path>]

Exit status: 0 when every judged image row passed and at least one call was
judged and no suite that calls compare_pdfs aborted, 1 otherwise.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

from qtest_results import parse_run

ORIGINAL_DESCRIPTIONS = frozenset(
    {"get cached original file image", "convert original file to image"}
)

# The runtest descriptions in qpdf_test_helpers.pm's compare_pdfs.
IMAGE_DESCRIPTIONS = frozenset(
    {
        "get cached original file image",
        "convert original file to image",
        "get cached new file image",
        "convert new file to image",
        "compare images",
    }
)


def _split_calls(image):
    """Group image rows into compare_pdfs calls: each starts with an
    original-file row and runs until the next one in the same suite."""
    calls = []
    for r in sorted(image, key=lambda r: (r.suite, r.ordinal)):
        if r.description in ORIGINAL_DESCRIPTIONS or not calls or calls[-1][0].suite != r.suite:
            calls.append([r])
        else:
            calls[-1].append(r)
    return calls


_VENDOR = Path(__file__).resolve().parent.parent / "vendor"


def suites_with_images(vendor: Path = _VENDOR) -> frozenset[str]:
    """Suites whose .test file calls compare_pdfs, so they can emit image rows."""
    return frozenset(
        path.stem
        for path in vendor.glob("*/*.test")
        if "compare_pdfs" in path.read_text(encoding="utf-8", errors="replace")
    )


def build_report(
    log_path: Path, xml_path: Path, image_suites: frozenset[str] | None = None
) -> tuple[str, bool]:
    if image_suites is None:
        image_suites = suites_with_images()
    run = parse_run(log_path, xml_path)
    image = [r for r in run.results if r.description in IMAGE_DESCRIPTIONS]
    calls = _split_calls(image)
    # Only a failed gs conversion of the original says nothing about flpdf;
    # "get cached original file image" is a plain copy and stays judged.
    unrenderable = [
        c
        for c in calls
        if not c[0].passed and c[0].description == "convert original file to image"
    ]
    judged = [c for c in calls if c not in unrenderable]
    failed = [r for c in judged for r in c if not r.passed]
    per_suite = Counter(c[0].suite for c in judged)
    failed_per_suite = Counter(r.suite for r in failed)
    skipped_per_suite = Counter(c[0].suite for c in unrenderable)
    other_failures = sum(
        1
        for r in run.results
        if r.description not in IMAGE_DESCRIPTIONS
        and r.outcome.value == "fail"
    )

    lines = ["# Image comparison (compare_pdfs)", ""]
    lines.append(f"- Image rows: **{len(image)}** in **{len(calls)}** calls")
    lines.append(f"- Judged calls: **{len(judged)}**, failed rows: **{len(failed)}**")
    lines.append(
        f"- Calls not judged (ghostscript cannot render the original input): "
        f"**{len(unrenderable)}**"
    )
    lines.append(
        f"- Other failed rows (judged by the ordinary survey, not here): "
        f"**{other_failures}**"
    )
    lines.append("")
    suites = sorted(set(per_suite) | set(skipped_per_suite))
    if suites:
        lines.append("| Suite | Judged calls | Failed rows | Not judged |")
        lines.append("| --- | --- | --- | --- |")
        for suite in suites:
            lines.append(
                f"| {suite} | {per_suite[suite]} | {failed_per_suite[suite]} "
                f"| {skipped_per_suite[suite]} |"
            )
        lines.append("")
    if failed:
        lines.append("## Failed image rows")
        lines.append("")
        for r in failed:
            lines.append(f"- `{r.id}` ({r.suite}): {r.description}")
        lines.append("")
    if unrenderable:
        lines.append("## Not judged: original input not renderable")
        lines.append("")
        for c in unrenderable:
            lines.append(f"- `{c[0].id}` ({c[0].suite})")
        lines.append("")
    aborted = [s for s in run.invalid_suites if s in image_suites]
    if aborted:
        lines.append("## Aborted suites with image comparisons")
        lines.append("")
        lines.append(
            "These suites call compare_pdfs but aborted before their summary, "
            "so their rows (image rows included) are missing from this report:"
        )
        lines.append("")
        for suite in aborted:
            lines.append(f"- `{suite}`")
        lines.append("")
    ok = bool(judged) and not failed and not aborted
    if not judged:
        lines.append(
            "No image comparison was judged: was QPDF_TEST_COMPARE_IMAGES=1 "
            "set, and are gs and tiffcmp on PATH?"
        )
        lines.append("")
    lines.append(f"**Verdict: {'OK' if ok else 'FAIL'}**")
    return "\n".join(lines) + "\n", ok


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("log", type=Path)
    parser.add_argument("xml", type=Path)
    parser.add_argument("--summary", type=Path)
    parser.add_argument("--step-summary", type=Path)
    args = parser.parse_args(argv)

    report, ok = build_report(args.log, args.xml)
    sys.stdout.write(report)
    if args.summary is not None:
        args.summary.write_text(report, encoding="utf-8")
    if args.step_summary is not None:
        with args.step_summary.open("a", encoding="utf-8") as handle:
            handle.write("\n" + report)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
