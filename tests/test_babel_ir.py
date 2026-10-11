# -*- coding: utf-8 -*-
"""
Golden tests: Babel IR interpreter must match the reference oracle.
"""

import unittest
import hashlib
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from reference.angelic_cipher import get_default_cipher
from babel.programs.angelic_cipher_ir import build_angelic_cipher_program
from babel.interpreter import Interpreter


class TestBabelIRMatchesReference(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref = get_default_cipher()
        cls.prog = build_angelic_cipher_program()
        cls.interp = Interpreter(cls.prog)

    # ---- transliterate ------------------------------------------------

    def test_transliterate_empty(self):
        self.assertEqual(self.interp.call("transliterate", ""), "")

    def test_transliterate_single(self):
        for eng, heb in [("A", "א"), ("B", "ב"), ("Z", "ז")]:
            self.assertEqual(self.interp.call("transliterate", eng), heb)

    def test_transliterate_case(self):
        self.assertEqual(
            self.interp.call("transliterate", "hello"),
            self.ref.transliterate_english_to_hebrew("hello"),
        )
        self.assertEqual(self.interp.call("transliterate", "hello"), "העללו")

    def test_transliterate_digraphs(self):
        for d in ["CH", "SH", "TH", "TS"]:
            self.assertEqual(
                self.interp.call("transliterate", d),
                self.ref.transliterate_english_to_hebrew(d),
            )

    def test_transliterate_x(self):
        self.assertEqual(self.interp.call("transliterate", "X"), "קס")

    def test_transliterate_unknown(self):
        self.assertEqual(
            self.interp.call("transliterate", "A1B!"),
            self.ref.transliterate_english_to_hebrew("A1B!"),
        )

    def test_transliterate_hebrew_passthrough(self):
        self.assertEqual(self.interp.call("transliterate", "שלום"), "שלום")

    # ---- encode / decode ----------------------------------------------

    def test_encode_empty(self):
        self.assertEqual(self.interp.call("encode", ""), [])

    def test_encode_single_hebrew(self):
        enc = self.interp.call("encode", "א")
        self.assertEqual(len(enc), 1)
        val, pair, translit = enc[0]
        self.assertEqual(val, "3")
        self.assertEqual(pair, ("א", "ב"))
        self.assertEqual(self.interp.call("decode", enc), "א")

    def test_roundtrip_hebrew(self):
        text = "שלום"
        enc = self.interp.call("encode", text)
        self.assertEqual(self.interp.call("decode", enc), text)

    def test_roundtrip_after_transliteration(self):
        for src in ["hello", "HELLO", "CH", "X", "A1B!", "שלום", ""]:
            heb = self.interp.call("transliterate", src)
            enc = self.interp.call("encode", heb)
            self.assertEqual(
                self.interp.call("decode", enc),
                heb,
                msg=f"failed for {src!r}",
            )

    def test_encode_matches_reference(self):
        for src in ["hello", "שלום", "A1B!", "X", ""]:
            heb = self.ref.transliterate_english_to_hebrew(src)
            ref_enc = self.ref.encode(heb)
            ir_enc = self.interp.call("encode", heb)
            self.assertEqual(ir_enc, ref_enc, msg=f"encode mismatch for {src!r}")

    def test_unknown_character_passthrough(self):
        enc = self.interp.call("encode", "1")
        self.assertEqual(len(enc), 1)
        val, pair, translit = enc[0]
        self.assertEqual(val, "")
        self.assertEqual(pair, ("", ""))
        self.assertEqual(translit, (["1"], ["1"]))
        self.assertEqual(self.interp.call("decode", enc), "1")

    def test_mixed_known_unknown(self):
        text = "א1ב"
        enc = self.interp.call("encode", text)
        self.assertEqual(len(enc), 3)
        self.assertEqual(enc[0][0], "3")
        self.assertEqual(enc[1][0], "")
        self.assertEqual(enc[2][0], "7")
        self.assertEqual(self.interp.call("decode", enc), text)

    # ---- checksum -----------------------------------------------------

    def test_checksum_empty(self):
        expected = hashlib.sha256(b"").hexdigest()
        self.assertEqual(self.interp.call("checksum", ""), expected)

    def test_checksum_hello(self):
        heb = self.interp.call("transliterate", "hello")
        self.assertEqual(heb, "העללו")
        self.assertEqual(
            self.interp.call("checksum", heb),
            "6c47c22e0d41e8d46e3f20068d7c016f5782e56ec49a1ccb119d40e21d2cc766",
        )

    def test_checksum_matches_reference(self):
        for src in ["hello", "שלום", ""]:
            heb = self.ref.transliterate_english_to_hebrew(src)
            self.assertEqual(
                self.interp.call("checksum", heb),
                self.ref.checksum(heb),
            )


if __name__ == "__main__":
    unittest.main()
