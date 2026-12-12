<div align="center">

<p align="center"><img src="assets/brand/product.svg" alt="huffstream" width="64" height="64"></p>

# huffstream

```text
█   █ █   █ █████ █████  ████ █████ ████  █████  ███  █   █
█   █ █   █ █     █     █       █   █   █ █     █   █ ██ ██
█████ █   █ ████  ████   ███    █   ████  ████  █████ █ █ █
█   █ █   █ █     █         █   █   █  █  █     █   █ █   █
█   █  ███  █     █     ████    █   █   █ █████ █   █ █   █
```

**A DEFLATE (RFC 1951) and gzip (RFC 1952) decoder in Rust with no dependencies and explicit limits.**

<p>
  <img alt="Rust 2021" src="https://img.shields.io/badge/RUST-2021-dea584?style=for-the-badge&logo=rust&logoColor=white&labelColor=05070a">
  <img alt="Dependencies: none" src="https://img.shields.io/badge/DEPENDENCIES-NONE-39c5cf?style=for-the-badge&labelColor=05070a">
  <img alt="Tests: 14 Cargo tests plus 600 differential members" src="https://img.shields.io/badge/TESTS-14_CARGO_%2B_600_DIFFERENTIAL-39c5cf?style=for-the-badge&labelColor=05070a">
  <img alt="License MIT" src="https://img.shields.io/badge/LICENSE-MIT-2ea043?style=for-the-badge&labelColor=05070a">
  <img alt="CI" src="https://github.com/Sifr-Dev/huffstream/actions/workflows/verification.yml/badge.svg">
</p>

</div>

huffstream decodes a gzip member with a decoder written directly from the RFCs.
It links no zlib, pulls no crates, and refuses input or output beyond limits you
set. Use it when you need a small decoder you can audit in one sitting, or strict
decoding that fails closed on malformed, truncated, oversized, or multi-member
input. It is a reference library, not a replacement for zlib where throughput is
the deciding factor.

The crate and the command are named `huffstream`; the repository is huffstream.
It is not published to crates.io.

<p align="center"><a href="README.ar.md">العربية</a> · <strong>English</strong></p>

## What it decodes

- One complete gzip member (RFC 1952), with stored, fixed-Huffman, and
  dynamic-Huffman DEFLATE blocks (RFC 1951).
- Multiple blocks per member, including a final block selected by `BFINAL`.
- Back-references that overlap their own output.
- Optional gzip header fields `FEXTRA`, `FNAME`, `FCOMMENT`, and `FHCRC`.
- CRC-32 and ISIZE from the gzip trailer.

It rejects reserved gzip flags, oversubscribed Huffman trees, incomplete trees
other than the single one-bit code RFC 1951 allows (plus an empty distance tree
in a block with no matches), symbols 286, 287, 30 and 31, truncated headers,
payloads and trailers, bad FHCRC, bad CRC-32, bad ISIZE, trailing bytes, and a
second gzip member. The exact tree policy is in
[docs/architecture.md](docs/architecture.md).

## What it deliberately does not do

- No encoder. This is a decoder only.
- No zlib (RFC 1950) wrapper, no zip archives, and no raw DEFLATE container
  detection. The gzip header is required.
- No multi-member mode. Exactly one member is accepted, which differs from
  `gzip -d` on concatenated files.
- No incremental decoding with a bounded window. The complete input and the
  complete output are held in memory before anything is written.
- No checksum beyond gzip's CRC-32 and ISIZE. There is no authentication.
- No coverage-guided fuzzing on every push. The mutation harness is
  deterministic and bounded.
- No sandbox, no CPU-time limit, and no constant-time claim.

## Limits

| Option | Default | Meaning |
|---|---|---|
| `--max-input <bytes>` | 64 MiB | Largest compressed member read from a file or stdin |
| `--max-output <bytes>` | 64 MiB | Largest decompressed output produced |

The same reader handles a named file and standard input, so both paths enforce
one compressed-input limit. The reader stops at the limit and probes one extra
byte to tell an exact fit from an oversized stream; it does not buffer the rest.
Every stored copy, literal, and match is checked against the output limit before
allocation. A failure produces no partial output because the CLI writes only
after CRC-32 and ISIZE pass.

A member larger than 64 MiB compressed or decompressed needs both limits raised.
Memory use is roughly the compressed size plus the decompressed size: about 79 MB
for the 65 MiB corpus below. See [docs/limits.md](docs/limits.md).

## Performance

