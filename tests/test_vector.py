# -*- coding: utf-8 -*-
"""
Golden tests: vector-engine cipher path must match the reference oracle.
"""

import unittest
import hashlib
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from reference.angelic_cipher import get_default_cipher
from babel.programs.angelic_cipher_vector import get_vector_cipher
from babel.vector import VectorEngine


class TestVectorEnginePrimitives(unittest.TestCase):
    def setUp(self):
        self.v = VectorEngine()

    def test_batch_lookup(self):
        table = {"a": 1, "b": 2}
        self.assertEqual(
            self.v.batch_lookup(["a", "x", "b"], table, 0),
            [1, 0, 2],
        )

    def test_batch_has_key(self):
        table = {"a": 1}
        self.assertEqual(
            self.v.batch_has_key(["a", "z"], table),
            [True, False],
        )

    def test_batch_add(self):
        self.assertEqual(self.v.batch_add([1, 2, 3], [10, 20, 30]), [11, 22, 33])

    def test_batch_select(self):
        self.assertEqual(
            self.v.batch_select(
                [True, False, True],
                ["A", "B", "C"],
                ["x", "y", "z"],
            ),
            ["A", "y", "C"],
        )

    def test_scan_longest_match_digraph(self):
        table = {"CH": "ח", "C": "ג", "H": "ה"}
        self.assertEqual(self.v.scan_longest_match("CH", table), "ח")


class TestVectorCipherMatchesReference(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref = get_default_cipher()
        cls.vec = get_vector_cipher()

    def test_transliterate_empty(self):
        self.assertEqual(self.vec.transliterate(""), "")

    def test_transliterate_single(self):
        for eng, heb in [("A", "א"), ("B", "ב"), ("Z", "ז")]:
            self.assertEqual(self.vec.transliterate(eng), heb)

    def test_transliterate_case(self):
        self.assertEqual(
            self.vec.transliterate("hello"),
            self.ref.transliterate_english_to_hebrew("hello"),
        )
        self.assertEqual(self.vec.transliterate("hello"), "העללו")

    def test_transliterate_digraphs(self):
        for d in ["CH", "SH", "TH", "TS"]:
            self.assertEqual(
                self.vec.transliterate(d),
                self.ref.transliterate_english_to_hebrew(d),
            )

    def test_transliterate_x(self):
        self.assertEqual(self.vec.transliterate("X"), "קס")

    def test_transliterate_unknown(self):
        self.assertEqual(
            self.vec.transliterate("A1B!"),
            self.ref.transliterate_english_to_hebrew("A1B!"),
        )

    def test_transliterate_hebrew_passthrough(self):
        self.assertEqual(self.vec.transliterate("שלום"), "שלום")

    def test_encode_empty(self):
        self.assertEqual(self.vec.encode(""), [])

    def test_encode_single_hebrew(self):
        enc = self.vec.encode("א")
        self.assertEqual(len(enc), 1)
        val, pair, translit = enc[0]
        self.assertEqual(val, "3")
        self.assertEqual(pair, ("א", "ב"))
        self.assertEqual(self.vec.decode(enc), "א")

    def test_roundtrip_hebrew(self):
        text = "שלום"
        enc = self.vec.encode(text)
        self.assertEqual(self.vec.decode(enc), text)

    def test_roundtrip_after_transliteration(self):
        for src in ["hello", "HELLO", "CH", "X", "A1B!", "שלום", ""]:
            heb = self.vec.transliterate(src)
            enc = self.vec.encode(heb)
            self.assertEqual(
                self.vec.decode(enc),
                heb,
                msg=f"failed for {src!r}",
            )

    def test_encode_matches_reference(self):
        for src in ["hello", "שלום", "A1B!", "X", ""]:
            heb = self.ref.transliterate_english_to_hebrew(src)
            ref_enc = self.ref.encode(heb)
            vec_enc = self.vec.encode(heb)
            self.assertEqual(vec_enc, ref_enc, msg=f"encode mismatch for {src!r}")

    def test_unknown_character_passthrough(self):
        enc = self.vec.encode("1")
        self.assertEqual(len(enc), 1)
        val, pair, translit = enc[0]
        self.assertEqual(val, "")
        self.assertEqual(pair, ("", ""))
        self.assertEqual(translit, (["1"], ["1"]))
        self.assertEqual(self.vec.decode(enc), "1")

    def test_mixed_known_unknown(self):
        text = "א1ב"
        enc = self.vec.encode(text)
        self.assertEqual(len(enc), 3)
        self.assertEqual(enc[0][0], "3")
        self.assertEqual(enc[1][0], "")
        self.assertEqual(enc[2][0], "7")
        self.assertEqual(self.vec.decode(enc), text)

    def test_checksum_empty(self):
        expected = hashlib.sha256(b"").hexdigest()
        self.assertEqual(self.vec.checksum(""), expected)

    def test_checksum_hello(self):
        heb = self.vec.transliterate("hello")
        self.assertEqual(heb, "העללו")
        self.assertEqual(
            self.vec.checksum(heb),
            "6c47c22e0d41e8d46e3f20068d7c016f5782e56ec49a1ccb119d40e21d2cc766",
        )

    def test_checksum_matches_reference(self):
        for src in ["hello", "שלום", ""]:
            heb = self.ref.transliterate_english_to_hebrew(src)
            self.assertEqual(
                self.vec.checksum(heb),
                self.ref.checksum(heb),
            )


if __name__ == "__main__":
    unittest.main()
