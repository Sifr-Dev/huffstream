# Limits

**English** | [العربية](ar/limits.md)

The decoder enforces one compressed-input limit and one decompressed-output
limit. They are independent and both are explicit.

| Limit | Library | CLI | Default |
|---|---|---|---|
| Compressed input | `input_limit` argument to `decompress_gzip_reader` | `--max-input BYTES` | 64 MiB (67,108,864 bytes) |
| Decompressed output | `limit` argument to every decode function | `--max-output BYTES` | 64 MiB (67,108,864 bytes) |

`inflate_raw` and `decompress_gzip` have no input limit because the caller
already owns the slice. They enforce the output limit.

## Input limit

`decompress_gzip_reader` reads at most `input_limit` bytes. When the buffer is
full it asks the reader for one more byte:

- a zero-length read means the member ended exactly at the limit and is decoded;
- one byte means the stream is larger and is rejected with
  `compressed input exceeds limit of N bytes`.

The same code path handles a named file and standard input, so the limit cannot
differ between them. A file is not read to end before the limit is checked. The
CLI opens the file, wraps it in a `Read`, and passes the wrapper to the same
reader used for `-`.

## Output limit

Every write to the output buffer goes through `reserve_output`, which checks the
prospective length with checked addition before calling `try_reserve`. A stored
block, a literal, and a match each fail with
`output exceeds limit of N bytes` if they would cross the limit. Overflow of
`usize` is reported as `output size overflow`.

The CLI buffers the complete output and writes it only after the CRC-32 and
ISIZE checks pass. A limit failure, a malformed stream, or a checksum failure
therefore produces no partial output on stdout and no output file.

## Memory

The decoder holds the compressed member and the decompressed output at the same
time. Huffman tables are small vectors allocated per tree and dropped with the
block. There is no fixed memory ceiling: peak usage is roughly the compressed
size plus the decompressed size plus small overhead.

Measured on the benchmark in [benchmarks.md](benchmarks.md): a 68,157,440-byte
plaintext compressed to 10,635,641 bytes peaked at about 79 MB RSS, close to the
sum of the two buffers.

With the default limits, a member may be at most 64 MiB compressed and 64 MiB
decompressed. A larger member needs both `--max-input` and `--max-output` raised.
The library caller chooses the limits directly and must size them for the input
it expects.

## CPU and isolation

The output limit bounds the bytes produced, and therefore the work of a stream
that expands without bound. It is not a time limit: a 64 MiB member can still
take seconds to decode, and adversarial input can choose expensive Huffman
tables. There is no sandbox, no signal-based timeout, no constant-time claim, and
no protection against a caller that passes an enormous limit.

Malformed input is rejected by structural checks before large allocation where
possible. Stored block lengths are checked against the remaining input before
copying, match distances are checked against the output produced, and dynamic
tree counts are bounded by the format fields.

## What the limits do not cover

- No limit on the number of gzip members, because exactly one member is
  accepted.
- No limit on header field length beyond the input limit.
- No streaming mode with a bounded window. Input and output are whole buffers.
- No encoder, so no compression limits.