Measured on 65 MiB of C headers collected from `/usr/include`, compressed with
`gzip -9` to 10,635,641 bytes, output discarded, best of five warm runs on an AMD
Ryzen 7 7435HS:

| Decoder | Time | Peak RSS | Throughput |
|---|---|---|---|
| `huffstream` (release) | 1.71 s | 79 MB | 38.0 MiB/s |
| `gzip -dc` (zlib 1.15) | 0.09 s | 2.5 MB | 722 MiB/s |

The decoder is about 19 times slower than zlib on this corpus. It searches a
canonical code table linearly for each symbol and validates every write. That is
the trade for a decoder small enough to read end to end. The output is
byte-identical to the source. The corpus and method are in
[docs/benchmarks.md](docs/benchmarks.md).

## Install

```sh
git clone https://github.com/Sifr-Dev/huffstream.git
cd huffstream
cargo build --release --locked
```

The binary is `./target/release/huffstream`. `cargo install --path .` puts it
on `PATH`. Python 3 is needed only for the differential and conformance oracles.

## Quick start

```console
$ printf 'huffstream reads gzip with no zlib.\n' > sample.txt
$ gzip -9 -c sample.txt > sample.txt.gz
$ ./target/release/huffstream sample.txt.gz
huffstream reads gzip with no zlib.

$ ./target/release/huffstream sample.txt.gz out.bin
$ cmp sample.txt out.bin && echo identical
identical

$ cat sample.txt.gz | ./target/release/huffstream -
huffstream reads gzip with no zlib.

$ ./target/release/huffstream --max-output 10 sample.txt.gz -
huffstream: output exceeds limit of 10 bytes
$ echo $?
1
```

The last positional argument is the output file. `-` means standard output.
With no output argument the decoded bytes go to standard output. The exit codes
are `0` for success, `1` for malformed, truncated, checksum-failing, or
limit-exceeding data, and `2` for usage or I/O errors. A closed output pipe is a
normal early exit.

## Library

```rust
use sifr_inflate::{decompress_gzip, decompress_gzip_reader, inflate_raw};

let plain = decompress_gzip(&member, 64 * 1024 * 1024)?;
let plain = decompress_gzip_reader(reader, 64 * 1024 * 1024, 64 * 1024 * 1024)?;
let (plain, compressed_bytes_used) = inflate_raw(&raw_deflate, 64 * 1024 * 1024)?;
```

All three return `Result<_, String>`. The string describes the format violation;
it never contains compressed payload bytes.

## Verification

```sh
cargo test --all-targets --locked
cargo test --test fuzz --locked -- 100000
python3 tests/differential.py target/debug/huffstream
python3 tests/conformance.py target/debug/huffstream --count 300
cargo clippy --all-targets --locked -- -D warnings
cargo fmt -- --check
```

The current results:

- 14 Cargo tests passed: 11 library tests and 3 CLI tests.
- 100,000 deterministic mutation inputs completed without a panic.
- 95 generated zlib fixtures and 15 crafted Huffman trees agreed with zlib.
- 36 malformed or truncated members and 1,000 seeded mutations agreed with the
  oracle.
- 23 named conformance cases passed, including all block types, multiple blocks,
  optional headers, bad CRC-32, bad ISIZE, truncation, trailing bytes, and the
  output limit.
- 683 strict truncation prefixes were rejected by both the decoder and zlib.
- 600 generated members matched byte for byte: 300 from Python zlib and 300 from
  system `gzip`.

The architecture is in [docs/architecture.md](docs/architecture.md), the
conformance evidence in [docs/verification.md](docs/verification.md), the limits
in [docs/limits.md](docs/limits.md), the timings in
[docs/benchmarks.md](docs/benchmarks.md), and contract changes in
[CHANGELOG.md](CHANGELOG.md). CI also builds with AddressSanitizer and
MemorySanitizer and runs Miri. The same documents are in Arabic in
[docs/ar/](docs/ar/).

<p align="center"><picture><source media="(prefers-color-scheme: light)" srcset="assets/brand/lockup-horizontal-light.svg"><img src="assets/brand/lockup-horizontal-dark.svg" alt="Sifr" width="240"></picture><br><sub><a href="https://sifr.is-a.dev/p/huffstream/">huffstream</a> · part of <a href="https://sifr.is-a.dev">Sifr</a> · <a href="assets/brand/README.md">Brand assets</a></sub></p>

## License

MIT. Copyright (c) 2026 Mohamed Salahy. See [LICENSE](LICENSE).
