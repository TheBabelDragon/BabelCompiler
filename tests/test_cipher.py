# -*- coding: utf-8 -*-
"""
Golden test suite for the Ultimate Angelic Cipher reference implementation.

These tests define the oracle behavior that every subsequent layer
(Babel IR, VM, accelerator, RTL) must match exactly.
"""

import unittest
import hashlib
import sys
from pathlib import Path

# Make the reference package importable when running from repo root
_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from reference.angelic_cipher import (
    BiblicalAngelicCipher,
    get_default_cipher,
    DEFAULT_GEMATRIA,
    DEFAULT_ANGELIC_PAIRS,
    ENGLISH_TO_HEBREW,
)


class TestTransliteration(unittest.TestCase):
    def setUp(self):
        self.cipher = get_default_cipher()

    def test_empty(self):
        self.assertEqual(self.cipher.transliterate_english_to_hebrew(""), "")

    def test_single_letters(self):
        self.assertEqual(self.cipher.transliterate_english_to_hebrew("A"), "א")
        self.assertEqual(self.cipher.transliterate_english_to_hebrew("B"), "ב")
        self.assertEqual(self.cipher.transliterate_english_to_hebrew("Z"), "ז")

    def test_case_insensitive(self):
        self.assertEqual(
            self.cipher.transliterate_english_to_hebrew("hello"),
            self.cipher.transliterate_english_to_hebrew("HELLO"),
        )
        self.assertEqual(self.cipher.transliterate_english_to_hebrew("hello"), "העללו")

    def test_digraphs_preferred(self):
        self.assertEqual(self.cipher.transliterate_english_to_hebrew("CH"), "ח")
        self.assertEqual(self.cipher.transliterate_english_to_hebrew("SH"), "ש")
        self.assertEqual(self.cipher.transliterate_english_to_hebrew("TH"), "ת")
        self.assertEqual(self.cipher.transliterate_english_to_hebrew("TS"), "צ")

    def test_x_expands_to_two_chars(self):
        self.assertEqual(self.cipher.transliterate_english_to_hebrew("X"), "קס")

    def test_unknown_characters_preserved(self):
        self.assertEqual(self.cipher.transliterate_english_to_hebrew("A1B!"), "א1ב!")
        self.assertEqual(self.cipher.transliterate_english_to_hebrew("hello world!"), "העללו וורלד!")

    def test_hebrew_passthrough(self):
        self.assertEqual(self.cipher.transliterate_english_to_hebrew("שלום"), "שלום")

    def test_mixed_english_hebrew(self):
        # English letters are converted; Hebrew letters stay; digits stay
        result = self.cipher.transliterate_english_to_hebrew("AבC")
        self.assertEqual(result, "אבג")


class TestEncodeDecode(unittest.TestCase):
    def setUp(self):
        self.cipher = get_default_cipher()

    def test_empty(self):
        enc = self.cipher.encode("")
        self.assertEqual(enc, [])
        self.assertEqual(self.cipher.decode(enc), "")

    def test_single_hebrew_letter(self):
        enc = self.cipher.encode("א")
        self.assertEqual(len(enc), 1)
        val, pair, translit = enc[0]
        self.assertEqual(val, "3")
        self.assertEqual(pair, ("א", "ב"))
        self.assertEqual(self.cipher.decode(enc), "א")

    def test_roundtrip_hebrew(self):
        text = "שלום"
        enc = self.cipher.encode(text)
        self.assertEqual(self.cipher.decode(enc), text)

    def test_roundtrip_after_transliteration(self):
        for src in ["hello", "HELLO", "CH", "X", "A1B!", "שלום", ""]:
            heb = self.cipher.transliterate_english_to_hebrew(src)
            enc = self.cipher.encode(heb)
            self.assertEqual(self.cipher.decode(enc), heb, msg=f"failed for {src!r}")

    def test_unknown_character_passthrough(self):
        enc = self.cipher.encode("1")
        self.assertEqual(len(enc), 1)
        val, pair, translit = enc[0]
        self.assertEqual(val, "")
        self.assertEqual(pair, ("", ""))
        self.assertEqual(translit, (["1"], ["1"]))
        self.assertEqual(self.cipher.decode(enc), "1")

    def test_mixed_known_unknown(self):
        text = "א1ב"
        enc = self.cipher.encode(text)
        self.assertEqual(len(enc), 3)
        self.assertEqual(enc[0][0], "3")   # א
        self.assertEqual(enc[1][0], "")    # 1
        self.assertEqual(enc[2][0], "7")   # ב
        self.assertEqual(self.cipher.decode(enc), text)


