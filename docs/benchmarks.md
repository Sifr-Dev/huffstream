# Benchmarks

Decompression of a 65 MiB text file compressed to 9.3 MiB with `gzip -9`, output
discarded, best of three runs, page cache warm.

- **Machine:** AMD Ryzen 7 7435HS (8 cores, 16 threads), 15 GiB RAM, Linux
  7.3.6-zen1-1-zen. Rust 1.100.0, release profile.
- **Input:** 1.2 million lines of an index plus eight random words from a fixed
  vocabulary, 68,484,962 bytes, compressed with `gzip -9` to 9,757,427 bytes.
- **Method:** `/usr/bin/time -f "%e s %M KB"` around
  `sifr-inflate --max-output 100000000 big.txt.gz - > /dev/null` and around
  `gzip -dc big.txt.gz > /dev/null`. The raised output limit is only needed
  because the file is larger than the 64 MiB default.

| Decoder | Time | Peak RSS | Throughput |
|---|---|---|---|
| `sifr-inflate` (release) | 0.64 s | 82 MB | ≈ 100 MiB/s |
| `gzip -dc` (zlib) | 0.07 s | 4.3 MB | ≈ 930 MiB/s |

The CLI buffers the whole input and the whole output, which explains the 82 MB
RSS; zlib streams through a fixed window. The output is byte-identical to the
source file.

I did not optimise this decoder for speed. It is written for auditability and
strict validation, and it is roughly ten times slower than zlib on this
workload.

To repeat it:

```sh
python3 - <<'PY'
import random
random.seed(11)
words = ["alpha", "bravo", "charlie", "delta", "echo", "foxtrot", "golf", "hotel"]
with open("big.txt", "w") as f:
    for i in range(1_200_000):
        f.write(f"{i} " + " ".join(random.choice(words) for _ in range(8)) + "\n")
PY
gzip -9 -c big.txt > big.txt.gz
/usr/bin/time -f "%e s %M KB" ./target/release/sifr-inflate --max-output 100000000 big.txt.gz - > /dev/null
/usr/bin/time -f "%e s %M KB" gzip -dc big.txt.gz > /dev/null
./target/release/sifr-inflate --max-output 100000000 big.txt.gz - | cmp - big.txt && echo byte-identical
```
