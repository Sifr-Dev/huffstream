<div align="center">

<img src="assets/banner.svg" alt="huffstream — gzip and DEFLATE decoder" width="100%">

# huffstream

```text
█   █ █   █ █████ █████  ████ █████ ████  █████  ███  █   █
█   █ █   █ █     █     █       █   █   █ █     █   █ ██ ██
█████ █   █ ████  ████   ███    █   ████  ████  █████ █ █ █
█   █ █   █ █     █         █   █   █  █  █     █   █ █   █
█   █  ███  █     █     ████    █   █   █ █████ █   █ █   █
```

**Zero-dependency DEFLATE (RFC 1951) and gzip (RFC 1952) decoder in Rust.**

<p>
  <img alt="Rust 2021" src="https://img.shields.io/badge/RUST-2021-dea584?style=for-the-badge&logo=rust&logoColor=white&labelColor=05070a">
  <img alt="Build: Cargo" src="https://img.shields.io/badge/BUILD-CARGO-c8cdd7?style=for-the-badge&labelColor=05070a">
  <img alt="Tests: 14 cargo + 100k fuzz inputs" src="https://img.shields.io/badge/TESTS-14_CARGO_%2B_100K_FUZZ-39c5cf?style=for-the-badge&labelColor=05070a">
  <img alt="License MIT" src="https://img.shields.io/badge/LICENSE-MIT-2ea043?style=for-the-badge&labelColor=05070a">
  <img alt="CI" src="https://github.com/Sifr-Dev/huffstream/actions/workflows/verification.yml/badge.svg">
</p>

</div>

Decompress a `.gz` file with a decoder written from the RFCs, with no zlib and no
dependencies. It checks every structure the format defines and refuses input or
output beyond limits you can set.

<p align="center"><a href="README.ar.md">العربية</a> · <strong>English</strong></p>

Use it when you want strict, auditable gzip decoding. It is about ten times
slower than zlib on a 65 MiB file (0.64 s against 0.07 s), so do not use it where
speed matters.

## Install

```sh
git clone https://github.com/Sifr-Dev/huffstream.git
cd huffstream
cargo build --release --locked
```

The binary is `./target/release/sifr-inflate`, and `cargo install --path .` puts
it on `PATH`. The crate and the command are both named `sifr-inflate`; the
repository is called huffstream. Python 3 is only needed for the differential
oracle.

## Run it

```console
$ printf 'huffstream reads gzip with no zlib.\n' > sample.txt
$ gzip -9 -c sample.txt > sample.txt.gz
$ ./target/release/sifr-inflate sample.txt.gz
huffstream reads gzip with no zlib.

$ ./target/release/sifr-inflate sample.txt.gz out.bin
$ cmp sample.txt out.bin && echo identical
identical

$ cat sample.txt.gz | ./target/release/sifr-inflate -
huffstream reads gzip with no zlib.
```

The last argument is the output file, and `-` means stdout. The CLI buffers the
whole input and the whole output before writing, so it is not an incremental
decoder.

## Options

| Option | Meaning |
|---|---|
| `--max-input <bytes>` | Largest compressed input accepted. Default 64 MiB. |
| `--max-output <bytes>` | Largest decompressed output accepted. Default 64 MiB. |

Limits apply the same way to a named file and to stdin, and reading stops one
byte past the limit instead of buffering the rest.

## Exit codes

- `0` success.
- `1` the data is malformed, truncated, fails a checksum, or crosses a limit.
- `2` usage or I/O error.
- A closed output pipe is a normal early exit.

```console
$ ./target/release/sifr-inflate --max-output 10 sample.txt.gz -
sifr-inflate: output exceeds limit of 10 bytes
$ echo $?
1
```

## What it accepts

Exactly one gzip member, with stored, fixed-Huffman and dynamic-Huffman blocks,
optional header fields, FHCRC, CRC-32 and ISIZE all verified. Oversubscribed
trees, invalid incomplete trees and the unused symbols 30, 31, 286 and 287 are
rejected. Concatenated members and trailing bytes are rejected, which differs
from `gzip -d`.

## Limits

- Decompression only. There is no compressor.
- Not incremental: input and output are held in memory before writing (about
  80 MB for a 65 MiB member).
- No raw zlib streams, zip archives or multi-member files.
- Size limits are the only protection against inputs that burn CPU. There is no
  sandboxing and no constant-time claim. See [SECURITY.md](SECURITY.md).

## What it does not do

- No compressor and no streaming decode with bounded buffers.
- No zlib (RFC 1950) container and no multi-member mode that matches `gzip -d`.
- No checksum beyond gzip's CRC-32 and ISIZE.
- The fuzz harness stays a bounded deterministic job rather than a coverage-led
  fuzzer on every push.

## Testing

```sh
cargo test --all-targets --locked
cargo build --locked
python3 tests/differential.py target/debug/sifr-inflate
cargo clippy --all-targets --locked -- -D warnings
cargo fmt -- --check
cargo test --test fuzz --locked -- 100000
```

```console
$ cargo test --all-targets --locked
running 11 tests
test result: ok. 11 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out
running 3 tests
test result: ok. 3 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out

$ python3 tests/differential.py target/debug/sifr-inflate
PASS 95 zlib/gzip stored/fixed/dynamic fixtures (seed 335634)
PASS 15 crafted incomplete/complete Huffman blocks agree with zlib
PASS committed incomplete-Huffman fixtures are rejected by CLI and Python gzip
PASS identical compressed-input limits for file and stdin around the boundary
PASS fragmented stdin at 1/2/3/7/31/4096-byte boundaries
PASS 36 malformed/truncated cases; 1000 mutations safe and oracle-consistent
PASS output limit and single-member/no-trailing-data behavior
```

14 Cargo tests, 95 zlib fixtures, 36 malformed cases, 1,000 seeded mutations and
a 100,000-input deterministic harness. CI also builds under AddressSanitizer and
MemorySanitizer and runs Miri for undefined behaviour. The decoder and the RFC
1951 incomplete-code policy are in [docs/architecture.md](docs/architecture.md),
the timings are in [docs/benchmarks.md](docs/benchmarks.md), and
[CHANGELOG.md](CHANGELOG.md) records contract changes.

## License

MIT, see [LICENSE](LICENSE).

---

<p align="center">
  <img src="assets/negative-mark.svg" alt="Negative mark" width="40" height="40"><br>
  <a href="README.ar.md">العربية</a>
</p>
