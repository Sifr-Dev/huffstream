<div align="center">

<img src="assets/banner.svg" alt="huffstream — gzip and DEFLATE decoder" width="100%">

# huffstream

**Zero-dependency DEFLATE (RFC 1951) and gzip (RFC 1952) decoder in Rust.**

<p>
  <img alt="Rust 2021" src="https://img.shields.io/badge/RUST-2021-dea584?style=for-the-badge&logo=rust&logoColor=white&labelColor=05070a">
  <img alt="Build: Cargo" src="https://img.shields.io/badge/BUILD-CARGO-c8cdd7?style=for-the-badge&labelColor=05070a">
  <img alt="Tests: 14 cargo + 100k fuzz inputs" src="https://img.shields.io/badge/TESTS-14_CARGO_%2B_100K_FUZZ-39c5cf?style=for-the-badge&labelColor=05070a">
  <img alt="License MIT" src="https://img.shields.io/badge/LICENSE-MIT-2ea043?style=for-the-badge&labelColor=05070a">
  <img alt="CI" src="https://github.com/Sifr-Dev/huffstream/actions/workflows/verification.yml/badge.svg">
</p>

</div>

> huffstream decodes one gzip member from scratch, checks
> every structure the format defines, and refuses anything larger or stranger
> than its configured limits.

<p align="center"><a href="README.ar.md">العربية</a> · <strong>English</strong></p>

## What it is

This project implements the DEFLATE decompressor and the gzip container directly from
the RFCs: stored blocks, fixed Huffman blocks, dynamic Huffman blocks,
back-references including overlapping copies, optional gzip header fields,
FHCRC, CRC-32 and ISIZE. It uses no zlib and no external crates, at build time or
runtime; Python's `zlib`/`gzip` are only test oracles.

The crate and binary are both named `sifr-inflate`.

## Current capabilities

- **All three DEFLATE block types** — stored, fixed Huffman and dynamic Huffman
  (`src/lib.rs`; unit tests, 95 zlib-generated fixtures in
  `tests/differential.py`).
- **gzip container handling** — optional header fields, FHCRC, CRC-32, ISIZE and
  exact member length are verified (`src/lib.rs`; fixtures
  `tests/fixtures/*.gz`).
- **Huffman validation** — oversubscribed trees, invalid incomplete trees,
  unused symbols 30/31 and 286/287, and empty literal trees are rejected
  (`docs/architecture.md`, `src/lib.rs`).
- **Bounded decoding** — 64 MiB default compressed-input and decompressed-output
  limits, both configurable (`DEFAULT_INPUT_LIMIT`, `DEFAULT_OUTPUT_LIMIT`,
  `--max-input`, `--max-output`); the same limit applies to files and stdin and
  reading stops one byte past it rather than buffering the whole oversized
  stream (`src/main.rs`, `src/lib.rs`).
- **Explicit failure contract** — malformed or truncated input exits 1, usage and
  I/O errors exit 2, and a broken stdout pipe is treated as a normal early exit
  (`SECURITY.md`, `src/main.rs`; `tests/cli.rs`).
- **Single-member policy** — exactly one gzip member; trailing bytes and
  concatenated members are rejected (`SECURITY.md`; differential suite).
- **14 Cargo tests** (11 library, 3 CLI).
- **Differential oracle** — 95 zlib/gzip fixtures, 15 crafted incomplete/complete
  Huffman blocks judged by zlib, 36 malformed/truncated cases, 1,000 seeded
  mutations, fragmented stdin at six chunk sizes, plus limit and trailing-data
  behaviour (`tests/differential.py`).
- **Deterministic fuzz harness** — 100,000 arbitrary/mutation inputs
  (`cargo test --test fuzz --locked -- 100000`).
- **CI matrix** — stable tests, clippy, rustfmt, nightly ASan and MSan builds,
  and Miri for undefined behaviour (`verification.yml`).

## Quick start

```sh
git clone https://github.com/Sifr-Dev/huffstream.git
cd huffstream
cargo build --release
./target/release/sifr-inflate file.gz                 # stdout
./target/release/sifr-inflate file.gz out.bin         # to a file
./target/release/sifr-inflate --max-output 1048576 file.gz -
cat file.gz | ./target/release/sifr-inflate -
```

