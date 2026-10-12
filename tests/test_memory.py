# -*- coding: utf-8 -*-
"""
Memory hierarchy model tests (Sprint 6).
"""

import unittest
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from babel.programs.angelic_cipher_ir import build_angelic_cipher_program
from babel.compiler import Compiler
from babel.isa import encode_program
from babel.memory import MemorySystem, DEFAULT_VECTOR_ELEMS
from babel.vector import VectorEngine
from reference.angelic_cipher import (
    ENGLISH_TO_HEBREW,
    DEFAULT_GEMATRIA,
    DEFAULT_ANGELIC_PAIRS,
    get_default_cipher,
)


class TestMemorySystemBasics(unittest.TestCase):
    def setUp(self):
        self.mem = MemorySystem()

    def test_load_program(self):
        codes = Compiler().compile_program(build_angelic_cipher_program())
        blob = encode_program(codes)
        self.mem.load_program(blob)
        self.assertIn("transliterate", self.mem.program)
        self.assertIn("encode", self.mem.program)
        self.assertEqual(self.mem.imem_used, len(blob))
        self.assertLess(len(blob), len(self.mem.imem))

    def test_load_tables(self):
        self.mem.load_tables(
            {
                "ENGLISH_TO_HEBREW": ENGLISH_TO_HEBREW,
                "GEMATRIA": DEFAULT_GEMATRIA,
            }
        )
        self.assertEqual(len(self.mem.const["ENGLISH_TO_HEBREW"]), 30)
        self.assertEqual(len(self.mem.const["GEMATRIA"]), 22)

    def test_scratch_push_pop(self):
        self.mem.alloc_frame(2)
        self.mem.local_write(0, "a")
        self.mem.local_write(1, "b")
        self.mem.push(10)
        self.mem.push(20)
        self.assertEqual(self.mem.pop(), 20)
        self.assertEqual(self.mem.pop(), 10)
        self.assertEqual(self.mem.local_read(0), "a")

    def test_scratch_underflow(self):
        self.mem.alloc_frame(0)
        with self.assertRaises(IndexError):
            self.mem.pop()

    def test_frame_stack(self):
        self.mem.alloc_frame(1)
        self.mem.local_write(0, 42)
        self.mem.push_frame(return_pc=100)
        self.mem.alloc_frame(1)
        self.mem.local_write(0, 99)
        rec = self.mem.pop_frame()
        self.assertEqual(rec.return_pc, 100)
        self.assertEqual(self.mem.local_read(0), 42)

    def test_vector_regions(self):
        self.mem.v_write("KEYS", list("שלום"))
        self.assertEqual(self.mem.v_read("KEYS"), ["ש", "ל", "ו", "ם"])
        self.mem.v_alloc("MASK", 4, False)
        self.assertEqual(self.mem.v_read("MASK"), [False, False, False, False])

    def test_vector_capacity(self):
        with self.assertRaises(ValueError):
            self.mem.v_alloc("BIG", DEFAULT_VECTOR_ELEMS + 1)

    def test_host_io(self):
        self.mem.host_write_in("hello")
        self.assertEqual(self.mem.host_read_in_text(), "hello")
        self.mem.host_write_out(["triple"])
        self.assertEqual(self.mem.host_read_out(), ["triple"])

    def test_footprint_after_cipher_load(self):
        codes = Compiler().compile_program(build_angelic_cipher_program())
        blob = encode_program(codes)
        self.mem.load_program(blob)
        self.mem.load_tables({"ENGLISH_TO_HEBREW": ENGLISH_TO_HEBREW})
        fp = self.mem.footprint()
        self.assertGreater(fp["imem_bytes"], 100)
        self.assertLess(fp["imem_bytes"], fp["imem_capacity"])
        self.assertEqual(fp["tables"], 1)


class TestMemoryBackedVectorPath(unittest.TestCase):
    def setUp(self):
        self.mem = MemorySystem()
        self.v = VectorEngine()
        self.ref = get_default_cipher()
        letter_to_sum = {
            ch: str(DEFAULT_GEMATRIA[a] + DEFAULT_GEMATRIA[b])
            for ch, (a, b) in DEFAULT_ANGELIC_PAIRS.items()
        }
        self.mem.load_tables(
            {
                "ENGLISH_TO_HEBREW": ENGLISH_TO_HEBREW,
                "LETTER_TO_SUM": letter_to_sum,
            }
        )

    def test_transliterate_via_memory(self):
        self.mem.host_write_in("hello")
        text = self.mem.host_read_in_text().upper()
        table = self.mem.const["ENGLISH_TO_HEBREW"]
        result = self.v.scan_longest_match(text, table)
        self.mem.host_write_out(result)
        self.assertEqual(
            self.mem.host_read_out(),
            self.ref.transliterate_english_to_hebrew("hello"),
        )

    def test_encode_lookups_via_memory(self):
        heb = self.ref.transliterate_english_to_hebrew("hello")
        chars = list(heb)
        self.mem.v_write("KEYS", chars)
        table = self.mem.const["LETTER_TO_SUM"]
        mask = self.v.batch_has_key(self.mem.v_read("KEYS"), table)
        vals = self.v.batch_lookup(self.mem.v_read("KEYS"), table, "")
        self.mem.v_write("MASK", mask)
        self.mem.v_write("VALS", vals)
        self.assertTrue(all(self.mem.v_read("MASK")))
        self.assertEqual(len(self.mem.v_read("VALS")), len(chars))
        ref_enc = self.ref.encode(heb)
        self.assertEqual(self.mem.v_read("VALS")[0], ref_enc[0][0])


if __name__ == "__main__":
    unittest.main()
