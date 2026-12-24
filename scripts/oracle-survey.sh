#!/usr/bin/env bash
#
# oracle-survey.sh — run the vendored qtest corpus against an upstream qpdf
# build instead of flpdf.
#
# Usage:
#   scripts/oracle-survey.sh <qpdf-build-dir> <out-dir>
#
# <qpdf-build-dir> is a CMake build tree of any qpdf release (the one that
# produced qpdf/qpdf, qpdf/test_driver, zlib-flate/zlib-flate and
# compare-for-test/qpdf-test-compare). <out-dir> receives harness.log,
# qtest-results.xml and TEST-qtest.xml, the same paired artifact set that
# scripts/run.sh writes for flpdf.
#
# Why: the vendored corpus is pinned to one qpdf release (vendor/UPSTREAM_TAG).
# Running that corpus against the pinned release's own binaries gives the
# baseline; running it against a newer release lists exactly the rows whose
# behaviour upstream changed on purpose. scripts/supersede-candidates.py turns
# the two runs into a parity/superseded-<tag>.jsonl allowance list.
#
# The upstream binaries are put on qtest-driver's -bindirs directly, with no
# shim and no stderr normalization: the point is to observe qpdf itself.
#
# QTEST_UPSTREAM=<tag> runs the migration-target corpus vendor-<tag>/ instead
# of vendor/ (same convention as run.sh). Running it against the same
# release's binaries checks that corpus: every row should pass.

set -euo pipefail

if [[ $# -ne 2 ]]; then
    echo "usage: $(basename "$0") <qpdf-build-dir> <out-dir>" >&2
    exit 2
fi

repo_root="$(cd "$(dirname "$0")/.." && pwd)"
build_dir="$(cd "$1" && pwd)"
mkdir -p "$2"
out_dir="$(cd "$2" && pwd)"

pinned_tag="$(tr -d '[:space:]' < "${repo_root}/vendor/UPSTREAM_TAG")"
upstream_tag="${QTEST_UPSTREAM:-${pinned_tag}}"
if [[ "${upstream_tag}" == "${pinned_tag}" ]]; then
    vendor_root="${repo_root}/vendor"
else
    vendor_root="${repo_root}/vendor-${upstream_tag}"
fi
if [[ ! -f "${vendor_root}/UPSTREAM_TAG" ]] \
    || [[ "$(tr -d '[:space:]' < "${vendor_root}/UPSTREAM_TAG")" != "${upstream_tag}" ]]; then
    echo "oracle-survey.sh: ${vendor_root} does not hold the ${upstream_tag} corpus" >&2
    exit 2
fi

for required in qpdf/qpdf qpdf/test_driver zlib-flate/zlib-flate \
    compare-for-test/qpdf-test-compare; do
    if [[ ! -x "${build_dir}/${required}" ]]; then
        echo "oracle-survey.sh: ${build_dir}/${required} is missing; build qpdf with tests first" >&2
        exit 2
    fi
done

rm -f "${out_dir}/harness.log" "${out_dir}/qtest.log" \
    "${out_dir}/qtest-results.xml" "${out_dir}/TEST-qtest.xml"

run_tmp="$(mktemp -d)"
trap 'rm -rf "${run_tmp}"' EXIT

# Same disposable datadir layout as run.sh: vendored corpus, the helper
# suites for zlib-flate and qpdf-test-compare, and the local suites, so the
# row identities line up with the parity manifest.
# Laid out as in the qpdf source tree (qpdf/qtest under a root that also
# holds completions/), because completion.test reads ../../../completions
# from qpdf/qtest/qpdf.
datadir="${run_tmp}/qpdf/qtest"
mkdir -p "${run_tmp}/qpdf"
if [[ -d "${vendor_root}/completions" ]]; then
    cp -a "${vendor_root}/completions" "${run_tmp}/completions"
fi
cp -a --reflink=auto "${vendor_root}/qpdf-qtest" "${datadir}"
if [[ -d "${repo_root}/tests/qpdf" ]]; then
    cp -a --reflink=auto "${repo_root}/tests/qpdf/." "${datadir}"
fi
for helper_qtest_source in "${vendor_root}/zlib-flate-qtest" \
    "${vendor_root}/compare-for-test-qtest"; do
    if [[ -d "${helper_qtest_source}" ]]; then
        cp -a --reflink=auto "${helper_qtest_source}/." "${datadir}"
    fi
done

# One bin directory holding every upstream executable the corpus may call.
# Symlinks keep argv[0] (and so qpdf's whoami) equal to the tool name.
bindir="${run_tmp}/bin"
mkdir "${bindir}"
for exe in "${build_dir}"/qpdf/* "${build_dir}/zlib-flate/zlib-flate" \
    "${build_dir}/compare-for-test/qpdf-test-compare"; do
    [[ -f "${exe}" && -x "${exe}" ]] || continue
    ln -s "${exe}" "${bindir}/$(basename "${exe}")"
done

mapfile -t stems < <(
    find "${datadir}" -maxdepth 1 -name '*.test' -printf '%f\n' \
        | sed 's/\.test$//' | sort -u
)

echo "==> qpdf build: ${build_dir}, corpus: ${upstream_tag}"
echo "==> Running qtest-driver on ${#stems[@]} suites"
(
    cd "${out_dir}" &&
    PATH="${bindir}:${PATH}" \
    TESTS="${stems[*]}" \
    perl "${vendor_root}/qtest/bin/qtest-driver" \
        -datadir "${datadir}" \
        -bindirs "${bindir}" \
        -stdout-tty=0
) 2>&1 | tee "${out_dir}/harness.log" || true

if [[ ! -f "${out_dir}/qtest-results.xml" ]]; then
    echo "oracle-survey.sh: qtest results XML not found in ${out_dir}" >&2
    exit 1
fi
