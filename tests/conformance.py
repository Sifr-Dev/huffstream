#!/usr/bin/env python3
"""Conformance and differential corpus for the sifr-inflate CLI (Python 3.8+).

The corpus has two parts. `CASES` exercises one named feature per member:
stored, fixed, dynamic, multiple blocks, optional gzip header fields, a bad
CRC-32, a bad ISIZE, truncation, concatenation, trailing data and the output
limit. `differential` compresses generated inputs with Python's zlib and with
the system `gzip`, then requires byte-identical output from sifr-inflate and
from each oracle.

No third-party package is used. `zlib` and `gzip` are the oracle, not runtime
dependencies of the decoder.
"""
import argparse
import gzip
import os
from pathlib import Path
import random
import struct
import subprocess
import tempfile
import zlib

SEED = 0x51F12


def raw_deflate(data, level=6, strategy=zlib.Z_DEFAULT_STRATEGY):
    compressor = zlib.compressobj(level, zlib.DEFLATED, -15, 8, strategy)
    return compressor.compress(data) + compressor.flush()


def gzip_member(raw, plain, flags=0, optional=b"", crc=None, isize=None):
    header = struct.pack("<BBBBIBB", 0x1F, 0x8B, 8, flags, 0, 0, 3)
    body = header + optional + raw
    if crc is None:
        crc = zlib.crc32(plain)
    if isize is None:
        isize = len(plain) & 0xFFFFFFFF
    return body + struct.pack("<II", crc, isize)


def optional_header(extra=b"", name=b"", comment=b""):
    """A complete gzip header with FEXTRA, FNAME, FCOMMENT and FHCRC."""
    fields = b""
    flags = 0
    if extra:
        fields += struct.pack("<H", len(extra)) + extra
        flags |= 4
    if name:
        fields += name + b"\0"
        flags |= 8
    if comment:
        fields += comment + b"\0"
        flags |= 16
    base = struct.pack("<BBBBIBB", 0x1F, 0x8B, 8, flags | 2, 0, 0, 3) + fields
    return base + struct.pack("<H", zlib.crc32(base) & 0xFFFF)


def multiple_block_payload():
    rng = random.Random(SEED + 1)
    first = b"stored prefix " * 400
    second = rng.randbytes(40000)
    third = b"dynamic suffix " * 900
    plain = first + second + third
    compressor = zlib.compressobj(6, zlib.DEFLATED, -15)
    raw = compressor.compress(first) + compressor.flush(zlib.Z_FULL_FLUSH)
    raw += compressor.compress(second) + compressor.flush(zlib.Z_FULL_FLUSH)
    raw += compressor.compress(third) + compressor.flush()
    assert zlib.decompress(raw, -15) == plain
    return plain, raw


class Runner:
    def __init__(self, binary, directory):
        self.binary = binary
        self.directory = directory
        self.counter = 0

    def decode(self, payload, *arguments):
        self.counter += 1
        path = self.directory / f"case-{self.counter}.gz"
        path.write_bytes(payload)
        return subprocess.run(
            [self.binary, *arguments, str(path), "-"], capture_output=True
        )

    def write(self, name, payload):
        path = self.directory / name
        path.write_bytes(payload)
        return path


