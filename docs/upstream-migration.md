# Moving the oracle to a newer qpdf release

## Current state (2027-01-02): the oracle is qpdf 12.4.4

flpdf's oracle pin moved from qpdf 11.9.0 to 12.4.4 (flpdf #2589, this
repository #206). The corpora were then swapped so that `vendor/` holds the
pinned corpus again:

| Corpus | Tree | Ledger | Judged in CI |
|---|---|---|---|
| pinned (v12.4.4) | `vendor/` | `parity/qtest-12.4.4.jsonl` + `allowlist.txt` | `qtest` job, blocking; `image-compare` and `large-file`, weekly; `oracle-target` checks the corpus against real qpdf 12.4.4 |
| former oracle (v11.9.0) | `vendor-v11.9.0/` | `parity/qtest-11.9.0.jsonl` | not run; kept for reference |

`QTEST_UPSTREAM=v11.9.0` still surveys the old corpus against its ledger
(`QTEST_FULL=1` required). The superseded lists below describe 11.9.0 rows
and are kept as history; they apply to no ledger that CI judges any more.
The rest of this page records how the move was made, and is the recipe for
the next one: vendor the new release as `vendor-<tag>/`, give it a ledger,
port until it has no failing rows, then flip the pin and swap the trees.

## How the 11.9.0 to 12.4.4 move was made

The parity ledger `parity/qtest-11.9.0.jsonl` was pinned to the qpdf release
in `vendor/UPSTREAM_TAG` (now `vendor-v11.9.0/UPSTREAM_TAG`). flpdf cannot be byte-identical to two qpdf releases at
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

## The target corpus and its ledger

Rows that exist only in the newer corpus (new `.test` files and new
`runtest` calls) are not in the 11.9.0 ledger at all. The target release is
therefore vendored whole beside the pinned one, with its own ledger. The
target was qpdf 12.4.3 until 2027-01-01, when it moved to 12.4.4 (see
"Target moved to 12.4.4" below):

| Corpus | Tree | Ledger | Judged in CI |
|---|---|---|---|
| pinned (v11.9.0) | `vendor/` | `parity/qtest-11.9.0.jsonl` + `allowlist.txt` | `qtest` job, blocking |
| target (v12.4.4) | `vendor-v12.4.4/` | `parity/qtest-12.4.4.jsonl` | `qtest-target` job, informational |

```bash
# Vendor (or refresh) the target corpus. completions/ comes along: qpdf
# 12.4's completion.test reads ../../../completions.
scripts/vendor-sync.sh v12.4.4 --dest vendor-v12.4.4

# Check the corpus itself against real qpdf 12.4.4 (CI: oracle-target job).
QTEST_UPSTREAM=v12.4.4 scripts/oracle-survey.sh build-12.4.4 /tmp/oracle/target

# Survey flpdf against it, then refresh the ledger from that run.
QTEST_UPSTREAM=v12.4.4 QTEST_VERIFY=0 QTEST_FULL=1 \
  QTEST_SURVEY_DIR=/tmp/survey/v12.4.4 scripts/run.sh
python3 scripts/target-ledger.py \
  /tmp/survey/v12.4.4/{harness.log,qtest-results.xml} --tag v12.4.4 \
  --pinned-ledger parity/qtest-11.9.0.jsonl \
  --output parity/qtest-12.4.4.jsonl --default-bead FLPDF-68
```

`QTEST_UPSTREAM` selects the corpus for `run.sh`, `oracle-survey.sh` and the
action's `upstream` input; unset means `vendor/`. A target run requires
`QTEST_FULL=1`, is not judged by `allowlist.txt` (it names 11.9.0 rows), and
rejects `QTEST_SUPERSEDED`. Both trees carry their own qtest driver, and the
run's datadir is laid out as `qpdf/qtest` under a root holding
`completions/`, as in the qpdf source tree.

Before flpdf ported qpdf 12.4.3's bound on hint-table shared object counts,
bound-checks 5 and 6 made it reserve about 6 GiB on this corpus, and on a
GitHub runner that killed the runner (the job showed as cancelled). The
`qtest-target` jobs keep passing `memory-limit-mb: "4096"`
(`QTEST_MEMORY_LIMIT_MB`) so that a future allocation of that size turns into
an ordinary failed row instead.

`target-ledger.py` keeps the triage already in the ledger: a non-passing row
with the same id and description keeps its state, rationale, owner and bead.
A row that now passes becomes `passing`. A new non-passing row inherits a
`represented`, `excluded` or `applicable` decision from the pinned ledger when
its suite and description match one (the C ABI rows), and is otherwise
`failing` with an "unclassified" rationale under `--default-bead`. Failing
rows name a Plane work item (`FLPDF-<n>`) in the `bead` field; the verifier
accepts those keys beside the older beads ids.

