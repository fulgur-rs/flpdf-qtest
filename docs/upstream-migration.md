# Moving the oracle to a newer qpdf release

The parity ledger `parity/qtest-11.9.0.jsonl` is pinned to the qpdf release in
`vendor/UPSTREAM_TAG`. flpdf cannot be byte-identical to two qpdf releases at
once, so while it moves to a newer release some 11.9.0 rows will start to
fail. This page describes how those rows are told apart from regressions.

## Superseded rows

A row is **superseded by `<tag>`** when real qpdf `<tag>` itself fails it: the
11.9.0 fixture or `.test` command no longer describes what upstream does. The
list is derived mechanically, by running the vendored 11.9.0 corpus against
upstream binaries:

```bash
# 1. Build each qpdf release once (CMake, tests included).
cmake -S qpdf-<ver> -B build-<ver> -DCMAKE_BUILD_TYPE=Release \
  -DBUILD_SHARED_LIBS=OFF -DBUILD_STATIC_LIBS=ON -DREQUIRE_CRYPTO_OPENSSL=ON
cmake --build build-<ver> --parallel

# 2. Run the vendored corpus against the pinned release and the target.
scripts/oracle-survey.sh build-11.9.0 /tmp/oracle/v11.9.0
scripts/oracle-survey.sh build-12.3.2 /tmp/oracle/v12.3.2

# 3. Rows whose outcome differs between the two runs.
python3 scripts/supersede-candidates.py \
  /tmp/oracle/v11.9.0/{harness.log,qtest-results.xml} \
  /tmp/oracle/v12.3.2/{harness.log,qtest-results.xml} \
  parity/qtest-11.9.0.jsonl --tag v12.3.2 \
  --output parity/superseded-v12.3.2.jsonl
```

The release tarballs are the `qpdf-<ver>.tar.gz` assets on the qpdf GitHub
releases page. A full oracle run takes under a minute.

If no row changed, the script writes no file (and removes an existing
`--output` file) and says to run without
`--superseded`; the verifier rejects an empty allowance on purpose.

`verify-parity-manifest.py --superseded parity/superseded-<tag>.jsonl` (or
`QTEST_SUPERSEDED=… scripts/run.sh`) then accepts a failure on a listed
`passing` row and reports it under "Superseded by `<tag>`" instead of as a
stale outcome. A failure on any other `passing` row is still a validation
error. Nothing in CI sets the allowance yet: it is switched on once the
target release is chosen.

## Current lists (2026-12-19)

| Target | Rows changed vs 11.9.0 | File |
|---|---|---|
| v12.3.2 | 82 | `parity/superseded-v12.3.2.jsonl` |
| v12.4.3 | 99 | `parity/superseded-v12.4.3.jsonl` |

The v12.4.3 list is a strict superset of the v12.3.2 list. The 17 extra rows
are 13 in `linearization`, 2 in `output-redirection`, and one each in
`bound-checks` and `specific-bugs`.

The baseline run of qpdf 11.9.0 has no failures (2812 passes and 3 expected
failures out of 2815; the 4 rows not in the manifest are
`c-api-key`, which the ledger did not track then; it now has four `passing`
rows). The 82 and 99 counts above
are therefore all real upstream changes, not harness artifacts. Example:
`keep-files-open` fails under 12.3.2 because `--verbose` gained
"checking for shared resources" lines and lost per-file "processing" lines.

The helper-program suites added on 2026-12-22 (`zlib-flate` 1-9 from
`vendor/zlib-flate-qtest/zf.test` and `compare` 1-38 from
`vendor/compare-for-test-qtest/compare.test`) pass unchanged against the
qpdf 12.4.3 `zlib-flate` and `qpdf-test-compare` binaries, so they add no
superseded rows. qpdf 12.x rewrote `zf.test` around zopfli; those new rows
belong to the target-release ledger below.

## What this does not cover

Rows that exist only in the newer corpus (new `.test` files and new
`runtest` calls) are not in the 11.9.0 ledger at all. They belong to a second,
informational ledger vendored from the target release, which is the next step
of the migration.
