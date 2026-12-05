# Verification — 2026-12-05

## Source note

`deflate-fuzz-0.1.0.zip` contains **no Rust source**: 12 files, all Python
(`fuzz/`, `tests/`, `results/`). The README names the decoder as the
`sifr-inflate` crate from the `huffstream` repository, so the binary was built
from a copy of the local cited source (left untouched):

```
tar -C /home/sifr/Workspaces/sifr/repos/huffstream \
    --exclude=.git --exclude=target -cf - . \
  | tar -C /tmp/opencode/huffstream-build -xf -
cd /tmp/opencode/huffstream-build && cargo build --release --offline
# huffstream commit 017e37b, sifr-inflate 0.1.0
```

## Suite

```
PYTHONPATH=.:tests python3 -m unittest discover -s tests
# Ran 12 tests in 0.044s — OK
```

## 3,945-case run

```
python3 -m fuzz.run \
  --binary /tmp/opencode/huffstream-build/target/release/sifr-inflate \
  --third-party-cmd "libdeflate-gunzip -c" \
  --random 3000 \
  --report /tmp/opencode/deflate-report-new.json
```

Result (7.4 s):

```
cases: 3945
against zlib:      agree_accept 256, agree_reject 3689,
                   decoder_rejects 0, decoder_accepts 0, decoder_differs 0
against libdeflate: agree_accept 256, agree_reject 3553,
                   decoder_rejects 136, decoder_accepts 0, decoder_differs 0
findings: []   strictness_differences: []
```

This matches `results/report.json` exactly (same seed, same buckets, same 136
documented strictness differences). The committed report keeps its original
`third_party_cmd` (a bubblewrap/rootfs path); only that string differs here.
