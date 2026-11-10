# deflate-fuzz

A differential harness for gzip and DEFLATE decoders. It builds a deterministic corpus of gzip members, feeds every case to three independent decoders, and reports where they disagree.

The decoders:

- `sifr-inflate`, a DEFLATE and gzip decoder in Rust with no dependencies (the huffstream crate).
- Python's `zlib` through the standard library.
- `libdeflate-gunzip`, an independent C implementation from libdeflate.

The point of comparing three is that a decoder tested only against itself proves nothing. Two independent implementations agreeing with a third is weak evidence but it is real evidence, and every disagreement is a concrete case someone can inspect.

## What the corpus covers

Valid members across four compression levels and four zlib strategies, over payloads chosen to hit different block types: empty input, a single byte, long runs, English text, JSON, all 256 byte values, pure random data, 100 KB of zeros, and a mixed payload. Header cases cover `FNAME`, `FCOMMENT`, `FEXTRA`, and `MTIME`.

Damage is applied on top of those members:

| Kind | What it does |
|---|---|
| `flip` | flips one random bit anywhere in the member |
| `truncate` | cuts the member at a random offset |
| `crc` | corrupts a byte of the CRC-32 in the trailer |
| `isize` | corrupts a byte of ISIZE in the trailer |
| `append` | appends a byte after the trailer |
| `concat` | concatenates the member with itself |
| `random` | substitutes one to four random bytes at random offsets |

Every case is derived from a seed, so a campaign reproduces exactly.

## Results from the run in `results/report.json`

Seed 20261204, 3945 cases, about 20 seconds on one core.

Against Python zlib:

```
agree_accept: 256
agree_reject: 3689
decoder_rejects: 0
decoder_accepts: 0
decoder_differs: 0
```

Against libdeflate:

```
agree_accept: 256
agree_reject: 3553
decoder_rejects: 136
decoder_accepts: 0
decoder_differs: 0
```

The 136 cases where `sifr-inflate` refuses and libdeflate accepts are all multi-member or trailing-byte inputs. `sifr-inflate` documents that it decodes exactly one member and rejects trailing bytes, while `libdeflate-gunzip` follows gzip and decodes concatenated members. That is a documented difference in scope, not a defect, and the harness reports it in its own bucket instead of hiding it inside an agreement count.

No case in this campaign had `sifr-inflate` accept input that either reference decoder refused, and no case produced different bytes where both accepted.

## Running it

```
python3 -m fuzz.run \
  --binary /path/to/sifr-inflate \
  --third-party-cmd "/downloads/rootfs/rr /downloads/rootfs/ubuntu libdeflate-gunzip -c" \
  --random 3000 \
  --report results/report.json
```

`--third-party-cmd` is any command prefix that takes a `.gz` path as its last argument and writes the plaintext to standard output. Drop the flag to compare against zlib alone. `--seed`, `--mutations` and `--random` control the campaign.

The default third-party route runs the decoder inside a clean distribution root filesystem, because that is where I installed libdeflate. Any local `libdeflate-gunzip` works the same way.

## What it does not do

- No coverage feedback. Cases are generated from a fixed catalogue and a seeded random stream, not from edge coverage inside the decoder.
- No in-process fuzzing, no sanitizers, no memory-safety claims. The Rust decoder is safe code; the harness does not test for memory errors.
- No throughput measurement. This is not a benchmark.
- No verdict on which implementation is correct when they disagree. The harness sorts disagreements; a person decides.

## Tests

```
PYTHONPATH=.:tests python3 -m unittest discover -s tests
```

12 tests. They check that the corpus is deterministic for a seed and differs across seeds, that valid members round-trip through zlib, that a corrupted CRC-32 is caught, that every bit flip really changes the bytes, and that each of the five classification buckets is reached by the case it should be.

## Licence

MIT. See [LICENSE](LICENSE).
