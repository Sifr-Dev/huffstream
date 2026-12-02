# Changes

## 0.1.0

Initial release of `sifr-inflate` as a Rust library and CLI.

### Added

- Zero-dependency decoding of one gzip member with stored, fixed-Huffman and
  dynamic-Huffman DEFLATE blocks, multiple blocks, and overlapping matches.
- Optional gzip header fields `FEXTRA`, `FNAME`, `FCOMMENT` and `FHCRC`, with
  CRC-32 and ISIZE verification from the trailer.
- Library API: `inflate_raw`, `decompress_gzip` and `decompress_gzip_reader`.
- CLI `sifr-inflate FILE.gz|- [OUTPUT|-]` with `--max-input BYTES` and
  `--max-output BYTES`, both defaulting to 64 MiB.
- One compressed-input limit shared by named files and standard input. The reader
  stops at the limit and probes one extra byte instead of buffering an oversized
  stream.
- Output checks before every stored copy, literal and match, with allocation
  failure returned as an error.
- Python `zlib`/`gzip` differential fixtures, a named conformance corpus, a
  truncation sweep, and a deterministic dependency-free mutation harness.
- Sanitizer and Miri jobs in CI.

### Format contract

- Exactly one gzip member is accepted. Concatenated members and trailing bytes
  are rejected, unlike `gzip -d`.
- A code-length tree must be complete. A literal/length or distance tree may hold
  a single one-bit code; a distance tree may be empty when the block has no
  back-references. Oversubscribed trees, other incomplete shapes, and a missing
  end-of-block symbol are rejected.
- Symbols 286, 287, 30 and 31 are rejected when decoded.
- Reserved gzip flags, bad FHCRC, bad CRC-32, bad ISIZE and truncation are
  rejected.
- Raw zlib streams, zip archives and multi-member gzip files are outside the
  format contract.
