import os
import sys
import unittest
import zlib

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fuzz.corpus import campaign, gzip_member  # noqa: E402
from fuzz.run import classify, run_zlib  # noqa: E402


class CorpusTest(unittest.TestCase):
    def test_campaign_is_deterministic(self):
        first = campaign(seed=7, mutate_per_case=2)
        second = campaign(seed=7, mutate_per_case=2)
        self.assertEqual(len(first), len(second))
        for a, b in zip(first, second):
            self.assertEqual(a[0], b[0])
            self.assertEqual(a[1], b[1])

    def test_different_seeds_differ(self):
        a = campaign(seed=1, mutate_per_case=2)
        b = campaign(seed=2, mutate_per_case=2)
        self.assertNotEqual([c[1] for c in a], [c[1] for c in b])

    def test_valid_member_round_trips_through_zlib(self):
        payload = b"round trip " * 500
        data = gzip_member(payload, level=6)
        rc, out, err = run_zlib(data)
        self.assertEqual(rc, 0)
        self.assertEqual(out, payload)

    def test_member_with_all_header_fields_round_trips(self):
        payload = b"header fields " * 100
        data = gzip_member(payload, fname=b"a.gz", fcomment=b"note", fextra=b"AB\x02\x00hi")
        rc, out, _ = run_zlib(data)
        self.assertEqual(rc, 0)
        self.assertEqual(out, payload)

    def test_corrupted_crc_is_detected_by_zlib(self):
        payload = b"checksum matters " * 50
        data = bytearray(gzip_member(payload))
        data[-8] ^= 0xFF
        rc, _, _ = run_zlib(bytes(data))
        self.assertNotEqual(rc, 0)

    def test_every_bit_flip_changes_the_bytes(self):
        cases = campaign(seed=11, mutate_per_case=6)
        valid = {c[0]: c[1] for c in cases if c[3] == "valid"}
        flips = [c for c in cases if c[3] == "flip"]
        self.assertTrue(flips)
        for name, data, _payload, _kind in flips:
            original_name = name[len("mut/flip/"):].rsplit("/", 1)[0]
            self.assertIn(original_name, valid)
            self.assertNotEqual(data, valid[original_name])


class ClassifyTest(unittest.TestCase):
    def test_both_accept_same_bytes(self):
        self.assertEqual(classify(0, b"abc", 0, b"abc"), "agree_accept")

    def test_both_accept_different_bytes(self):
        self.assertEqual(classify(0, b"abc", 0, b"abd"), "decoder_differs")

    def test_both_reject(self):
        self.assertEqual(classify(1, b"", "error", b""), "agree_reject")

    def test_decoder_accepts_where_zlib_fails(self):
        self.assertEqual(classify(0, b"abc", "error", b""), "decoder_accepts")

    def test_decoder_rejects_where_zlib_accepts(self):
        self.assertEqual(classify(1, b"", 0, b"abc"), "decoder_rejects")

    def test_zlib_reports_trailing_data(self):
        payload = b"multi member " * 20
        member = gzip_member(payload)
        rc, out, _ = run_zlib(member + member)
        self.assertEqual(rc, "trailing")
        self.assertEqual(out, payload)


if __name__ == "__main__":
    unittest.main()
