"""Differential driver: sifr-inflate against Python's zlib, over the same corpus.

For every case the driver records what each decoder did and sorts the case into
one of five buckets:

  agree_accept      both accepted and produced identical bytes
  agree_reject      both refused the input
  decoder_accepts   sifr-inflate accepted where zlib refused  (a finding)
  decoder_rejects   sifr-inflate refused where zlib accepted  (strictness)
  decoder_differs   both accepted, different bytes            (a finding)

The driver never writes a verdict about which side is right for strictness
differences: sifr-inflate documents that it rejects trailing bytes, multi-member
input and several malformed-tree cases on purpose, so those are expected and are
reported separately from real disagreements.
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
import zlib
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from fuzz.corpus import campaign  # noqa: E402


def run_decoder(binary, data, max_output=8 * 1024 * 1024):
    with tempfile.NamedTemporaryFile(suffix=".gz", delete=False) as f:
        f.write(data)
        path = f.name
    try:
        proc = subprocess.run(
            [binary, "--max-output", str(max_output), path],
            capture_output=True, timeout=30,
        )
        return proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired:
        return "timeout", b"", b""
    finally:
        os.unlink(path)


def run_external(cmd_prefix, data, timeout=30):
    """Run any decoder that takes a gzip file path and writes to stdout."""
    import shlex
    with tempfile.NamedTemporaryFile(suffix=".gz", delete=False) as f:
        f.write(data)
        path = f.name
    try:
        proc = subprocess.run(shlex.split(cmd_prefix) + [path],
                              capture_output=True, timeout=timeout)
        return proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired:
        return "timeout", b"", b""
    finally:
        os.unlink(path)


def run_zlib(data, max_output=8 * 1024 * 1024):
    d = zlib.decompressobj(wbits=31)  # gzip wrapper
    try:
        out = d.decompress(data, max_output)
        if d.unconsumed_tail:
            return "output_limit", b"", b""
        if not d.eof:
            return "truncated", b"", b""
        if d.unused_data:
            return "trailing", out, b""
        return 0, out, b""
    except zlib.error as exc:
        return "error", b"", str(exc).encode()


def classify(dec_rc, dec_out, zl_rc, zl_out):
    dec_ok = dec_rc == 0
    zl_ok = zl_rc == 0
    if dec_ok and zl_ok:
        return "agree_accept" if dec_out == zl_out else "decoder_differs"
    if not dec_ok and not zl_ok:
        return "agree_reject"
    if dec_ok and not zl_ok:
        return "decoder_accepts"
    return "decoder_rejects"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--binary", required=True, help="path to the sifr-inflate binary")
    ap.add_argument("--seed", type=int, default=20261204)
    ap.add_argument("--mutations", type=int, default=6)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--random", type=int, default=0, help="extra fully random damaged cases")
    ap.add_argument("--report", default="results/report.json")
    ap.add_argument("--show", type=int, default=12, help="findings to print")
    ap.add_argument("--third-party-cmd", default=None,
                    help="shell command prefix for a third decoder that takes a .gz path "
                         "and writes plaintext to stdout, e.g. "
                         "'/downloads/rootfs/rr /downloads/rootfs/ubuntu libdeflate-gunzip -c'")
    args = ap.parse_args()

    cases = campaign(args.seed, args.mutations, args.random)
    if args.limit:
        cases = cases[: args.limit]

    buckets = Counter()
    findings = []
    strictness = []

    third_buckets = Counter()
    for name, data, payload, kind in cases:
        dec_rc, dec_out, dec_err = run_decoder(args.binary, data)
        if args.third_party_cmd:
            t_rc, t_out, t_err = run_external(args.third_party_cmd, data)
            t_ok = t_rc == 0
            d_ok = dec_rc == 0
            if d_ok and t_ok:
                third_buckets["agree_accept" if dec_out == t_out else "decoder_differs"] += 1
            elif not d_ok and not t_ok:
                third_buckets["agree_reject"] += 1
            elif d_ok and not t_ok:
                third_buckets["decoder_accepts"] += 1
            else:
                third_buckets["decoder_rejects"] += 1
        zl_rc, zl_out, zl_err = run_zlib(data)
        verdict = classify(dec_rc, dec_out, zl_rc, zl_out)
        buckets[verdict] += 1
        record = {
            "case": name, "kind": kind, "bytes": len(data),
            "decoder_rc": dec_rc, "zlib_rc": zl_rc,
            "decoder_bytes": len(dec_out), "zlib_bytes": len(zl_out),
            "decoder_error": dec_err.decode("utf-8", "replace").strip()[:200],
            "zlib_error": zl_err.decode("utf-8", "replace").strip()[:200],
        }
        if verdict in ("decoder_accepts", "decoder_differs"):
            findings.append(record)
        elif verdict == "decoder_rejects":
            strictness.append(record)

    report = {
        "seed": args.seed,
        "third_party_cmd": args.third_party_cmd,
        "third_party_buckets": dict(third_buckets),
        "cases": len(cases),
        "buckets": dict(buckets),
        "findings": findings,
        "strictness_differences": strictness,
        "binary": os.path.basename(args.binary),
    }
    os.makedirs(os.path.dirname(args.report), exist_ok=True)
    with open(args.report, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print(f"cases: {len(cases)}")
    for key in ("agree_accept", "agree_reject", "decoder_rejects",
                "decoder_accepts", "decoder_differs"):
        print(f"  {key}: {buckets[key]}")
    if findings:
        print(f"\nfindings ({len(findings)}), first {args.show}:")
        for rec in findings[: args.show]:
            print(f"  {rec['case']}: decoder={rec['decoder_rc']} "
                  f"({rec['decoder_bytes']}B) zlib={rec['zlib_rc']} ({rec['zlib_bytes']}B) "
                  f"{rec['decoder_error'][:60]}")
    else:
        print("\nno findings: the decoder never accepted input that zlib refused, "
              "and never produced different bytes where both accepted.")
    if args.third_party_cmd:
        print("\nagainst the third-party decoder:")
        for key in ("agree_accept", "agree_reject", "decoder_rejects",
                    "decoder_accepts", "decoder_differs"):
            print(f"  {key}: {third_buckets[key]}")
    if strictness:
        kinds = Counter(rec["kind"] for rec in strictness)
        print(f"\nstrictness differences: {len(strictness)} {dict(kinds)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
