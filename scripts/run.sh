#!/usr/bin/env bash
#
# scripts/run.sh — drive the qtest acceptance suite against flpdf-cli.
#
# Required env:
#   FLPDF_CLI_BIN           Absolute path to a built flpdf binary (the
#                           flpdf-cli crate builds a binary literally named
#                           `flpdf`). If unset, resolution order is:
#                             1. FLPDF_DIR is set → build there and use
#                                ${FLPDF_DIR}/target/release/flpdf. FLPDF_DIR
#                                is treated as an explicit dev-loop override
#                                and takes precedence over any pre-existing
#                                repo-layout artifact so that iterating on
#                                flpdf always uses fresh code.
#                             2. Otherwise, use ./flpdf/target/release/flpdf
#                                if it exists (matches the CI checkout layout).
#                             3. Otherwise, error out.
#   FLPDF_TEST_COMPARE_BIN  Absolute path to a built flpdf-test-compare
#                           binary (the Rust port of qpdf's compare-for-test,
#                           used by shim/qpdf-test-compare). Same resolution
#                           order as FLPDF_CLI_BIN.
#   FLPDF_TEST_DRIVER_BIN   Absolute path to a built flpdf-test-driver
#                           binary (the Rust port of qpdf's test_driver.cc,
#                           used by shim/test_driver). Same resolution
#                           order as FLPDF_CLI_BIN.
#   FLPDF_TEST_TOKENIZER_BIN
#                           Absolute path to a built flpdf-test-tokenizer
#                           binary (the Rust port of qpdf's
#                           test_tokenizer.cc, used by shim/test_tokenizer).
#                           Same resolution order as FLPDF_CLI_BIN.
#   FLPDF_TEST_QPDFJOB_BIN  Absolute path to qpdfjob-ctest, the Rust port of
#                           qpdf's qpdfjob-ctest.c helper, used by
#                           shim/qpdfjob-ctest. Same resolution order as
#                           FLPDF_CLI_BIN.
#   FLPDF_TEST_QPDF_CTEST_BIN
#                           Absolute path to qpdf-ctest, the Rust port of
#                           selected qpdf-ctest.c cases, used by
#                           shim/qpdf-ctest.
#                           Same resolution order as FLPDF_CLI_BIN.
#   FLPDF_TEST_PDF_DOC_ENCODING_BIN
#                           Absolute path to flpdf-test-pdf-doc-encoding,
#                           used by shim/test_pdf_doc_encoding. Same
#                           resolution order as FLPDF_CLI_BIN.
#   FLPDF_TEST_PDF_UNICODE_BIN
#                           Absolute path to flpdf-test-pdf-unicode, used by
#                           shim/test_pdf_unicode. Same resolution order as
#                           FLPDF_CLI_BIN.
#   FLPDF_TEST_UNICODE_FILENAMES_BIN
#                           Absolute path to flpdf-test-unicode-filenames,
#                           used by shim/test_unicode_filenames. Same
#                           resolution order as FLPDF_CLI_BIN.
#   FLPDF_TEST_XREF_BIN    Absolute path to test_xref, the qpdf metadata
#                           helper used by get-xref.test. Same resolution
#                           order as FLPDF_CLI_BIN.
#   FLPDF_TEST_PARSED_OFFSET_BIN
#                           Absolute path to test_parsedoffset, the qpdf
#                           metadata helper used by parsed-offset.test. Same
#                           resolution order as FLPDF_CLI_BIN.
#   FLPDF_TEST_LARGE_FILE_BIN
#                           Absolute path to flpdf-test-large-file, the Rust
#                           port of qpdf/test_large_file.cc. Same resolution
#                           order as FLPDF_CLI_BIN.
#   FLPDF_TEST_FROM_SCRATCH_BIN
#                           Absolute path to pdf_from_scratch, the Rust port
#                           of qpdf/pdf_from_scratch.cc. Same resolution
#                           order as FLPDF_CLI_BIN.
#   FLPDF_TEST_MANY_NULLS_BIN
#                           Absolute path to test_many_nulls, the Rust port
#                           of qpdf/test_many_nulls.cc. Same resolution order
#                           as FLPDF_CLI_BIN.
#   FLPDF_TEST_RENUMBER_BIN
#                           Absolute path to test_renumber, the Rust port of
#                           qpdf/test_renumber.cc. Same resolution order as
#                           FLPDF_CLI_BIN.
#   FLPDF_TEST_COMPLETION_BIN
#                           Absolute path to test_completion, the Rust port
#                           of qpdf 12.4.3's qpdf/test_completion.cc. Same
#                           resolution order as FLPDF_CLI_BIN.
#
# Optional env:
#   FLPDF_DIR      Absolute path to a flpdf checkout. If set and any of
#                  FLPDF_CLI_BIN / FLPDF_TEST_COMPARE_BIN /
#                  FLPDF_TEST_DRIVER_BIN / FLPDF_TEST_TOKENIZER_BIN /
#                  FLPDF_TEST_QPDFJOB_BIN /
#                  FLPDF_TEST_QPDF_CTEST_BIN /
#                  FLPDF_TEST_PDF_DOC_ENCODING_BIN /
#                  FLPDF_TEST_PDF_UNICODE_BIN /
#                  FLPDF_TEST_UNICODE_FILENAMES_BIN /
#                  FLPDF_TEST_XREF_BIN / FLPDF_TEST_PARSED_OFFSET_BIN /
#                  FLPDF_TEST_LARGE_FILE_BIN /
#                  FLPDF_TEST_FROM_SCRATCH_BIN /
#                  FLPDF_TEST_MANY_NULLS_BIN / FLPDF_TEST_RENUMBER_BIN /
#                  FLPDF_TEST_COMPLETION_BIN is not,
#                  the script runs one release build selecting all sixteen
#                  binaries there and always
#                  uses those freshly-built binaries.
#   QTEST_FULL     When "1", run every *.test in vendor/qpdf-qtest/,
#                  vendor/zlib-flate-qtest/, vendor/compare-for-test-qtest/,
#                  and tests/qpdf/.
#   QTEST_SURVEY_DIR
#                  Directory the run's artifacts are written to.
#                  Defaults to survey/latest under this repository. The
#                  reusable action sets it because a remote action is
#                  unpacked under _actions/, outside the workspace.
#   QTEST_VERIFY   "0" or "1"; anything else is an error. When "0", stop
#                  after the artifacts are produced and skip
#                  verify-allowlist.py / verify-parity-manifest.py.
#                  Those judge the run against allowlist.txt and the
#                  parity ledger, which are this repository's data; an
#                  external caller judges against its own baseline with
#                  scripts/diff-survey.py instead. Defaults to "1".
#   QTEST_SUPERSEDED  Optional path to a parity/superseded-<tag>.jsonl
#                  allowance list, forwarded to verify-parity-manifest.py
#                  as --superseded. See docs/upstream-migration.md.
#   QTEST_UPSTREAM Which vendored qpdf corpus to run. Unset, or the tag in
#                  vendor/UPSTREAM_TAG, runs vendor/ and judges it against
#                  allowlist.txt and parity/qtest-<ver>.jsonl. Any other tag
#                  (e.g. v12.4.3, the migration target) runs vendor-<tag>/
#                  and judges it against parity/qtest-<ver>.jsonl only:
#                  allowlist.txt names rows of the pinned corpus. A target
#                  corpus requires QTEST_FULL=1 and rejects QTEST_SUPERSEDED,
#                  which only describes the pinned ledger.
#   QTEST_MEMORY_LIMIT_MB
#                  Optional cap, in MiB, on the virtual memory of every
#                  process qtest-driver starts (ulimit -v). A fixture that
#                  makes a binary reserve gigabytes then fails that row
#                  instead of exhausting the machine; on a GitHub runner an
#                  out-of-memory kill takes the runner down with the job.
#                  Unset or empty means no cap.
#
# Outputs:
#   harness.log         — full qtest-driver stdout+stderr captured by tee
#   qtest-results.xml   — qtest-driver's authoritative per-subtest results;
#                         consumed together with harness.log by
#                         verify-allowlist.py.
#   qtest.log           — qtest-driver's own testlog (failure dumps).
#                         qtest-driver writes this in cwd unconditionally
#                         (`my $testlogfile = 'qtest.log';` upstream),
#                         which is why we MUST NOT name our tee target
#                         qtest.log — qtest-driver `unlink`s it, breaking
#                         the tee fd and silently losing our columnar
#                         status lines.
#   qtest-summary.md    — verify-allowlist.py judgment
#   qtest-parity-summary.md — verify-parity-manifest.py judgment for the
#                              complete qtest survey only