The CLI buffers the complete input and output before writing, so it is not an
incremental decoder.

## Verification

```sh
cargo test --all-targets --locked
cargo build --locked
python3 tests/differential.py target/debug/sifr-inflate
cargo clippy --all-targets --locked -- -D warnings
cargo fmt -- --check
cargo test --test fuzz --locked -- 100000
```

Observed on this machine (2026-11-28; Rust 1.100.0, Python 3.14.10, AMD Ryzen 7
7435HS, Linux 7.3.4):

```text
11 library tests, 3 CLI tests: 14 passed, 0 failed
PASS 95 zlib/gzip stored/fixed/dynamic fixtures (seed 335634)
PASS 15 crafted incomplete/complete Huffman blocks agree with zlib
PASS 36 malformed/truncated cases; 1000 mutations safe and oracle-consistent
PASS fragmented stdin at 1/2/3/7/31/4096-byte boundaries
PASS 100000 deterministic arbitrary/mutation inputs (seed 0x51f12d3ea4b5c697)
```

`SECURITY.md` states the failure and memory contract; `docs/architecture.md`
documents the decoder and the RFC 1951 incomplete-code policy; `CHANGELOG.md`
records contract changes. CI additionally runs ASan, MSan and Miri (there is no
Rust UBSan backend; Miri covers undefined behaviour in Rust terms).

## Architecture

| Path | Responsibility |
|---|---|
| `src/lib.rs` | Bit reader, Huffman tables, block decoders, gzip header/trailer, limits |
| `src/main.rs` | CLI: limit flags, file/stdin reads, output writing, exit codes |
| `tests/cli.rs` | Process-level failure and limit behaviour |
| `tests/fuzz.rs` | Deterministic arbitrary-input/mutation harness (`harness = false`) |
| `tests/differential.py` | Independent zlib/gzip oracle and crafted-stream checks |
| `tests/fixtures/` | Committed gzip streams for incomplete-Huffman regressions |

## Benchmarks

Decompression of a 61 MiB text file compressed to 9.2 MiB with `gzip -9`, output
discarded, best of three runs, page cache warm.

- **Hardware:** AMD Ryzen 7 7435HS (8C/16T), 15 GiB RAM, Linux 7.3.4-zen2 x86_64.
- **Workload:** 1.2 M lines of eight random words plus an index; `gzip -9`.
- **Methodology:** `/usr/bin/time -f "%e s %M KB"` around
  `sifr-inflate big.txt.gz > /dev/null` and `gzip -dc big.txt.gz > /dev/null`.

| Decoder | Time | Peak RSS | Throughput |
|---|---|---|---|
| `sifr-inflate` (release) | 0.97 s | 75 MB | ≈ 63 MiB/s |
| `gzip -dc` (zlib) | 0.10 s | 4–228 MB | ≈ 610 MiB/s |

The CLI buffers the whole input and output, which explains the 75 MB RSS; zlib's
figure varies with its window and allocator. This implementation is not
optimised for speed — it is written for auditability and strict validation — and
is roughly 10× slower than zlib on this workload.

## Limitations

- Decompression only. There is no compressor.
- Exactly one gzip member; concatenated members and trailing bytes are rejected,
  unlike `gzip.decompress`.
- Raw zlib streams, zip archives and multi-member `.gz` files are out of scope.
- Not incremental: input, decoded output and the optional output file are held
  in memory before writing.
- Defaults cap both compressed input and decompressed output at 64 MiB; raise
  both with `--max-input`/`--max-output`.
- No protection against CPU-exhaustion inputs beyond the size limits; no
  constant-time or sandboxing claims (`SECURITY.md`).
- No checksum/hash beyond gzip's CRC-32 and ISIZE.

## Roadmap (NOT IMPLEMENTED)

- Streaming/incremental decode with bounded ring buffers.
- A matching compressor.
- zlib (RFC 1950) container support.
- Optional multi-member mode that matches `gzip -d`.
- Fuzzing integrated into the required per-push CI job rather than a bounded
  deterministic harness.

## License

MIT. See [LICENSE](LICENSE).

---

<p align="center">
  <img src="assets/negative-mark.svg" alt="Negative mark" width="40" height="40"><br>
  Part of the <strong>Negative</strong> portfolio · <a href="README.ar.md">العربية</a>
</p>
