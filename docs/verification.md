# Verification

**English** | [العربية](ar/verification.md)

The evidence in this document comes from the commands shown, run on the machine
described at the end. The decoder is compared with two independent oracles:
Python's standard-library `zlib` and `gzip`, and the system `gzip` binary (zlib
1.15). The oracle creates the compressed bytes and judges the rejected cases; it
is never part of the decoder.

## Test commands

```sh
TMPDIR=/home/sifr/.cache/huffstream-tmp cargo test --all-targets --locked
TMPDIR=/home/sifr/.cache/huffstream-tmp python3 tests/differential.py target/debug/sifr-inflate
TMPDIR=/home/sifr/.cache/huffstream-tmp python3 tests/conformance.py target/debug/sifr-inflate --count 300
TMPDIR=/home/sifr/.cache/huffstream-tmp cargo test --test fuzz --locked -- 100000
cargo clippy --all-targets --locked -- -D warnings
cargo fmt -- --check
```

Results:

- `cargo test --all-targets`: 11 library tests passed, 0 failed; 3 CLI tests
  passed, 0 failed; the fuzz target ran its default 20,000 inputs.
- `tests/differential.py`: 95 generated stored/fixed/dynamic fixtures, 15 crafted
  Huffman trees, 36 malformed or truncated members, and 1,000 seeded mutations
  agreed with the oracle.
- `tests/conformance.py`: 23 named cases passed, 683 truncation prefixes were
  rejected by both the decoder and zlib, and 600 generated members matched byte
  for byte (300 compressed by Python zlib, 300 by system `gzip`).
- `cargo test --test fuzz -- 100000`: 100,000 deterministic mutation inputs
  completed with no panic.
- `cargo clippy -- -D warnings`: clean.
- `cargo fmt -- --check`: clean.

## Conformance matrix

Each row is one named case in `tests/conformance.py`. An accepted case must
produce exactly the original plaintext. A rejected case must exit 1, write
nothing to stdout, and report the stated error.

| Case | Required result | Observed |
|---|---|---|
| Stored block, 70,000 random bytes | accept | decoded byte-exact |
| Fixed Huffman block | accept | decoded byte-exact |
| Dynamic Huffman block | accept | decoded byte-exact |
| Multiple blocks from `Z_FULL_FLUSH` segments | accept | decoded byte-exact |
| Gzip header with FEXTRA, FNAME, FCOMMENT and FHCRC | accept | decoded byte-exact |
| Bad CRC-32 | reject | `CRC mismatch`, gzip rejects too |
| Bad ISIZE | reject | `ISIZE mismatch`, gzip rejects too |
| Empty input | reject | `not a gzip stream`, gzip rejects too |
| Reserved gzip flags | reject | `reserved gzip flags` |
| Concatenated second member | reject | `trailing data or concatenated gzip member` |
| One trailing byte | reject | `trailing data or concatenated gzip member` |
| Header cut at byte 5 | reject | exit 1, gzip rejects too |
| Payload cut in half | reject | exit 1, gzip rejects too |
| Trailer cut by three bytes | reject | exit 1, gzip rejects too |
| Output limit one byte below the plaintext | reject | `output exceeds limit` |

A concatenated second member is a deliberate difference: `gzip -dc` decodes both
members and exits 0, while this decoder rejects the file. `gzip -dc` also rejects
a trailing byte, but it writes the first member before reporting the error; this
decoder writes nothing. Every other rejected case with a gzip equivalent also
fails under `gzip`, apart from the output limit, which gzip does not have.

## Truncation sweep

For one stored, one fixed-Huffman, one dynamic-Huffman and one optional-header
member, every strict prefix was fed to the CLI and to `zlib.decompress` with the
gzip wrapper. All 683 prefixes were rejected by both. No prefix produced partial
stdout.

## Generated differential corpus

`tests/conformance.py --count 300` generates 300 inputs from four distributions:
uniform random bytes, random words from a fixed vocabulary, repeated lines, and
printable text. Each input is compressed with a random level from {0, 1, 6, 9}
and a random strategy from {default, fixed}. The same 300 plaintexts are also
compressed by system `gzip` at levels 1, 6 and 9.

- 300 Python `zlib` gzip members: output byte-identical to the plaintext.
- 300 system `gzip` members: output byte-identical to the plaintext and to
  `gzip -dc`.

The input sizes range from 0 to about 150,000 bytes per case. The random seed is
fixed, so the corpus is deterministic.

## Deterministic mutation harness

`tests/fuzz.rs` is not coverage-guided fuzzing. It starts from four seeds, flips
random bits, truncates, and feeds the result to all three public entry points. It
checks that the decoder returns a value or an error and never panics. The
100,000-input run is the largest local run; CI runs 100,000 on every push.

## Continuous integration

`.github/workflows/verification.yml` runs the unit and CLI tests, the
differential script, the conformance script, clippy, rustfmt and the 100,000
input mutation harness on every push and pull request. Two further jobs build
with AddressSanitizer and MemorySanitizer on nightly, and a Miri job interprets
the unit tests plus a short mutation run for Rust-level undefined behavior. CI
also asserts that the dependency graph has no third-party packages.

## Scope of the evidence

This is empirical evidence over a deterministic corpus, not a proof of RFC 1951
or RFC 1952 conformance for every possible stream. The decoder and zlib agree on
every accepted input in the corpus and on every rejected input except the
documented single-member rule. The corpus covers each block type, multiple
blocks, optional headers, all truncation points of four representative members,
corrupt checksums, and output-limit enforcement.

## Environment

- AMD Ryzen 7 7435HS, 8 cores and 16 threads, 15 GiB RAM.
- Linux 7.3.6-zen1-1-zen, x86_64.
- `rustc 1.100.0 (0ef1bc386 2025-01-06)`.
- `gzip 1.15`, Python 3.14.10.
- Builds used `TMPDIR=/home/sifr/.cache/huffstream-tmp`.
