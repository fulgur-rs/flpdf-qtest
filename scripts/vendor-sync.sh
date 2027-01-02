#!/usr/bin/env bash
#
# vendor-sync.sh — re-vendor the qpdf qtest tree at a specified upstream tag.
#
# Usage:
#   scripts/vendor-sync.sh <qpdf-tag>                  # e.g. v12.4.4
#   scripts/vendor-sync.sh <qpdf-tag> --dest <dir>     # e.g. v11.9.0 --dest vendor-v11.9.0
#
# <dir> (relative to the repository root, default `vendor`) receives the four
# trees and UPSTREAM_TAG. `vendor/` is the corpus the parity ledger is pinned
# to; any other release (the former oracle, or a migration target) is vendored beside it (see docs/upstream-migration.md)
# so both corpora can be surveyed from one checkout.
#
# Effects (idempotent):
#   - Downloads qpdf source tarball for <qpdf-tag> from github.com/qpdf/qpdf
#   - Replaces vendor/qtest/      with the upstream qtest/ subtree
#   - Replaces vendor/qpdf-qtest/ with the upstream qpdf/qtest/ subtree
#   - Replaces vendor/zlib-flate-qtest/ and vendor/compare-for-test-qtest/
#     with the upstream zlib-flate/qtest/ and compare-for-test/qtest/ subtrees
#   - Replaces vendor/completions/ with the upstream completions/ tree, which
#     qpdf 12.4's completion.test compares against
#   - Records the tag in vendor/UPSTREAM_TAG
#
# vendor/qtest/      contains the qtest framework (Artistic 2.0)
# vendor/qpdf-qtest/ contains qpdf-specific .test files and fixtures (Apache 2.0)
# vendor/zlib-flate-qtest/ and vendor/compare-for-test-qtest/ hold the suites
# for qpdf's two test helper programs (Apache 2.0)
#
# Both trees are intended to be pristine copies of upstream. Do not patch them
# locally; absorb divergences via shim/, normalize/, or allowlist.txt instead.

set -euo pipefail

usage() {
    echo "usage: $(basename "$0") <qpdf-tag> [--dest <dir>]" >&2
    echo "example: $(basename "$0") v12.4.4" >&2
    echo "example: $(basename "$0") v11.9.0 --dest vendor-v11.9.0" >&2
    exit 2
}

[[ $# -ge 1 ]] || usage
tag="$1"
shift
dest_rel="vendor"
while [[ $# -gt 0 ]]; do
    case "$1" in
        --dest)
            [[ $# -ge 2 ]] || usage
            dest_rel="$2"
            shift 2
            ;;
        *) usage ;;
    esac
done
case "${dest_rel}" in
    ""|/*|*..*)
        echo "error: --dest must be a relative path inside the repository" >&2
        exit 2
        ;;
esac

repo_root="$(cd "$(dirname "$0")/.." && pwd)"
dest_root="${repo_root}/${dest_rel}"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

# The release asset first: it is what oracle-survey.sh users build from, and
# some proxies refuse the archive/codeload endpoint. The tag archive is the
# fallback for tags without a release tarball.
release_url="https://github.com/qpdf/qpdf/releases/download/${tag}/qpdf-${tag#v}.tar.gz"
archive_url="https://github.com/qpdf/qpdf/archive/refs/tags/${tag}.tar.gz"
echo "==> Fetching ${release_url}"
if ! curl -fL --retry 3 -o "${work}/qpdf.tar.gz" "${release_url}"; then
    echo "==> Falling back to ${archive_url}"
    curl -fL --retry 3 -o "${work}/qpdf.tar.gz" "${archive_url}"
fi

echo "==> Extracting"
tar -xzf "${work}/qpdf.tar.gz" -C "${work}"

src_root="$(find "${work}" -maxdepth 1 -mindepth 1 -type d -name "qpdf-*" | head -n1)"
if [[ -z "${src_root}" || ! -d "${src_root}/qtest" || ! -d "${src_root}/qpdf/qtest" \
      || ! -d "${src_root}/zlib-flate/qtest" || ! -d "${src_root}/compare-for-test/qtest" ]]; then
    echo "error: extracted tree does not contain qtest/, qpdf/qtest/, zlib-flate/qtest/, or compare-for-test/qtest/" >&2
    exit 1
fi

mkdir -p "${dest_root}"
dst_qtest="${dest_root}/qtest"
dst_qpdf_qtest="${dest_root}/qpdf-qtest"
dst_zf_qtest="${dest_root}/zlib-flate-qtest"
dst_compare_qtest="${dest_root}/compare-for-test-qtest"

echo "==> Refreshing ${dst_qtest}"
rm -rf "${dst_qtest}"
cp -a "${src_root}/qtest" "${dst_qtest}"

echo "==> Refreshing ${dst_qpdf_qtest}"
rm -rf "${dst_qpdf_qtest}"
cp -a "${src_root}/qpdf/qtest" "${dst_qpdf_qtest}"

echo "==> Refreshing ${dst_zf_qtest} and ${dst_compare_qtest}"
rm -rf "${dst_zf_qtest}" "${dst_compare_qtest}"
cp -a "${src_root}/zlib-flate/qtest" "${dst_zf_qtest}"
cp -a "${src_root}/compare-for-test/qtest" "${dst_compare_qtest}"

# qpdf 12.4 checks the generated shell completions against the top-level
# completions/ tree (completion.test reads ../../../completions from
# qpdf/qtest/qpdf). Older releases ship the tree too but do not read it.
dst_completions="${dest_root}/completions"
rm -rf "${dst_completions}"
if [[ -d "${src_root}/completions" ]]; then
    echo "==> Refreshing ${dst_completions}"
    cp -a "${src_root}/completions" "${dst_completions}"
fi

echo "==> Recording upstream tag"
printf '%s\n' "${tag}" > "${dest_root}/UPSTREAM_TAG"

echo "==> Done. Summary:"
{
    printf '  qtest:      %s files, %s\n' \
        "$(find "${dst_qtest}" -type f | wc -l | tr -d ' ')" \
        "$(du -sh "${dst_qtest}" | cut -f1)"
    printf '  qpdf-qtest: %s files, %s\n' \
        "$(find "${dst_qpdf_qtest}" -type f | wc -l | tr -d ' ')" \
        "$(du -sh "${dst_qpdf_qtest}" | cut -f1)"
    printf '  helpers:    %s files\n' \
        "$(find "${dst_zf_qtest}" "${dst_compare_qtest}" -type f | wc -l | tr -d ' ')"
    printf '  tag:        %s\n' "${tag}"
}