set -euo pipefail

repo_root="$(cd "$(dirname "$0")/.." && pwd)"
cd "${repo_root}"

# Clear every generated artifact before binary resolution or any other
# preflight check. A failed invocation must never leave a previous success
# looking current.
live_dir="${QTEST_SURVEY_DIR:-${repo_root}/survey/latest}"
mkdir -p "${live_dir}"
log="${live_dir}/harness.log"
qtest_log="${live_dir}/qtest.log"
qtest_xml="${live_dir}/qtest-results.xml"
qtest_junit="${live_dir}/TEST-qtest.xml"
summary="${live_dir}/qtest-summary.md"
metrics="${live_dir}/qtest-metrics.jsonl"
parity_summary="${live_dir}/qtest-parity-summary.md"
parity_metrics="${live_dir}/qtest-parity-metrics.jsonl"
rm -f \
    "${log}" \
    "${qtest_log}" \
    "${qtest_xml}" \
    "${qtest_junit}" \
    "${summary}" \
    "${metrics}" \
    "${parity_summary}" \
    "${parity_metrics}"

# --- select the vendored corpus ----------------------------------------------
#
# vendor/ is the corpus the parity ledger is pinned to; a migration target is
# vendored beside it as vendor-<tag>/. Both carry their own qtest driver, so a
# run never mixes one release's driver with another's .test files.
pinned_tag="$(tr -d '[:space:]' < "${repo_root}/vendor/UPSTREAM_TAG")"
upstream_tag="${QTEST_UPSTREAM:-${pinned_tag}}"
if [[ ! "${upstream_tag}" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
    echo "run.sh: QTEST_UPSTREAM must look like v12.4.3, got '${upstream_tag}'" >&2
    exit 2
fi
if [[ "${upstream_tag}" == "${pinned_tag}" ]]; then
    vendor_root="${repo_root}/vendor"
    upstream_is_pinned=1
else
    vendor_root="${repo_root}/vendor-${upstream_tag}"
    upstream_is_pinned=0
fi
if [[ ! -f "${vendor_root}/UPSTREAM_TAG" ]] \
    || [[ "$(tr -d '[:space:]' < "${vendor_root}/UPSTREAM_TAG")" != "${upstream_tag}" ]]; then
    echo "run.sh: ${vendor_root} does not hold the ${upstream_tag} corpus" >&2
    echo "run.sh: vendor it with scripts/vendor-sync.sh ${upstream_tag} --dest vendor-${upstream_tag}" >&2
    exit 2
fi
if [[ ${upstream_is_pinned} -eq 0 ]]; then
    if [[ "${QTEST_FULL:-0}" != "1" ]]; then
        echo "run.sh: the ${upstream_tag} corpus is only run in full (QTEST_FULL=1)" >&2
        exit 2
    fi
    if [[ -n "${QTEST_SUPERSEDED:-}" ]]; then
        echo "run.sh: QTEST_SUPERSEDED applies to the ${pinned_tag} ledger, not ${upstream_tag}" >&2
        exit 2
    fi
fi
manifest="${repo_root}/parity/qtest-${upstream_tag#v}.jsonl"

# --- locate flpdf-cli and flpdf-test-compare ---------------------------------
#
# Both binaries come from the same flpdf workspace, so if we're building
# from FLPDF_DIR do it in a single cargo invocation (they share the
# target dir and flpdf as a dependency; the second binary is essentially
# free once flpdf-cli's dependency graph is compiled).
#
# Select them with `--bin`, not `-p`. The binary names are what this harness
# actually consumes (FLPDF_CLI_BIN / FLPDF_TEST_COMPARE_BIN point at
# target/release/<bin>, and shim/qpdf-test-compare execs that path), whereas
# the package names are an flpdf-internal layout detail that can change
# without any observable difference here. Keeping this off package names
# means an flpdf-side crate reorganization cannot break this repository's CI.

need_build=0
if [[ -z "${FLPDF_CLI_BIN:-}" ]]; then
    if [[ -n "${FLPDF_DIR:-}" ]]; then
        need_build=1
        FLPDF_CLI_BIN="${FLPDF_DIR}/target/release/flpdf"
    elif [[ -x "${repo_root}/flpdf/target/release/flpdf" ]]; then
        FLPDF_CLI_BIN="${repo_root}/flpdf/target/release/flpdf"
    else
        echo "run.sh: cannot locate flpdf-cli (set FLPDF_CLI_BIN or FLPDF_DIR)" >&2
        exit 2
    fi
fi

if [[ -z "${FLPDF_TEST_COMPARE_BIN:-}" ]]; then
    if [[ -n "${FLPDF_DIR:-}" ]]; then
        need_build=1
        FLPDF_TEST_COMPARE_BIN="${FLPDF_DIR}/target/release/flpdf-test-compare"
    elif [[ -x "${repo_root}/flpdf/target/release/flpdf-test-compare" ]]; then
        FLPDF_TEST_COMPARE_BIN="${repo_root}/flpdf/target/release/flpdf-test-compare"
    else
        echo "run.sh: cannot locate flpdf-test-compare (set FLPDF_TEST_COMPARE_BIN or FLPDF_DIR)" >&2
        exit 2
    fi
fi

if [[ -z "${FLPDF_TEST_DRIVER_BIN:-}" ]]; then
    if [[ -n "${FLPDF_DIR:-}" ]]; then
        need_build=1
        FLPDF_TEST_DRIVER_BIN="${FLPDF_DIR}/target/release/flpdf-test-driver"
    elif [[ -x "${repo_root}/flpdf/target/release/flpdf-test-driver" ]]; then
        FLPDF_TEST_DRIVER_BIN="${repo_root}/flpdf/target/release/flpdf-test-driver"
    else
        echo "run.sh: cannot locate flpdf-test-driver (set FLPDF_TEST_DRIVER_BIN or FLPDF_DIR)" >&2
        exit 2
    fi
fi

if [[ -z "${FLPDF_TEST_TOKENIZER_BIN:-}" ]]; then
    if [[ -n "${FLPDF_DIR:-}" ]]; then
        need_build=1
        FLPDF_TEST_TOKENIZER_BIN="${FLPDF_DIR}/target/release/flpdf-test-tokenizer"
    elif [[ -x "${repo_root}/flpdf/target/release/flpdf-test-tokenizer" ]]; then
        FLPDF_TEST_TOKENIZER_BIN="${repo_root}/flpdf/target/release/flpdf-test-tokenizer"
    else
        echo "run.sh: cannot locate flpdf-test-tokenizer (set FLPDF_TEST_TOKENIZER_BIN or FLPDF_DIR)" >&2
        exit 2
    fi
fi

if [[ -z "${FLPDF_TEST_QPDFJOB_BIN:-}" ]]; then
    if [[ -n "${FLPDF_DIR:-}" ]]; then
        need_build=1
        FLPDF_TEST_QPDFJOB_BIN="${FLPDF_DIR}/target/release/qpdfjob-ctest"
    elif [[ -x "${repo_root}/flpdf/target/release/qpdfjob-ctest" ]]; then
        FLPDF_TEST_QPDFJOB_BIN="${repo_root}/flpdf/target/release/qpdfjob-ctest"
    else
        echo "run.sh: cannot locate qpdfjob-ctest (set FLPDF_TEST_QPDFJOB_BIN or FLPDF_DIR)" >&2
        exit 2
    fi
fi

if [[ -z "${FLPDF_TEST_QPDF_CTEST_BIN:-}" ]]; then
    if [[ -n "${FLPDF_DIR:-}" ]]; then
        need_build=1
        FLPDF_TEST_QPDF_CTEST_BIN="${FLPDF_DIR}/target/release/qpdf-ctest"
    elif [[ -x "${repo_root}/flpdf/target/release/qpdf-ctest" ]]; then
        FLPDF_TEST_QPDF_CTEST_BIN="${repo_root}/flpdf/target/release/qpdf-ctest"
    else
        echo "run.sh: cannot locate qpdf-ctest (set FLPDF_TEST_QPDF_CTEST_BIN or FLPDF_DIR)" >&2
        exit 2
    fi
fi

if [[ -z "${FLPDF_TEST_PDF_DOC_ENCODING_BIN:-}" ]]; then
    if [[ -n "${FLPDF_DIR:-}" ]]; then
        need_build=1
        FLPDF_TEST_PDF_DOC_ENCODING_BIN="${FLPDF_DIR}/target/release/flpdf-test-pdf-doc-encoding"
    elif [[ -x "${repo_root}/flpdf/target/release/flpdf-test-pdf-doc-encoding" ]]; then
        FLPDF_TEST_PDF_DOC_ENCODING_BIN="${repo_root}/flpdf/target/release/flpdf-test-pdf-doc-encoding"
    else
        echo "run.sh: cannot locate flpdf-test-pdf-doc-encoding (set FLPDF_TEST_PDF_DOC_ENCODING_BIN or FLPDF_DIR)" >&2
        exit 2
    fi
fi

if [[ -z "${FLPDF_TEST_PDF_UNICODE_BIN:-}" ]]; then
    if [[ -n "${FLPDF_DIR:-}" ]]; then
        need_build=1
        FLPDF_TEST_PDF_UNICODE_BIN="${FLPDF_DIR}/target/release/flpdf-test-pdf-unicode"
    elif [[ -x "${repo_root}/flpdf/target/release/flpdf-test-pdf-unicode" ]]; then
        FLPDF_TEST_PDF_UNICODE_BIN="${repo_root}/flpdf/target/release/flpdf-test-pdf-unicode"
    else
        echo "run.sh: cannot locate flpdf-test-pdf-unicode (set FLPDF_TEST_PDF_UNICODE_BIN or FLPDF_DIR)" >&2
        exit 2
    fi
fi

if [[ -z "${FLPDF_TEST_UNICODE_FILENAMES_BIN:-}" ]]; then
    if [[ -n "${FLPDF_DIR:-}" ]]; then
        need_build=1
        FLPDF_TEST_UNICODE_FILENAMES_BIN="${FLPDF_DIR}/target/release/flpdf-test-unicode-filenames"
    elif [[ -x "${repo_root}/flpdf/target/release/flpdf-test-unicode-filenames" ]]; then
        FLPDF_TEST_UNICODE_FILENAMES_BIN="${repo_root}/flpdf/target/release/flpdf-test-unicode-filenames"
    else
        echo "run.sh: cannot locate flpdf-test-unicode-filenames (set FLPDF_TEST_UNICODE_FILENAMES_BIN or FLPDF_DIR)" >&2
        exit 2
    fi
fi

if [[ -z "${FLPDF_TEST_XREF_BIN:-}" ]]; then
    if [[ -n "${FLPDF_DIR:-}" ]]; then
        need_build=1
        FLPDF_TEST_XREF_BIN="${FLPDF_DIR}/target/release/test_xref"
    elif [[ -x "${repo_root}/flpdf/target/release/test_xref" ]]; then
        FLPDF_TEST_XREF_BIN="${repo_root}/flpdf/target/release/test_xref"
    else
        echo "run.sh: cannot locate test_xref (set FLPDF_TEST_XREF_BIN or FLPDF_DIR)" >&2
        exit 2
    fi
fi

if [[ -z "${FLPDF_TEST_PARSED_OFFSET_BIN:-}" ]]; then
    if [[ -n "${FLPDF_DIR:-}" ]]; then
        need_build=1
        FLPDF_TEST_PARSED_OFFSET_BIN="${FLPDF_DIR}/target/release/test_parsedoffset"
    elif [[ -x "${repo_root}/flpdf/target/release/test_parsedoffset" ]]; then
        FLPDF_TEST_PARSED_OFFSET_BIN="${repo_root}/flpdf/target/release/test_parsedoffset"
    else
        echo "run.sh: cannot locate test_parsedoffset (set FLPDF_TEST_PARSED_OFFSET_BIN or FLPDF_DIR)" >&2
        exit 2
    fi
fi

if [[ -z "${FLPDF_TEST_LARGE_FILE_BIN:-}" ]]; then
    if [[ -n "${FLPDF_DIR:-}" ]]; then
        need_build=1
        FLPDF_TEST_LARGE_FILE_BIN="${FLPDF_DIR}/target/release/flpdf-test-large-file"
    elif [[ -x "${repo_root}/flpdf/target/release/flpdf-test-large-file" ]]; then
        FLPDF_TEST_LARGE_FILE_BIN="${repo_root}/flpdf/target/release/flpdf-test-large-file"
    else
        echo "run.sh: cannot locate flpdf-test-large-file (set FLPDF_TEST_LARGE_FILE_BIN or FLPDF_DIR)" >&2
        exit 2
    fi
fi

if [[ -z "${FLPDF_TEST_FROM_SCRATCH_BIN:-}" ]]; then
    if [[ -n "${FLPDF_DIR:-}" ]]; then
        need_build=1
        FLPDF_TEST_FROM_SCRATCH_BIN="${FLPDF_DIR}/target/release/pdf_from_scratch"
    elif [[ -x "${repo_root}/flpdf/target/release/pdf_from_scratch" ]]; then
        FLPDF_TEST_FROM_SCRATCH_BIN="${repo_root}/flpdf/target/release/pdf_from_scratch"
    else
        echo "run.sh: cannot locate pdf_from_scratch (set FLPDF_TEST_FROM_SCRATCH_BIN or FLPDF_DIR)" >&2
        exit 2
    fi
fi

if [[ -z "${FLPDF_TEST_MANY_NULLS_BIN:-}" ]]; then
    if [[ -n "${FLPDF_DIR:-}" ]]; then
        need_build=1
        FLPDF_TEST_MANY_NULLS_BIN="${FLPDF_DIR}/target/release/test_many_nulls"
    elif [[ -x "${repo_root}/flpdf/target/release/test_many_nulls" ]]; then
        FLPDF_TEST_MANY_NULLS_BIN="${repo_root}/flpdf/target/release/test_many_nulls"
    else
        echo "run.sh: cannot locate test_many_nulls (set FLPDF_TEST_MANY_NULLS_BIN or FLPDF_DIR)" >&2
        exit 2
    fi
fi

if [[ -z "${FLPDF_TEST_RENUMBER_BIN:-}" ]]; then
    if [[ -n "${FLPDF_DIR:-}" ]]; then
        need_build=1
        FLPDF_TEST_RENUMBER_BIN="${FLPDF_DIR}/target/release/test_renumber"
    elif [[ -x "${repo_root}/flpdf/target/release/test_renumber" ]]; then
        FLPDF_TEST_RENUMBER_BIN="${repo_root}/flpdf/target/release/test_renumber"
    else
        echo "run.sh: cannot locate test_renumber (set FLPDF_TEST_RENUMBER_BIN or FLPDF_DIR)" >&2
        exit 2
    fi
fi

if [[ -z "${FLPDF_TEST_COMPLETION_BIN:-}" ]]; then
    if [[ -n "${FLPDF_DIR:-}" ]]; then
        need_build=1
        FLPDF_TEST_COMPLETION_BIN="${FLPDF_DIR}/target/release/test_completion"
    elif [[ -x "${repo_root}/flpdf/target/release/test_completion" ]]; then
        FLPDF_TEST_COMPLETION_BIN="${repo_root}/flpdf/target/release/test_completion"
    else
        echo "run.sh: cannot locate test_completion (set FLPDF_TEST_COMPLETION_BIN or FLPDF_DIR)" >&2
        exit 2
    fi
fi

if [[ ${need_build} -eq 1 ]]; then
    echo "==> Building flpdf and fifteen qtest helper binaries in ${FLPDF_DIR}"
    # qtest compares re-filtered stream files byte-for-byte with qpdf 11.9.0.
    # Use flpdf's opt-in classic libz backend for that strict oracle boundary;
    # ordinary flpdf production builds keep the default pure-Rust backend.
    ( cd "${FLPDF_DIR}" && cargo build --release --features qpdf-zlib-compat --bin flpdf --bin flpdf-test-compare --bin flpdf-test-driver --bin qpdfjob-ctest --bin qpdf-ctest --bin flpdf-test-tokenizer --bin flpdf-test-pdf-doc-encoding --bin flpdf-test-pdf-unicode --bin flpdf-test-unicode-filenames --bin test_xref --bin test_parsedoffset --bin flpdf-test-large-file --bin pdf_from_scratch --bin test_many_nulls --bin test_renumber --bin test_completion )
fi

export FLPDF_CLI_BIN
export FLPDF_TEST_COMPARE_BIN
export FLPDF_TEST_DRIVER_BIN
export FLPDF_TEST_TOKENIZER_BIN
export FLPDF_TEST_QPDFJOB_BIN
export FLPDF_TEST_QPDF_CTEST_BIN
export FLPDF_TEST_PDF_DOC_ENCODING_BIN
export FLPDF_TEST_PDF_UNICODE_BIN
export FLPDF_TEST_UNICODE_FILENAMES_BIN
export FLPDF_TEST_XREF_BIN
export FLPDF_TEST_PARSED_OFFSET_BIN
export FLPDF_TEST_LARGE_FILE_BIN
export FLPDF_TEST_FROM_SCRATCH_BIN
export FLPDF_TEST_MANY_NULLS_BIN
export FLPDF_TEST_RENUMBER_BIN
export FLPDF_TEST_COMPLETION_BIN

for bin in \
    "${FLPDF_CLI_BIN}" \
    "${FLPDF_TEST_COMPARE_BIN}" \
    "${FLPDF_TEST_DRIVER_BIN}" \
    "${FLPDF_TEST_TOKENIZER_BIN}" \
    "${FLPDF_TEST_QPDFJOB_BIN}" \
    "${FLPDF_TEST_QPDF_CTEST_BIN}" \
    "${FLPDF_TEST_PDF_DOC_ENCODING_BIN}" \
    "${FLPDF_TEST_PDF_UNICODE_BIN}" \
    "${FLPDF_TEST_UNICODE_FILENAMES_BIN}" \
    "${FLPDF_TEST_XREF_BIN}" \
    "${FLPDF_TEST_PARSED_OFFSET_BIN}" \
    "${FLPDF_TEST_LARGE_FILE_BIN}" \
    "${FLPDF_TEST_FROM_SCRATCH_BIN}" \
    "${FLPDF_TEST_MANY_NULLS_BIN}" \
    "${FLPDF_TEST_RENUMBER_BIN}" \
    "${FLPDF_TEST_COMPLETION_BIN}"; do
    if [[ ! -x "${bin}" ]]; then
        echo "run.sh: ${bin} is not executable" >&2
        exit 2
    fi
done

# --- isolate the vendored qtest datadir -------------------------------------
#
# qtest suites may write relative output beneath their datadir. Run every
# invocation against a disposable copy so one survey cannot modify the
# vendored corpus or affect the next survey's inputs.

if ! run_tmp="$(mktemp -d)"; then
    echo "run.sh: cannot create temporary qtest run directory" >&2
    exit 2
fi
trap 'rm -rf "${run_tmp}"' EXIT

qtest_source="${vendor_root}/qpdf-qtest"
# Laid out as in the qpdf source tree (qpdf/qtest under a root that also
# holds completions/), because completion.test reads ../../../completions
# from qpdf/qtest/qpdf.
qtest_datadir="${run_tmp}/qpdf/qtest"
mkdir -p "${run_tmp}/qpdf"
if [[ -d "${vendor_root}/completions" ]]; then
    cp -a "${vendor_root}/completions" "${run_tmp}/completions"
fi
if ! cp -a --reflink=auto "${qtest_source}" "${qtest_datadir}"; then
    echo \
        "run.sh: failed to create isolated qtest datadir from ${qtest_source} (copy/reflink failed; check available space)" \
        >&2
    exit 2
fi

# Local parity suites are maintained outside the vendored qpdf corpus. Copy
# them into the same disposable datadir so they exercise the same qtest-driver
# and shim boundary without patching upstream files. Their stems participate in
# the normal full-run manifest and allowlist validation below.
local_qtest_source="${repo_root}/tests/qpdf"
if [[ -d "${local_qtest_source}" ]]; then
    if ! cp -a --reflink=auto "${local_qtest_source}/." "${qtest_datadir}"; then
        echo "run.sh: failed to overlay local qtest suites from ${local_qtest_source}" >&2
        exit 2
    fi
fi

# qpdf's two test helper programs, zlib-flate and qpdf-test-compare, have
# their own upstream qtest suites (zlib-flate/qtest, compare-for-test/qtest).
# They are vendored pristine beside qpdf/qtest and overlaid into the same
# datadir so the shims for those helpers are exercised against qpdf's own
# expectations. compare.test chdirs into its compare/ fixture directory and
# zf.test only creates and removes a.* scratch files, so neither collides with
# the qpdf/qtest fixtures.
for helper_qtest_source in \
    "${vendor_root}/zlib-flate-qtest" \
    "${vendor_root}/compare-for-test-qtest"; do
    # A missing tree drops its rows, which the full-run parity check reports
    # as missing manifest identities, so skipping it here cannot fail open.
    [[ -d "${helper_qtest_source}" ]] || continue
    if ! cp -a --reflink=auto "${helper_qtest_source}/." "${qtest_datadir}"; then
        echo "run.sh: failed to overlay helper qtest suites from ${helper_qtest_source}" >&2
        exit 2
    fi
done

# --- prepare shim PATH -------------------------------------------------------
#
# Copy every executable in shim/ — not just qpdf — so any qpdf-side helper
# a .test invokes (fix-qdf, zlib-flate, etc.) is intercepted. Hosts where
# the qpdf apt package is installed ship /usr/bin/fix-qdf and
# /usr/bin/zlib-flate, which would otherwise silently shadow the test and
# produce spurious PASSes that don't reflect flpdf. The stubs in shim/
# fail loudly, so survey numbers from local runs match CI.

shim_bin="${run_tmp}/shim"
mkdir "${shim_bin}"
for shim in "${repo_root}"/shim/*; do
    [[ -f "${shim}" && -x "${shim}" ]] || continue
    name="$(basename "${shim}")"
    cp "${shim}" "${shim_bin}/${name}"
done

export PATH="${shim_bin}:${PATH}"
export FLPDF_QPDF_COMPAT=1
export FLPDF_QTEST_NORMALIZE="${repo_root}/normalize/stderr-rules.sed"

# --- decide which .test stems to run ----------------------------------------

if [[ "${QTEST_FULL:-0}" == "1" ]]; then
    mapfile -t stems < <(
        find "${qtest_datadir}" -maxdepth 1 -name '*.test' \
            -printf '%f\n' | sed 's/\.test$//' | sort -u
    )
else
    # This read distinguishes the supported empty-allowlist bring-up probe
    # from a nonempty partial survey, which is rejected before execution.
    mapfile -t stems < <(
        awk '
            { sub(/#.*/,""); gsub(/^[[:space:]]+|[[:space:]]+$/,""); }
            $0 == "" { next }
            { split($0, p, ":"); print p[1] }
        ' "${repo_root}/allowlist.txt" | sort -u
    )