### Target moved to 12.4.4 (2027-01-01)

By the time every 12.4.3 row passed (2971 passing, 0 failing), qpdf 12.4.4
(2026-12-20) was out, so the oracle moves there instead. `vendor-v12.4.3/` and
its ledger were replaced by `vendor-v12.4.4/` and `parity/qtest-12.4.4.jsonl`.
12.4.4 mostly adds rows and fixtures (27 rows, almost all for security
fixes). Two existing expectations changed: `linearization 11`, whose `/T`
mismatch warning gained its closing parenthesis, and `linearization 329`
(`xref-compressed-in-compressed.out`), where an object stream stored in
another object stream is now rejected.

qpdf 12.4.4 on its own corpus: 3043 passes and 4 expected failures of 3048
(`completion 3` fails only when the survey runs as root; see the README).
flpdf (main 58bb5ed) on it: **2975 passing of 3048**; 23 rows fail, all under
FLPDF-68 (`arg-parsing 24`, `bound-checks 7`-`10`, `deterministic-id 41`,
`encryption 301`, `interactive-form 16`-`18`, `linearization 11`,
`329`-`331`, `name-number-trees 7`-`9`, `replace-input 10`,
`specific-bugs 28`-`31` and `33`). `completion 3` is recorded as passing:
its fixtures are unchanged from 12.4.3, where it passed on a GitHub runner.

First port batch (flpdf branch `claude/project-thread-52zgek`): object
stream nesting and stream-as-/Length rejection, the empty RC4 key, the JSON
encryption methods, the linearization hint-table bounds, `/T` at end of file,
linearized files without pages, `.` in `--pages` with `--empty`, the
`--replace-input` temporary file, the name/number tree revisit stop and
`test_driver 104`. 2994 passing; left: `deterministic-id 41` and
`interactive-form 16`-`18`.

Second port batch: the 12.4.4 form-field walks (100-parent depth limit,
loop detection from depth ten, 4096-byte qualified-name truncation),
`traverseField` in full (unnamed and bad fields, invalid top-level
`/Parent` removal, fields with two parents) and `test_driver` 103, 105 and
106. 2998 passing, 0 failing.

### First survey (2026-12-24, flpdf v0.11.0 / d4d0bb4)

qpdf 12.4.3 on its own corpus: 3016 passes and 4 expected failures of 3021.
The one failure, `completion 3`, drives an interactive bash through a pty and
failed only in the sandbox the survey ran in; the `oracle-target` job checks
it on a GitHub runner.

flpdf on the 12.4.3 corpus: **2772 passing of 3019** (the 11.9.0 corpus:
2813 of 2862). The 247 other rows:

| Phase | Plane | Rows | Upstream changed the row | Row added after 11.9.0 | Fixture or command changed |
|---|---|---:|---:|---:|---:|
| 2a parser and xref recovery | FLPDF-61 | 53 | 38 | 15 | 0 |
| 2b object model and page tree | FLPDF-62 | 27 | 24 | 3 | 0 |
| 2c writer, linearization, deterministic ID | FLPDF-63 | 41 | 18 | 16 | 7 |
| 2d JSON | FLPDF-64 | 7 | 0 | 1 | 6 |
| 2e document helpers | FLPDF-65 | 12 | 3 | 5 | 4 |
| 2f CLI options and job | FLPDF-66 | 52 | 7 | 40 | 5 |
| test helper programs | FLPDF-67 | 5 | | | |
| C ABI rows carried from 11.9.0 (`represented` 33, `excluded` 13) | | 46 | | | |
| upstream expected failures (`applicable`) | | 4 | | | |

"Upstream changed the row" means the matching 11.9.0 row is in
`superseded-v12.4.3.jsonl`; "fixture or command changed" means flpdf passes
the 11.9.0 row with the same description but not the 12.4.3 one. Two rows
are crashes rather than wording: `bound-checks 5` and `6` abort on a 6 GiB
allocation where 12.4.3 rejects the hint table (11.9.0 also dies, with
`std::bad_alloc`), and `qpdf-json 113` panics with "RefCell already
borrowed" (qpdf fixed the same case as #1814). All three now pass, and
bound-checks 3 with them: the same bound replaces its bit-stream overflow
with 12.4.3's message. That makes the 11.9.0 bound-checks 3 row, which
upstream 12.4.3 also fails, `failing` in `parity/qtest-11.9.0.jsonl`. The zopfli rows (`zopfli`,
`zf 10-11`) wait on whether zopfli falls under CLAUDE.md's DEFLATE exception.