def cases(runner):
    """Return (name, accepted, detail). Accepted cases also check the bytes."""
    rng = random.Random(SEED)
    text = b"huffstream conformance corpus\n" * 300
    stored_plain = rng.randbytes(70000)
    stored_raw = raw_deflate(stored_plain, 0)
    fixed_raw = raw_deflate(text, 9, zlib.Z_FIXED)
    dynamic_raw = raw_deflate(text, 9)
    multi_plain, multi_raw = multiple_block_payload()
    optional_plain = b"gzip optional fields\n" * 50
    optional = optional_header(b"extra-field", b"name.bin", b"comment")
    optional_raw = raw_deflate(optional_plain, 9)

    members = {
        "stored-block": (gzip_member(stored_raw, stored_plain), stored_plain),
        "fixed-huffman": (gzip_member(fixed_raw, text), text),
        "dynamic-huffman": (gzip_member(dynamic_raw, text), text),
        "multiple-blocks": (gzip_member(multi_raw, multi_plain), multi_plain),
        "optional-header-fields": (
            optional
            + optional_raw
            + struct.pack("<II", zlib.crc32(optional_plain), len(optional_plain)),
            optional_plain,
        ),
    }

    results = []
    for name, (payload, expected) in members.items():
        result = runner.decode(payload)
        ok = result.returncode == 0 and result.stdout == expected
        results.append((name, ok, "decoded", ""))

    base = members["dynamic-huffman"][0]
    crc_offset = len(base) - 8
    bad_crc = bytearray(base)
    bad_crc[crc_offset] ^= 0xFF
    bad_isize = bytearray(base)
    bad_isize[crc_offset + 4] ^= 0x01

    rejected = [
        ("bad-crc32", bytes(bad_crc), "CRC mismatch"),
        ("bad-isize", bytes(bad_isize), "ISIZE mismatch"),
        ("empty-input", b"", "not a gzip stream"),
        (
            "reserved-flags",
            bytes([0x1F, 0x8B, 8, 0xE0]) + base[4:],
            "reserved gzip flags",
        ),
        (
            "concatenated-member",
            base + gzip.compress(b"second", mtime=0),
            "trailing data or concatenated gzip member",
        ),
        ("trailing-byte", base + b"x", "trailing data or concatenated gzip member"),
    ]
    for name, payload, message in rejected:
        result = runner.decode(payload)
        ok = (
            result.returncode == 1
            and result.stdout == b""
            and message.encode() in result.stderr
        )
        results.append((name, ok, "rejected", message))

    # The system gzip must reject the same corrupt members, so the rejection is
    # not a private stricter reading of the format.
    for name, payload in (
        ("bad-crc32", bytes(bad_crc)),
        ("bad-isize", bytes(bad_isize)),
        ("empty-input", b""),
        ("reserved-flags", bytes([0x1F, 0x8B, 8, 0xE0]) + base[4:]),
        ("truncated-header", base[:5]),
        ("truncated-payload", base[: len(base) // 2]),
        ("truncated-trailer", base[:-3]),
    ):
        result = runner.decode(payload)
        oracle = subprocess.run(["gzip", "-dc"], input=payload, capture_output=True)
        ok = result.returncode == 1 and oracle.returncode != 0
        results.append((name + "-oracle", ok, "rejected", "gzip agrees"))

    # The one deliberate contract difference: gzip concatenates members.
    second = gzip.compress(b"second", mtime=0)
    concatenated = base + second
    oracle = subprocess.run(["gzip", "-dc"], input=concatenated, capture_output=True)
    ok = oracle.returncode == 0 and oracle.stdout == members["dynamic-huffman"][1] + b"second"
    results.append(
        ("concatenated-member-oracle", ok, "differs", "gzip decodes both members")
    )

    truncated = {
        "truncated-header": base[:5],
        "truncated-payload": base[: len(base) // 2],
        "truncated-trailer": base[:-3],
    }
    for name, payload in truncated.items():
        result = runner.decode(payload)
        ok = result.returncode == 1 and result.stdout == b""
        results.append((name, ok, "rejected", "exit 1 with no output"))

    limited = members["dynamic-huffman"]
    result = runner.decode(limited[0], "--max-output", str(len(limited[1]) - 1))
    ok = (
        result.returncode == 1
        and result.stdout == b""
        and b"output exceeds limit" in result.stderr
    )
    results.append(
        ("output-limit", ok, "rejected", f"limit {len(limited[1]) - 1} bytes")
    )
    return results


def truncation_sweep(runner):
    """Every strict prefix of four members must fail, and zlib must agree."""
    plain = b"truncation sweep \x00\x01\x02\n" * 24
    members = {
        "stored": gzip_member(raw_deflate(plain, 0), plain),
        "fixed": gzip_member(raw_deflate(plain, 9, zlib.Z_FIXED), plain),
        "dynamic": gzip_member(raw_deflate(plain, 9), plain),
        "optional": optional_header(b"x", b"name", b"comment")
        + raw_deflate(plain, 9)
        + struct.pack("<II", zlib.crc32(plain), len(plain)),
    }
    prefixes = 0
    for name, member in members.items():
        for end in range(len(member)):
            result = runner.decode(member[:end])
            if result.returncode != 1 or result.stdout != b"":
                raise AssertionError(("truncation", name, end, result.returncode))
            try:
                zlib.decompress(member[:end], 31)
            except (zlib.error, EOFError):
                pass
            else:
                raise AssertionError(("zlib accepted truncation", name, end))
            prefixes += 1
    return prefixes


def differential(runner, count):
    """Generated inputs through zlib and the system gzip, both directions."""
    rng = random.Random(SEED)
    words = [b"alpha", b"bravo", b"charlie", b"delta", b"echo", b"foxtrot"]
    zlib_cases = 0
    gzip_cases = 0
    for index in range(count):
        kind = index % 4
        size = rng.randrange(0, 150000)
        if kind == 0:
            plain = rng.randbytes(size)
        elif kind == 1:
            plain = b" ".join(rng.choice(words) for _ in range(size // 6 + 1))[:size]
        elif kind == 2:
            plain = (b"line %d\n" % index) * (size // 16 + 1)
            plain = plain[:size]
        else:
            plain = bytes(rng.randrange(32, 127) for _ in range(min(size, 30000)))
            plain = (plain + b"\n") * (size // max(1, len(plain) + 1) + 1)
            plain = plain[:size]
        level = rng.choice([0, 1, 6, 9])
        strategy = rng.choice([zlib.Z_DEFAULT_STRATEGY, zlib.Z_FIXED])
        raw = raw_deflate(plain, level, strategy)
        member = gzip_member(raw, plain)
        assert zlib.decompress(member, 31) == plain
        result = runner.decode(member, "--max-output", str(max(1, len(plain))))
        if result.returncode != 0 or result.stdout != plain:
            raise AssertionError(("zlib fixture", index, result.returncode))
        zlib_cases += 1

        # The system gzip CLI is an independent binary built on zlib.
        gz = runner.directory / f"system-{index}.txt.gz"
        source = runner.directory / f"system-{index}.txt"
        source.write_bytes(plain)
        subprocess.run(
            ["gzip", "-c", f"-{rng.choice([1, 6, 9])}", str(source)],
            check=True,
            stdout=gz.open("wb"),
        )
        result = runner.decode(gz.read_bytes(), "--max-output", str(max(1, len(plain))))
        oracle = subprocess.run(["gzip", "-dc", str(gz)], capture_output=True, check=True)
        if result.returncode != 0 or result.stdout != plain or oracle.stdout != plain:
            raise AssertionError(("system gzip", index, result.returncode))
        gzip_cases += 1
        source.unlink()
        gz.unlink()
    return zlib_cases, gzip_cases


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("binary")
    parser.add_argument("--count", type=int, default=120)
    arguments = parser.parse_args()
    binary = os.path.abspath(arguments.binary)

    with tempfile.TemporaryDirectory(prefix="sifr-conformance-") as temporary:
        runner = Runner(binary, Path(temporary))
        results = cases(runner)
        width = max(len(name) for name, _, _, _ in results)
        failed = 0
        for name, ok, verdict, detail in results:
            status = "PASS" if ok else "FAIL"
            failed += not ok
            print(f"{status} {name:<{width}} {verdict:<9} {detail}")
        prefixes = truncation_sweep(runner)
        print(f"PASS {prefixes} truncation prefixes rejected by sifr-inflate and zlib")
        zlib_cases, gzip_cases = differential(runner, arguments.count)
        print(
            f"PASS differential: {zlib_cases} zlib members and "
            f"{gzip_cases} system-gzip members matched byte for byte"
        )
        if failed:
            raise SystemExit(f"{failed} conformance cases failed")
        print(f"PASS {len(results)} named conformance cases, 0 failed")


if __name__ == "__main__":
    main()
