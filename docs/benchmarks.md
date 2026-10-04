# Benchmarks

**English** | [العربية](ar/benchmarks.md)

Measured on a real text corpus: every C header under `/usr/include`, sorted by
path and concatenated until the input reached 65 MiB.

- **Input:** 68,157,440 bytes from 7,167 header files.
- **Compressed:** 10,635,641 bytes with `gzip -9`, a ratio of 84.4%.
- **Output:** discarded with `> /dev/null`.
- **Method:** five runs of `/usr/bin/time -f "%e %M"`, best and median reported.
  Page cache warm. The output limit was raised to 100,000,000 bytes because the
  input is larger than the 64 MiB default.
- **Machine:** AMD Ryzen 7 7435HS, 8 cores and 16 threads, 15 GiB RAM,
  Linux 7.3.6-zen1-1-zen. `rustc 1.100.0`, release profile.
- **Oracle:** `gzip 1.15`, which decompresses with zlib.

| Decoder | Best | Median | Peak RSS | Throughput (best) |
|---|---|---|---|---|
| `sifr-inflate` | 1.71 s | 1.74 s | 79 MB | 38.0 MiB/s |
| `gzip -dc` (zlib) | 0.09 s | 0.09 s | 2.5 MB | 722 MiB/s |

The decoder is about 19 times slower than zlib on this corpus. The gap is the
cost of the design: a linear search over a canonical code table for every
Huffman symbol, no lookup table, and checks around every output write. The
decoder is written for auditability and strict validation, not throughput.

The 79 MB peak RSS is the compressed member plus the decompressed output plus
small overhead. zlib streams through a fixed window and keeps only 2.5 MB
resident. The output was compared with the source file and is byte-identical.

`/usr/bin/time` reports hundredths of a second, so the `gzip` figure carries
about ±0.005 s of resolution error. The 1.71 s and 1.74 s figures for
`sifr-inflate` are stable across the five runs.

## Reproduce

The corpus is generated from the system headers, so the exact bytes depend on the
installed toolchain packages. On this machine the input hash was
`0462db66022b917abe829e8a58b1d4bc7a2d919f79420abfe99cd224c6096c41`.

```sh
export TMPDIR=/home/sifr/.cache/huffstream-tmp
mkdir -p "$TMPDIR/bench"
python3 - <<'PY'
import pathlib
root = pathlib.Path("/usr/include")
target = 65 * 1024 * 1024
out = pathlib.Path("/home/sifr/.cache/huffstream-tmp/bench/corpus.txt")
written = 0
files = 0
with out.open("wb") as fh:
    for path in sorted(root.rglob("*.h")):
        if written >= target:
            break
        try:
            data = path.read_bytes()
        except OSError:
            continue
        take = data[: target - written]
        fh.write(take)
        written += len(take)
        files += 1
print(files, written)
PY
gzip -9 -c "$TMPDIR/bench/corpus.txt" > "$TMPDIR/bench/corpus.txt.gz"
for i in 1 2 3 4 5; do
  /usr/bin/time -f "%e %M" ./target/release/sifr-inflate \
    --max-output 100000000 "$TMPDIR/bench/corpus.txt.gz" - > /dev/null
done
for i in 1 2 3 4 5; do
  /usr/bin/time -f "%e %M" gzip -dc "$TMPDIR/bench/corpus.txt.gz" > /dev/null
done
./target/release/sifr-inflate --max-output 100000000 \
  "$TMPDIR/bench/corpus.txt.gz" - | cmp - "$TMPDIR/bench/corpus.txt" \
  && echo byte-identical
```
