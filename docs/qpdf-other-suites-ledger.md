# qpdf test suites outside `qpdf/qtest`: disposition ledger

qpdf 11.9.0 ships qtest suites in five places. The parity manifest
(`parity/qtest-11.9.0.jsonl`) only covers the suites this repository vendors
and runs. Its passing count is **not** a parity figure for qpdf's whole test
tree. This ledger records, area by area, how the other suites are handled.

Each area gets one of three dispositions:

- **vendored**: the qpdf qtest suite is vendored under `vendor/` and run by
  `scripts/run.sh` through a shim, so its rows are in the manifest.
- **native**: the behavior is covered by flpdf's own Rust tests, which are
  checked against qpdf output (golden files or a live qpdf oracle). The suite
  is not vendored because it drives a C++ test program (`libtests/*.cc`)
  rather than the `qpdf` CLI.
- **excluded**: the suite tests C++ or C scaffolding with no Rust
  counterpart. The reason is given in the row.

| Location | Suite | Disposition | Where / why |
|---|---|---|---|
| `qpdf/qtest` | all | vendored | `vendor/qpdf-qtest` |
| `zlib-flate/qtest` | zf | vendored | `vendor/zlib-flate-qtest` |
| `compare-for-test/qtest` | compare | vendored | `vendor/compare-for-test-qtest` |
| `fuzz/qtest` | fuzz | native | `fuzz/fuzz_targets/*` in flpdf (`roundtrip`, `writer`, `pages`, `json`, …) replay qpdf's fuzz corpus and OSS-Fuzz reproducers from `tests/fixtures/fuzz_regressions/qpdf` |
| `examples/qtest` | 22 suites | native | Ported as Rust examples tests in flpdf, compared byte for byte with the outputs the qpdf examples produce. C-API examples are excluded: see below |

## `libtests/qtest`

| Suite | Disposition | Where / why |
|---|---|---|
| aes | native | `crates/flpdf/src/pipeline/aes.rs` unit tests |
| arg_parser | excluded | Tests the C++ `QPDFArgParser` class. flpdf uses clap for the parser shell; the qpdf argv grammar is covered by `vendor/qpdf-qtest` `arg-parsing` and `completion` rows |
| ascii85 | native | `crates/flpdf/src/pipeline/ascii85_decoder.rs` unit tests |
| base64 | native | `crates/flpdf/src/pipeline/base64.rs` unit tests |
| bits | native | `crates/flpdf/src/bit_stream.rs`, `bit_writer.rs` unit tests |
| buffer | excluded | C++ `Buffer` class; Rust uses `Vec<u8>` |
| closedfile | excluded | C++ `ClosedFileInputSource`; no Rust counterpart |
| cxx11 | excluded | Checks C++11 language features |
| dct | native | `crates/flpdf/src/pipeline/dct.rs` unit tests. qpdf delegates full DCT coverage to `examples/qtest/create.test` |
| flate | native | `crates/flpdf/src/pipeline/flate.rs` unit tests |
| hex | native | `crates/flpdf/src/pipeline/ascii_hex.rs` unit tests |
| input_source | native | `crates/flpdf/src/input_source.rs` unit tests |
| json | native | `crates/flpdf/src/json` unit tests |
| json_handler | native | `crates/flpdf/tests/json_handler_tests.rs` |
| json_parse | native | `crates/flpdf/tests/json_parse_tests.rs` |
| logger | native | `crates/flpdf/tests/qpdf_logger_tests.rs`, `pdf_logger_tests.rs` |
| logger_c (program) | excluded | C ABI wrapper of the logger, run from `logger.test` |
| lzw | native | `crates/flpdf/src/pipeline/lzw.rs` unit tests |
| main_from_wmain (program) | excluded | Windows C++ `main` entry helper |
| matrix | native | `crates/flpdf/tests/matrix_tests.rs` |
| md5 | native | `crates/flpdf/src/md5.rs`, `pipeline/md5.rs` unit tests |
| nntree | native | `crates/flpdf/src/nntree.rs` unit tests, `crates/flpdf/tests/nntree_logger_failure_tests.rs` |
| numrange | native | `crates/flpdf/src/qutil.rs`, `job/page_range.rs` unit tests |
| ph | excluded | C++ `PointerHolder`; Rust uses ownership |
| pl_function | excluded | C++ `Pl_Function` callback adapter; Rust closures need no adapter |
| predictors | native | `crates/flpdf/src/pipeline/png_filter.rs`, `tiff_predictor.rs` unit tests |
| qintc | excluded | C++ integer-conversion helpers; Rust uses checked `TryFrom` |
| qutil | native | `crates/flpdf/src/qutil.rs` unit tests |
| random | excluded | C++ random-provider plumbing; flpdf uses the OS RNG directly |
| rc4 | native | `crates/flpdf/src/pipeline/rc4.rs` unit tests |
| runlength | native | `crates/flpdf/src/pipeline/run_length.rs` unit tests |
| sha2 | native | `crates/flpdf/src/pipeline/sha2.rs` unit tests |
| sparse_array | excluded | C++ `SparseOHArray` container; not part of the public model |
| version | native | `crates/flpdf/tests/pdf_version_tests.rs`, `crates/flpdf-cli/tests/cli_version.rs` |
| concatenate (program) | excluded | C++ `Pl_Concatenate` test program run from `runlength.test`; the stage itself is covered by `crates/flpdf/src/pipeline/concatenate.rs` unit tests |

## `examples/qtest` C-API suites

`c-objects`, `extend-c-api`, `linearize` (`pdf-linearize.c`), `npages`
(`pdf-npages.c`), `qpdfjob-c` and `save-attachment` (C half) drive the qpdf C
ABI. They are excluded on the same ABI-only ground as
[`qpdf-ctest-inventory.md`](qpdf-ctest-inventory.md#abi-only-scope). Their
portable halves (page count, linearization check, attachment save) are
covered by the vendored `qpdf/qtest` CLI rows.
