# -*- coding: utf-8 -*-
"""FPGA host protocol unit tests (no hardware required)."""

import unittest
import struct
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from fpga.host.loader import (
    encode_imem_cmd,
    encode_table_cmd,
    encode_const_cmd,
    encode_start,
    encode_status,
    encode_vbuf_cmd,
    build_cipher_blob,
)


class TestFPGAProtocol(unittest.TestCase):
    def test_imem_header(self):
        blob = b"\x01\x02\x03"
        cmd = encode_imem_cmd(blob)
        self.assertEqual(cmd[0], 0x01)
        self.assertEqual(struct.unpack_from("<H", cmd, 1)[0], 3)
        self.assertEqual(cmd[3:], blob)

    def test_table_cmd(self):
        cmd = encode_table_cmd(2, ord("A"), 10)
        self.assertEqual(cmd[0], 0x02)
        self.assertEqual(cmd[1], 2)
        self.assertEqual(cmd[2], ord("A"))
        self.assertEqual(struct.unpack_from("<I", cmd, 3)[0], 10)

    def test_const_cmd(self):
        cmd = encode_const_cmd(1, 4)
        self.assertEqual(cmd[0], 0x03)
        self.assertEqual(cmd[1], 1)
        self.assertEqual(struct.unpack_from("<I", cmd, 2)[0], 4)

    def test_start_status(self):
        self.assertEqual(encode_start(), b"\x04")
        self.assertEqual(encode_status(), b"\x05")

    def test_vbuf_cmd(self):
        cmd = encode_vbuf_cmd(7, 99)
        self.assertEqual(cmd[0], 0x06)
        self.assertEqual(struct.unpack_from("<H", cmd, 1)[0], 7)
        self.assertEqual(struct.unpack_from("<I", cmd, 3)[0], 99)

    def test_cipher_blob_builds(self):
        blob = build_cipher_blob()
        self.assertTrue(blob.startswith(b"BBLP"))
        self.assertGreater(len(blob), 100)
        self.assertLess(len(blob), 8192)


if __name__ == "__main__":
    unittest.main()
