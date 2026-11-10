"""Deterministic corpus generator for gzip members.

Every case is a (name, bytes) pair built from a fixed seed, so a campaign is
reproducible byte for byte. The generator covers valid members across zlib
levels and strategies, then a catalogue of mutations: single bit flips,
truncation, trailer corruption, header field edits, and multi-member input.
"""

import random
import zlib

# Payload shapes chosen to exercise stored, fixed-Huffman and dynamic-Huffman
# blocks, long matches, overlapping back-references, and incompressible data.
PAYLOADS = [
    ("empty", b""),
    ("one", b"A"),
    ("repeat", b"a" * 4096),
    ("runs", b"".join(bytes([65 + (i % 26)]) * (i % 300 + 1) for i in range(60))),
    ("text", (b"the quick brown fox jumps over the lazy dog. " * 200)),
    ("json", (b'{"id":1234,"name":"sifr","tags":["a","b","c"],"ok":true}\n' * 120)),
    ("binary", bytes(range(256)) * 40),
    ("random", None),  # filled from the campaign seed
    ("zeros", b"\x00" * 100000),
    ("mixed", b"header" + bytes(range(256)) * 8 + b"a" * 5000 + b"tail"),
]

LEVELS = [0, 1, 6, 9]
STRATEGIES = [zlib.Z_DEFAULT_STRATEGY, zlib.Z_FIXED, zlib.Z_HUFFMAN_ONLY, zlib.Z_RLE]


def _random_payload(rng, n=8192):
    return bytes(rng.getrandbits(8) for _ in range(n))


def gzip_member(payload, level=6, strategy=zlib.Z_DEFAULT_STRATEGY, mtime=0,
                fname=None, fcomment=None, fextra=None):
    """Build one gzip member with the header fields the caller asks for."""
    co = zlib.compressobj(level, zlib.DEFLATED, -zlib.MAX_WBITS, 8, strategy)
    deflated = co.compress(payload) + co.flush()

    flags = 0
    header = bytearray(b"\x1f\x8b\x08")  # magic, CM=deflate
    if fextra is not None:
        flags |= 0x04
    if fname is not None:
        flags |= 0x08
    if fcomment is not None:
        flags |= 0x10
    header.append(flags)
    header += mtime.to_bytes(4, "little")
    header += b"\x00"  # XFL
    header += b"\x03"  # OS: unix
    if fextra is not None:
        header += len(fextra).to_bytes(2, "little") + fextra
    if fname is not None:
        header += fname + b"\x00"
    if fcomment is not None:
        header += fcomment + b"\x00"
    if flags & 0x02:
        header += (zlib.crc32(bytes(header)) & 0xFFFF).to_bytes(2, "little")
    trailer = (zlib.crc32(payload) & 0xFFFFFFFF).to_bytes(4, "little")
    trailer += (len(payload) & 0xFFFFFFFF).to_bytes(4, "little")
    return bytes(header) + deflated + trailer


def valid_cases(rng):
    for name, payload in PAYLOADS:
        if payload is None:
            payload = _random_payload(rng)
        for level in LEVELS:
            for strategy in STRATEGIES:
                if level == 0 and strategy != zlib.Z_DEFAULT_STRATEGY:
                    continue
                yield (f"valid/{name}/L{level}/S{strategy}",
                       gzip_member(payload, level, strategy), payload)


def header_cases(rng):
    payload = b"header fields matter " * 40
    yield ("header/fname", gzip_member(payload, fname=b"greeter-1.0.0.tar.gz"), payload)
    yield ("header/fcomment", gzip_member(payload, fcomment=b"built by the harness"), payload)
    yield ("header/fextra", gzip_member(payload, fextra=b"AB\x04\x00abcd"), payload)
    yield ("header/all-fields",
           gzip_member(payload, fname=b"a.gz", fcomment=b"c", fextra=b"XY\x02\x00hi"), payload)
    yield ("header/mtime", gzip_member(payload, mtime=0x5F5E100), payload)


def mutations(rng, cases, per_case=6):
    """Structural and byte-level damage applied to already valid members."""
    for name, data, payload in cases:
        for i in range(per_case):
            kind = i % 6
            if kind == 0 and data:
                pos = rng.randrange(len(data))
                bit = 1 << rng.randrange(8)
                damaged = bytearray(data)
                damaged[pos] ^= bit
                yield (f"mut/flip/{name}/{i}", bytes(damaged), payload, "flip")
            elif kind == 1 and len(data) > 2:
                cut = rng.randrange(1, len(data))
                yield (f"mut/truncate/{name}/{i}", data[:cut], payload, "truncate")
            elif kind == 2 and len(data) >= 8:
                damaged = bytearray(data)
                damaged[-8] ^= 0xFF  # CRC-32 byte
                yield (f"mut/crc/{name}/{i}", bytes(damaged), payload, "crc")
            elif kind == 3 and len(data) >= 4:
                damaged = bytearray(data)
                damaged[-4] ^= 0x01  # ISIZE byte
                yield (f"mut/isize/{name}/{i}", bytes(damaged), payload, "isize")
            elif kind == 4:
                yield (f"mut/append/{name}/{i}", data + bytes([rng.getrandbits(8)]), payload, "append")
            elif kind == 5:
                yield (f"mut/concat/{name}/{i}", data + data, payload, "concat")


def random_cases(rng, n=2000):
    """Fully random damage: 1 to 4 byte substitutions at random offsets."""
    base = list(valid_cases(rng))
    for i in range(n):
        name, data, payload = base[rng.randrange(len(base))]
        damaged = bytearray(data)
        for _ in range(rng.randint(1, 4)):
            if not damaged:
                break
            damaged[rng.randrange(len(damaged))] = rng.getrandbits(8)
        yield (f"random/{i}/{name}", bytes(damaged), payload, "random")


def campaign(seed=20261204, mutate_per_case=6, random_count=0):
    """Return the full deterministic case list: (name, data, payload, kind)."""
    rng = random.Random(seed)
    valid = list(valid_cases(rng))
    headers = list(header_cases(rng))
    out = [(n, d, p, "valid") for (n, d, p) in valid]
    out += [(n, d, p, "valid") for (n, d, p) in headers]
    out += list(mutations(rng, valid + headers, mutate_per_case))
    if random_count:
        out += list(random_cases(rng, random_count))
    return out


if __name__ == "__main__":
    cases = campaign()
    print(f"{len(cases)} cases")
    from collections import Counter
    print(Counter(k for _, _, _, k in cases))
