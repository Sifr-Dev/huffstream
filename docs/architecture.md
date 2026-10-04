# Architecture

**English** | [العربية](ar/architecture.md)

`sifr-inflate` is one Rust crate with no third-party dependencies. The library
decodes exactly one gzip member into a `Vec<u8>`; the CLI reads a file or
standard input through the same bounded reader and writes the verified result to
a file or standard output. Python's `zlib` and `gzip` modules and the system
`gzip` binary are test oracles only. They are not linked into the binary.

## Decoding pipeline

`src/lib.rs` contains the whole decoder.

`BitReader` owns the compressed slice and a bit position. DEFLATE packs bit
fields least-significant bit first, so `bits(n)` reads bit 0 of a byte before bit
1. Canonical Huffman codes are the exception: the decoder accumulates one bit at
a time and compares the accumulated value most-significant code-bit first, which
is the order RFC 1951 uses on the wire.

`Huffman::from_lengths` builds a canonical code table in two passes. The first
pass counts code lengths, rejects any length above 15, computes the Kraft
inequality as `left = left * 2 - count`, and rejects an oversubscribed tree when
`left` becomes negative. The second pass assigns canonical codes in symbol order
and records the longest code. `Huffman::decode` reads bits until it finds a
matching code or passes `max_length`, at which point the code cannot exist.

`inflate_raw` dispatches on `BTYPE`:

| `BTYPE` | Block |
|---|---|
| 0 | Stored. Aligns to a byte, checks `LEN` against the one's complement `NLEN`, copies `LEN` bytes, and rejects a truncated header or body. |
| 1 | Fixed Huffman. Literal/length lengths follow RFC 1951 section 3.2.6; the distance tree is 32 five-bit codes. |
| 2 | Dynamic Huffman. Reads `HLIT`, `HDIST` and `HCLEN`, builds the code-length tree, decodes the literal/length and distance lengths including repeat symbols 16, 17 and 18, then decodes the block. |
| 3 | Reserved and rejected. |

The block loop continues until a block with `BFINAL` set. Length and distance
extra bits are read least-significant bit first in widths from RFC 1951 section
3.2.5. A back-reference may overlap the bytes it produces: the copy loop reads
`out[start + offset]` and appends, so a distance shorter than the match length
repeats the bytes correctly. A distance greater than the output produced so far
is rejected. Symbols 286 and 287 in a literal/length tree and distance symbols
30 and 31 are rejected when they are decoded.

## Huffman tree policy

RFC 1951 section 3.2.7 allows an incomplete code only in a narrow case. The
decoder follows the policy zlib implements, so input is neither accepted more
loosely nor rejected more strictly than the reference implementation:

- A code-length tree must be complete. A code-length tree with no codes is
  rejected.
- A literal/length or distance tree may contain exactly one code of one bit.
  That is the only incomplete shape accepted. A single code longer than one bit,
  or an incomplete tree with more than one code, is rejected.
- A distance tree with no codes is accepted. It is legal when the block contains
  no back-references; the first attempted distance decode still fails.
- A dynamic literal/length tree must contain end-of-block symbol 256.
- An oversubscribed tree is always rejected.

## gzip container

`decompress_gzip` validates the 10-byte base header, the compression method, and
the reserved flag bits. It walks `FEXTRA`, `FNAME`, `FCOMMENT` and `FHCRC` in
order, checking each length and terminator. FHCRC is the low 16 bits of the
CRC-32 of the header bytes that precede it.

The decoder passes the payload slice to `inflate_raw`, which returns the number
of compressed bytes consumed by the final block. That count, not the input
length, locates the 8-byte trailer. The trailer must end exactly at the end of
the input, so trailing bytes and a second member are rejected. The stored CRC-32
is compared with the CRC-32 of the output and the stored ISIZE with the output
length modulo 2^32.

## Bounded input and output

`decompress_gzip_reader` fills a `Vec<u8>` from an arbitrary `Read`. It asks for
at most `input_limit` bytes, then probes a single extra byte to distinguish a
member that is exactly at the limit from an oversized stream. A short read does
not end the member; only a zero-length read does. The reader rejects a `Read`
implementation that reports more bytes than requested.

`reserve_output` runs before every stored copy, literal append and match copy. It
checks `out.len() + additional <= output_limit` with checked arithmetic, then
calls `try_reserve`; an allocation failure becomes an error. The output Vec is
never allowed to grow past the caller's limit.

Both limits are documented in [limits.md](limits.md). The decoder buffers the
complete compressed member and the complete output; it does not release output
before CRC-32 and ISIZE pass.

## Public API

```rust
pub fn inflate_raw(data: &[u8], limit: usize) -> Result<(Vec<u8>, usize), String>
pub fn decompress_gzip(data: &[u8], limit: usize) -> Result<Vec<u8>, String>
pub fn decompress_gzip_reader(
    reader: impl Read,
    limit: usize,
    input_limit: usize,
) -> Result<Vec<u8>, String>
```

`DEFAULT_OUTPUT_LIMIT` and `DEFAULT_INPUT_LIMIT` are both 64 MiB. The CLI applies
them unless `--max-output` or `--max-input` overrides them.

## Verification

The conformance corpus, differential comparisons, truncation sweeps and CI jobs
are described in [verification.md](verification.md). Timing and memory are in
[benchmarks.md](benchmarks.md).