class TestGematriaAndPairs(unittest.TestCase):
    def setUp(self):
        self.cipher = get_default_cipher()

    def test_all_letters_have_pairs(self):
        for letter in DEFAULT_GEMATRIA:
            self.assertIn(letter, self.cipher.letter_to_pair)
            self.assertIn(letter, self.cipher.letter_to_sum)

    def test_sums_are_unique(self):
        sums = list(self.cipher.letter_to_sum.values())
        self.assertEqual(len(sums), len(set(sums)), "Gematria sums must be unique for unambiguous decode")

    def test_sum_values(self):
        # Spot-check a few known sums
        self.assertEqual(self.cipher.letter_to_sum["א"], "3")    # 1+2
        self.assertEqual(self.cipher.letter_to_sum["ב"], "7")    # 3+4
        self.assertEqual(self.cipher.letter_to_sum["ת"], "301")  # 300+1
        self.assertEqual(self.cipher.letter_to_sum["כ"], "700")  # 300+400

    def test_inverse_sum_to_letter(self):
        for letter, s in self.cipher.letter_to_sum.items():
            self.assertEqual(self.cipher.sum_to_letter[s], letter)


class TestChecksum(unittest.TestCase):
    def setUp(self):
        self.cipher = get_default_cipher()

    def test_empty(self):
        expected = hashlib.sha256(b"").hexdigest()
        self.assertEqual(self.cipher.checksum(""), expected)
        self.assertEqual(
            self.cipher.checksum(""),
            "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        )

    def test_known_vector(self):
        heb = self.cipher.transliterate_english_to_hebrew("hello")
        self.assertEqual(heb, "העללו")
        self.assertEqual(
            self.cipher.checksum(heb),
            "6c47c22e0d41e8d46e3f20068d7c016f5782e56ec49a1ccb119d40e21d2cc766",
        )

    def test_checksum_of_hebrew_form(self):
        # The original application always checksums the post-transliteration
        # (Hebrew) string, never the raw English input.
        heb = self.cipher.transliterate_english_to_hebrew("Hello")
        self.assertEqual(heb, "העללו")
        self.assertEqual(
            self.cipher.checksum(heb),
            "6c47c22e0d41e8d46e3f20068d7c016f5782e56ec49a1ccb119d40e21d2cc766",
        )
        # Raw English produces a different digest (expected)
        self.assertNotEqual(self.cipher.checksum("Hello"), self.cipher.checksum(heb))


class TestUnicodeHandling(unittest.TestCase):
    def setUp(self):
        self.cipher = get_default_cipher()

    def test_non_ascii_unknown(self):
        # Characters outside the Hebrew alphabet and English map stay as-is
        text = "א☃ב"  # aleph, snowman, bet
        enc = self.cipher.encode(text)
        self.assertEqual(self.cipher.decode(enc), text)

    def test_emoji_and_symbols(self):
        text = "A😀B"
        heb = self.cipher.transliterate_english_to_hebrew(text)
        self.assertIn("😀", heb)
        enc = self.cipher.encode(heb)
        self.assertEqual(self.cipher.decode(enc), heb)


if __name__ == "__main__":
    unittest.main()