fi

if [[ "${QTEST_FULL:-0}" == "1" && ${#stems[@]} -eq 0 ]]; then
    echo "run.sh: full qtest corpus contains no vendored .test suites" >&2
    exit 2
fi

# --- run qtest-driver --------------------------------------------------------

memory_limit_kb=""
if [[ -n "${QTEST_MEMORY_LIMIT_MB:-}" ]]; then
    if [[ ! "${QTEST_MEMORY_LIMIT_MB}" =~ ^[1-9][0-9]*$ ]]; then
        echo "run.sh: QTEST_MEMORY_LIMIT_MB must be a positive integer, got '${QTEST_MEMORY_LIMIT_MB}'" >&2
        exit 2
    fi
    memory_limit_kb=$(( QTEST_MEMORY_LIMIT_MB * 1024 ))
fi

: > "${log}"

if [[ ${#stems[@]} -eq 0 ]]; then
    # Empty allowlist — we still want CI to assert that the harness boots, so
    # dry-run qtest-driver with --version and write an empty results section.
    echo "==> Allowlist is empty."
    {
        echo "qtest-driver dry run (allowlist empty)"
        perl "${vendor_root}/qtest/bin/qtest-driver" --version
    } | tee -a "${log}"
else
    if [[ "${QTEST_FULL:-0}" != "1" ]]; then
        echo "run.sh: parity manifest validation requires QTEST_FULL=1" >&2
        exit 2
    fi

    echo "==> Running qtest-driver on: ${stems[*]}"
    # qtest-driver hardcodes qtest.log / qtest-results.xml / TEST-qtest.xml
    # relative to its cwd and vendor/ must not be patched, so run it from the
    # live artifact directory instead of moving files afterwards. It captures
    # cwd once at startup, and -datadir / -bindirs are absolute, so nothing
    # else in the invocation is cwd-relative.
    (
        if [[ -n "${memory_limit_kb}" ]]; then
            ulimit -v "${memory_limit_kb}"
        fi
        cd "${live_dir}" &&
        TESTS="${stems[*]}" \
        perl "${vendor_root}/qtest/bin/qtest-driver" \
            -datadir "${qtest_datadir}" \
            -bindirs "${shim_bin}" \
            -stdout-tty=0
    ) 2>&1 | tee -a "${log}" || true

    if [[ ! -f "${qtest_xml}" ]]; then
        echo "run.sh: qtest results XML not found: ${qtest_xml}" >&2
        exit 1
    fi
fi

# --- verify against allowlist -----------------------------------------------
#
# Everything below judges the run against this repository's own data.
# A caller that does not own allowlist.txt or the parity ledger stops here
# with the artifacts in hand and compares them to its own baseline.
# Matched exactly, not by exclusion: `!= "1"` would fail open, so a typo in
# QTEST_VERIFY would drop both gates and leave a green run that verified
# nothing.
case "${QTEST_VERIFY:-1}" in
    1) ;;
    0) exit 0 ;;
    *)
        echo "run.sh: QTEST_VERIFY must be 0 or 1, got '${QTEST_VERIFY}'" >&2
        exit 2
        ;;
esac

if [[ ${#stems[@]} -eq 0 ]]; then
    # No subtest lines will be present; emit a minimal summary directly.
    cat > "${summary}" <<EOF
# qtest-summary

- Allowlist is empty — no subtests required to pass.
- Harness bring-up verified: qtest-driver $(perl "${vendor_root}/qtest/bin/qtest-driver" --version | head -n1).

**Verdict: OK (empty allowlist)**
EOF
    cat "${summary}"
    # Surface the same minimal summary in the CI Job Summary (append). If a
    # prior step left content without a trailing newline, separate it first so
    # our header starts on its own line.
    if [[ -n "${GITHUB_STEP_SUMMARY:-}" ]]; then
        [[ -s "${GITHUB_STEP_SUMMARY}" ]] && echo "" >> "${GITHUB_STEP_SUMMARY}"
        cat "${summary}" >> "${GITHUB_STEP_SUMMARY}"
    fi
    exit 0
fi

# Under GitHub Actions, also append a headline (counts + regressions, no long
# candidate list) to the run's Job Summary. Locally GITHUB_STEP_SUMMARY is
# unset, so this is a no-op and only the full qtest-summary.md is written.
verify_args=(
    "${log}"
    "${qtest_xml}"
    "${repo_root}/allowlist.txt"
    --summary "${summary}"
)
if [[ -n "${GITHUB_STEP_SUMMARY:-}" ]]; then
    verify_args+=( --step-summary "${GITHUB_STEP_SUMMARY}" )
fi

# Always emit a single metrics line for this run (harmless locally). CI decides
# whether to persist it to the metrics-data history. FLPDF_COMMIT is the SHA of
# the flpdf checkout under test, supplied by CI; empty locally.
: > "${metrics}"
verify_args+=(
    --metrics "${metrics}"
    --commit "${FLPDF_COMMIT:-}"
    --timestamp "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
)

# allowlist.txt names rows of the pinned corpus; a migration-target run is
# judged by its own parity ledger alone.
if [[ ${upstream_is_pinned} -eq 1 ]]; then
    python3 "${repo_root}/scripts/verify-allowlist.py" "${verify_args[@]}"
fi

# The allowlist is intentionally a small acceptance subset. Only a full qtest
# survey can be compared to the complete parity ledger, and this runs after
# the allowlist verifier so its existing verdict remains the first gate.
parity_args=(
    "${log}"
    "${qtest_xml}"
    "${manifest}"
    --summary "${parity_summary}"
)
# QTEST_SUPERSEDED names an allowance list (parity/superseded-<tag>.jsonl,
# written by supersede-candidates.py). Passing rows it lists may fail without
# a validation error while flpdf moves to that upstream release. Unset by
# default, so the 11.9.0 ledger stays fully strict.
if [[ -n "${QTEST_SUPERSEDED:-}" ]]; then
    parity_args+=( --superseded "${QTEST_SUPERSEDED}" )
fi
if [[ -n "${GITHUB_STEP_SUMMARY:-}" ]]; then
    parity_args+=( --step-summary "${GITHUB_STEP_SUMMARY}" )
fi

# The parity ledger gets its own time series. verify-allowlist.py owns
# qtest-metrics.jsonl, so keeping these separate means neither validator has
# to know the other's schema, and the two trends stay independently plottable.
: > "${parity_metrics}"
parity_args+=(
    --metrics "${parity_metrics}"
    --commit "${FLPDF_COMMIT:-}"
    --timestamp "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
)
python3 "${repo_root}/scripts/verify-parity-manifest.py" "${parity_args[@]}"
